#!/usr/bin/env python3
"""
Global Scouting Radar -- High-Priority Gap-Fill Activator (Wave 4)
==================================================================
Promotes 14 verified club portals & official hiring streams from
`needs_verification` -> `active` in data/clubs_registry.json across 7 leagues
(Swiss Super League, Danish Superliga, Brasileirao Serie A, A-League Men,
Allsvenskan, J1 League, Ligue 1) -- crossing the 300+ active mapped club
milestone and completing 12/12 mapped coverage in the Danish Superliga.

Also documents 6 confirmed email-only / non-ATS clubs in their notes field.
Creates data/clubs_registry.json.pre_gap_fill_w4.bak before writing.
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

VERIFIED_PORTALS_W4: list[dict[str, Any]] = [
    # --- Swiss Super League (sui_sl) ---
    {
        "club_ids": ("grasshopper_club_zurich",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.gcz.ch/jobs/",
        "feed_endpoint": "https://www.gcz.ch/jobs/",
        "notes": "Verified Grasshopper Club Zurich official Jobs portal.",
    },
    # --- Danish Superliga (den_sl -> completes 12/12 = 100% mapped) ---
    {
        "club_ids": ("agf_aarhus",),
        "ats_provider": "club_news_feed",
        "career_url": "https://agf.dk/nyheder/",
        "feed_endpoint": "https://agf.dk/nyheder/",
        "notes": "Verified AGF Aarhus official news stream (publishes AGF Talent & club staff vacancies).",
    },
    # --- Brasileirao Serie A (bra_s1) ---
    {
        "club_ids": ("ec_bahia",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.esporteclubebahia.com.br/oportunidades/",
        "feed_endpoint": "https://www.esporteclubebahia.com.br/oportunidades/",
        "notes": "Verified Esporte Clube Bahia SAF (City Football Group) official Oportunidades portal.",
    },
    {
        "club_ids": ("ec_vitoria",),
        "ats_provider": "solides",
        "career_url": "https://ecvitoria.vagas.solides.com.br/",
        "feed_endpoint": "https://ecvitoria.vagas.solides.com.br/",
        "notes": "Verified Esporte Clube Vitoria Solides Vagas career portal.",
    },
    # --- A-League Men (aus_alm) ---
    {
        "club_ids": ("auckland_fc",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.zeil.com/org/gehf/auckland-fc",
        "feed_endpoint": "https://www.zeil.com/org/gehf/auckland-fc",
        "notes": "Verified Auckland FC official ZEIL careers portal.",
    },
    {
        "club_ids": ("brisbane_roar",),
        "ats_provider": "club_news_feed",
        "career_url": "https://brisbaneroar.com.au/news/",
        "feed_endpoint": "https://brisbaneroar.com.au/news/",
        "notes": "Verified Brisbane Roar official news stream (publishes coaching & club staff EOIs).",
    },
    {
        "club_ids": ("perth_glory",),
        "ats_provider": "club_news_feed",
        "career_url": "https://perthglory.com.au/news/",
        "feed_endpoint": "https://perthglory.com.au/news/",
        "notes": "Verified Perth Glory official news stream (publishes PGFC Academy & football staff roles).",
    },
    # --- Allsvenskan (swe_all) ---
    {
        "club_ids": ("djurgardens_if",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.dif.se/nyheter/",
        "feed_endpoint": "https://www.dif.se/nyheter/",
        "notes": "Verified Djurgardens IF Fotboll official news stream (posts sporting & club vacancies).",
    },
    {
        "club_ids": ("bk_hacken",),
        "ats_provider": "club_news_feed",
        "career_url": "https://bkhacken.se/nyheter",
        "feed_endpoint": "https://bkhacken.se/nyheter",
        "notes": "Verified BK Hacken official news stream (posts club & match-org vacancies).",
    },
    {
        "club_ids": ("gais",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.gais.se/nyheter/",
        "feed_endpoint": "https://www.gais.se/nyheter/",
        "notes": "Verified GAIS official news stream (posts active sporting leadership & academy roles).",
    },
    # --- J1 League (jpn_j1) ---
    {
        "club_ids": ("kyoto_sanga",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.sanga-fc.jp/news",
        "feed_endpoint": "https://www.sanga-fc.jp/news",
        "notes": "Verified Kyoto Sanga F.C. official news stream (publishes staff recruitment notices).",
    },
    {
        "club_ids": ("sanfrecce_hiroshima",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.sanfrecce.co.jp/news/other",
        "feed_endpoint": "https://www.sanfrecce.co.jp/news/other",
        "notes": "Verified Sanfrecce Hiroshima official Other news stream (posts club staff notices).",
    },
    {
        "club_ids": ("avispa_fukuoka",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.avispa.co.jp/news",
        "feed_endpoint": "https://www.avispa.co.jp/news",
        "notes": "Verified Avispa Fukuoka official news stream (posts academy & club notices).",
    },
    # --- Ligue 1 (fra_l1) ---
    {
        "club_ids": ("angers_sco",),
        "ats_provider": "club_news_feed",
        "career_url": "https://angers-sco.fr/",
        "feed_endpoint": "https://angers-sco.fr/feed/",
        "notes": "Verified Angers SCO WordPress RSS feed (publishes club Recrutement notices).",
    },
]

CONFIRMED_NON_ATS_NOTES_W4: dict[str, str] = {
    "sc_braga": "Confirmed email-only HR intake (rh@scbraga.pt); no public standalone club ATS.",
    "sporting_cp": "Confirmed email HR intake (drhumanos@sporting.pt / recrutamento@sporting.pt) & external boards; no standalone club ATS.",
    "rc_lens": "Distributes technical/medical vacancies via Foot Unis & direct email (recrutement.medical@rclens.fr); no standalone club ATS.",
    "servette_fc": "Uses general contact form (Emploi et stage / Scouting) & email (secretariat@servettefc.ch); no standalone club ATS.",
    "fc_barcelona": "No public direct club ATS (ABJ Job Center is ex-players only); recruits via InfoJobs & LinkedIn.",
    "athletic_bilbao": "Official perfil-del-contratante is procurement tenders only; football staff recruited privately/via email.",
}


def activate_wave4(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    clubs_by_id = {c["club_id"]: c for c in clubs}

    activated: list[tuple[str, str, str]] = []
    already_active: list[str] = []
    not_found: list[str] = []

    for spec in VERIFIED_PORTALS_W4:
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
    for cid, note in CONFIRMED_NON_ATS_NOTES_W4.items():
        if cid in clubs_by_id and clubs_by_id[cid].get("monitor_status") == "needs_verification":
            if clubs_by_id[cid].get("notes") != note:
                clubs_by_id[cid]["notes"] = note
                notes_updated += 1

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w4.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")

    print(f"Gap-Fill Wave 4 complete on {registry_path}:")
    print(f"  + Newly activated portals : {len(activated)}")
    for cid, lid, url in activated:
        print(f"      - [{lid}] {cid:24s} -> {url}")
    if already_active:
        print(f"  ~ Already active (preserved): {', '.join(already_active)}")
    if notes_updated:
        print(f"  ~ Confirmed email/non-ATS gap notes updated: {notes_updated}")
    if not_found:
        print(f"  ! Not present in registry: {', '.join(not_found)}")
    print(f"  = Registry totals: {total_mapped} active mapped | {total_gaps} remaining gaps | {len(clubs)} total clubs")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    activate_wave4(target)