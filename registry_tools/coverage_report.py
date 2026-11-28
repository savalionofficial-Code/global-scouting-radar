#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar — Coverage & Health Telemetry Builder (v2.0)
======================================================================================
Fuses data/clubs_registry.json + data/audit_report.csv (emitted by direct_scraper.py v2.0
--emit-audit) into data/coverage_summary.json for:
  - frontend/global-scouting-map.html (Coverage & Health tab via coverage-health.js)
  - desktop/desktop_app.py (live Windows system tray health indicator & alerts)
  - GitHub Pages static telemetry endpoint

Usage:
  python registry_tools/coverage_report.py
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_REGISTRY = PROJECT_ROOT / "data" / "clubs_registry.json"
DEFAULT_AUDIT_CSV = PROJECT_ROOT / "data" / "audit_report.csv"
DEFAULT_OPPORTUNITIES = PROJECT_ROOT / "data" / "opportunities.json"
DEFAULT_OUT = PROJECT_ROOT / "data" / "coverage_summary.json"


def _to_int(val: Any, default: int = 0) -> int:
    try:
        if val is None or str(val).strip() == "":
            return default
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def _to_int_or_none(val: Any) -> int | None:
    try:
        if val is None or str(val).strip() == "":
            return None
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return None


def _load_audit_rows(csv_path: Path) -> dict[str, dict[str, Any]]:
    if not csv_path.exists():
        return {}
    by_club: dict[str, dict[str, Any]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            cid = (row.get("club_id") or "").strip()
            if cid:
                by_club[cid] = row
    return by_club


def _infer_tier_from_registry(club: dict[str, Any]) -> str:
    if not club.get("career_url") or club.get("monitor_status") == "needs_verification":
        return "SKIP_UNVERIFIED_GAP"
    st = club.get("last_http_status")
    fails = _to_int(club.get("consecutive_failures"), 0)
    if fails > 0 or (st is not None and not (200 <= int(st) < 400)):
        return "FAIL_BLOCKED_OR_HTTP"
    if st is not None and 200 <= int(st) < 400:
        return "PASS_BOARD_VERIFIED"
    return "WARN_SILENT_EMPTY_OR_JS"


def build_coverage_summary(
    registry_path: Path, audit_csv_path: Path, opportunities_path: Path
) -> dict[str, Any]:
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    leagues = registry.get("leagues", [])
    leagues_by_id = {lg["league_id"]: lg for lg in leagues}
    clubs = registry.get("clubs", [])
    audit_by_club = _load_audit_rows(audit_csv_path)

    # Pull batch timestamp from opportunities.json if available, else current UTC
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    feed_direct_roles = 0
    feed_curated_roles = 0
    if opportunities_path.exists():
        try:
            opp = json.loads(opportunities_path.read_text(encoding="utf-8"))
            if isinstance(opp, dict):
                if opp.get("generated_utc"):
                    generated_utc = str(opp["generated_utc"])
                feed_direct_roles = _to_int(opp.get("direct_club_roles"), 0)
                feed_curated_roles = _to_int(opp.get("curated_pathways"), 0)
        except Exception:
            pass

    club_records: list[dict[str, Any]] = []
    for club in clubs:
        cid = club["club_id"]
        lg_id = club["league_id"]
        lg = leagues_by_id.get(lg_id, {"league_id": lg_id, "name": lg_id, "country": "", "continent": "Europe"})
        arow = audit_by_club.get(cid)

        if arow:
            tier = (arow.get("confidence_tier") or "WARN_SILENT_EMPTY_OR_JS").strip()
            used_pw = str(arow.get("used_playwright") or "").strip().lower() in ("yes", "true", "1")
            http_status = _to_int_or_none(arow.get("http_status"))
            duration_ms = _to_int(arow.get("duration_ms"), 0)
            raw_count = _to_int(arow.get("raw_extracted_count"), 0)
            scoped_count = _to_int(arow.get("club_scoped_count"), 0)
            non_boiler = _to_int(arow.get("non_boilerplate_count"), 0)
            rel_count = _to_int(arow.get("relevant_count"), 0)
            flags = [f.strip() for f in (arow.get("diagnostic_flags") or "").split(";") if f.strip()]
            err_msg = (arow.get("error_message") or "").strip()
            sample_rel = [s.strip() for s in (arow.get("sample_relevant") or "").split(" | ") if s.strip()]
            sample_oth = [s.strip() for s in (arow.get("sample_other") or "").split(" | ") if s.strip()]
            rec_action = (arow.get("recommended_action") or "").strip()
            endpoint = (arow.get("endpoint_url") or club.get("feed_endpoint") or club.get("career_url") or "").strip()
        else:
            tier = _infer_tier_from_registry(club)
            used_pw = False
            http_status = _to_int_or_none(club.get("last_http_status"))
            duration_ms = 0
            raw_count = 0
            scoped_count = 0
            non_boiler = 0
            rel_count = 0
            flags = ["NEEDS_VERIFICATION"] if tier == "SKIP_UNVERIFIED_GAP" else []
            err_msg = str(club.get("last_error") or "")
            sample_rel = []
            sample_oth = []
            rec_action = str(club.get("notes") or "")
            endpoint = str(club.get("feed_endpoint") or club.get("career_url") or "")

        club_records.append(
            {
                "club_id": cid,
                "name": club["name"],
                "city": club.get("city", ""),
                "league_id": lg_id,
                "league_name": lg.get("name", lg_id),
                "country": lg.get("country", ""),
                "continent": lg.get("continent", "Europe"),
                "ats_provider": club.get("ats_provider", "unknown"),
                "confidence_tier": tier,
                "used_playwright": used_pw,
                "playwright_recovered": "PLAYWRIGHT_RECOVERED" in flags,
                "shared_board_zero": "SHARED_BOARD_ZERO_TODAY" in flags,
                "http_status": http_status,
                "duration_ms": duration_ms,
                "raw_count": raw_count,
                "scoped_count": scoped_count,
                "non_boilerplate_count": non_boiler,
                "relevant_count": rel_count,
                "sample_relevant": sample_rel[:5],
                "sample_other": sample_oth[:3],
                "flags": flags,
                "error_message": err_msg,
                "recommended_action": rec_action,
                "url": club.get("career_url") or endpoint,
                "endpoint_url": endpoint,
                "last_checked_utc": club.get("last_checked_utc") or generated_utc,
            }
        )

    total = len(club_records)
    tier_counts = Counter(c["confidence_tier"] for c in club_records)
    verified = tier_counts["PASS_ROLES_FOUND"] + tier_counts["PASS_BOARD_VERIFIED"]
    gaps = tier_counts["SKIP_UNVERIFIED_GAP"]
    mapped = total - gaps
    pw_recovered = sum(1 for c in club_records if c["playwright_recovered"])
    shared_zeros = sum(1 for c in club_records if c["shared_board_zero"])
    total_roles = sum(c["relevant_count"] for c in club_records)

    headline = {
        "total_clubs": total,
        "mapped_clubs": mapped,
        "unverified_gaps": gaps,
        "verified_working": verified,
        "verified_working_pct_all": round((verified / total) * 100.0, 1) if total else 0.0,
        "verified_working_pct_mapped": round((verified / mapped) * 100.0, 1) if mapped else 0.0,
        "pass_roles_found": tier_counts["PASS_ROLES_FOUND"],
        "pass_board_verified": tier_counts["PASS_BOARD_VERIFIED"],
        "warn_silent_empty": tier_counts["WARN_SILENT_EMPTY_OR_JS"],
        "fail_blocked_http": tier_counts["FAIL_BLOCKED_OR_HTTP"],
        "playwright_recovered": pw_recovered,
        "shared_board_zero_today": shared_zeros,
        "total_roles_found": total_roles,
        "active_direct_roles_in_feed": feed_direct_roles or total_roles,
        "curated_pathways_in_feed": feed_curated_roles,
    }

    # Per-league breakdown
    league_rows: list[dict[str, Any]] = []
    league_ids_ordered = [lg["league_id"] for lg in leagues] + [
        lid for lid in dict.fromkeys(c["league_id"] for c in club_records) if lid not in leagues_by_id
    ]
    for lg_id in league_ids_ordered:
        lg_clubs = [c for c in club_records if c["league_id"] == lg_id]
        if not lg_clubs:
            continue
        lg_meta = leagues_by_id.get(lg_id, {"name": lg_id, "country": "", "continent": "Europe"})
        lc = Counter(c["confidence_tier"] for c in lg_clubs)
        lg_ok = lc["PASS_ROLES_FOUND"] + lc["PASS_BOARD_VERIFIED"]
        lg_gap = lc["SKIP_UNVERIFIED_GAP"]
        lg_mapped = len(lg_clubs) - lg_gap
        league_rows.append(
            {
                "league_id": lg_id,
                "name": lg_meta.get("name", lg_id),
                "country": lg_meta.get("country", ""),
                "continent": lg_meta.get("continent", "Europe"),
                "clubs": len(lg_clubs),
                "mapped": lg_mapped,
                "verified_working": lg_ok,
                "pass_roles": lc["PASS_ROLES_FOUND"],
                "pass_verified_zero": lc["PASS_BOARD_VERIFIED"],
                "warn": lc["WARN_SILENT_EMPTY_OR_JS"],
                "fail": lc["FAIL_BLOCKED_OR_HTTP"],
                "gap": lg_gap,
                "playwright_recovered": sum(1 for c in lg_clubs if c["playwright_recovered"]),
                "roles_found": sum(c["relevant_count"] for c in lg_clubs),
                "verified_pct": round((lg_ok / len(lg_clubs)) * 100.0, 1),
                "mapped_verified_pct": round((lg_ok / lg_mapped) * 100.0, 1) if lg_mapped else 0.0,
            }
        )

    # Per-ATS adapter breakdown
    adapter_rows: list[dict[str, Any]] = []
    for prov, cnt in Counter(c["ats_provider"] for c in club_records).most_common():
        pr = [c for c in club_records if c["ats_provider"] == prov]
        ok = sum(1 for c in pr if c["confidence_tier"] in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"))
        pw = sum(1 for c in pr if c["playwright_recovered"])
        wn = sum(1 for c in pr if c["confidence_tier"] == "WARN_SILENT_EMPTY_OR_JS")
        fl = sum(1 for c in pr if c["confidence_tier"] == "FAIL_BLOCKED_OR_HTTP")
        gp = sum(1 for c in pr if c["confidence_tier"] == "SKIP_UNVERIFIED_GAP")
        rf = sum(c["relevant_count"] for c in pr)
        adapter_rows.append(
            {
                "ats_provider": prov,
                "clubs": cnt,
                "verified_working": ok,
                "verified_pct": round((ok / cnt) * 100.0, 1) if cnt else 0.0,
                "playwright_recovered": pw,
                "warn": wn,
                "fail": fl,
                "gap": gp,
                "roles_found": rf,
            }
        )

    triage_queue = [
        {
            "club_id": c["club_id"],
            "name": c["name"],
            "league_id": c["league_id"],
            "league_name": c["league_name"],
            "ats_provider": c["ats_provider"],
            "confidence_tier": c["confidence_tier"],
            "http_status": c["http_status"],
            "flags": c["flags"],
            "error_message": c["error_message"],
            "recommended_action": c["recommended_action"],
            "url": c["url"],
        }
        for c in club_records
        if c["confidence_tier"] in ("FAIL_BLOCKED_OR_HTTP", "WARN_SILENT_EMPTY_OR_JS")
    ]

    return {
        "schema_version": "2.0",
        "generated_utc": generated_utc,
        "audit_source": "audit_report.csv" if audit_by_club else "clubs_registry.json",
        "headline": headline,
        "leagues": league_rows,
        "adapters": adapter_rows,
        "triage_queue": triage_queue,
        "clubs": club_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build data/coverage_summary.json from registry + audit CSV.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--opportunities", type=Path, default=DEFAULT_OPPORTUNITIES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    payload = build_coverage_summary(args.registry, args.audit_csv, args.opportunities)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    hl = payload["headline"]
    print(
        f"Rebuilt {args.out.name} (schema v2.0 | source={payload['audit_source']}): "
        f"{hl['verified_working']}/{hl['total_clubs']} ({hl['verified_working_pct_all']}%) overall | "
        f"{hl['verified_working']}/{hl['mapped_clubs']} ({hl['verified_working_pct_mapped']}%) mapped | "
        f"{hl['total_roles_found']} roles | {hl['playwright_recovered']} PW recovered | "
        f"{len(payload['triage_queue'])} triage."
    )


if __name__ == "__main__":
    main()
