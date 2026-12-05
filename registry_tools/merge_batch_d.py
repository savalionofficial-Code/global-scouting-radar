#!/usr/bin/env python3
"""
Global Scouting Radar — Wave 3 Batch D Registry Merger (Global Footprint)
=========================================================================
Idempotently merges 3 global top-flight leagues (52 clubs across South America,
East Asia, and Oceania) into data/clubs_registry.json:

  1. bra_s1  — Brasileirão Série A (20 clubs, 2026 season)
  2. jpn_j1  — J1 League (20 clubs, 2026-27 season)
  3. aus_alm — A-League Men (12 clubs, 2026-27 season)

Creates data/clubs_registry.json.pre_batch_d.bak before writing.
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

BATCH_D_LEAGUES: list[dict[str, Any]] = [
    {
        "league_id": "bra_s1",
        "name": "Brasileirão Série A",
        "country": "Brazil",
        "continent": "South America",
        "tier": 1,
        "total_clubs": 20,
    },
    {
        "league_id": "jpn_j1",
        "name": "J1 League",
        "country": "Japan",
        "continent": "Asia",
        "tier": 1,
        "total_clubs": 20,
    },
    {
        "league_id": "aus_alm",
        "name": "A-League Men",
        "country": "Australia & New Zealand",
        "continent": "Oceania",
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
    if company_filter:
        rec["company_filter"] = company_filter
    return rec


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


def build_batch_d_clubs() -> list[dict[str, Any]]:
    clubs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. Brasileirão Série A (2026 — 20 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "flamengo",
                "Flamengo",
                "bra_s1",
                "Rio de Janeiro",
                -22.9121,
                -43.2302,
                ats_provider="gupy",
                career_url="https://flamengo.gupy.io/",
                feed_endpoint="https://flamengo.gupy.io/",
                notes="Verified Clube de Regatas do Flamengo Gupy career portal.",
            ),
            _active_club(
                "atletico_mineiro",
                "Atlético Mineiro",
                "bra_s1",
                "Belo Horizonte",
                -19.9300,
                -44.0139,
                ats_provider="gupy",
                career_url="https://galo.gupy.io/",
                feed_endpoint="https://galo.gupy.io/",
                notes="Verified Clube Atlético Mineiro Gupy career portal (galo.gupy.io).",
            ),
            _active_club(
                "botafogo",
                "Botafogo",
                "bra_s1",
                "Rio de Janeiro",
                -22.8932,
                -43.2923,
                ats_provider="gupy",
                career_url="https://safbotafogo.gupy.io/",
                feed_endpoint="https://safbotafogo.gupy.io/",
                notes="Verified SAF Botafogo Gupy career portal.",
            ),
            _active_club(
                "corinthians",
                "Corinthians",
                "bra_s1",
                "São Paulo",
                -23.5453,
                -46.4742,
                ats_provider="custom_club_page",
                career_url="https://www.corinthians.com.br/vagas",
                feed_endpoint="https://www.corinthians.com.br/vagas",
                notes="Verified Sport Club Corinthians Paulista official Trabalhe Conosco / Vagas portal.",
            ),
            _active_club(
                "red_bull_bragantino",
                "Red Bull Bragantino",
                "bra_s1",
                "Bragança Paulista",
                -22.9652,
                -46.5378,
                ats_provider="redbull_jobs",
                career_url="https://jobs.redbull.com/pt-br?searchText=Bragantino",
                feed_endpoint="https://jobs.redbull.com/api/search?locale=pt&searchText=Bragantino&pageSize=50",
                company_filter="Bragantino",
                notes="Verified Red Bull Jobs portal filtered for Red Bull Bragantino.",
            ),
            _gap_club("athletico_paranaense", "Athletico Paranaense", "bra_s1", "Curitiba", -25.4483, -49.2770),
            _gap_club("ec_bahia", "Bahia", "bra_s1", "Salvador", -12.9788, -38.5044, notes="City Football Group club; direct Bahia ATS verification pending."),
            _gap_club("chapecoense", "Chapecoense", "bra_s1", "Chapecó", -27.1042, -52.6070),
            _gap_club("coritiba", "Coritiba", "bra_s1", "Curitiba", -25.4211, -49.2594),
            _gap_club("cruzeiro", "Cruzeiro", "bra_s1", "Belo Horizonte", -19.8659, -43.9711),
            _gap_club("fluminense", "Fluminense", "bra_s1", "Rio de Janeiro", -22.9121, -43.2302),
            _gap_club("gremio", "Grêmio", "bra_s1", "Porto Alegre", -29.9739, -51.1949),
            _gap_club("internacional", "Internacional", "bra_s1", "Porto Alegre", -30.0656, -51.2360),
            _gap_club("mirassol", "Mirassol", "bra_s1", "Mirassol", -20.8169, -49.5067),
            _gap_club("palmeiras", "Palmeiras", "bra_s1", "São Paulo", -23.5275, -46.6785),
            _gap_club("clube_do_remo", "Remo", "bra_s1", "Belém", -1.4519, -48.4633),
            _gap_club("santos_fc", "Santos", "bra_s1", "Santos", -23.9511, -46.3389),
            _gap_club("sao_paulo_fc", "São Paulo", "bra_s1", "São Paulo", -23.6001, -46.7201),
            _gap_club("vasco_da_gama", "Vasco da Gama", "bra_s1", "Rio de Janeiro", -22.8908, -43.2280),
            _gap_club("ec_vitoria", "Vitória", "bra_s1", "Salvador", -12.9293, -38.4272),
        ]
    )

    # ------------------------------------------------------------------
    # 2. J1 League (2026-27 — 20 clubs, autumn-spring calendar)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "fc_tokyo",
                "FC Tokyo",
                "jpn_j1",
                "Chōfu, Tokyo",
                35.6643,
                139.5271,
                ats_provider="custom_club_page",
                career_url="https://www.fctokyo.co.jp/recruit/",
                feed_endpoint="https://www.fctokyo.co.jp/recruit/",
                notes="Verified FC Tokyo official recruitment portal.",
            ),
            _active_club(
                "kashima_antlers",
                "Kashima Antlers",
                "jpn_j1",
                "Kashima, Ibaraki",
                35.9919,
                140.6404,
                ats_provider="custom_club_page",
                career_url="https://www.antlers.co.jp/en/pages/lp-recruit",
                feed_endpoint="https://www.antlers.co.jp/en/pages/lp-recruit",
                notes="Verified Kashima Antlers official recruitment portal.",
            ),
            _active_club(
                "cerezo_osaka",
                "Cerezo Osaka",
                "jpn_j1",
                "Osaka",
                34.6140,
                135.5186,
                ats_provider="custom_club_page",
                career_url="https://www.cerezo.jp/club/recruit/",
                feed_endpoint="https://www.cerezo.jp/club/recruit/",
                notes="Verified Cerezo Osaka official recruitment portal.",
            ),
            _active_club(
                "gamba_osaka",
                "Gamba Osaka",
                "jpn_j1",
                "Suita, Osaka",
                34.8026,
                135.5378,
                ats_provider="custom_club_page",
                career_url="https://www.gamba-osaka.net/c/recruit/index.html",
                feed_endpoint="https://www.gamba-osaka.net/c/recruit/index.html",
                notes="Verified Gamba Osaka official recruitment page.",
            ),
            _gap_club("avispa_fukuoka", "Avispa Fukuoka", "jpn_j1", "Fukuoka", 33.5859, 130.4608),
            _gap_club("fagiano_okayama", "Fagiano Okayama", "jpn_j1", "Okayama", 34.6806, 133.9192),
            _gap_club("jef_united_chiba", "JEF United Chiba", "jpn_j1", "Chiba", 35.5777, 140.1228),
            _gap_club("kashiwa_reysol", "Kashiwa Reysol", "jpn_j1", "Kashiwa, Chiba", 35.8485, 139.9752),
            _gap_club("kawasaki_frontale", "Kawasaki Frontale", "jpn_j1", "Kawasaki, Kanagawa", 35.5858, 139.6527),
            _gap_club("kyoto_sanga", "Kyoto Sanga", "jpn_j1", "Kameoka, Kyoto", 35.0168, 135.5857),
            _gap_club("machida_zelvia", "Machida Zelvia", "jpn_j1", "Machida, Tokyo", 35.5924, 139.4391),
            _gap_club("mito_hollyhock", "Mito HollyHock", "jpn_j1", "Mito, Ibaraki", 36.3455, 140.4121),
            _gap_club("nagoya_grampus", "Nagoya Grampus", "jpn_j1", "Toyota, Aichi", 35.0844, 137.1709),
            _gap_club("sanfrecce_hiroshima", "Sanfrecce Hiroshima", "jpn_j1", "Hiroshima", 34.4024, 132.4543),
            _gap_club("shimizu_s_pulse", "Shimizu S-Pulse", "jpn_j1", "Shizuoka", 34.9846, 138.4813),
            _gap_club("tokyo_verdy", "Tokyo Verdy", "jpn_j1", "Chōfu, Tokyo", 35.6643, 139.5271),
            _gap_club("urawa_red_diamonds", "Urawa Red Diamonds", "jpn_j1", "Saitama", 35.9031, 139.7176),
            _gap_club("v_varen_nagasaki", "V-Varen Nagasaki", "jpn_j1", "Nagasaki", 32.7586, 129.8648),
            _gap_club("vissel_kobe", "Vissel Kobe", "jpn_j1", "Kobe, Hyōgo", 34.6567, 135.1689),
            _gap_club("yokohama_f_marinos", "Yokohama F. Marinos", "jpn_j1", "Yokohama, Kanagawa", 35.5100, 139.6062),
        ]
    )

    # ------------------------------------------------------------------
    # 3. A-League Men (2026-27 — 12 clubs, Australia & New Zealand)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "melbourne_victory",
                "Melbourne Victory",
                "aus_alm",
                "Melbourne",
                -37.8251,
                144.9838,
                ats_provider="custom_club_page",
                career_url="https://melbournevictory.com.au/club/careers/",
                feed_endpoint="https://melbournevictory.com.au/club/careers/",
                notes="Verified Melbourne Victory FC official careers & student placements page.",
            ),
            _active_club(
                "melbourne_city",
                "Melbourne City",
                "aus_alm",
                "Melbourne",
                -37.8251,
                144.9838,
                ats_provider="custom_club_page",
                career_url="https://melbournecityfc.com.au/about/careers/",
                feed_endpoint="https://melbournecityfc.com.au/about/careers/",
                notes="Verified Melbourne City FC (City Football Group) official careers portal.",
            ),
            _active_club(
                "wellington_phoenix",
                "Wellington Phoenix",
                "aus_alm",
                "Wellington",
                -41.2731,
                174.7859,
                ats_provider="custom_club_page",
                career_url="https://wellingtonphoenix.com/job-vacancies/",
                feed_endpoint="https://wellingtonphoenix.com/job-vacancies/",
                notes="Verified Wellington Phoenix FC official Job Vacancies portal (posts Academy & Performance Scientist roles).",
            ),
            _active_club(
                "adelaide_united",
                "Adelaide United",
                "aus_alm",
                "Adelaide",
                -34.9072,
                138.5689,
                ats_provider="custom_club_page",
                career_url="https://adelaideunited.com.au/careers/",
                feed_endpoint="https://adelaideunited.com.au/careers/",
                notes="Verified Adelaide United FC official careers & university internships page.",
            ),
            _gap_club("auckland_fc", "Auckland FC", "aus_alm", "Auckland", -36.9183, 174.8129),
            _gap_club("brisbane_roar", "Brisbane Roar", "aus_alm", "Brisbane", -27.4648, 153.0095),
            _gap_club("central_coast_mariners", "Central Coast Mariners", "aus_alm", "Gosford", -33.4283, 151.3378),
            _gap_club("macarthur_fc", "Macarthur FC", "aus_alm", "Sydney", -34.0503, 150.8342),
            _gap_club("newcastle_jets", "Newcastle Jets", "aus_alm", "Newcastle", -32.9189, 151.7266),
            _gap_club("perth_glory", "Perth Glory", "aus_alm", "Perth", -31.9458, 115.8700),
            _gap_club("sydney_fc", "Sydney FC", "aus_alm", "Sydney", -33.8891, 151.2254, notes="Posts roles via Sportspeople / SEEK; direct club board pending."),
            _gap_club("western_sydney_wanderers", "Western Sydney Wanderers", "aus_alm", "Sydney", -33.8080, 150.9997),
        ]
    )

    return clubs


def merge_batch_d(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    leagues: list[dict[str, Any]] = reg.setdefault("leagues", [])
    clubs: list[dict[str, Any]] = reg.setdefault("clubs", [])

    existing_league_ids = {lg["league_id"] for lg in leagues}
    existing_clubs_by_id = {c["club_id"]: c for c in clubs}

    added_leagues = 0
    for lg in BATCH_D_LEAGUES:
        if lg["league_id"] not in existing_league_ids:
            leagues.append(dict(lg))
            existing_league_ids.add(lg["league_id"])
            added_leagues += 1

    added_clubs = 0
    active_added = 0
    gap_added = 0
    for new_c in build_batch_d_clubs():
        cid = new_c["club_id"]
        if cid in existing_clubs_by_id:
            continue
        clubs.append(new_c)
        existing_clubs_by_id[cid] = new_c
        added_clubs += 1
        if new_c.get("monitor_status") == "active":
            active_added += 1
        else:
            gap_added += 1

    for lg in leagues:
        lg["total_clubs"] = sum(1 for c in clubs if c.get("league_id") == lg["league_id"])

    reg["verified_date_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    backup = registry_path.with_name(registry_path.name + ".pre_batch_d.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Merged Batch D into {registry_path}:")
    print(f"  + Leagues added : {added_leagues} (Total leagues: {len(leagues)})")
    print(f"  + Clubs added   : {added_clubs} ({active_added} active portals, {gap_added} tracked gaps) -> Total clubs: {len(clubs)}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    merge_batch_d(target)
