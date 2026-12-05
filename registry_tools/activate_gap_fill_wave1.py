#!/usr/bin/env python3
"""
Global Scouting Radar — High-Priority Gap-Fill Activator (Wave 1)
=================================================================
Promotes 15 verified club portals from `needs_verification` -> `active` in
data/clubs_registry.json across 7 leagues (2. Bundesliga, Swiss Super League,
Danish Superliga, Serie A, La Liga, Brasileirão Série A, and A-League Men),
while leaving already-active club entries untouched.

Also documents email-only clubs (ACF Fiorentina, Fluminense, Real Sociedad)
in their notes field so future gap-fill passes skip re-checking them.

Creates data/clubs_registry.json.pre_gap_fill_w1.bak before writing.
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

VERIFIED_PORTALS: list[dict[str, Any]] = [
    # --- 2. Bundesliga (ger_bl2) ---
    {
        "club_ids": ("holstein_kiel",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.holstein-kiel.de/verein/karriere/",
        "feed_endpoint": "https://www.holstein-kiel.de/verein/karriere/",
        "notes": "Verified Holstein Kiel Karriere portal (lists active NLZ U14-U16 Scouting roles).",
    },
    {
        "club_ids": ("vfl_bochum", "bochum"),
        "ats_provider": "custom_club_page",
        "career_url": "https://jobs.vfl-bochum.de/jobs",
        "feed_endpoint": "https://jobs.vfl-bochum.de/jobs",
        "notes": "Verified VfL Bochum dedicated jobs portal (JS-hydrated via Playwright fallback).",
    },
    {
        "club_ids": ("greuther_furth",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.sgf1903.de/das-kleeblatt/jobs",
        "feed_endpoint": "https://www.sgf1903.de/das-kleeblatt/jobs",
        "notes": "Verified SpVgg Greuther Fürth official jobs portal.",
    },
    {
        "club_ids": ("vfl_osnabruck",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.vfl.de/vfl/jobs",
        "feed_endpoint": "https://www.vfl.de/vfl/jobs",
        "notes": "Verified VfL Osnabrück official jobs portal.",
    },
    {
        "club_ids": ("vfl_wolfsburg", "wolfsburg"),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.vfl-wolfsburg.de/der-vfl/jobs",
        "feed_endpoint": "https://www.vfl-wolfsburg.de/der-vfl/jobs",
        "notes": "Verified VfL Wolfsburg official jobs portal.",
    },
    {
        "club_ids": ("1_fc_heidenheim", "heidenheim"),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.fc-heidenheim.de/jobs",
        "feed_endpoint": "https://www.fc-heidenheim.de/jobs",
        "notes": "Verified 1. FC Heidenheim 1846 official jobs portal (covers Hartmann NLZ & First Team).",
    },
    # --- Swiss Super League (sui_sl) ---
    {
        "club_ids": ("fc_thun",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.fcthun.ch/de/club/jobs",
        "feed_endpoint": "https://www.fcthun.ch/de/club/jobs",
        "notes": "Verified FC Thun Berner Oberland official jobs page.",
    },
    # --- Danish Superliga (den_sl) ---
    {
        "club_ids": ("odense_boldklub",),
        "ats_provider": "hr_on",
        "career_url": "https://ob.dk/kontakt-os/job",
        "feed_endpoint": "https://ob.dk/kontakt-os/job",
        "notes": "Verified OB (Odense Boldklub) HR-ON e-Recruitment portal (JS-hydrated via Playwright).",
    },
    # --- Serie A (ita_sa) ---
    {
        "club_ids": ("ssc_napoli",),
        "ats_provider": "custom_club_page",
        "career_url": "https://sscnapoli.it/jobs",
        "feed_endpoint": "https://sscnapoli.it/jobs",
        "notes": "Verified SSC Napoli official Jobs portal.",
    },
    # --- La Liga (esp_ll) ---
    {
        "club_ids": ("deportivo_alaves",),
        "ats_provider": "custom_club_page",
        "career_url": "https://deportivoalaves.com/trabaja-con-nosotros",
        "feed_endpoint": "https://deportivoalaves.com/trabaja-con-nosotros",
        "notes": "Verified Deportivo Alavés official Trabaja con Nosotros portal.",
    },
    # --- Brasileirão Série A (bra_s1) ---
    {
        "club_ids": ("cruzeiro",),
        "ats_provider": "solides",
        "career_url": "https://cruzeiro.vagas.solides.com.br/",
        "feed_endpoint": "https://cruzeiro.vagas.solides.com.br/",
        "notes": "Verified Cruzeiro Esporte Clube SAF Sólides Vagas portal.",
    },
    {
        "club_ids": ("gremio",),
        "ats_provider": "solides",
        "career_url": "https://gremio.vagas.solides.com.br/",
        "feed_endpoint": "https://gremio.vagas.solides.com.br/",
        "notes": "Verified Grêmio Foot-Ball Porto Alegrense Sólides Vagas portal.",
    },
    {
        "club_ids": ("coritiba",),
        "ats_provider": "solides",
        "career_url": "https://coritiba.vagas.solides.com.br/",
        "feed_endpoint": "https://coritiba.vagas.solides.com.br/",
        "notes": "Verified Coritiba SAF Sólides Vagas portal.",
    },
    # --- A-League Men (aus_alm) ---
    {
        "club_ids": ("newcastle_jets",),
        "ats_provider": "custom_club_page",
        "career_url": "https://newcastlejetsfc.com.au/careers/",
        "feed_endpoint": "https://newcastlejetsfc.com.au/careers/",
        "notes": "Verified Newcastle Jets FC official careers page.",
    },
    {
        "club_ids": ("central_coast_mariners",),
        "ats_provider": "custom_club_page",
        "career_url": "https://ccmariners.com.au/work-for-us/",
        "feed_endpoint": "https://ccmariners.com.au/work-for-us/",
        "notes": "Verified Central Coast Mariners official Work For Us page.",
    },
]

CONFIRMED_EMAIL_ONLY_NOTES: dict[str, str] = {
    "acf_fiorentina": "Confirmed email-only HR intake (careers@acffiorentina.it); no public ATS board.",
    "fluminense": "Confirmed email-only HR intake (trabalhe.conosco@fluminense.com.br); no public ATS board.",
    "real_sociedad": "No public club ATS board; store/club intake handled via direct email / LinkedIn.",
}


def activate_wave1(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    clubs_by_id = {c["club_id"]: c for c in clubs}

    activated: list[tuple[str, str, str]] = []
    already_active: list[str] = []
    not_found: list[str] = []

    for spec in VERIFIED_PORTALS:
        matched = None
        for cid in spec["club_ids"]:
            if cid in clubs_by_id:
                matched = clubs_by_id[cid]
                break
        if matched is None:
            not_found.append(spec["club_ids"][0])
            continue

        # Never overwrite an already-active portal (e.g., if Wolfsburg/Heidenheim is already mapped in ger_bl1)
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
        activated.append((matched["club_id"], matched.get("league_id", ""), spec["career_url"]))

    notes_updated = 0
    for cid, note in CONFIRMED_EMAIL_ONLY_NOTES.items():
        if cid in clubs_by_id and clubs_by_id[cid].get("monitor_status") == "needs_verification":
            if clubs_by_id[cid].get("notes") != note:
                clubs_by_id[cid]["notes"] = note
                notes_updated += 1

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w1.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")

    print(f"Gap-Fill Wave 1 complete on {registry_path}:")
    print(f"  + Newly activated portals : {len(activated)}")
    for cid, lid, url in activated:
        print(f"      - [{lid}] {cid:24s} -> {url}")
    if already_active:
        print(f"  ~ Already active (preserved): {', '.join(already_active)}")
    if notes_updated:
        print(f"  ~ Confirmed email-only gap notes updated: {notes_updated}")
    if not_found:
        print(f"  ! Not present in registry: {', '.join(not_found)}")
    print(f"  = Registry totals: {total_mapped} active mapped | {total_gaps} remaining gaps | {len(clubs)} total clubs")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    activate_wave1(target)
