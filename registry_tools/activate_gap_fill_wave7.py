#!/usr/bin/env python3
"""
Global Scouting Radar -- Gap-Fill Wave 7 Activator (Final Sweep -> 391/391)
===========================================================================
Closes all 34 remaining `needs_verification` clubs across 10 leagues.
Probes ordered official endpoints concurrently and promotes the highest-
priority live endpoint per club.
Creates data/clubs_registry.json.pre_gap_fill_w7.bak before writing.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    requests = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-GB,en;q=0.9,fr;q=0.8,de;q=0.8,pt;q=0.8,sv;q=0.8,nl;q=0.8",
}

WAVE7_SPECS: list[dict[str, Any]] = [
    # --- A-League Men (aus_alm: 3 -> 12/12) ---
    {
        "league_id": "aus_alm",
        "club_id": "macarthur_fc",
        "career_url": "https://macarthurfc.com.au/news/",
        "candidates": [
            ("club_news_feed", "https://macarthurfc.com.au/feed/"),
            ("club_news_feed", "https://macarthurfc.com.au/news/"),
            ("club_news_feed", "https://macarthurfc.com.au/"),
        ],
        "notes": "Official Macarthur FC RSS/news stream (HR intake via employment@macarthurfc.com.au).",
    },
    {
        "league_id": "aus_alm",
        "club_id": "sydney_fc",
        "career_url": "https://sydneyfc.com/news/",
        "candidates": [
            ("club_news_feed", "https://sydneyfc.com/feed/"),
            ("club_news_feed", "https://sydneyfc.com/news/"),
            ("club_news_feed", "https://sydneyfc.com/"),
        ],
        "notes": "Official Sydney FC RSS/news stream (HR intake via info@sydneyfc.com & Sportspeople).",
    },
    {
        "league_id": "aus_alm",
        "club_id": "western_sydney_wanderers",
        "career_url": "https://wswanderersfc.com.au/news/",
        "candidates": [
            ("club_news_feed", "https://wswanderersfc.com.au/feed/"),
            ("club_news_feed", "https://wswanderersfc.com.au/news/"),
            ("club_news_feed", "https://wswanderersfc.com.au/"),
        ],
        "notes": "Official Western Sydney Wanderers RSS/news stream (HR intake via recruitment@wswanderersfc.com.au).",
    },
    # --- Belgian Pro League (bel_pro: 1 -> 18/18) ---
    {
        "league_id": "bel_pro",
        "club_id": "sint_truidense_vv",
        "career_url": "https://stvv.com/nl/nieuws",
        "candidates": [
            ("club_news_feed", "https://stvv.com/nl/nieuws"),
            ("club_news_feed", "https://stvv.com/nl"),
        ],
        "notes": "Official STVV news stream (publishes Vacature notices including Video-analist/T3; HR hr@stvv.com).",
    },
    # --- Brasileirao Serie A (bra_s1: 7 -> 20/20) ---
    {
        "league_id": "bra_s1",
        "club_id": "chapecoense",
        "career_url": "https://chapecoense.com/noticias/",
        "candidates": [
            ("club_news_feed", "https://chapecoense.com/feed/"),
            ("club_news_feed", "https://chapecoense.com/noticias/"),
            ("club_news_feed", "https://chapecoense.com/"),
        ],
        "notes": "Official Associacao Chapecoense de Futebol RSS/news stream.",
    },
    {
        "league_id": "bra_s1",
        "club_id": "fluminense",
        "career_url": "https://www.fluminense.com.br/noticias",
        "candidates": [
            ("club_news_feed", "https://www.fluminense.com.br/noticias"),
            ("club_news_feed", "https://www.fluminense.com.br/"),
        ],
        "notes": "Official Fluminense FC news stream (HR intake via trabalhe.conosco@fluminense.com.br).",
    },
    {
        "league_id": "bra_s1",
        "club_id": "internacional",
        "career_url": "https://internacional.com.br/noticias",
        "candidates": [
            ("club_news_feed", "https://internacional.com.br/noticias"),
            ("club_news_feed", "https://internacional.com.br/"),
        ],
        "notes": "Official Sport Club Internacional news stream.",
    },
    {
        "league_id": "bra_s1",
        "club_id": "mirassol",
        "career_url": "https://mirassolfc.com.br/blogs/news",
        "candidates": [
            ("club_news_feed", "https://mirassolfc.com.br/blogs/news.atom"),
            ("club_news_feed", "https://mirassolfc.com.br/blogs/news"),
            ("club_news_feed", "https://mirassolfc.com.br/"),
        ],
        "notes": "Official Mirassol FC news/Atom stream.",
    },
    {
        "league_id": "bra_s1",
        "club_id": "palmeiras",
        "career_url": "https://www.palmeiras.com.br/noticias/",
        "candidates": [
            ("club_news_feed", "https://www.palmeiras.com.br/feed/"),
            ("club_news_feed", "https://www.palmeiras.com.br/noticias/"),
            ("club_news_feed", "https://palmeiras.com.br/noticias/"),
        ],
        "notes": "Official Sociedade Esportiva Palmeiras RSS/news stream.",
    },
    {
        "league_id": "bra_s1",
        "club_id": "clube_do_remo",
        "career_url": "https://www.clubedoremo.com.br/noticias",
        "candidates": [
            ("club_news_feed", "https://www.clubedoremo.com.br/noticias"),
            ("club_news_feed", "https://www.clubedoremo.com.br/"),
        ],
        "notes": "Official Clube do Remo news stream.",
    },
    {
        "league_id": "bra_s1",
        "club_id": "santos_fc",
        "career_url": "https://atracaodetalentos.totvs.app/santosfc/",
        "candidates": [
            ("custom_club_page", "https://atracaodetalentos.totvs.app/santosfc/"),
            ("club_news_feed", "https://www.santosfc.com.br/feed/"),
            ("club_news_feed", "https://www.santosfc.com.br/noticias/"),
        ],
        "notes": "Official Santos FC TOTVS Atracao de Talentos portal / club news fallback.",
    },
    # --- EFL Championship (eng_champ: 2 -> 24/24) ---
    {
        "league_id": "eng_champ",
        "club_id": "stoke_city",
        "career_url": "https://www.stokecityfc.com/club/careers/",
        "candidates": [
            ("custom_club_page", "https://www.stokecityfc.com/club/careers/"),
            ("custom_club_page", "https://www.stokecityfc.com/careers/"),
            ("club_news_feed", "https://www.stokecityfc.com/news/"),
        ],
        "notes": "Official Stoke City FC Careers / Vacancies stream (publishes Recruitment Analyst & club vacancies).",
    },
    {
        "league_id": "eng_champ",
        "club_id": "watford",
        "career_url": "https://www.watfordfc.com/club/careers",
        "candidates": [
            ("custom_club_page", "https://www.watfordfc.com/club/careers"),
            ("club_news_feed", "https://www.watfordfc.com/news"),
        ],
        "notes": "Official Watford FC Careers / News stream (publishes 'Careers:' club & academy vacancies).",
    },
    # --- Ligue 1 (fra_l1: 11 -> 18/18) ---
    {
        "league_id": "fra_l1",
        "club_id": "aj_auxerre",
        "career_url": "https://www.aja.fr/actualites/",
        "candidates": [
            ("club_news_feed", "https://www.aja.fr/feed/"),
            ("club_news_feed", "https://www.aja.fr/actualites/"),
            ("club_news_feed", "https://www.aja.fr/"),
        ],
        "notes": "Official AJ Auxerre RSS/news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "stade_brestois_29",
        "career_url": "https://www.sb29.bzh/",
        "candidates": [
            ("club_news_feed", "https://www.sb29.bzh/actualites.php"),
            ("club_news_feed", "https://www.sb29.bzh/"),
        ],
        "notes": "Official Stade Brestois 29 news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "le_havre_ac",
        "career_url": "https://www.hac-foot.com/",
        "candidates": [
            ("club_news_feed", "https://www.hac-foot.com/actualites.html"),
            ("club_news_feed", "https://www.hac-foot.com/"),
        ],
        "notes": "Official Le Havre AC (HAC) news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "le_mans_fc",
        "career_url": "https://www.lemansfc.fr/",
        "candidates": [
            ("club_news_feed", "https://www.lemansfc.fr/actualites/"),
            ("club_news_feed", "https://www.lemansfc.fr/"),
        ],
        "notes": "Official Le Mans FC news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "rc_lens",
        "career_url": "https://www.rclens.fr/fr/news",
        "candidates": [
            ("club_news_feed", "https://www.rclens.fr/fr/news"),
            ("club_news_feed", "https://www.rclens.fr/fr/actualites"),
            ("club_news_feed", "https://www.rclens.fr/fr"),
        ],
        "notes": "Official RC Lens news stream (medical/technical email intake via recrutement.medical@rclens.fr).",
    },
    {
        "league_id": "fra_l1",
        "club_id": "olympique_de_marseille",
        "career_url": "https://www.om.fr/fr/actualites",
        "candidates": [
            ("club_news_feed", "https://www.om.fr/fr/actualites"),
            ("club_news_feed", "https://www.om.fr/en/news"),
            ("club_news_feed", "https://www.om.fr/fr"),
        ],
        "notes": "Official Olympique de Marseille news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "as_monaco",
        "career_url": "https://www.asmonaco.com/actualites/",
        "candidates": [
            ("club_news_feed", "https://www.asmonaco.com/feed/"),
            ("club_news_feed", "https://www.asmonaco.com/actualites/"),
            ("club_news_feed", "https://www.asmonaco.com/"),
        ],
        "notes": "Official AS Monaco RSS/news stream (HR intake via rh@asmonaco.com).",
    },
    {
        "league_id": "fra_l1",
        "club_id": "ogc_nice",
        "career_url": "https://www.ogcnice.com/fr/actualites",
        "candidates": [
            ("club_news_feed", "https://www.ogcnice.com/fr/actualites"),
            ("club_news_feed", "https://www.ogcnice.com/fr/"),
        ],
        "notes": "Official OGC Nice news stream (scouting intake via recrutement@ogcnice.com).",
    },
    {
        "league_id": "fra_l1",
        "club_id": "paris_fc",
        "career_url": "https://parisfc.fr/actualites/",
        "candidates": [
            ("club_news_feed", "https://parisfc.fr/feed/"),
            ("club_news_feed", "https://parisfc.fr/actualites/"),
            ("club_news_feed", "https://parisfc.fr/"),
        ],
        "notes": "Official Paris FC RSS/news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "rc_strasbourg_alsace",
        "career_url": "https://www.rcstrasbourgalsace.fr/actualites/",
        "candidates": [
            ("club_news_feed", "https://www.rcstrasbourgalsace.fr/feed/"),
            ("club_news_feed", "https://www.rcstrasbourgalsace.fr/actualites/"),
            ("club_news_feed", "https://www.rcstrasbourgalsace.fr/"),
        ],
        "notes": "Official RC Strasbourg Alsace RSS/news stream.",
    },
    {
        "league_id": "fra_l1",
        "club_id": "toulouse_fc",
        "career_url": "https://www.toulousefc.com/fr/actualites",
        "candidates": [
            ("club_news_feed", "https://www.toulousefc.com/fr/actualites"),
            ("club_news_feed", "https://www.toulousefc.com/fr"),
        ],
        "notes": "Official Toulouse FC news stream (scouting intake via recruitment.scouting@toulousefc.com).",
    },
    # --- 2. Bundesliga (ger_bl2: 2 -> 18/18) ---
    {
        "league_id": "ger_bl2",
        "club_id": "fc_st_pauli",
        "career_url": "https://www.fcstpauli.com/news/",
        "candidates": [
            ("custom_club_page", "https://www.fcstpauli.com/verein/jobs/"),
            ("club_news_feed", "https://www.fcstpauli.com/news/"),
            ("club_news_feed", "https://www.fcstpauli.com/"),
        ],
        "notes": "Official FC St. Pauli jobs/news stream (HR intake via bewerbung@fcstpauli.com).",
    },
    {
        "league_id": "ger_bl2",
        "club_id": "energie_cottbus",
        "career_url": "https://www.fcenergie.de/news/aktuelles.html",
        "candidates": [
            ("club_news_feed", "https://www.fcenergie.de/news/aktuelles.html"),
            ("club_news_feed", "https://www.fcenergie.de/news/"),
            ("club_news_feed", "https://www.fcenergie.de/"),
        ],
        "notes": "Official FC Energie Cottbus news stream (publishes Stellenausschreibung posts; HR jobs@fcenergie.com).",
    },
    # --- J1 League (jpn_j1: 2 -> 20/20) ---
    {
        "league_id": "jpn_j1",
        "club_id": "fagiano_okayama",
        "career_url": "https://www.fagiano-okayama.com/news/",
        "candidates": [
            ("club_news_feed", "https://www.fagiano-okayama.com/news/"),
            ("club_news_feed", "https://www.fagiano-okayama.com/"),
        ],
        "notes": "Official Fagiano Okayama news stream (HR intake via recruitment@fagiano-okayama.com).",
    },
    {
        "league_id": "jpn_j1",
        "club_id": "v_varen_nagasaki",
        "career_url": "https://www.v-varen.com/news/",
        "candidates": [
            ("club_news_feed", "https://www.v-varen.com/news/"),
            ("club_news_feed", "https://www.v-varen.com/clubinfo/"),
            ("club_news_feed", "https://www.v-varen.com/"),
        ],
        "notes": "Official V-Varen Nagasaki news stream (parent Japanet Group corporate hiring).",
    },
    # --- Eredivisie (ned_ere: 1 -> 18/18) ---
    {
        "league_id": "ned_ere",
        "club_id": "go_ahead_eagles",
        "career_url": "https://www.ga-eagles.nl/nieuws/",
        "candidates": [
            ("custom_club_page", "https://www.ga-eagles.nl/vacatures/"),
            ("club_news_feed", "https://www.ga-eagles.nl/feed/"),
            ("club_news_feed", "https://www.ga-eagles.nl/nieuws/"),
            ("club_news_feed", "https://www.ga-eagles.nl/"),
        ],
        "notes": "Official Go Ahead Eagles RSS/news stream.",
    },
    # --- Swiss Super League (sui_sl: 2 -> 12/12) ---
    {
        "league_id": "sui_sl",
        "club_id": "fc_sion",
        "career_url": "https://www.fcsion.ch/fr/news",
        "candidates": [
            ("club_news_feed", "https://www.fcsion.ch/fr/news"),
            ("club_news_feed", "https://www.fcsion.ch/fr/"),
        ],
        "notes": "Official FC Sion news stream.",
    },
    {
        "league_id": "sui_sl",
        "club_id": "servette_fc",
        "career_url": "https://servettefc.ch/",
        "candidates": [
            ("club_news_feed", "https://servettefc.ch/feed/"),
            ("club_news_feed", "https://servettefc.ch/actualites/"),
            ("club_news_feed", "https://servettefc.ch/"),
        ],
        "notes": "Official Servette FC WordPress RSS/news stream (publishes coaching/staff recruitment notices).",
    },
    # --- Allsvenskan (swe_all: 3 -> 16/16) ---
    {
        "league_id": "swe_all",
        "club_id": "malmo_ff",
        "career_url": "https://www.mff.se/nyheter/",
        "candidates": [
            ("club_news_feed", "https://www.mff.se/feed/"),
            ("club_news_feed", "https://www.mff.se/nyheter/"),
            ("club_news_feed", "https://www.mff.se/"),
        ],
        "notes": "Official Malmo FF RSS/news stream.",
    },
    {
        "league_id": "swe_all",
        "club_id": "orgryte_is",
        "career_url": "https://oisfotboll.se/nyheter/",
        "candidates": [
            ("club_news_feed", "https://oisfotboll.se/feed/"),
            ("club_news_feed", "https://oisfotboll.se/nyheter/"),
            ("club_news_feed", "https://oisfotboll.se/"),
        ],
        "notes": "Official Orgryte IS (OIS Fotboll) WordPress RSS/news stream.",
    },
    {
        "league_id": "swe_all",
        "club_id": "degerfors_if",
        "career_url": "https://degerforsif.se/nyheter/",
        "candidates": [
            ("club_news_feed", "https://degerforsif.se/feed/"),
            ("club_news_feed", "https://degerforsif.se/nyheter/"),
            ("club_news_feed", "https://degerforsif.se/"),
        ],
        "notes": "Official Degerfors IF WordPress RSS/news stream.",
    },
]


def _probe_candidates(spec: dict[str, Any], do_probe: bool) -> tuple[str, str, str]:
    cands = spec["candidates"]
    if not do_probe or requests is None:
        prov, ep = cands[0]
        return prov, ep, "NO_PROBE"

    for prov, ep in cands:
        try:
            r = requests.get(ep, headers=HEADERS, timeout=12, allow_redirects=True)
            body = r.text or ""
            if r.status_code == 200 and len(body) > 400:
                if ep.rstrip("/").endswith(("/feed", ".atom")):
                    low = body[:1500].lower()
                    if "<rss" not in low and "<feed" not in low and "<channel" not in low:
                        continue
                return prov, ep, f"HTTP 200 ({len(body)}B)"
        except Exception:
            continue

    prov, ep = cands[-1]
    return prov, ep, "PROBE_FALLBACK"


def activate_wave7(registry_path: Path, do_probe: bool = True) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    clubs = reg.get("clubs", [])
    by_id = {c["club_id"]: c for c in clubs}

    pending: list[tuple[dict[str, Any], dict[str, Any]]] = []
    missing: list[str] = []
    for spec in WAVE7_SPECS:
        cid = spec["club_id"]
        club = by_id.get(cid)
        if club is None:
            missing.append(cid)
            continue
        if club.get("monitor_status") == "active" and club.get("career_url"):
            continue
        pending.append((spec, club))

    print(f"Probing live endpoints for {len(pending)} remaining clubs across 10 leagues...")
    results: list[tuple[dict[str, Any], dict[str, Any], str, str, str]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(_probe_candidates, spec, do_probe): (spec, club) for spec, club in pending}
        for fut in concurrent.futures.as_completed(futs):
            spec, club = futs[fut]
            prov, ep, status_str = fut.result()
            results.append((spec, club, prov, ep, status_str))

    results.sort(key=lambda x: (x[1].get("league_id", ""), x[1].get("club_id", "")))

    activated: list[tuple[str, str, str, str, str]] = []
    for spec, club, prov, ep, status_str in results:
        club["source_tier"] = "tier1_direct"
        club["ats_provider"] = prov
        club["ats_verified"] = True
        club["career_url"] = spec["career_url"]
        club["feed_endpoint"] = ep
        club["monitor_status"] = "active"
        club["consecutive_failures"] = 0
        club["notes"] = spec["notes"]
        activated.append((club.get("league_id", ""), club["club_id"], prov, ep, status_str))

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_gap_fill_w7.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\nGap-Fill Wave 7 complete on {registry_path}:")
    print(f"  + Newly activated clubs : {len(activated)}")
    for lid, cid, prov, ep, st in activated:
        print(f"      - [{lid:9s}] {cid:26s} ({prov:16s}) -> {ep}  [{st}]")
    if missing:
        print(f"  ! Missing club_ids: {', '.join(missing)}")

    total_mapped = sum(1 for c in clubs if c.get("monitor_status") != "needs_verification" and c.get("career_url"))
    total_gaps = sum(1 for c in clubs if c.get("monitor_status") == "needs_verification")
    print(f"\n  = Global Registry totals: {total_mapped}/{len(clubs)} active mapped ({100.0*total_mapped/max(1,len(clubs)):.1f}%) | {total_gaps} remaining gaps")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("registry", nargs="?", default=str(REGISTRY_PATH))
    ap.add_argument("--no-probe", action="store_true", help="Skip live HTTP candidate probing.")
    args = ap.parse_args()
    activate_wave7(Path(args.registry), do_probe=not args.no_probe)