#!/usr/bin/env python3
"""
Global Scouting Radar -- High-Priority Gap-Fill Activator (Wave 3)
==================================================================
Promotes 14 verified club portals & official hiring streams from
`needs_verification` -> `active` in data/clubs_registry.json across 5 leagues
(Brasileirao Serie A, J1 League, Danish Superliga, Allsvenskan, Liga Portugal)
and documents 6 confirmed email/partner-only clubs.

Creates data/clubs_registry.json.pre_gap_fill_w3.bak before writing.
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

VERIFIED_PORTALS_W3: list[dict[str, Any]] = [
    # --- Brasileirao Serie A (bra_s1) ---
    {
        "club_ids": ("sao_paulo_fc",),
        "ats_provider": "solides",
        "career_url": "https://saopaulofc.vagas.solides.com.br/",
        "feed_endpoint": "https://saopaulofc.vagas.solides.com.br/",
        "notes": "Verified Sao Paulo FC Solides Vagas career portal.",
    },
    # --- J1 League (jpn_j1) ---
    {
        "club_ids": ("tokyo_verdy",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.verdy.co.jp/fcontent/career/",
        "feed_endpoint": "https://www.verdy.co.jp/fcontent/career/",
        "notes": "Verified Tokyo Verdy official recruitment portal.",
    },
    {
        "club_ids": ("machida_zelvia",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.zelvia.co.jp/club/recruit/",
        "feed_endpoint": "https://www.zelvia.co.jp/club/recruit/",
        "notes": "Verified FC Machida Zelvia official recruitment portal.",
    },
    {
        "club_ids": ("jef_united_chiba",),
        "ats_provider": "custom_club_page",
        "career_url": "https://jefunited.co.jp/club/recruit/",
        "feed_endpoint": "https://jefunited.co.jp/club/recruit/",
        "notes": "Verified JEF United Chiba official recruitment portal.",
    },
    {
        "club_ids": ("yokohama_f_marinos",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.f-marinos.com/news/other",
        "feed_endpoint": "https://www.f-marinos.com/news/other",
        "notes": "Verified Yokohama F. Marinos official Other/Staff recruitment news stream.",
    },
    {
        "club_ids": ("vissel_kobe",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.vissel-kobe.co.jp/news/",
        "feed_endpoint": "https://www.vissel-kobe.co.jp/news/",
        "notes": "Verified Vissel Kobe official news stream (posts coaching & club staff roles).",
    },
    {
        "club_ids": ("urawa_red_diamonds",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.urawa-reds.co.jp/clubinfo/",
        "feed_endpoint": "https://www.urawa-reds.co.jp/clubinfo/",
        "notes": "Verified Urawa Red Diamonds official clubinfo stream (posts academy & club staff roles).",
    },
    # --- Danish Superliga (den_sl) ---
    {
        "club_ids": ("viborg_ff",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.vff.dk/viborg-f-f/job",
        "feed_endpoint": "https://www.vff.dk/viborg-f-f/job",
        "notes": "Verified Viborg F.F. official Job portal.",
    },
    {
        "club_ids": ("sonderjyske",),
        "ats_provider": "club_news_feed",
        "career_url": "https://soenderjyskefodbold.dk/",
        "feed_endpoint": "https://soenderjyskefodbold.dk/feed/",
        "notes": "Verified Sonderjyske Fodbold WordPress RSS feed (publishes Jobopslag academy & first-team roles).",
    },
    {
        "club_ids": ("ac_horsens",),
        "ats_provider": "club_news_feed",
        "career_url": "https://achorsens.dk/nyheder",
        "feed_endpoint": "https://achorsens.dk/nyheder",
        "notes": "Verified AC Horsens official news stream (posts club staff vacancies).",
    },
    # --- Allsvenskan (swe_all) ---
    {
        "club_ids": ("ifk_goteborg",),
        "ats_provider": "club_news_feed",
        "career_url": "https://ifkgoteborg.se/nyheter/",
        "feed_endpoint": "https://ifkgoteborg.se/nyheter/",
        "notes": "Verified IFK Goteborg official news stream (posts full-time club roles).",
    },
    {
        "club_ids": ("kalmar_ff",),
        "ats_provider": "club_news_feed",
        "career_url": "https://kalmarff.se/",
        "feed_endpoint": "https://kalmarff.se/feed/",
        "notes": "Verified Kalmar FF WordPress RSS feed (posts sporting leadership & coaching roles).",
    },
    {
        "club_ids": ("ik_sirius",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.siriusfotboll.se/nyheter/",
        "feed_endpoint": "https://www.siriusfotboll.se/nyheter/",
        "notes": "Verified IK Sirius Fotboll official news stream (posts club & match-org vacancies).",
    },
    # --- Liga Portugal (por_lp) ---
    {
        "club_ids": ("fc_porto",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.fcporto.pt/pt/noticias/tags/candidaturas",
        "feed_endpoint": "https://www.fcporto.pt/pt/noticias/tags/candidaturas",
        "notes": "Verified FC Porto official candidaturas recruitment tag stream.",
    },
]

CONFIRMED_NON_ATS_NOTES_W3: dict[str, str] = {
    "fc_st_pauli": "Confirmed email intake (bewerbung@fcstpauli.com) & SPOBIS Jobs profile; no standalone club ATS.",
    "energie_cottbus": "Confirmed email intake (jobs@fcenergie.com) via occasional club news posts; no standalone ATS.",
    "fagiano_okayama": "Confirmed email intake (recruitment@fagiano-okayama.com) via occasional news posts; no standalone ATS.",
    "v_varen_nagasaki": "Graduate/corporate hiring handled via parent Japanet Group (jh_recruit_freshman@japanet.co.jp); no standalone club ATS.",
    "real_betis": "Confirmed email-only HR intake (rrhh@realbetisbalompie.es); no standalone club ATS.",
    "real_madrid": "Venue/retail roles routed via Legends Global; football & technical roles recruited privately/via LinkedIn.",
}


def activate_wave3(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    clubs_by_id = {c["club_id"]: c for c in clubs}

    activated: list[tuple[str, str, str]] = []
    already_active: list[str] = []
    not_found: list[str] = []

    for spec in VERIFIED_PORTALS_W3:
        matched = None
        for cid in spec["club_ids"]:
            if cid in clubs_by_id:
                matched = clubs_by_id[cid]
                break
        if matched is None:
            not_found.append(spec["club_ids"][0])
            continue

        if matched.get("monitor_status") == "active" and matched.get("career_url"):
            already_active.append(f"{matched['club_id']} ({matched.get('league_id')})")
            continue

        matched["source_tier"] = "tier1_direct"
        matched["ats_provider"] = spec["ats_provider"]
        matched["ats_verified"] = True
        matched["career_url"] = spec["career_url"]
        matched["feed_endpoint"] = spec["feed_endpoint"]
        matched["monitor_status"] = "active"
        matched["consecutive_failures"] = 0
        matched["notes"] = spec["notes"]
        activated.append((matched["club_id"], matched.get("league_id", ""), spec["feed_endpoint"]))

    notes_updated = 0
    for cid, note in CONFIRMED_NON_ATS_NOTES_W3.items():
        if cid in clubs_by_id and clubs_by_id[cid].get("monitor_status") == "needs_verification":
            if clubs_by_id[cid].get("notes") != note:
                clubs_by_id[cid]["notes"] = note
                notes_updated += 1

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w3.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")

    print(f"Gap-Fill Wave 3 complete on {registry_path}:")
    print(f"  + Newly activated portals : {len(activated)}")
    for cid, lid, url in activated:
        print(f"      - [{lid}] {cid:24s} -> {url}")
    if already_active:
        print(f"  ~ Already active (preserved): {', '.join(already_active)}")
    if notes_updated:
        print(f"  ~ Confirmed email/partner-only gap notes updated: {notes_updated}")
    if not_found:
        print(f"  ! Not present in registry: {', '.join(not_found)}")
    print(f"  = Registry totals: {total_mapped} active mapped | {total_gaps} remaining gaps | {len(clubs)} total clubs")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    activate_wave3(target)