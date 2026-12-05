#!/usr/bin/env python3
"""
Global Scouting Radar — Wave 3 Batch C Registry Merger
======================================================
Idempotently merges the 4 DACH & Nordic leagues (58 clubs total, 2026 / 2026-27
rosters) into data/clubs_registry.json while preventing any duplicate club_id
OR club-name collisions (e.g., recently relegated Bundesliga clubs already
present in ger_bl1):

  1. ger_bl2 — 2. Bundesliga (18 clubs, 2026-27)
  2. sui_sl  — Swiss Super League (12 clubs, 2026-27)
  3. swe_all — Allsvenskan (16 clubs, 2026)
  4. den_sl  — Danish Superliga (12 clubs, 2026-27)

Creates data/clubs_registry.json.pre_batch_c.bak before writing.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"

BATCH_C_LEAGUES: list[dict[str, Any]] = [
    {
        "league_id": "ger_bl2",
        "name": "2. Bundesliga",
        "country": "Germany",
        "continent": "Europe",
        "tier": 2,
        "total_clubs": 18,
    },
    {
        "league_id": "sui_sl",
        "name": "Swiss Super League",
        "country": "Switzerland",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 12,
    },
    {
        "league_id": "swe_all",
        "name": "Allsvenskan",
        "country": "Sweden",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 16,
    },
    {
        "league_id": "den_sl",
        "name": "Danish Superliga",
        "country": "Denmark",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 12,
    },
]


def _active_club(
    club_id: str,
    name: str,
    league_id: str,
    city: str,
    lat: float,
    lon: float,
    ats_provider: str,
    career_url: str,
    feed_endpoint: str,
    notes: str = "",
) -> dict[str, Any]:
    return {
        "club_id": club_id,
        "name": name,
        "league_id": league_id,
        "city": city,
        "lat": lat,
        "lon": lon,
        "source_tier": "tier1_direct",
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


def _gap_club(
    club_id: str,
    name: str,
    league_id: str,
    city: str,
    lat: float,
    lon: float,
    notes: str = "No public ATS job board verified yet; tracked gap for future portal mapping.",
) -> dict[str, Any]:
    return {
        "club_id": club_id,
        "name": name,
        "league_id": league_id,
        "city": city,
        "lat": lat,
        "lon": lon,
        "source_tier": "tier3_no_public_portal",
        "ats_provider": "unverified",
        "ats_verified": False,
        "career_url": "",
        "feed_endpoint": "",
        "monitor_status": "needs_verification",
        "last_checked_utc": None,
        "last_http_status": None,
        "consecutive_failures": 0,
        "notes": notes,
    }


def _norm_club_name(name: str) -> str:
    s = name.lower()
    for ch, rep in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss"), ("ø", "o"), ("æ", "ae"), ("å", "a"), ("é", "e")):
        s = s.replace(ch, rep)
    s = re.sub(r"\b(1\.?|fc|f\.c\.|vfl|sv|sc|bsc|spvgg|dsc|sg|if|ik|bk|aif|ff|ob|agf|ac|sk|is|1848|1879|1893|96|98)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def build_batch_c_clubs() -> list[dict[str, Any]]:
    clubs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. 2. Bundesliga (2026-27 — 18 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "hertha_bsc",
                "Hertha BSC",
                "ger_bl2",
                "Berlin",
                52.5147,
                13.2395,
                ats_provider="personio",
                career_url="https://www.herthabsc.com/de/club/jobs",
                feed_endpoint="https://www.herthabsc.com/de/club/jobs",
                notes="Verified Hertha BSC Personio-powered jobs portal.",
            ),
            _active_club(
                "1_fc_magdeburg",
                "1. FC Magdeburg",
                "ger_bl2",
                "Magdeburg",
                52.1260,
                11.6713,
                ats_provider="custom_club_page",
                career_url="https://1.fc-magdeburg.de/club/ueber-den-fcm/fcm-jobs",
                feed_endpoint="https://1.fc-magdeburg.de/club/ueber-den-fcm/fcm-jobs",
                notes="Verified 1. FC Magdeburg official FCM-Jobs page.",
            ),
            _active_club(
                "1_fc_nurnberg",
                "1. FC Nürnberg",
                "ger_bl2",
                "Nuremberg",
                49.4262,
                11.1257,
                ats_provider="custom_club_page",
                career_url="https://bewerbung.fcn.de/de",
                feed_endpoint="https://bewerbung.fcn.de/de",
                notes="Verified 1. FC Nürnberg dedicated career portal (bewerbung.fcn.de).",
            ),
            _active_club(
                "1_fc_kaiserslautern",
                "1. FC Kaiserslautern",
                "ger_bl2",
                "Kaiserslautern",
                49.4345,
                7.7759,
                ats_provider="custom_club_page",
                career_url="https://fck.de/fck/jobs/",
                feed_endpoint="https://fck.de/fck/jobs/",
                notes="Verified 1. FC Kaiserslautern official jobs page.",
            ),
            _active_club(
                "arminia_bielefeld",
                "Arminia Bielefeld",
                "ger_bl2",
                "Bielefeld",
                52.0320,
                8.5168,
                ats_provider="custom_club_page",
                career_url="https://www.arminia.de/jobs",
                feed_endpoint="https://www.arminia.de/jobs",
                notes="Verified DSC Arminia Bielefeld official jobs page.",
            ),
            _active_club(
                "hannover_96",
                "Hannover 96",
                "ger_bl2",
                "Hannover",
                52.3600,
                9.7312,
                ats_provider="custom_club_page",
                career_url="https://www.hannover96.de/ueber-96/klub/jobs",
                feed_endpoint="https://www.hannover96.de/ueber-96/klub/jobs",
                notes="Verified Hannover 96 official jobs & academy portal.",
            ),
            _active_club(
                "eintracht_braunschweig",
                "Eintracht Braunschweig",
                "ger_bl2",
                "Braunschweig",
                52.2900,
                10.5214,
                ats_provider="custom_club_page",
                career_url="https://www.eintracht.com/eintracht/gmbh-co-kg/jobspraktika",
                feed_endpoint="https://www.eintracht.com/eintracht/gmbh-co-kg/jobspraktika",
                notes="Verified Eintracht Braunschweig official Jobs & Praktika page.",
            ),
            _active_club(
                "dynamo_dresden",
                "Dynamo Dresden",
                "ger_bl2",
                "Dresden",
                51.0408,
                13.7481,
                ats_provider="custom_club_page",
                career_url="https://www.dynamo-dresden.de/verein/jobs/stellenausschreibungen",
                feed_endpoint="https://www.dynamo-dresden.de/verein/jobs/stellenausschreibungen",
                notes="Verified SG Dynamo Dresden Stellenausschreibungen portal.",
            ),
            _active_club(
                "sv_darmstadt_98",
                "SV Darmstadt 98",
                "ger_bl2",
                "Darmstadt",
                49.8578,
                8.6724,
                ats_provider="custom_club_page",
                career_url="https://www.sv98.de/verein/jobs/offene-stellen/",
                feed_endpoint="https://www.sv98.de/verein/jobs/offene-stellen/",
                notes="Verified SV Darmstadt 98 Offene Stellen page.",
            ),
            _active_club(
                "karlsruher_sc",
                "Karlsruher SC",
                "ger_bl2",
                "Karlsruhe",
                49.0200,
                8.4130,
                ats_provider="custom_club_page",
                career_url="https://www.ksc.de/club/organisation/karriere",
                feed_endpoint="https://www.ksc.de/club/organisation/karriere",
                notes="Verified Karlsruher SC official Karriere portal.",
            ),
            # Remaining 8 clubs (automatically skipped if already tracked in ger_bl1)
            _gap_club("vfl_wolfsburg", "VfL Wolfsburg", "ger_bl2", "Wolfsburg", 52.4326, 10.8039),
            _gap_club("1_fc_heidenheim", "1. FC Heidenheim", "ger_bl2", "Heidenheim", 48.6685, 10.1393),
            _gap_club("vfl_bochum", "VfL Bochum", "ger_bl2", "Bochum", 51.4899, 7.2365),
            _gap_club("fc_st_pauli", "FC St. Pauli", "ger_bl2", "Hamburg", 53.5546, 9.9677),
            _gap_club("greuther_furth", "SpVgg Greuther Fürth", "ger_bl2", "Fürth", 49.4869, 10.9992),
            _gap_club("vfl_osnabruck", "VfL Osnabrück", "ger_bl2", "Osnabrück", 52.2809, 8.0715),
            _gap_club("holstein_kiel", "Holstein Kiel", "ger_bl2", "Kiel", 54.3492, 10.1236),
            _gap_club("energie_cottbus", "Energie Cottbus", "ger_bl2", "Cottbus", 51.7478, 14.3456),
        ]
    )

    # ------------------------------------------------------------------
    # 2. Swiss Super League (2026-27 — 12 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "fc_basel",
                "FC Basel",
                "sui_sl",
                "Basel",
                47.5415,
                7.6201,
                ats_provider="custom_club_page",
                career_url="https://jobs.fcb.ch/",
                feed_endpoint="https://jobs.fcb.ch/",
                notes="Verified FC Basel 1893 dedicated jobs portal (jobs.fcb.ch).",
            ),
            _active_club(
                "bsc_young_boys",
                "BSC Young Boys",
                "sui_sl",
                "Bern",
                46.9631,
                7.4648,
                ats_provider="custom_club_page",
                career_url="https://www.bscyb.ch/jobs",
                feed_endpoint="https://www.bscyb.ch/jobs",
                notes="Verified BSC Young Boys official jobs portal.",
            ),
            _active_club(
                "fc_st_gallen",
                "FC St. Gallen",
                "sui_sl",
                "St. Gallen",
                47.4083,
                9.3102,
                ats_provider="custom_club_page",
                career_url="https://jobs.fcsg.ch/job-overview",
                feed_endpoint="https://jobs.fcsg.ch/job-overview",
                notes="Verified FC St. Gallen 1879 dedicated jobs portal.",
            ),
            _active_club(
                "fc_zurich",
                "FC Zürich",
                "sui_sl",
                "Zurich",
                47.3827,
                8.5039,
                ats_provider="custom_club_page",
                career_url="https://www.fcz.ch/pages/arbeiten-beim-fc-zurich",
                feed_endpoint="https://www.fcz.ch/pages/arbeiten-beim-fc-zurich",
                notes="Verified FC Zürich official Offene Stellen page.",
            ),
            _active_club(
                "fc_luzern",
                "FC Luzern",
                "sui_sl",
                "Lucerne",
                47.0332,
                8.3052,
                ats_provider="custom_club_page",
                career_url="https://fcl.ch/club/jobs/",
                feed_endpoint="https://fcl.ch/club/jobs/",
                notes="Verified FC Luzern official jobs page.",
            ),
            _active_club(
                "fc_lugano",
                "FC Lugano",
                "sui_sl",
                "Lugano",
                46.0226,
                8.9606,
                ats_provider="custom_club_page",
                career_url="https://fclugano.com/en/working-with-us",
                feed_endpoint="https://fclugano.com/en/working-with-us",
                notes="Verified FC Lugano official Working With Us portal.",
            ),
            _active_club(
                "fc_lausanne_sport",
                "FC Lausanne-Sport",
                "sui_sl",
                "Lausanne",
                46.5404,
                6.6190,
                ats_provider="custom_club_page",
                career_url="https://www.lausanne-sport.ch/pages/ls-jobs",
                feed_endpoint="https://www.lausanne-sport.ch/pages/ls-jobs",
                notes="Verified FC Lausanne-Sport official LS Jobs page.",
            ),
            _gap_club("fc_sion", "FC Sion", "sui_sl", "Sion", 46.2334, 7.3765),
            _gap_club("servette_fc", "Servette FC", "sui_sl", "Geneva", 46.1778, 6.1275),
            _gap_club("fc_thun", "FC Thun", "sui_sl", "Thun", 46.7574, 7.6041),
            _gap_club("grasshopper_club_zurich", "Grasshopper Club Zurich", "sui_sl", "Zurich", 47.3827, 8.5039, notes="Posts corporate roles via jobs.ch; direct club ATS pending."),
            _gap_club("fc_vaduz", "FC Vaduz", "sui_sl", "Vaduz", 47.1404, 9.5103),
        ]
    )

    # ------------------------------------------------------------------
    # 3. Allsvenskan (2026 — 16 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "aik_fotboll",
                "AIK",
                "swe_all",
                "Solna",
                59.3726,
                18.0002,
                ats_provider="custom_club_page",
                career_url="https://www.aikfotboll.se/jobba-hos-aik-fotboll/lediga-tjanster",
                feed_endpoint="https://www.aikfotboll.se/jobba-hos-aik-fotboll/lediga-tjanster",
                notes="Verified AIK Fotboll official Lediga Tjänster page (posts sporting & performance leadership roles).",
            ),
            _active_club(
                "if_elfsborg",
                "IF Elfsborg",
                "swe_all",
                "Borås",
                57.7357,
                12.9348,
                ats_provider="custom_club_page",
                career_url="https://elfsborg.se/jobba-i-if-elfsborg/",
                feed_endpoint="https://elfsborg.se/jobba-i-if-elfsborg/",
                notes="Verified IF Elfsborg official careers page.",
            ),
            _gap_club("ik_sirius", "IK Sirius", "swe_all", "Uppsala", 59.8528, 17.6418),
            _gap_club("hammarby_if", "Hammarby IF", "swe_all", "Stockholm", 59.2913, 18.0846),
            _gap_club("djurgardens_if", "Djurgårdens IF", "swe_all", "Stockholm", 59.2913, 18.0846),
            _gap_club("bk_hacken", "BK Häcken", "swe_all", "Gothenburg", 57.7192, 11.9308),
            _gap_club("vasteras_sk", "Västerås SK", "swe_all", "Västerås", 59.6277, 16.5356),
            _gap_club("gais", "GAIS", "swe_all", "Gothenburg", 57.7062, 11.9806),
            _gap_club("malmo_ff", "Malmö FF", "swe_all", "Malmö", 55.5837, 12.9877, notes="Note: karriarakademin.mff.se is a community partner job board, not club football staff."),
            _gap_club("ifk_goteborg", "IFK Göteborg", "swe_all", "Gothenburg", 57.7062, 11.9806),
            _gap_club("if_brommapojkarna", "IF Brommapojkarna", "swe_all", "Stockholm", 59.3578, 17.8763),
            _gap_club("mjallby_aif", "Mjällby AIF", "swe_all", "Hällevik", 56.0119, 14.6967),
            _gap_club("kalmar_ff", "Kalmar FF", "swe_all", "Kalmar", 56.6908, 16.3143),
            _gap_club("orgryte_is", "Örgryte IS", "swe_all", "Gothenburg", 57.7062, 11.9806),
            _gap_club("halmstads_bk", "Halmstads BK", "swe_all", "Halmstad", 56.6844, 12.8664),
            _gap_club("degerfors_if", "Degerfors IF", "swe_all", "Degerfors", 59.2392, 14.4328),
        ]
    )

    # ------------------------------------------------------------------
    # 4. Danish Superliga (2026-27 — 12 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "fc_copenhagen",
                "FC Copenhagen",
                "den_sl",
                "Copenhagen",
                55.7027,
                12.5723,
                ats_provider="custom_club_page",
                career_url="https://fck.dk/job",
                feed_endpoint="https://fck.dk/job",
                notes="Verified F.C. København official Ledige Stillinger portal (covers Academy & First Team).",
            ),
            _active_club(
                "fc_midtjylland",
                "FC Midtjylland",
                "den_sl",
                "Herning",
                56.1167,
                8.9519,
                ats_provider="custom_club_page",
                career_url="https://www.fcm.dk/klubben/karriere/",
                feed_endpoint="https://www.fcm.dk/klubben/karriere/",
                notes="Verified FC Midtjylland official Karriere portal.",
            ),
            _active_club(
                "fc_nordsjaelland",
                "FC Nordsjælland",
                "den_sl",
                "Farum",
                55.8158,
                12.3522,
                ats_provider="custom_club_page",
                career_url="https://fcn.dk/klubben/job",
                feed_endpoint="https://fcn.dk/klubben/job",
                notes="Verified FC Nordsjælland (Right to Dream Park) official Job page.",
            ),
            _active_club(
                "brondby_if",
                "Brøndby IF",
                "den_sl",
                "Brøndby",
                55.6488,
                12.4184,
                ats_provider="emply",
                career_url="https://bif.career.emply.com/da/forside",
                feed_endpoint="https://bif.career.emply.com/da/forside",
                notes="Verified Brøndby IF Emply ATS career portal.",
            ),
            _gap_club("viborg_ff", "Viborg FF", "den_sl", "Viborg", 56.4561, 9.4017),
            _gap_club("odense_boldklub", "OB", "den_sl", "Odense", 55.3976, 10.3501),
            _gap_club("agf_aarhus", "AGF", "den_sl", "Aarhus", 56.1319, 10.1965),
            _gap_club("ac_horsens", "AC Horsens", "den_sl", "Horsens", 55.8716, 9.8576),
            _gap_club("silkeborg_if", "Silkeborg IF", "den_sl", "Silkeborg", 56.1859, 9.5754),
            _gap_club("randers_fc", "Randers FC", "den_sl", "Randers", 56.4659, 10.0110),
            _gap_club("lyngby_boldklub", "Lyngby Boldklub", "den_sl", "Kongens Lyngby", 55.7834, 12.5015),
            _gap_club("sonderjyske", "Sønderjyske", "den_sl", "Haderslev", 55.2612, 9.4864),
        ]
    )

    return clubs


def merge_batch_c(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    leagues: list[dict[str, Any]] = reg.setdefault("leagues", [])
    clubs: list[dict[str, Any]] = reg.setdefault("clubs", [])

    existing_league_ids = {lg["league_id"] for lg in leagues}
    existing_clubs_by_id = {c["club_id"]: c for c in clubs}
    existing_by_norm_name = {_norm_club_name(c.get("name", "")): c for c in clubs if _norm_club_name(c.get("name", ""))}

    added_leagues = 0
    for lg in BATCH_C_LEAGUES:
        if lg["league_id"] not in existing_league_ids:
            leagues.append(dict(lg))
            existing_league_ids.add(lg["league_id"])
            added_leagues += 1

    added_clubs = 0
    active_added = 0
    gap_added = 0
    skipped_existing: list[str] = []

    for new_c in build_batch_c_clubs():
        cid = new_c["club_id"]
        norm_nm = _norm_club_name(new_c["name"])
        if cid in existing_clubs_by_id:
            prev = existing_clubs_by_id[cid]
            skipped_existing.append(f"{cid} (already in {prev.get('league_id')})")
            continue
        if norm_nm and norm_nm in existing_by_norm_name:
            prev = existing_by_norm_name[norm_nm]
            skipped_existing.append(f"{cid} -> matched existing '{prev.get('club_id')}' in {prev.get('league_id')}")
            continue
        clubs.append(new_c)
        existing_clubs_by_id[cid] = new_c
        if norm_nm:
            existing_by_norm_name[norm_nm] = new_c
        added_clubs += 1
        if new_c.get("monitor_status") == "active":
            active_added += 1
        else:
            gap_added += 1

    for lg in leagues:
        lg["total_clubs"] = sum(1 for c in clubs if c.get("league_id") == lg["league_id"])

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_batch_c.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Merged Batch C into {registry_path}:")
    print(f"  + Leagues added : {added_leagues} (Total leagues: {len(leagues)})")
    print(f"  + Clubs added   : {added_clubs} ({active_added} active portals, {gap_added} tracked gaps) -> Total clubs: {len(clubs)}")
    if skipped_existing:
        print(f"  ~ Existing clubs preserved without duplication ({len(skipped_existing)}):")
        for s in skipped_existing:
            print(f"      - {s}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    merge_batch_c(target)
