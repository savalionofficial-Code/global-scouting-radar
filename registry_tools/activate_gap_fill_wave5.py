#!/usr/bin/env python3
"""
Global Scouting Radar -- High-Priority Gap-Fill Activator (Wave 5)
==================================================================
Promotes 18 verified portals & official hiring streams from
`needs_verification` -> `active` in data/clubs_registry.json across 3 leagues:
  - Ligue 1 (12 clubs via Foot Unis shared board -> 18/18 = 100% mapped)
  - Allsvenskan (4 clubs via verified club RSS / news streams -> 13/16 mapped)
  - J1 League (2 clubs: Mito HollyHock & Kashiwa Reysol -> 18/20 mapped)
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

FOOT_UNIS_URL = "https://www.foot-unis.fr/offres-demploi-clubs/"


def _foot_unis_entry(club_id: str, company_filter: str, notes: str) -> dict[str, Any]:
    return {
        "club_ids": (club_id,),
        "ats_provider": "foot_unis",
        "career_url": FOOT_UNIS_URL,
        "feed_endpoint": FOOT_UNIS_URL,
        "company_filter": company_filter,
        "notes": notes,
    }


VERIFIED_PORTALS_W5: list[dict[str, Any]] = [
    _foot_unis_entry("as_monaco", "Monaco", "Monitored via official Foot Unis French pro clubs job board (filtered for AS Monaco)."),
    _foot_unis_entry("ogc_nice", "Nice", "Monitored via official Foot Unis French pro clubs job board (filtered for OGC Nice)."),
    _foot_unis_entry("rc_strasbourg_alsace", "Strasbourg", "Monitored via official Foot Unis French pro clubs job board (filtered for RC Strasbourg Alsace)."),
    _foot_unis_entry("olympique_de_marseille", "Marseille", "Monitored via official Foot Unis French pro clubs job board (filtered for Olympique de Marseille)."),
    _foot_unis_entry("rc_lens", "Lens", "Monitored via official Foot Unis French pro clubs job board (filtered for RC Lens)."),
    _foot_unis_entry("toulouse_fc", "Toulouse", "Monitored via official Foot Unis French pro clubs job board (filtered for Toulouse FC)."),
    _foot_unis_entry("aj_auxerre", "Auxerre", "Monitored via official Foot Unis French pro clubs job board (filtered for AJ Auxerre)."),
    _foot_unis_entry("stade_brestois_29", "Brest", "Monitored via official Foot Unis French pro clubs job board (filtered for Stade Brestois 29)."),
    _foot_unis_entry("le_havre_ac", "Le Havre", "Monitored via official Foot Unis French pro clubs job board (filtered for Le Havre AC)."),
    _foot_unis_entry("le_mans_fc", "Le Mans", "Monitored via official Foot Unis French pro clubs job board (filtered for Le Mans FC)."),
    _foot_unis_entry("paris_fc", "Paris FC", "Monitored via official Foot Unis French pro clubs job board (filtered for Paris FC)."),
    _foot_unis_entry("es_troyes_ac", "Troyes", "Monitored via official Foot Unis French pro clubs job board (filtered for ES Troyes AC)."),
    {
        "club_ids": ("mjallby_aif",),
        "ats_provider": "club_news_feed",
        "career_url": "https://maif.se/",
        "feed_endpoint": "https://maif.se/feed/",
        "notes": "Verified Mjallby AIF WordPress RSS feed (publishes senior & performance staff roles).",
    },
    {
        "club_ids": ("if_brommapojkarna",),
        "ats_provider": "club_news_feed",
        "career_url": "https://bpfotboll.se/",
        "feed_endpoint": "https://bpfotboll.se/feed/",
        "notes": "Verified IF Brommapojkarna WordPress RSS feed (publishes academy scout & analyst openings).",
    },
    {
        "club_ids": ("vasteras_sk",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.vskfotboll.nu/",
        "feed_endpoint": "https://www.vskfotboll.nu/feed/",
        "notes": "Verified Vasteras SK (VSK Fotboll) WordPress RSS feed (publishes club staff openings).",
    },
    {
        "club_ids": ("halmstads_bk",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.hbk.se/nyheter",
        "feed_endpoint": "https://www.hbk.se/nyheter",
        "notes": "Verified Halmstads BK official news stream (publishes club & matchday recruitment notices).",
    },
    {
        "club_ids": ("mito_hollyhock",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.mito-hollyhock.net/news/",
        "feed_endpoint": "https://www.mito-hollyhock.net/news/",
        "notes": "Verified Mito HollyHock official news stream (publishes full-time club staff openings).",
    },
    {
        "club_ids": ("kashiwa_reysol",),
        "ats_provider": "club_news_feed",
        "career_url": "https://www.reysol.co.jp/news/",
        "feed_endpoint": "https://www.reysol.co.jp/news/",
        "notes": "Verified Kashiwa Reysol official news stream (club FAQ confirms recruitment notices post here).",
    },
]

CONFIRMED_NON_ATS_NOTES_W5: dict[str, str] = {
    "udinese_calcio": "Spontaneous CV submission form only (udinese.it/club/invia-la-tua-candidatura); no open job listings board.",
    "como_1907": "No public standalone club ATS; hires corporate & sporting staff via LinkedIn/direct HR.",
}


def activate_wave5(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    clubs_by_id = {c["club_id"]: c for c in clubs}

    activated: list[tuple[str, str, str]] = []
    already_active: list[str] = []
    not_found: list[str] = []

    for spec in VERIFIED_PORTALS_W5:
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
        if spec.get("company_filter"):
            matched["company_filter"] = spec["company_filter"]
        matched["monitor_status"] = "active"
        matched["consecutive_failures"] = 0
        matched["notes"] = spec["notes"]
        activated.append((matched["club_id"], matched.get("league_id", ""), spec["feed_endpoint"]))

    notes_updated = 0
    for cid, note in CONFIRMED_NON_ATS_NOTES_W5.items():
        if cid in clubs_by_id and clubs_by_id[cid].get("monitor_status") == "needs_verification":
            if clubs_by_id[cid].get("notes") != note:
                clubs_by_id[cid]["notes"] = note
                notes_updated += 1

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w5.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")

    print(f"Gap-Fill Wave 5 complete on {registry_path}:")
    print(f"  + Newly activated portals : {len(activated)}")
    for cid, lid, url in activated:
        print(f"      - [{lid}] {cid:24s} -> {url}")
    if already_active:
        print(f"  ~ Already active (preserved): {', '.join(already_active)}")
    if notes_updated:
        print(f"  ~ Confirmed form/non-ATS gap notes updated: {notes_updated}")
    if not_found:
        print(f"  ! Not present in registry: {', '.join(not_found)}")
    print(f"  = Registry totals: {total_mapped} active mapped | {total_gaps} remaining gaps | {len(clubs)} total clubs")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    activate_wave5(target)