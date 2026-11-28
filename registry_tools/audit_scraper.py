#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar — Direct Feed Confidence Auditor (v1.2)
=================================================================================
Audits all 128 clubs in data/clubs_registry.json using the exact production
adapters from registry_tools/direct_scraper.py.

v1.2 Upgrades:
  - Routes hibob and redbull_jobs to their dedicated JSON API adapters.
  - Prints exact exception/error messages in the Markdown triage table (no more opaque "ERR").
  - Adds `--inspect <club_id>` deep-dive mode to print exact HTTP status, error text,
    response length, first 12 extracted anchors/hrefs, and raw HTML snippet for any club.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import direct_scraper as ds  # noqa: E402

DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"
DEFAULT_CSV_OUT = PROJECT_ROOT / "data" / "audit_report.csv"
DEFAULT_MD_OUT = PROJECT_ROOT / "data" / "audit_report.md"

WAF_BLOCK_PAGE_RE = re.compile(
    r"(<title>\s*(?:just\s+a\s+moment|attention\s+required!\s*\|\s*cloudflare|access\s+denied)\b|"
    r"cf-browser-verification|checking\s+if\s+the\s+site\s+connection\s+is\s+secure|"
    r"verify\s+you\s+are\s+human|sorry,\s+you\s+have\s+been\s+blocked|"
    r"pardon\s+our\s+interruption|datadome\s+captcha|incapsula\s+incident)",
    re.IGNORECASE,
)

JS_SPA_SHELL_RE = re.compile(
    r"(you need to enable javascript|please enable javascript|"
    r"javascript is required|<div\s+id=[\"'](?:root|app|__next)[\"']\s*>\s*</div>|"
    r"<app-root\b[^>]*>\s*</app-root>)",
    re.IGNORECASE,
)

BOILERPLATE_LINK_RE = re.compile(
    r"^(home|about|about us|contact|contact us|careers|jobs|vacancies|vacatures|"
    r"karriere|stellenangebote|news|nieuws|actualit[eé]s|tickets|shop|store|club|"
    r"academy|foundation|privacy|privacy policy|cookie|cookies|terms|legal|"
    r"accessibility|safeguarding|equality|diversity|login|sign in|register|"
    r"apply|apply now|read more|learn more|view all|search|skip to|menu|close|"
    r"back to|next|previous|men|women|first team|matches|fixtures|results|table|"
    r"squad|players|stadium|hospitality|partners|sponsors|media|press|faq|help)$",
    re.IGNORECASE,
)


@dataclass
class ClubAuditRow:
    club_id: str
    club_name: str
    league_id: str
    league_name: str
    ats_provider: str
    endpoint_url: str
    confidence_tier: str
    http_status: int | None
    duration_ms: int
    raw_extracted_count: int
    club_scoped_count: int
    non_boilerplate_count: int
    relevant_count: int
    diagnostic_flags: list[str] = field(default_factory=list)
    error_message: str = ""
    sample_relevant: list[str] = field(default_factory=list)
    sample_other: list[str] = field(default_factory=list)
    recommended_action: str = ""


def _is_boilerplate_title(title: str) -> bool:
    t = ds.normalize_job_title(title)
    if len(t) < 5:
        return True
    if t.lower() in ds.BARE_SECTION_HEADERS or t.lower() in ds.GENERIC_CTA_LINKS:
        return True
    if BOILERPLATE_LINK_RE.match(t):
        return True
    if " " not in t and not ds.is_relevant_football_role(t):
        return True
    return False


def _inspect_html_signals(html_text: str, status: int | None, extracted_count: int) -> list[str]:
    flags: list[str] = []
    if not html_text:
        return flags
    sample = html_text[:30000]
    if status in (403, 429, 503) and ("cloudflare" in sample.lower() or WAF_BLOCK_PAGE_RE.search(sample)):
        flags.append("WAF_OR_CLOUDFLARE")
    elif WAF_BLOCK_PAGE_RE.search(sample) and extracted_count == 0:
        flags.append("WAF_OR_CLOUDFLARE")

    if JS_SPA_SHELL_RE.search(sample) and extracted_count == 0:
        flags.append("JS_SPA_SHELL")
    if len(html_text.strip()) < 1200:
        flags.append("VERY_SHORT_BODY")
    return flags


def _call_adapter(club: dict[str, Any], fetcher: Any) -> tuple[int | None, list[ds.RawListing], str]:
    provider = club.get("ats_provider", "unknown")
    if provider == "teamtailor":
        return ds.adapter_teamtailor_rss(club, fetcher)
    if provider == "workday":
        return ds.adapter_workday_cxs(club, fetcher)
    if provider == "pinpoint":
        return ds.adapter_pinpoint_json(club, fetcher)
    if provider == "hibob":
        return ds.adapter_hibob_json(club, fetcher)
    if provider == "redbull_jobs":
        return ds.adapter_redbull_jobs(club, fetcher)
    if provider == "teamwork_online":
        return ds.adapter_teamwork_online(club, fetcher)
    if provider == "efl_irecruit":
        return ds.adapter_efl_irecruit(club, fetcher)
    if provider == "paylocity":
        return ds.adapter_paylocity(club, fetcher)
    if provider == "club_news_feed":
        return ds.adapter_rss_or_html(club, fetcher)
    return ds.adapter_multilingual_html(club, fetcher)


def audit_single_club(
    club: dict[str, Any], league: dict[str, Any], fetcher: ds.SharedHTTPFetcher
) -> ClubAuditRow:
    club_id = club["club_id"]
    club_name = club["name"]
    league_id = league["league_id"]
    league_name = league["name"]
    provider = club.get("ats_provider", "unknown")
    endpoint = club.get("feed_endpoint") or club.get("career_url") or ""

    if not endpoint or club.get("monitor_status") == "needs_verification":
        return ClubAuditRow(
            club_id=club_id,
            club_name=club_name,
            league_id=league_id,
            league_name=league_name,
            ats_provider=provider,
            endpoint_url=endpoint,
            confidence_tier="SKIP_UNVERIFIED_GAP",
            http_status=None,
            duration_ms=0,
            raw_extracted_count=0,
            club_scoped_count=0,
            non_boilerplate_count=0,
            relevant_count=0,
            diagnostic_flags=["NEEDS_VERIFICATION"],
            error_message=club.get("notes", ""),
            recommended_action="Verify official club career URL or confirm tier3_no_public_portal.",
        )

    t0 = time.perf_counter()

    class _SpyFetcher:
        def __init__(self, inner: ds.SharedHTTPFetcher) -> None:
            self._inner = inner
            self.last_body = ""

        def get(self, url: str, use_cache: bool = False):
            st, body, er = self._inner.get(url, use_cache=use_cache)
            if body:
                self.last_body = body
            return st, body, er

        def post_form(self, url: str, data: dict[str, str], referer: str | None = None):
            st, body, er = self._inner.post_form(url, data, referer=referer)
            if body:
                self.last_body = body
            return st, body, er

        def post_json(self, url: str, payload: dict[str, Any], extra_headers: dict[str, str] | None = None):
            return self._inner.post_json(url, payload, extra_headers=extra_headers)

    spy = _SpyFetcher(fetcher)

    try:
        status, raw_list, err = _call_adapter(club, spy)
    except Exception as exc:
        status, raw_list, err = None, [], f"Adapter exception: {exc}"

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    flags = _inspect_html_signals(spy.last_body, status, len(raw_list))

    if err or status is None or not (200 <= status < 400) or "WAF_OR_CLOUDFLARE" in flags:
        short_err = (err or f"HTTP {status}")[:90].replace("|", "/")
        if status in (403, 429) or "WAF_OR_CLOUDFLARE" in flags:
            rec = f"Blocked ({short_err}): inspect hidden ATS JSON XHR or route to Playwright."
        elif status == 404:
            rec = f"URL 404 ({short_err}): club moved career page — re-verify URL."
        else:
            rec = f"Error ({short_err}): inspect with --inspect {club_id}."
        return ClubAuditRow(
            club_id=club_id,
            club_name=club_name,
            league_id=league_id,
            league_name=league_name,
            ats_provider=provider,
            endpoint_url=endpoint,
            confidence_tier="FAIL_BLOCKED_OR_HTTP",
            http_status=status,
            duration_ms=elapsed_ms,
            raw_extracted_count=len(raw_list),
            club_scoped_count=0,
            non_boilerplate_count=0,
            relevant_count=0,
            diagnostic_flags=sorted(set(flags)),
            error_message=err or f"HTTP {status}",
            recommended_action=rec,
        )

    club_scoped = ds.apply_company_filter(raw_list, club)
    if len(raw_list) > 0 and len(club_scoped) == 0 and club.get("company_filter"):
        flags.append("COMPANY_FILTER_DROPPED_ALL")

    relevant_titles: list[str] = []
    other_titles: list[str] = []
    seen_rel: set[str] = set()
    seen_oth: set[str] = set()

    for item in club_scoped:
        clean_t = ds.normalize_job_title(item.title)
        norm = ds.title_dedup_key(clean_t, club_name)
        if not norm:
            continue
        if ds.is_relevant_football_role(clean_t, item.summary):
            if norm not in seen_rel:
                seen_rel.add(norm)
                relevant_titles.append(clean_t)
        elif not _is_boilerplate_title(clean_t):
            if norm not in seen_oth:
                seen_oth.add(norm)
                other_titles.append(clean_t)

    non_boilerplate_count = len(relevant_titles) + len(other_titles)

    if relevant_titles:
        tier = "PASS_ROLES_FOUND"
        action = "Spot-check sample_relevant titles for false positives."
    elif non_boilerplate_count >= 1:
        tier = "PASS_BOARD_VERIFIED"
        action = "Healthy board; spot-check sample_other to confirm no missed scouting titles."
    else:
        tier = "WARN_SILENT_EMPTY_OR_JS"
        if "COMPANY_FILTER_DROPPED_ALL" in flags:
            action = f"Check company_filter '{club.get('company_filter')}' (board had {len(raw_list)} items, 0 matched filter)."
        elif "JS_SPA_SHELL" in flags:
            action = f"Client-side JS SPA detected: run --inspect {club_id} to find JSON XHR or enable Playwright."
        else:
            action = f"0 non-boilerplate listings parsed (raw={len(raw_list)}): run --inspect {club_id}."

    return ClubAuditRow(
        club_id=club_id,
        club_name=club_name,
        league_id=league_id,
        league_name=league_name,
        ats_provider=provider,
        endpoint_url=endpoint,
        confidence_tier=tier,
        http_status=status,
        duration_ms=elapsed_ms,
        raw_extracted_count=len(raw_list),
        club_scoped_count=len(club_scoped),
        non_boilerplate_count=non_boilerplate_count,
        relevant_count=len(relevant_titles),
        diagnostic_flags=sorted(set(flags)),
        error_message="",
        sample_relevant=relevant_titles[:5],
        sample_other=other_titles[:5],
        recommended_action=action,
    )


def inspect_club_deep(club: dict[str, Any], league: dict[str, Any], timeout: int) -> None:
    """Deep-dive diagnostic for a single club to eliminate blind troubleshooting."""
    endpoint = club.get("feed_endpoint") or club.get("career_url") or ""
    print(f"\n=== DEEP INSPECT: {club['name']} ({club['club_id']}) ===")
    print(f"League      : {league['name']} ({league['league_id']})")
    print(f"ATS Provider: {club.get('ats_provider')}")
    print(f"Endpoint    : {endpoint}")
    print(f"Comp Filter : {club.get('company_filter')}")

    fetcher = ds.SharedHTTPFetcher(timeout=timeout)
    status, body, err = fetcher.get(endpoint)
    print(f"\n[Raw GET] HTTP={status} | bytes={len(body)} | err={err or 'None'}")
    if body:
        m_title = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        if m_title:
            print(f"[HTML <title>] {ds.clean_text(m_title.group(1))}")
        _, anchors, headings, _ = ds._extract_dom_elements(body)
        print(f"[DOM Counts] anchors={len(anchors)} | headings={len(headings)}")
        print("[First 12 Anchors (text -> href)]")
        for href, txt, _ in anchors[:12]:
            print(f"   - {txt[:70]!r} -> {href[:95]}")
        print("[First 8 Headings]")
        for h_txt, _ in headings[:8]:
            print(f"   - {h_txt[:90]!r}")
        print(f"[Signals] __NEXT_DATA__={'YES' if '__NEXT_DATA__' in body else 'no'} | __doPostBack={'YES' if '__doPostBack' in body else 'no'}")
        iframes = re.findall(r"<iframe[^>]+src=['\"]([^'\"]+)['\"]", body, re.I)
        if iframes:
            print(f"[iFrames] {iframes[:5]}")
        pagers = [(t, h) for h, t, _ in anchors if t.lower() in ('next', 'next >', '2', '3', 'last') or 'page' in h.lower() or '__doPostBack' in h]
        if pagers:
            print(f"[Pagination Links] {pagers[:8]}")

    row = audit_single_club(club, league, fetcher)
    print(f"\n[Adapter Result] tier={row.confidence_tier} | raw={row.raw_extracted_count} | scoped={row.club_scoped_count} | non_boiler={row.non_boilerplate_count} | relevant={row.relevant_count}")
    print(f"[Flags] {row.diagnostic_flags} | err={row.error_message}")
    print(f"[Sample Relevant] {row.sample_relevant}")
    print(f"[Sample Other]    {row.sample_other}\n")


def write_csv_report(rows: list[ClubAuditRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "league_id", "league_name", "club_id", "club_name", "ats_provider",
        "confidence_tier", "http_status", "duration_ms", "raw_extracted_count",
        "club_scoped_count", "non_boilerplate_count", "relevant_count",
        "diagnostic_flags", "error_message", "sample_relevant", "sample_other",
        "recommended_action", "endpoint_url",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({
                "league_id": r.league_id, "league_name": r.league_name,
                "club_id": r.club_id, "club_name": r.club_name,
                "ats_provider": r.ats_provider, "confidence_tier": r.confidence_tier,
                "http_status": r.http_status if r.http_status is not None else "",
                "duration_ms": r.duration_ms, "raw_extracted_count": r.raw_extracted_count,
                "club_scoped_count": r.club_scoped_count,
                "non_boilerplate_count": r.non_boilerplate_count,
                "relevant_count": r.relevant_count,
                "diagnostic_flags": ";".join(r.diagnostic_flags),
                "error_message": r.error_message,
                "sample_relevant": " | ".join(r.sample_relevant),
                "sample_other": " | ".join(r.sample_other),
                "recommended_action": r.recommended_action,
                "endpoint_url": r.endpoint_url,
            })


def build_markdown_report(rows: list[ClubAuditRow], generated_utc: str) -> str:
    total = len(rows)
    tier_counts = Counter(r.confidence_tier for r in rows)
    verified_working = tier_counts["PASS_ROLES_FOUND"] + tier_counts["PASS_BOARD_VERIFIED"]
    pct_working = round((verified_working / total) * 100.0, 1) if total else 0.0
    total_roles = sum(r.relevant_count for r in rows)

    lines: list[str] = [
        "# Direct Club Feed Confidence Audit",
        f"**Generated:** `{generated_utc}` | **Clubs Audited:** `{total}` | "
        f"**Verified Working:** `{verified_working}/{total} ({pct_working}%)` | "
        f"**Relevant Scouting/Analysis Roles Found:** `{total_roles}`",
        "",
        "## 1. Confidence Tier Breakdown",
        "| Confidence Tier | Clubs | Share | Meaning |",
        "| :--- | :---: | :---: | :--- |",
    ]

    tier_meta = [
        ("PASS_ROLES_FOUND", "HTTP 2xx + live scouting/analysis roles extracted"),
        ("PASS_BOARD_VERIFIED", "HTTP 2xx + real non-boilerplate listings parsed (0 scouting roles open today)"),
        ("WARN_SILENT_EMPTY_OR_JS", "HTTP 2xx, but 0 valid listings parsed (JS SPA, empty board, or filter mismatch)"),
        ("FAIL_BLOCKED_OR_HTTP", "HTTP 4xx/5xx, WAF/Cloudflare challenge, or timeout"),
        ("SKIP_UNVERIFIED_GAP", "Marked `needs_verification` in `clubs_registry.json`"),
    ]
    for tier, desc in tier_meta:
        cnt = tier_counts[tier]
        share = round((cnt / total) * 100.0, 1) if total else 0.0
        lines.append(f"| `{tier}` | {cnt} | {share}% | {desc} |")

    lines.extend([
        "",
        "## 2. League Reliability Scorecard",
        "| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    league_order = list(dict.fromkeys((r.league_id, r.league_name) for r in rows))
    for lg_id, lg_name in league_order:
        lg_rows = [r for r in rows if r.league_id == lg_id]
        c = Counter(r.confidence_tier for r in lg_rows)
        ok = c["PASS_ROLES_FOUND"] + c["PASS_BOARD_VERIFIED"]
        p = round((ok / len(lg_rows)) * 100.0, 1) if lg_rows else 0.0
        lines.append(
            f"| {lg_name} | {len(lg_rows)} | {c['PASS_ROLES_FOUND']} | {c['PASS_BOARD_VERIFIED']} | "
            f"{c['WARN_SILENT_EMPTY_OR_JS']} | {c['FAIL_BLOCKED_OR_HTTP']} | {c['SKIP_UNVERIFIED_GAP']} | **{p}%** |"
        )

    lines.extend([
        "",
        "## 3. Adapter Performance (By ATS Provider)",
        "| ATS Provider | Clubs | Verified Working | Warn (Silent/JS) | Fail (HTTP/WAF) | Roles Found |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for prov, cnt in Counter(r.ats_provider for r in rows).most_common():
        pr = [r for r in rows if r.ats_provider == prov]
        ok = sum(1 for r in pr if r.confidence_tier in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"))
        wn = sum(1 for r in pr if r.confidence_tier == "WARN_SILENT_EMPTY_OR_JS")
        fl = sum(1 for r in pr if r.confidence_tier == "FAIL_BLOCKED_OR_HTTP")
        rf = sum(r.relevant_count for r in pr)
        lines.append(f"| `{prov}` | {cnt} | {ok} | {wn} | {fl} | {rf} |")

    role_rows = [r for r in rows if r.relevant_count > 0]
    lines.extend(["", f"## 4. Extracted Scouting & Analysis Roles ({total_roles} total across {len(role_rows)} clubs)"])
    if role_rows:
        for r in role_rows:
            lines.append(f"* **{r.club_name}** (`{r.league_id}`, `{r.ats_provider}`): {'; '.join(r.sample_relevant)}")
    else:
        lines.append("_No relevant roles detected in this audit pass._")

    triage = [r for r in rows if r.confidence_tier in ("FAIL_BLOCKED_OR_HTTP", "WARN_SILENT_EMPTY_OR_JS")]
    lines.extend(["", f"## 5. Actionable Triage Queue ({len(triage)} clubs needing tuning)"])
    if triage:
        lines.extend([
            "| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |",
            "| :--- | :--- | :--- | :--- | :---: | :--- | :--- |",
        ])
        for r in triage:
            st = str(r.http_status) if r.http_status is not None else "ERR"
            fl = ", ".join(r.diagnostic_flags) or "-"
            lines.append(
                f"| {r.league_name} | {r.club_name} | `{r.ats_provider}` | `{r.confidence_tier}` | "
                f"{st} | {fl} | {r.recommended_action} |"
            )
    else:
        lines.append("_Zero failures or silent-empty portals detected._")

    return "\n".join(lines) + "\n"


def print_console_summary(rows: list[ClubAuditRow]) -> None:
    total = len(rows)
    c = Counter(r.confidence_tier for r in rows)
    ok = c["PASS_ROLES_FOUND"] + c["PASS_BOARD_VERIFIED"]
    pct = round((ok / total) * 100.0, 1) if total else 0.0
    total_roles = sum(r.relevant_count for r in rows)

    print("\n================ DIRECT FEED CONFIDENCE AUDIT ================")
    print(f"Clubs Audited       : {total}")
    print(f"Verified Working    : {ok}/{total} ({pct}%)")
    print(f"  - PASS_ROLES_FOUND      : {c['PASS_ROLES_FOUND']} clubs ({total_roles} roles)")
    print(f"  - PASS_BOARD_VERIFIED   : {c['PASS_BOARD_VERIFIED']} clubs (real listings seen, 0 scouting open)")
    print(f"  - WARN_SILENT_EMPTY_JS  : {c['WARN_SILENT_EMPTY_OR_JS']} clubs (needs JS/filter inspection)")
    print(f"  - FAIL_BLOCKED_OR_HTTP  : {c['FAIL_BLOCKED_OR_HTTP']} clubs (403/404/WAF/timeout)")
    print(f"  - SKIP_UNVERIFIED_GAP   : {c['SKIP_UNVERIFIED_GAP']} clubs (needs_verification)")
    print("==============================================================\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit direct club scraper reliability across clubs_registry.json.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY_PATH)
    parser.add_argument("--csv-out", type=Path, default=DEFAULT_CSV_OUT)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD_OUT)
    parser.add_argument("--league", type=str, default=None)
    parser.add_argument("--club", type=str, default=None)
    parser.add_argument("--inspect", type=str, default=None, help="Deep-inspect a single club_id (e.g. blackburn_rovers)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    leagues_by_id = {lg["league_id"]: lg for lg in registry.get("leagues", [])}
    clubs = registry.get("clubs", [])

    if args.inspect:
        matches = [c for c in clubs if c.get("club_id") == args.inspect]
        if not matches:
            print(f"Unknown club_id: {args.inspect}", file=sys.stderr)
            sys.exit(1)
        c = matches[0]
        inspect_club_deep(c, leagues_by_id[c["league_id"]], args.timeout)
        return

    if args.league:
        clubs = [c for c in clubs if c.get("league_id") == args.league]
    if args.club:
        clubs = [c for c in clubs if c.get("club_id") == args.club]

    if not clubs:
        print("No clubs matched the requested filter.", file=sys.stderr)
        sys.exit(1)

    print(f"Running confidence audit across {len(clubs)} clubs...")

    fetcher = ds.SharedHTTPFetcher(timeout=args.timeout)
    shared_urls = {
        c.get("feed_endpoint")
        for c in clubs
        if c.get("ats_provider") == "teamwork_online"
        and c.get("feed_endpoint")
        and "mls-league-office-soccer-united-marketing" in c["feed_endpoint"]
    }
    for url in shared_urls:
        fetcher.get(url, use_cache=True)

    # EFL iRecruit multi-page crawl is cached internally by adapter_efl_irecruit

    rows: list[ClubAuditRow] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(audit_single_club, c, leagues_by_id[c["league_id"]], fetcher): c
            for c in clubs
        }
        for fut in concurrent.futures.as_completed(futures):
            rows.append(fut.result())

    rows.sort(key=lambda r: (r.league_id, r.club_id))
    gen_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    write_csv_report(rows, args.csv_out)
    md_text = build_markdown_report(rows, gen_utc)
    args.md_out.write_text(md_text, encoding="utf-8")

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        try:
            with open(gh_summary, "a", encoding="utf-8") as fh:
                fh.write(md_text + "\n")
        except Exception as exc:
            print(f"[Warn] Could not write GITHUB_STEP_SUMMARY: {exc}", file=sys.stderr)

    print_console_summary(rows)
    print(f"CSV audit table : {args.csv_out.resolve()}")
    print(f"Markdown report : {args.md_out.resolve()}")


if __name__ == "__main__":
    main()
