#!/usr/bin/env python3
"""
Global Scouting Radar -- Tier-2 Football Ecosystem Scraper
==========================================================
Ingests football scouting, recruitment, analytics, computer vision, and video
analysis roles from Tier-2 organizations in `data/ecosystem_registry.json`:
  - Greenhouse Public Boards JSON API (`?content=true` -> full JD in 1 request)
  - Workday CXS JSON API (`/wday/cxs/<tenant>/<site>/jobs`)
  - Teamtailor & Generic HTML career boards

Applies a strict 2-stage football relevance filter so multi-sport vendors and
agencies do NOT pollute the map with basketball, hockey, music, or payroll roles.

Usage:
  python registry_tools/ecosystem_scraper.py --dry-run
  python registry_tools/ecosystem_scraper.py --merge
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from bs4 import BeautifulSoup  # type: ignore
except ImportError:
    BeautifulSoup = None

import jd_intelligence

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = ROOT / "data" / "ecosystem_registry.json"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"
DEFAULT_DB = ROOT / "data" / "scouting_history.db"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

ROLE_INCLUDE_RE = re.compile(
    r"\b(?:scout(?:ing)?|talent\s+id(?:entification)?|recruitment\s+analyst|"
    r"performance\s+analyst|match\s+analyst|video\s+analyst|tactical\s+analyst|"
    r"football\s+analyst|soccer\s+analyst|data\s+(?:analyst|scientist|engineer)|"
    r"machine\s+learning|computer\s+vision|tracking\s+data|sports?\s+scien(?:ce|tist)|"
    r"research\s+scientist|quantitative|analytics|solutions?\s+consultant|impect|wyscout|statsbomb)\b",
    re.I,
)

NOISE_EXCLUDE_RE = re.compile(
    r"\b(?:basketball|nba|wnba|ice\s+hockey|nhl|american\s+football|nfl|baseball|mlb|"
    r"cricket|rugby|volleyball|lacrosse|netball|esports|music|film|television|motion\s+picture|"
    r"payroll|accounts\s+payable|hris|legal\s+counsel|tax\s+manager|facilities|receptionist|renewals)\b",
    re.I,
)

FOOTBALL_CONTEXT_RE = re.compile(
    r"\b(?:football|soccer|fifa|uefa|premier\s+league|mls|usl|bundesliga|ligue\s*1|serie\s*a|la\s*liga|"
    r"efl|wsl|nwsl|wyscout|statsbomb|impect|opta|transferroom|skillcorner|match\s+analysis|player\s+tracking)\b",
    re.I,
)

CITY_COORDS: dict[str, tuple[float, float, str]] = {
    "london": (51.5074, -0.1278, "United Kingdom"),
    "manchester": (53.4808, -2.2426, "United Kingdom"),
    "leeds": (53.7965, -1.5478, "United Kingdom"),
    "birmingham": (52.4862, -1.8904, "United Kingdom"),
    "burton": (52.8286, -1.7372, "United Kingdom"),
    "paris": (48.8566, 2.3522, "France"),
    "barcelona": (41.3874, 2.1686, "Spain"),
    "madrid": (40.4168, -3.7038, "Spain"),
    "cologne": (50.9375, 6.9603, "Germany"),
    "berlin": (52.5200, 13.4050, "Germany"),
    "munich": (48.1351, 11.5820, "Germany"),
    "den bosch": (51.6978, 5.3037, "Netherlands"),
    "amsterdam": (52.3676, 4.9041, "Netherlands"),
    "chiavari": (44.3168, 9.3228, "Italy"),
    "milan": (45.4642, 9.1900, "Italy"),
    "aveiro": (40.6405, -8.6538, "Portugal"),
    "lisbon": (38.7223, -9.1393, "Portugal"),
    "copenhagen": (55.6761, 12.5683, "Denmark"),
    "st. gallen": (47.4245, 9.3767, "Switzerland"),
    "zurich": (47.3769, 8.5417, "Switzerland"),
    "new york": (40.7128, -74.0060, "United States"),
    "boston": (42.3601, -71.0589, "United States"),
    "chicago": (41.8781, -87.6298, "United States"),
    "los angeles": (34.0522, -118.2437, "United States"),
    "lincoln": (40.8136, -96.7026, "United States"),
    "austin": (30.2672, -97.7431, "United States"),
    "melbourne": (-37.8136, 144.9631, "Australia"),
    "sydney": (-33.8688, 151.2093, "Australia"),
}


def infer_coords(location_str: str, org: dict[str, Any]) -> tuple[float, float, str]:
    low = (location_str or "").lower()
    for city, (lat, lon, country) in CITY_COORDS.items():
        if city in low:
            return lat, lon, country
    return float(org["lat"]), float(org["lon"]), str(org.get("default_country") or "United Kingdom")


def classify_track(title: str, body: str) -> str:
    low = f"{title} {body[:400]}".lower()
    if any(k in low for k in ("computer vision", "machine learning", "data scientist", "data engineer", "quantitative", "python", "pytorch")):
        return "Data / Quantitative"
    if any(k in low for k in ("video", "sportscode", "hudl", "performance analyst", "match analyst")):
        return "Video Analysis"
    return "Scouting / Talent ID"


def is_relevant_football_role(title: str, body: str, multi_sport: bool) -> bool:
    if not ROLE_INCLUDE_RE.search(title):
        return False
    if NOISE_EXCLUDE_RE.search(title):
        return False
    if multi_sport:
        combined = f"{title}\n{body[:2500]}"
        if not FOOTBALL_CONTEXT_RE.search(combined):
            return False
    return True


def _http_json(url: str, *, method: str = "GET", payload: dict[str, Any] | None = None, timeout: int = 15) -> Any:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def scrape_greenhouse(org: dict[str, Any]) -> list[dict[str, Any]]:
    token = org["board_token"]
    url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    data = _http_json(url)
    out: list[dict[str, Any]] = []
    for job in data.get("jobs", []):
        title = str(job.get("title") or "").strip()
        raw_html = html.unescape(str(job.get("content") or ""))
        body = jd_intelligence.clean_html_to_text(raw_html)
        if not is_relevant_football_role(title, body, bool(org.get("multi_sport", True))):
            continue
        loc = str((job.get("location") or {}).get("name") or org.get("default_city") or "")
        out.append({
            "title": title,
            "url": str(job.get("absolute_url") or org["careers_url"]),
            "location": loc,
            "jd_text": body,
        })
    return out


def scrape_workday(org: dict[str, Any]) -> list[dict[str, Any]]:
    host = org["workday_host"]
    tenant = org["workday_tenant"]
    site = org["workday_site"]
    api_url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    out: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    for query in ("football", "soccer", "scout", "analyst", "data"):
        try:
            res = _http_json(
                api_url,
                method="POST",
                payload={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": query},
            )
        except Exception:
            continue
        for post in res.get("jobPostings", []):
            ext = str(post.get("externalPath") or "")
            if not ext or ext in seen_paths:
                continue
            seen_paths.add(ext)
            title = str(post.get("title") or "").strip()
            loc = str(post.get("locationsText") or org.get("default_city") or "")
            if not ROLE_INCLUDE_RE.search(title) or NOISE_EXCLUDE_RE.search(title):
                continue

            body = ""
            try:
                detail = _http_json(f"https://{host}/wday/cxs/{tenant}/{site}{ext}")
                desc_html = str((detail.get("jobPostingInfo") or {}).get("jobDescription") or "")
                body = jd_intelligence.clean_html_to_text(html.unescape(desc_html))
            except Exception:
                pass

            if not is_relevant_football_role(title, body, bool(org.get("multi_sport", True))):
                continue

            out.append({
                "title": title,
                "url": f"https://{host}/{site}{ext}",
                "location": loc,
                "jd_text": body,
            })
    return out


def scrape_html_board(org: dict[str, Any]) -> list[dict[str, Any]]:
    if BeautifulSoup is None:
        return []
    req = urllib.request.Request(org["careers_url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        soup = BeautifulSoup(resp.read().decode("utf-8", errors="replace"), "html.parser")

    out: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for a in soup.find_all("a", href=True):
        title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if len(title) < 6 or len(title) > 140:
            continue
        if not ROLE_INCLUDE_RE.search(title) or NOISE_EXCLUDE_RE.search(title):
            continue
        href = urllib.parse.urljoin(org["careers_url"], a["href"])
        if href in seen_urls or not href.startswith(("http://", "https://")):
            continue
        seen_urls.add(href)
        body, _ = jd_intelligence.fetch_jd_body(href, timeout=10)
        if not is_relevant_football_role(title, body, bool(org.get("multi_sport", True))):
            continue
        out.append({
            "title": title,
            "url": href,
            "location": str(org.get("default_city") or ""),
            "jd_text": body,
        })
    return out


def build_ecosystem_opportunities(registry_path: Path, db_path: Path) -> list[dict[str, Any]]:
    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    orgs = reg.get("organizations", [])
    results: list[dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for org in orgs:
        ats = org.get("ats", "html")
        name = org["name"]
        try:
            if ats == "greenhouse":
                raw_jobs = scrape_greenhouse(org)
            elif ats == "workday":
                raw_jobs = scrape_workday(org)
            else:
                raw_jobs = scrape_html_board(org)
            print(f"  [OK]   {name:30s} ({ats:10s}) -> {len(raw_jobs)} football role(s)")
        except Exception as exc:
            print(f"  [WARN] {name:30s} ({ats:10s}) -> {exc}")
            continue

        for job in raw_jobs:
            lat, lon, country = infer_coords(job["location"], org)
            uid = "eco_" + hashlib.sha1(f"{org['id']}|{job['url']}".encode("utf-8")).hexdigest()[:12]
            results.append({
                "id": uid,
                "org": name,
                "title": job["title"],
                "url": job["url"],
                "location": job["location"] or org.get("default_city", ""),
                "country": country,
                "lat": lat,
                "lon": lon,
                "track": classify_track(job["title"], job.get("jd_text", "")),
                "source_type": "ecosystem_tier2",
                "org_tier": "tier2_ecosystem",
                "org_category": org.get("org_category", "data_vendor"),
                "jd_text": job.get("jd_text", ""),
                "summary": re.sub(r"\s+", " ", job.get("jd_text", ""))[:650].strip(),
                "first_seen_utc": now_iso,
                "days_open": 0,
                "repost_count": 0,
                "is_reposted": False,
                "urgency_tier": "new_today",
            })

    if results:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
        try:
            jd_intelligence.enrich_opportunity_records(results, conn=conn, fetch_remote=False)
        finally:
            conn.close()

    return results


def merge_into_opportunities(eco_items: list[dict[str, Any]], opps_path: Path) -> None:
    if not opps_path.exists():
        raise SystemExit(f"Missing {opps_path}")
    payload = json.loads(opps_path.read_text(encoding="utf-8"))
    existing = payload.get("opportunities", []) if isinstance(payload, dict) else payload

    kept = [o for o in existing if isinstance(o, dict) and o.get("source_type") != "ecosystem_tier2"]
    seen_ids = {str(o.get("id")) for o in kept if o.get("id")}
    added = [o for o in eco_items if str(o.get("id")) not in seen_ids]
    merged = kept + added

    if isinstance(payload, dict):
        payload["opportunities"] = merged
        meta = payload.setdefault("metadata", {})
        meta["ecosystem_tier2_count"] = len(added)
        meta["ecosystem_tier2_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        payload = merged

    opps_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Merged {len(added)} Tier-2 ecosystem roles into {opps_path} (total={len(merged)}).")


def main() -> None:
    ap = argparse.ArgumentParser(description="Scrape Tier-2 football data vendors, agencies & federations.")
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--dry-run", action="store_true", help="Print matched Tier-2 roles without writing opportunities.json")
    ap.add_argument("--merge", action="store_true", help="Merge matched Tier-2 roles into data/opportunities.json")
    args = ap.parse_args()

    print(f"=== TIER-2 FOOTBALL ECOSYSTEM SCRAPE ({args.registry.name}) ===")
    eco_items = build_ecosystem_opportunities(args.registry, args.db)
    print(f"\nMatched {len(eco_items)} football-relevant Tier-2 roles.")
    for item in eco_items[:20]:
        sal = item.get("salary_extracted", {}).get("raw") or item.get("jd_structured", {}).get("comp_signal", "unlisted")
        tools = ", ".join(item.get("tools_all", [])[:4]) or "-"
        print(f"  + [{item['org_category']}] {item['org']} -- {item['title']} ({item['location']}) | tools=[{tools}] | comp={sal}")

    if args.merge and not args.dry_run:
        merge_into_opportunities(eco_items, args.opps)


if __name__ == "__main__":
    main()
