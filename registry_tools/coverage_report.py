from __future__ import annotations

import argparse
import concurrent.futures
import json
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY = SCRIPT_DIR.parent / "data" / "clubs_registry.json"
DEFAULT_OUT = SCRIPT_DIR.parent / "data" / "coverage_summary.json"

STRUCTURED_ATS_PROVIDERS = {
    "efl_irecruit",
    "teamtailor",
    "talos_ats",
    "workday",
    "pinpoint",
    "hibob",
    "tribepad",
    "corehr",
    "cloud_online_recruitment",
    "greenhouse",
    "lever",
    "personio",
    "teamwork_online",
    "softgarden",
    "hrworks",
    "sap_successfactors",
    "paylocity",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def probe_url(url: str, timeout: int = 12) -> tuple[int | None, str | None]:
    """Check whether a career portal or feed endpoint is reachable."""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(
            url,
            method=method,
            headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return int(resp.status), None
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in (400, 403, 405, 501):
                continue
            return int(exc.code), f"HTTP {exc.code}"
        except Exception as exc:
            if method == "HEAD":
                continue
            return None, str(exc)
    return None, "Probe failed"


def run_live_probes(clubs: list[dict[str, Any]], max_workers: int = 8) -> None:
    """Probe each club's career_url in parallel and update health fields in-place."""
    now_iso = utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")
    unique_urls = {
        c["career_url"]
        for c in clubs
        if c.get("career_url") and c.get("monitor_status") != "needs_verification"
    }

    url_results: dict[str, tuple[int | None, str | None]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {pool.submit(probe_url, url): url for url in unique_urls}
        for future in concurrent.futures.as_completed(future_map):
            url = future_map[future]
            url_results[url] = future.result()

    for club in clubs:
        url = club.get("career_url")
        if not url or club.get("monitor_status") == "needs_verification":
            continue
        status, err = url_results.get(url, (None, "Not probed"))
        club["last_checked_utc"] = now_iso
        club["last_http_status"] = status
        if status is not None and 200 <= status < 400:
            club["consecutive_failures"] = 0
            club["monitor_status"] = "active"
        else:
            club["consecutive_failures"] = int(club.get("consecutive_failures", 0)) + 1
            club["last_error"] = err


def is_healthy_live(club: dict[str, Any], freshness_hours: int = 48) -> bool:
    if club.get("monitor_status") != "active":
        return False
    status = club.get("last_http_status")
    if status is None or not (200 <= int(status) < 400):
        return False
    if int(club.get("consecutive_failures", 0)) > 0:
        return False
    checked = parse_iso_utc(club.get("last_checked_utc"))
    if checked is None:
        return False
    return (utc_now() - checked) <= timedelta(hours=freshness_hours)


def pct(num: int, den: int) -> float:
    return round((num / den) * 100.0, 1) if den > 0 else 0.0


def compute_coverage(registry: dict[str, Any]) -> dict[str, Any]:
    leagues_by_id = {lg["league_id"]: lg for lg in registry.get("leagues", [])}
    clubs = registry.get("clubs", [])

    league_summaries: list[dict[str, Any]] = []
    ats_counter: Counter[str] = Counter()
    gaps: list[dict[str, str]] = []

    for lg_id, lg in leagues_by_id.items():
        lg_clubs = [c for c in clubs if c.get("league_id") == lg_id]
        total = int(lg.get("total_clubs", len(lg_clubs)))

        no_portal = [c for c in lg_clubs if c.get("source_tier") == "tier3_no_public_portal"]
        addressable = max(0, total - len(no_portal))

        mapped_direct = [
            c
            for c in lg_clubs
            if c.get("career_url")
            and c.get("monitor_status") != "needs_verification"
            and c.get("source_tier") in ("tier1_direct", "tier2_league_ats")
        ]
        structured_ats = [
            c
            for c in mapped_direct
            if c.get("ats_provider") in STRUCTURED_ATS_PROVIDERS and c.get("ats_verified")
        ]
        healthy_live = [c for c in mapped_direct if is_healthy_live(c)]

        for c in lg_clubs:
            ats_counter[c.get("ats_provider", "unknown")] += 1
            if c.get("monitor_status") == "needs_verification":
                gaps.append(
                    {
                        "league": lg["name"],
                        "club": c["name"],
                        "issue": "needs_verification",
                        "notes": c.get("notes", ""),
                    }
                )
            elif int(c.get("consecutive_failures", 0)) > 0:
                gaps.append(
                    {
                        "league": lg["name"],
                        "club": c["name"],
                        "issue": f"probe_failed ({c.get('last_http_status')})",
                        "notes": c.get("career_url", ""),
                    }
                )

        league_summaries.append(
            {
                "league_id": lg_id,
                "league_name": lg["name"],
                "continent": lg.get("continent", "Europe"),
                "total_clubs": total,
                "addressable_clubs": addressable,
                "mapped_direct_count": len(mapped_direct),
                "structured_ats_count": len(structured_ats),
                "healthy_live_count": len(healthy_live),
                "mapped_pct": pct(len(mapped_direct), total),
                "addressable_mapped_pct": pct(len(mapped_direct), addressable),
                "structured_ats_pct": pct(len(structured_ats), total),
                "live_health_pct": pct(len(healthy_live), total),
            }
        )

    tot_clubs = sum(x["total_clubs"] for x in league_summaries)
    tot_addressable = sum(x["addressable_clubs"] for x in league_summaries)
    tot_mapped = sum(x["mapped_direct_count"] for x in league_summaries)
    tot_structured = sum(x["structured_ats_count"] for x in league_summaries)
    tot_healthy = sum(x["healthy_live_count"] for x in league_summaries)

    return {
        "generated_utc": utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "season": registry.get("season", ""),
        "overall": {
            "total_clubs": tot_clubs,
            "addressable_clubs": tot_addressable,
            "mapped_direct_count": tot_mapped,
            "structured_ats_count": tot_structured,
            "healthy_live_count": tot_healthy,
            "mapped_pct": pct(tot_mapped, tot_clubs),
            "addressable_mapped_pct": pct(tot_mapped, tot_addressable),
            "structured_ats_pct": pct(tot_structured, tot_clubs),
            "live_health_pct": pct(tot_healthy, tot_clubs),
        },
        "by_league": league_summaries,
        "ats_breakdown": [
            {"ats_provider": k, "club_count": v, "share_pct": pct(v, tot_clubs)}
            for k, v in ats_counter.most_common()
        ],
        "actionable_gaps": gaps,
    }


def print_report(summary: dict[str, Any]) -> None:
    ov = summary["overall"]
    print("\n=== DIRECT CLUB COVERAGE REPORT ===")
    print(f"Season: {summary['season']} | Generated: {summary['generated_utc']}\n")
    header = (
        f"{'League':<22} {'Clubs':>5} {'Mapped':>14} "
        f"{'Structured ATS':>16} {'Live Healthy':>14}"
    )
    print(header)
    print("-" * len(header))
    for row in summary["by_league"]:
        print(
            f"{row['league_name']:<22} "
            f"{row['total_clubs']:>5} "
            f"{row['mapped_direct_count']:>2}/{row['total_clubs']:<2} ({row['mapped_pct']:>5.1f}%) "
            f"{row['structured_ats_count']:>2}/{row['total_clubs']:<2} ({row['structured_ats_pct']:>5.1f}%) "
            f"{row['healthy_live_count']:>2}/{row['total_clubs']:<2} ({row['live_health_pct']:>5.1f}%)"
        )
    print("-" * len(header))
    print(
        f"{'OVERALL':<22} "
        f"{ov['total_clubs']:>5} "
        f"{ov['mapped_direct_count']:>3}/{ov['total_clubs']:<3} ({ov['mapped_pct']:>5.1f}%) "
        f"{ov['structured_ats_count']:>2}/{ov['total_clubs']:<3} ({ov['structured_ats_pct']:>5.1f}%) "
        f"{ov['healthy_live_count']:>2}/{ov['total_clubs']:<3} ({ov['live_health_pct']:>5.1f}%)"
    )

    print("\n=== ATS ADAPTER LEVERAGE ===")
    for item in summary["ats_breakdown"]:
        print(f"  - {item['ats_provider']:<28} {item['club_count']:>2} clubs ({item['share_pct']:>4.1f}%)")

    if summary["actionable_gaps"]:
        print("\n=== ACTIONABLE GAPS / FIXES NEEDED ===")
        for gap in summary["actionable_gaps"]:
            print(f"  * [{gap['league']}] {gap['club']} -> {gap['issue']}: {gap['notes']}")
    else:
        print("\nNo verification or health gaps detected.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute direct football club coverage metrics.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Run live HTTP checks against mapped career URLs and persist health status.",
    )
    args = parser.parse_args()

    registry = json.loads(args.registry.read_text(encoding="utf-8"))

    if args.probe:
        print("Probing mapped club career URLs...")
        run_live_probes(registry["clubs"])
        args.registry.write_text(
            json.dumps(registry, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    summary = compute_coverage(registry)
    args.out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_report(summary)
    print(f"\nSaved machine-readable summary to: {args.out.resolve()}")


if __name__ == "__main__":
    main()
