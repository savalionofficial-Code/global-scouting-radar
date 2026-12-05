#!/usr/bin/env python3
"""
Global Scouting Radar — Wave 3 Batch A Registry Merger
======================================================
Idempotently merges 4 English-language leagues (2026 / 2026-27 rosters) into
data/clubs_registry.json while preserving existing club telemetry and avoiding
any duplicate club_id collisions (e.g., recently relegated Championship clubs):

  1. eng_l1   — EFL League One (24 clubs, 2026-27)
  2. sco_prem — Scottish Premiership (12 clubs, 2026-27)
  3. usa_nwsl — National Women's Soccer League (16 clubs, 2026)
  4. usa_uslc — USL Championship (25 clubs, 2026)

Creates data/clubs_registry.json.pre_batch_a.bak before writing.
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"

EFL_IRECRUIT_URL = "https://irecruit.efl.com/vacancies/vacancy-search-results.aspx"
NWSL_TWO_URL = "https://www.teamworkonline.com/soccer-jobs/nwslsoccer/nwsl-league-office"
USLC_TWO_URL = "https://www.teamworkonline.com/soccer-jobs/usl-soccer-jobs/usl-championship-jobs"

BATCH_A_LEAGUES: list[dict[str, Any]] = [
    {
        "league_id": "eng_l1",
        "name": "EFL League One",
        "country": "England",
        "continent": "Europe",
        "tier": 3,
        "total_clubs": 24,
    },
    {
        "league_id": "sco_prem",
        "name": "Scottish Premiership",
        "country": "Scotland",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 12,
    },
    {
        "league_id": "usa_nwsl",
        "name": "NWSL",
        "country": "United States",
        "continent": "North America",
        "tier": 1,
        "total_clubs": 16,
    },
    {
        "league_id": "usa_uslc",
        "name": "USL Championship",
        "country": "United States",
        "continent": "North America",
        "tier": 2,
        "total_clubs": 25,
    },
]


def _club(
    club_id: str,
    name: str,
    league_id: str,
    city: str,
    lat: float,
    lon: float,
    ats_provider: str,
    career_url: str,
    feed_endpoint: str,
    source_tier: str = "tier1_direct",
    company_filter: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "club_id": club_id,
        "name": name,
        "league_id": league_id,
        "city": city,
        "lat": lat,
        "lon": lon,
        "source_tier": source_tier,
        "ats_provider": ats_provider,
        "ats_verified": True,
        "career_url": career_url,
        "feed_endpoint": feed_endpoint,
        "monitor_status": "active",
        "last_checked_utc": None,
        "last_http_status": None,
        "consecutive_failures": 0,
        "notes": notes,
    }
    if company_filter:
        rec["company_filter"] = company_filter
    return rec


def build_batch_a_clubs() -> list[dict[str, Any]]:
    clubs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. EFL League One (2026-27 — 24 clubs)
    # ------------------------------------------------------------------
    efl_l1_specs = [
        ("afc_wimbledon", "AFC Wimbledon", "London", 51.4314, -0.1866),
        ("barnsley", "Barnsley", "Barnsley", 53.5522, -1.4675),
        ("blackpool", "Blackpool", "Blackpool", 53.8047, -3.0481),
        ("bradford_city", "Bradford City", "Bradford", 53.8042, -1.7589),
        ("bromley", "Bromley", "London", 51.3900, 0.0211),
        ("burton_albion", "Burton Albion", "Burton upon Trent", 52.8219, -1.6271),
        ("cambridge_united", "Cambridge United", "Cambridge", 52.2128, 0.1543),
        ("doncaster_rovers", "Doncaster Rovers", "Doncaster", 53.5097, -1.1139),
        ("huddersfield_town", "Huddersfield Town", "Huddersfield", 53.6543, -1.7683),
        ("leicester_city", "Leicester City", "Leicester", 52.6204, -1.1422),
        ("leyton_orient", "Leyton Orient", "London", 51.5601, -0.0126),
        ("luton_town", "Luton Town", "Luton", 51.8842, -0.4316),
        ("mansfield_town", "Mansfield Town", "Mansfield", 53.1378, -1.2006),
        ("milton_keynes_dons", "Milton Keynes Dons", "Milton Keynes", 52.0096, -0.7335),
        ("notts_county", "Notts County", "Nottingham", 52.9425, -1.1372),
        ("oxford_united", "Oxford United", "Oxford", 51.7164, -1.2081),
        ("peterborough_united", "Peterborough United", "Peterborough", 52.5648, -0.2404),
        ("plymouth_argyle", "Plymouth Argyle", "Plymouth", 50.3881, -4.1508),
        ("reading", "Reading", "Reading", 51.4222, -0.9828),
        ("sheffield_wednesday", "Sheffield Wednesday", "Sheffield", 53.4114, -1.5008),
        ("stevenage", "Stevenage", "Stevenage", 51.8897, -0.1936),
        ("stockport_county", "Stockport County", "Stockport", 53.3997, -2.1664),
        ("wigan_athletic", "Wigan Athletic", "Wigan", 53.5478, -2.6542),
        ("wycombe_wanderers", "Wycombe Wanderers", "High Wycombe", 51.6306, -0.8003),
    ]
    for cid, name, city, lat, lon in efl_l1_specs:
        if cid == "luton_town":
            clubs.append(
                _club(
                    cid,
                    name,
                    "eng_l1",
                    city,
                    lat,
                    lon,
                    ats_provider="teamtailor",
                    career_url="https://careers.lutontown.co.uk/",
                    feed_endpoint="https://careers.lutontown.co.uk/jobs.rss",
                    notes="Verified Teamtailor portal for Luton Town FC.",
                )
            )
        elif cid == "huddersfield_town":
            clubs.append(
                _club(
                    cid,
                    name,
                    "eng_l1",
                    city,
                    lat,
                    lon,
                    ats_provider="custom_club_page",
                    career_url="https://careers.htafc.com/",
                    feed_endpoint="https://careers.htafc.com/",
                    notes="Verified dedicated Huddersfield Town AFC careers portal.",
                )
            )
        else:
            clubs.append(
                _club(
                    cid,
                    name,
                    "eng_l1",
                    city,
                    lat,
                    lon,
                    ats_provider="efl_irecruit",
                    career_url=EFL_IRECRUIT_URL,
                    feed_endpoint=EFL_IRECRUIT_URL,
                    source_tier="tier2_shared_league_ats",
                    company_filter=name,
                    notes=f"Monitored via shared EFL iRecruit board with company_filter='{name}'.",
                )
            )

    # ------------------------------------------------------------------
    # 2. Scottish Premiership (2026-27 — 12 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _club(
                "celtic",
                "Celtic",
                "sco_prem",
                "Glasgow",
                55.8497,
                -4.2055,
                ats_provider="custom_club_page",
                career_url="https://www.celticfc.com/club/jobs-at-celtic/permanent-and-fixed-term-roles/",
                feed_endpoint="https://www.celticfc.com/club/jobs-at-celtic/permanent-and-fixed-term-roles/",
                notes="Verified Celtic FC permanent & fixed-term roles portal.",
            ),
            _club(
                "rangers",
                "Rangers",
                "sco_prem",
                "Glasgow",
                55.8532,
                -4.3093,
                ats_provider="people_first",
                career_url="https://rangershr.jobs.people-first.com/",
                feed_endpoint="https://rangershr.jobs.people-first.com/",
                notes="Verified MHR People First ATS portal for Rangers FC.",
            ),
            _club(
                "hibernian",
                "Hibernian",
                "sco_prem",
                "Edinburgh",
                55.9617,
                -3.1656,
                ats_provider="people_first",
                career_url="https://hibernian.jobs.people-first.com/",
                feed_endpoint="https://hibernian.jobs.people-first.com/",
                notes="Verified MHR People First ATS portal for Hibernian FC (includes Football Analysis & Scouting category).",
            ),
            _club(
                "heart_of_midlothian",
                "Heart of Midlothian",
                "sco_prem",
                "Edinburgh",
                55.9392,
                -3.2325,
                ats_provider="custom_club_page",
                career_url="https://www.heartsfc.co.uk/pages/careers",
                feed_endpoint="https://www.heartsfc.co.uk/pages/careers",
                notes="Verified Heart of Midlothian official careers page.",
            ),
            _club(
                "aberdeen",
                "Aberdeen",
                "sco_prem",
                "Aberdeen",
                57.1592,
                -2.0889,
                ats_provider="custom_club_page",
                career_url="https://www.afc.co.uk/en/news/category/careers",
                feed_endpoint="https://www.afc.co.uk/en/news/category/careers",
                notes="Verified Aberdeen FC Careers news category feed.",
            ),
            _club(
                "kilmarnock",
                "Kilmarnock",
                "sco_prem",
                "Kilmarnock",
                55.6042,
                -4.5081,
                ats_provider="custom_club_page",
                career_url="https://kilmarnockfc.co.uk/vacancies/",
                feed_endpoint="https://kilmarnockfc.co.uk/vacancies/",
                notes="Verified Kilmarnock FC vacancies page.",
            ),
            _club(
                "motherwell",
                "Motherwell",
                "sco_prem",
                "Motherwell",
                55.7800,
                -3.9800,
                ats_provider="custom_club_page",
                career_url="https://www.motherwellfc.co.uk/club/careers/",
                feed_endpoint="https://www.motherwellfc.co.uk/club/careers/",
                notes="Verified Motherwell FC careers page.",
            ),
            _club(
                "dundee",
                "Dundee",
                "sco_prem",
                "Dundee",
                56.4747,
                -2.9736,
                ats_provider="custom_club_page",
                career_url="https://dundeefc.co.uk/job-opportunities/",
                feed_endpoint="https://dundeefc.co.uk/job-opportunities/",
                notes="Verified Dundee FC job opportunities page.",
            ),
            _club(
                "dundee_united",
                "Dundee United",
                "sco_prem",
                "Dundee",
                56.4747,
                -2.9689,
                ats_provider="club_news_feed",
                career_url="https://www.dundeeunitedfc.co.uk/news",
                feed_endpoint="https://www.dundeeunitedfc.co.uk/news",
                notes="Dundee United posts club vacancies directly via official news feed.",
            ),
            _club(
                "st_mirren",
                "St Mirren",
                "sco_prem",
                "Paisley",
                55.8506,
                -4.4439,
                ats_provider="club_news_feed",
                career_url="https://www.stmirren.com/news",
                feed_endpoint="https://www.stmirren.com/news",
                notes="St Mirren posts club vacancies directly via official news feed.",
            ),
            _club(
                "st_johnstone",
                "St Johnstone",
                "sco_prem",
                "Perth",
                56.4097,
                -3.4769,
                ats_provider="club_news_feed",
                career_url="https://www.perthstjohnstonefc.co.uk/news/",
                feed_endpoint="https://www.perthstjohnstonefc.co.uk/news/",
                notes="St Johnstone posts first-team & academy vacancies via official news feed.",
            ),
            _club(
                "falkirk",
                "Falkirk",
                "sco_prem",
                "Falkirk",
                56.0053,
                -3.7525,
                ats_provider="club_news_feed",
                career_url="https://falkirkfc.co.uk/news/",
                feed_endpoint="https://falkirkfc.co.uk/news/",
                notes="Falkirk FC posts club vacancies via official WordPress news stream.",
            ),
        ]
    )

    # ------------------------------------------------------------------
    # 3. NWSL (2026 — 16 clubs via shared NWSL TeamWork Online directory)
    # ------------------------------------------------------------------
    nwsl_specs = [
        ("angel_city_fc", "Angel City FC", "Los Angeles, CA", 34.0128, -118.2845),
        ("bay_fc", "Bay FC", "San Jose, CA", 37.3514, -121.9250),
        ("boston_legacy_fc", "Boston Legacy FC", "Boston, MA", 42.3133, -71.0919),
        ("chicago_stars_fc", "Chicago Stars FC", "Chicago, IL", 42.0653, -87.6744),
        ("denver_summit_fc", "Denver Summit FC", "Denver, CO", 39.5807, -104.8772),
        ("gotham_fc", "Gotham FC", "Harrison, NJ", 40.7369, -74.1503),
        ("houston_dash", "Houston Dash", "Houston, TX", 29.7522, -95.3524),
        ("kansas_city_current", "Kansas City Current", "Kansas City, MO", 39.1194, -94.5736),
        ("north_carolina_courage", "North Carolina Courage", "Cary, NC", 35.7861, -78.7547),
        ("orlando_pride", "Orlando Pride", "Orlando, FL", 28.5411, -81.3893),
        ("portland_thorns_fc", "Portland Thorns FC", "Portland, OR", 45.5216, -122.6917),
        ("racing_louisville_fc", "Racing Louisville FC", "Louisville, KY", 38.2594, -85.7319),
        ("san_diego_wave_fc", "San Diego Wave FC", "San Diego, CA", 32.7844, -117.1228),
        ("seattle_reign_fc", "Seattle Reign FC", "Seattle, WA", 47.5952, -122.3316),
        ("utah_royals", "Utah Royals", "Sandy, UT", 40.5829, -111.8934),
        ("washington_spirit", "Washington Spirit", "Washington, D.C.", 38.8686, -77.0128),
    ]
    for cid, name, city, lat, lon in nwsl_specs:
        clubs.append(
            _club(
                cid,
                name,
                "usa_nwsl",
                city,
                lat,
                lon,
                ats_provider="teamwork_online",
                career_url=NWSL_TWO_URL,
                feed_endpoint=NWSL_TWO_URL,
                source_tier="tier2_shared_league_ats",
                company_filter=name,
                notes=f"Monitored via shared NWSL TeamWork Online directory with company_filter='{name}'.",
            )
        )

    # ------------------------------------------------------------------
    # 4. USL Championship (2026 — 25 clubs via shared USLC TeamWork Online)
    # ------------------------------------------------------------------
    uslc_specs = [
        ("birmingham_legion_fc", "Birmingham Legion FC", "Birmingham, AL", 33.5300, -86.8103),
        ("brooklyn_fc", "Brooklyn FC", "Brooklyn, NY", 40.5744, -73.9844),
        ("charleston_battery", "Charleston Battery", "Mount Pleasant, SC", 32.7908, -79.9044),
        ("colorado_springs_switchbacks_fc", "Colorado Springs Switchbacks FC", "Colorado Springs, CO", 38.8286, -104.8211),
        ("detroit_city_fc", "Detroit City FC", "Hamtramck, MI", 42.3886, -83.0467),
        ("el_paso_locomotive_fc", "El Paso Locomotive FC", "El Paso, TX", 31.7589, -106.4928),
        ("fc_tulsa", "FC Tulsa", "Tulsa, OK", 36.1597, -95.9878),
        ("hartford_athletic", "Hartford Athletic", "Hartford, CT", 41.7525, -72.6592),
        ("indy_eleven", "Indy Eleven", "Indianapolis, IN", 39.7717, -86.1767),
        ("las_vegas_lights_fc", "Las Vegas Lights FC", "Las Vegas, NV", 36.1797, -115.1300),
        ("lexington_sc", "Lexington SC", "Lexington, KY", 38.0128, -84.4219),
        ("loudoun_united_fc", "Loudoun United FC", "Leesburg, VA", 39.0928, -77.5269),
        ("louisville_city_fc", "Louisville City FC", "Louisville, KY", 38.2594, -85.7319),
        ("miami_fc", "Miami FC", "Miami, FL", 25.7525, -80.3778),
        ("monterey_bay_fc", "Monterey Bay FC", "Seaside, CA", 36.6531, -121.8022),
        ("new_mexico_united", "New Mexico United", "Albuquerque, NM", 35.0697, -106.6292),
        ("oakland_roots_sc", "Oakland Roots SC", "Oakland, CA", 37.7516, -122.2005),
        ("orange_county_sc", "Orange County SC", "Irvine, CA", 33.6714, -117.7422),
        ("phoenix_rising_fc", "Phoenix Rising FC", "Phoenix, AZ", 33.4425, -111.9997),
        ("pittsburgh_riverhounds_sc", "Pittsburgh Riverhounds SC", "Pittsburgh, PA", 40.4328, -80.0086),
        ("rhode_island_fc", "Rhode Island FC", "Pawtucket, RI", 41.8744, -71.3842),
        ("sacramento_republic_fc", "Sacramento Republic FC", "Sacramento, CA", 38.5917, -121.4342),
        ("san_antonio_fc", "San Antonio FC", "San Antonio, TX", 29.5381, -98.3953),
        ("sporting_club_jacksonville", "Sporting Club Jacksonville", "Jacksonville, FL", 30.2753, -81.5092),
        ("tampa_bay_rowdies", "Tampa Bay Rowdies", "St. Petersburg, FL", 27.7681, -82.6331),
    ]
    for cid, name, city, lat, lon in uslc_specs:
        clubs.append(
            _club(
                cid,
                name,
                "usa_uslc",
                city,
                lat,
                lon,
                ats_provider="teamwork_online",
                career_url=USLC_TWO_URL,
                feed_endpoint=USLC_TWO_URL,
                source_tier="tier2_shared_league_ats",
                company_filter=name,
                notes=f"Monitored via shared USL Championship TeamWork Online directory with company_filter='{name}'.",
            )
        )

    return clubs


def merge_batch_a(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    leagues: list[dict[str, Any]] = reg.setdefault("leagues", [])
    clubs: list[dict[str, Any]] = reg.setdefault("clubs", [])

    existing_league_ids = {lg["league_id"] for lg in leagues}
    existing_clubs_by_id = {c["club_id"]: c for c in clubs}

    added_leagues = 0
    for lg in BATCH_A_LEAGUES:
        if lg["league_id"] not in existing_league_ids:
            leagues.append(dict(lg))
            existing_league_ids.add(lg["league_id"])
            added_leagues += 1

    added_clubs = 0
    moved_clubs: list[str] = []
    skipped_existing: list[str] = []

    for new_c in build_batch_a_clubs():
        cid = new_c["club_id"]
        if cid in existing_clubs_by_id:
            prev = existing_clubs_by_id[cid]
            if prev.get("league_id") != new_c["league_id"]:
                skipped_existing.append(f"{cid} (already in {prev.get('league_id')})")
            else:
                skipped_existing.append(f"{cid} (already in {new_c['league_id']})")
            continue
        clubs.append(new_c)
        existing_clubs_by_id[cid] = new_c
        added_clubs += 1

    # Sync total_clubs count on every league header to reflect exact club rows
    for lg in leagues:
        lg["total_clubs"] = sum(1 for c in clubs if c.get("league_id") == lg["league_id"])

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_batch_a.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Merged Batch A into {registry_path}:")
    print(f"  + Leagues added : {added_leagues} (Total leagues: {len(leagues)})")
    print(f"  + Clubs added   : {added_clubs} (Total clubs: {len(clubs)})")
    if skipped_existing:
        print(f"  ~ Existing club_ids preserved without duplication ({len(skipped_existing)}):")
        for s in skipped_existing:
            print(f"      - {s}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    merge_batch_a(target)
