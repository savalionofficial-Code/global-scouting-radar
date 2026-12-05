#!/usr/bin/env python3
"""
Global Scouting Radar — High-Priority Gap-Fill Activator (Wave 2)
=================================================================
Promotes 14 verified club portals from `needs_verification` -> `active` in
data/clubs_registry.json across 8 leagues (Ligue 1, La Liga, Serie A,
Swiss Super League, Allsvenskan, Danish Superliga, Brasileirão Série A,
and J1 League), while preserving any already-active portals untouched.

Also documents 7 confirmed email-only / staffing-partner clubs in their
notes field so future gap-fill passes skip re-checking them.

Creates data/clubs_registry.json.pre_gap_fill_w2.bak before writing.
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

VERIFIED_PORTALS_W2: list[dict[str, Any]] = [
    # --- Ligue 1 (fra_l1) ---
    {
        "club_ids": ("stade_rennais",),
        "ats_provider": "custom_club_page",
        "career_url": "https://offres-stade-emploi.staderennais.com/",
        "feed_endpoint": "https://offres-stade-emploi.staderennais.com/",
        "notes": "Verified Stade Rennais FC official Offres Stade Emploi portal (emploi/stage/alternance).",
    },
    {
        "club_ids": ("fc_lorient",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.fclorient.bzh/nous-rejoindre/",
        "feed_endpoint": "https://www.fclorient.bzh/nous-rejoindre/",
        "notes": "Verified FC Lorient official Nous Rejoindre recruitment page.",
    },
    # --- La Liga (esp_ll) ---
    {
        "club_ids": ("elche_cf",),
        "ats_provider": "custom_club_page",
        "career_url": "https://academy.elchecf.es/trabaja-con-nosotros/",
        "feed_endpoint": "https://academy.elchecf.es/trabaja-con-nosotros/",
        "notes": "Verified Elche CF Academy Trabaja con Nosotros portal.",
    },
    # --- Serie A (ita_sa) ---
    {
        "club_ids": ("parma_calcio_1913",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.parmacalcio1913.com/lavora-con-noi/",
        "feed_endpoint": "https://www.parmacalcio1913.com/lavora-con-noi/",
        "notes": "Verified Parma Calcio 1913 official Lavora con Noi portal.",
    },
    # --- Swiss Super League (sui_sl) ---
    {
        "club_ids": ("fc_vaduz",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.fcvaduz.li/verein/offene-stellen",
        "feed_endpoint": "https://www.fcvaduz.li/verein/offene-stellen",
        "notes": "Verified FC Vaduz official Offene Stellen portal.",
    },
    # --- Allsvenskan (swe_all) ---
    {
        "club_ids": ("hammarby_if",),
        "ats_provider": "hailey_hr",
        "career_url": "https://hammarbyfotboll.careers.haileyhr.app/",
        "feed_endpoint": "https://hammarbyfotboll.careers.haileyhr.app/",
        "notes": "Verified Hammarby Fotboll Hailey HR ATS portal (JS-hydrated via Playwright fallback).",
    },
    # --- Danish Superliga (den_sl) ---
    {
        "club_ids": ("silkeborg_if",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.silkeborgif.com/jobs/",
        "feed_endpoint": "https://www.silkeborgif.com/jobs/",
        "notes": "Verified Silkeborg IF official Jobs portal.",
    },
    {
        "club_ids": ("randers_fc",),
        "ats_provider": "custom_club_page",
        "career_url": "https://randersfc.dk/klubben/jobmuligheder",
        "feed_endpoint": "https://randersfc.dk/klubben/jobmuligheder",
        "notes": "Verified Randers FC official Jobmuligheder page.",
    },
    {
        "club_ids": ("lyngby_boldklub",),
        "ats_provider": "club_news_feed",
        "career_url": "https://lyngby-boldklub.dk/tag/job/",
        "feed_endpoint": "https://lyngby-boldklub.dk/tag/job/",
        "notes": "Verified Lyngby Boldklub official Job tag news stream.",
    },
    # --- Brasileirão Série A (bra_s1) ---
    {
        "club_ids": ("vasco_da_gama",),
        "ats_provider": "solides",
        "career_url": "https://vascodagamasaf.vagas.solides.com.br/",
        "feed_endpoint": "https://vascodagamasaf.vagas.solides.com.br/",
        "notes": "Verified Vasco da Gama SAF Sólides Vagas career portal.",
    },
    {
        "club_ids": ("athletico_paranaense",),
        "ats_provider": "gupy",
        "career_url": "https://athletico.gupy.io/",
        "feed_endpoint": "https://athletico.gupy.io/",
        "notes": "Verified Club Athletico Paranaense Gupy career portal.",
    },
    # --- J1 League (jpn_j1) ---
    {
        "club_ids": ("kawasaki_frontale",),
        "ats_provider": "custom_club_page",
        "career_url": "https://www.frontale.co.jp/info/wanted/",
        "feed_endpoint": "https://www.frontale.co.jp/info/wanted/",
        "notes": "Verified Kawasaki Frontale official Wanted / Recruit listings page.",
    },
    {
        "club_ids": ("shimizu_s_pulse",),
        "ats_provider": "airwork",
        "career_url": "https://arwrk.net/recruit/o2eymbxt4lnmobd/",
        "feed_endpoint": "https://arwrk.net/recruit/o2eymbxt4lnmobd/",
        "notes": "Verified Shimizu S-Pulse official AirWork recruitment site.",
    },
    {
        "club_ids": ("nagoya_grampus",),
        "ats_provider": "club_news_feed",
        "career_url": "https://nagoya-grampus.jp/news/clubteam/",
        "feed_endpoint": "https://nagoya-grampus.jp/news/clubteam/",
        "notes": "Verified Nagoya Grampus Club/Team news stream (posts full-time football & academy openings).",
    },
]

CONFIRMED_NON_ATS_NOTES_W2: dict[str, str] = {
    "malaga_cf": "Confirmed email-only HR intake (cv@malagacf.es); no public ATS board.",
    "toulouse_fc": "Scouting roles distributed via Foot Unis & direct email (recruitment.scouting@toulousefc.com); no standalone ATS.",
    "atalanta_bc": "Parent group hiring routed via Percassi (percassi.com/lavora-con-noi/, predominantly retail); no football-only ATS.",
    "bologna_fc": "Club staffing managed via agency partner Lavoropiù; no standalone club ATS.",
    "western_sydney_wanderers": "Confirmed email-only HR intake (recruitment@wswanderersfc.com.au); no public ATS board.",
    "macarthur_fc": "Confirmed email-only HR intake (employment@macarthurfc.com.au); no public ATS board.",
    "sydney_fc": "Confirmed email-only HR intake (info@sydneyfc.com) & Sportspeople/SEEK; no standalone ATS.",
}


def activate_wave2(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    clubs_by_id = {c["club_id"]: c for c in clubs}

    activated: list[tuple[str, str, str]] = []
    already_active: list[str] = []
    not_found: list[str] = []

    for spec in VERIFIED_PORTALS_W2:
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
        activated.append((matched["club_id"], matched.get("league_id", ""), spec["career_url"]))

    notes_updated = 0
    for cid, note in CONFIRMED_NON_ATS_NOTES_W2.items():
        if cid in clubs_by_id and clubs_by_id[cid].get("monitor_status") == "needs_verification":
            if clubs_by_id[cid].get("notes") != note:
                clubs_by_id[cid]["notes"] = note
                notes_updated += 1

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w2.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")

    print(f"Gap-Fill Wave 2 complete on {registry_path}:")
    print(f"  + Newly activated portals : {len(activated)}")
    for cid, lid, url in activated:
        print(f"      - [{lid}] {cid:24s} -> {url}")
    if already_active:
        print(f"  ~ Already active (preserved): {', '.join(already_active)}")
    if notes_updated:
        print(f"  ~ Confirmed email/agency-only gap notes updated: {notes_updated}")
    if not_found:
        print(f"  ! Not present in registry: {', '.join(not_found)}")
    print(f"  = Registry totals: {total_mapped} active mapped | {total_gaps} remaining gaps | {len(clubs)} total clubs")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    activate_wave2(target)
