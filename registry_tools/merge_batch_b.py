#!/usr/bin/env python3
"""
Global Scouting Radar — Wave 3 Batch B Registry Merger
======================================================
Idempotently merges the 4 Southern & Western European top-flight leagues
(2026-27 rosters, 76 clubs total) into data/clubs_registry.json:

  1. fra_l1 — Ligue 1 (18 clubs, 2026-27)
  2. esp_ll — La Liga (20 clubs, 2026-27)
  3. ita_sa — Serie A (20 clubs, 2026-27)
  4. por_lp — Liga Portugal (18 clubs, 2026-27)

Clubs with verified public ATS / career portals are set to `monitor_status: "active"`.
Clubs that recruit primarily via LinkedIn/network (no public job board verified yet)
are registered with full stadium coordinates and `monitor_status: "needs_verification"`
so they appear in the Coverage & Health matrix without inflating false HTTP 404s.

Creates data/clubs_registry.json.pre_batch_b.bak before writing.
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

BATCH_B_LEAGUES: list[dict[str, Any]] = [
    {
        "league_id": "fra_l1",
        "name": "Ligue 1",
        "country": "France",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 18,
    },
    {
        "league_id": "esp_ll",
        "name": "La Liga",
        "country": "Spain",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 20,
    },
    {
        "league_id": "ita_sa",
        "name": "Serie A",
        "country": "Italy",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 20,
    },
    {
        "league_id": "por_lp",
        "name": "Liga Portugal",
        "country": "Portugal",
        "continent": "Europe",
        "tier": 1,
        "total_clubs": 18,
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
    notes: str = "No public ATS job board verified yet; typically recruits via LinkedIn/direct network.",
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


def build_batch_b_clubs() -> list[dict[str, Any]]:
    clubs: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. Ligue 1 (2026-27 — 18 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "paris_saint_germain",
                "Paris Saint-Germain",
                "fra_l1",
                "Paris",
                48.8414,
                2.2530,
                ats_provider="workday",
                career_url="https://parissaintgermain.wd3.myworkdayjobs.com/en-US/rejoigneznous",
                feed_endpoint="https://parissaintgermain.wd3.myworkdayjobs.com/wday/cxs/parissaintgermain/rejoigneznous/jobs",
                notes="Verified Workday CXS tenant (rejoigneznous) for PSG Campus & Boulogne-Billancourt.",
            ),
            _active_club(
                "olympique_lyonnais",
                "Olympique Lyonnais",
                "fra_l1",
                "Lyon",
                45.7653,
                4.9820,
                ats_provider="custom_club_page",
                career_url="https://www.ol.fr/fr/olgroupe/espace-carriere/nos-offres-emploi",
                feed_endpoint="https://www.ol.fr/fr/olgroupe/espace-carriere/nos-offres-emploi",
                notes="Verified OL Groupe Espace Carriere job listings page.",
            ),
            _active_club(
                "losc_lille",
                "LOSC Lille",
                "fra_l1",
                "Villeneuve-d'Ascq",
                50.6119,
                3.1305,
                ats_provider="custom_club_page",
                career_url="https://www.losc.fr/losc-espace-carriere",
                feed_endpoint="https://www.losc.fr/losc-espace-carriere",
                notes="Verified LOSC Espace Carriere page.",
            ),
            _gap_club("angers_sco", "Angers SCO", "fra_l1", "Angers", 47.4606, -0.5308),
            _gap_club("aj_auxerre", "AJ Auxerre", "fra_l1", "Auxerre", 47.7869, 3.5886),
            _gap_club("stade_brestois_29", "Stade Brestois 29", "fra_l1", "Brest", 48.4029, -4.4617),
            _gap_club("le_havre_ac", "Le Havre AC", "fra_l1", "Le Havre", 49.4989, 0.1697),
            _gap_club("le_mans_fc", "Le Mans FC", "fra_l1", "Le Mans", 47.9564, 0.2219),
            _gap_club("rc_lens", "RC Lens", "fra_l1", "Lens", 50.4329, 2.8150),
            _gap_club("fc_lorient", "FC Lorient", "fra_l1", "Lorient", 47.7488, -3.3694),
            _gap_club("olympique_de_marseille", "Olympique de Marseille", "fra_l1", "Marseille", 43.2698, 5.3959),
            _gap_club("as_monaco", "AS Monaco", "fra_l1", "Monaco", 43.7276, 7.4156),
            _gap_club("ogc_nice", "OGC Nice", "fra_l1", "Nice", 43.7051, 7.1926),
            _gap_club("paris_fc", "Paris FC", "fra_l1", "Paris", 48.8431, 2.2531),
            _gap_club("stade_rennais", "Stade Rennais", "fra_l1", "Rennes", 48.1075, -1.7128),
            _gap_club("rc_strasbourg_alsace", "RC Strasbourg Alsace", "fra_l1", "Strasbourg", 48.5600, 7.7550),
            _gap_club("toulouse_fc", "Toulouse FC", "fra_l1", "Toulouse", 43.5832, 1.4341),
            _gap_club("es_troyes_ac", "ES Troyes AC", "fra_l1", "Troyes", 48.3076, 4.0985),
        ]
    )

    # ------------------------------------------------------------------
    # 2. La Liga (2026-27 — 20 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "atletico_madrid",
                "Atlético Madrid",
                "esp_ll",
                "Madrid",
                40.4362,
                -3.5995,
                ats_provider="custom_club_page",
                career_url="https://www.atleticodemadrid.com/atm/trabaja-con-nosotros",
                feed_endpoint="https://www.atleticodemadrid.com/atm/trabaja-con-nosotros",
                notes="Verified Atlético de Madrid Trabaja con Nosotros portal.",
            ),
            _active_club(
                "villarreal_cf",
                "Villarreal CF",
                "esp_ll",
                "Villarreal",
                39.9442,
                -0.1036,
                ats_provider="custom_club_page",
                career_url="https://villarrealcf.es/trabaja-con-nosotros/",
                feed_endpoint="https://villarrealcf.es/trabaja-con-nosotros/",
                notes="Verified Villarreal CF Trabaja con Nosotros page.",
            ),
            _active_club(
                "rcd_espanyol",
                "RCD Espanyol",
                "esp_ll",
                "Cornellà de Llobregat",
                41.3479,
                2.0757,
                ats_provider="custom_club_page",
                career_url="https://www.rcdespanyol.com/es/trabaja-con-nosotros",
                feed_endpoint="https://www.rcdespanyol.com/es/trabaja-con-nosotros",
                notes="Verified RCD Espanyol Trabaja con Nosotros page.",
            ),
            _active_club(
                "celta_vigo",
                "Celta Vigo",
                "esp_ll",
                "Vigo",
                42.2118,
                -8.7397,
                ats_provider="custom_club_page",
                career_url="https://rccelta.es/grupo-rccelta/trabaja-con-nosotros/",
                feed_endpoint="https://rccelta.es/grupo-rccelta/trabaja-con-nosotros/",
                notes="Verified Grupo RC Celta Trabaja con Nosotros page.",
            ),
            _active_club(
                "valencia_cf",
                "Valencia CF",
                "esp_ll",
                "Valencia",
                39.4747,
                -0.3583,
                ats_provider="custom_club_page",
                career_url="https://www.valenciacf.com/rrhh",
                feed_endpoint="https://www.valenciacf.com/rrhh",
                notes="Verified Valencia CF RRHH careers page.",
            ),
            _gap_club("deportivo_alaves", "Deportivo Alavés", "esp_ll", "Vitoria-Gasteiz", 42.8371, -2.6880),
            _gap_club("athletic_bilbao", "Athletic Bilbao", "esp_ll", "Bilbao", 43.2641, -2.9494),
            _gap_club("fc_barcelona", "FC Barcelona", "esp_ll", "Barcelona", 41.3809, 2.1228, notes="Recruits primarily via InfoJobs / LinkedIn; direct ATS verification pending."),
            _gap_club("deportivo_la_coruna", "Deportivo A Coruña", "esp_ll", "A Coruña", 43.3687, -8.4175),
            _gap_club("elche_cf", "Elche CF", "esp_ll", "Elche", 38.2670, -0.6634),
            _gap_club("getafe_cf", "Getafe CF", "esp_ll", "Getafe", 40.3256, -3.7149),
            _gap_club("levante_ud", "Levante UD", "esp_ll", "Valencia", 39.4947, -0.3642),
            _gap_club("malaga_cf", "Málaga CF", "esp_ll", "Málaga", 36.7336, -4.4264),
            _gap_club("ca_osasuna", "CA Osasuna", "esp_ll", "Pamplona", 42.7967, -1.6370),
            _gap_club("racing_santander", "Racing Santander", "esp_ll", "Santander", 43.4764, -3.7933),
            _gap_club("rayo_vallecano", "Rayo Vallecano", "esp_ll", "Madrid", 40.3919, -3.6590),
            _gap_club("real_betis", "Real Betis", "esp_ll", "Seville", 37.3565, -5.9818),
            _gap_club("real_madrid", "Real Madrid", "esp_ll", "Madrid", 40.4530, -3.6883, notes="Recruits corporate/technical roles via LinkedIn & partner portals; direct ATS verification pending."),
            _gap_club("real_sociedad", "Real Sociedad", "esp_ll", "San Sebastián", 43.3014, -1.9736),
            _gap_club("sevilla_fc", "Sevilla FC", "esp_ll", "Seville", 37.3840, -5.9706),
        ]
    )

    # ------------------------------------------------------------------
    # 3. Serie A (2026-27 — 20 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "juventus_fc",
                "Juventus FC",
                "ita_sa",
                "Turin",
                45.1096,
                7.6413,
                ats_provider="teamtailor",
                career_url="https://careers.juventus.com/",
                feed_endpoint="https://careers.juventus.com/jobs.rss",
                notes="Verified Teamtailor RSS portal covering Men's, Women's & Youth Football departments.",
            ),
            _active_club(
                "inter_milan",
                "Inter Milan",
                "ita_sa",
                "Milan",
                45.4781,
                9.1240,
                ats_provider="custom_club_page",
                career_url="https://www.inter.it/it/club/posizioni-aperte",
                feed_endpoint="https://www.inter.it/it/club/posizioni-aperte",
                notes="Verified FC Internazionale Milano Posizioni Aperte portal.",
            ),
            _active_club(
                "ac_milan",
                "AC Milan",
                "ita_sa",
                "Milan",
                45.4781,
                9.1240,
                ats_provider="custom_club_page",
                career_url="https://www.acmilan.com/en/club/work-with-us",
                feed_endpoint="https://www.acmilan.com/en/club/work-with-us",
                notes="Verified AC Milan Work With Us careers page.",
            ),
            _active_club(
                "as_roma",
                "AS Roma",
                "ita_sa",
                "Rome",
                41.9341,
                12.4547,
                ats_provider="custom_club_page",
                career_url="https://www.asroma.com/en/careers",
                feed_endpoint="https://www.asroma.com/en/careers",
                notes="Verified AS Roma official Careers page.",
            ),
            _gap_club("atalanta_bc", "Atalanta BC", "ita_sa", "Bergamo", 45.7092, 9.6808),
            _gap_club("bologna_fc", "Bologna FC 1909", "ita_sa", "Bologna", 44.4922, 11.3097),
            _gap_club("cagliari_calcio", "Cagliari Calcio", "ita_sa", "Cagliari", 39.2000, 9.1375),
            _gap_club("como_1907", "Como 1907", "ita_sa", "Como", 45.8141, 9.0725),
            _gap_club("acf_fiorentina", "ACF Fiorentina", "ita_sa", "Florence", 43.7808, 11.2823),
            _gap_club("frosinone_calcio", "Frosinone Calcio", "ita_sa", "Frosinone", 41.6350, 13.3219),
            _gap_club("genoa_cfc", "Genoa CFC", "ita_sa", "Genoa", 44.4165, 8.9526),
            _gap_club("ss_lazio", "S.S. Lazio", "ita_sa", "Rome", 41.9341, 12.4547),
            _gap_club("us_lecce", "U.S. Lecce", "ita_sa", "Lecce", 40.3653, 18.2089),
            _gap_club("ac_monza", "AC Monza", "ita_sa", "Monza", 45.5829, 9.3081),
            _gap_club("ssc_napoli", "SSC Napoli", "ita_sa", "Naples", 40.8280, 14.1931),
            _gap_club("parma_calcio_1913", "Parma Calcio 1913", "ita_sa", "Parma", 44.7950, 10.3383),
            _gap_club("us_sassuolo", "U.S. Sassuolo Calcio", "ita_sa", "Reggio Emilia", 44.7147, 10.6497),
            _gap_club("torino_fc", "Torino FC", "ita_sa", "Turin", 45.0418, 7.6500),
            _gap_club("udinese_calcio", "Udinese Calcio", "ita_sa", "Udine", 46.0815, 13.2001),
            _gap_club("venezia_fc", "Venezia FC", "ita_sa", "Venice", 45.4278, 12.3636),
        ]
    )

    # ------------------------------------------------------------------
    # 4. Liga Portugal (2026-27 — 18 clubs)
    # ------------------------------------------------------------------
    clubs.extend(
        [
            _active_club(
                "sl_benfica",
                "S.L. Benfica",
                "por_lp",
                "Lisbon",
                38.7527,
                -9.1847,
                ats_provider="successfactors",
                career_url="https://recrutamento.slbenfica.pt/?locale=en_US",
                feed_endpoint="https://recrutamento.slbenfica.pt/?locale=en_US",
                notes="Verified SL Benfica dedicated SuccessFactors recruitment portal.",
            ),
            _active_club(
                "vitoria_sc",
                "Vitória S.C.",
                "por_lp",
                "Guimarães",
                41.4458,
                -8.3011,
                ats_provider="custom_club_page",
                career_url="https://vitoriasc.pt/recrutamento/",
                feed_endpoint="https://vitoriasc.pt/recrutamento/",
                notes="Verified Vitória Sport Clube official Recrutamento portal.",
            ),
            _gap_club("academico_de_viseu", "Académico de Viseu F.C.", "por_lp", "Viseu", 40.6594, -7.9014),
            _gap_club("fc_alverca", "F.C. Alverca", "por_lp", "Alverca do Ribatejo", 38.8944, -9.0358),
            _gap_club("fc_arouca", "F.C. Arouca", "por_lp", "Arouca", 40.9278, -8.2506),
            _gap_club("sc_braga", "S.C. Braga", "por_lp", "Braga", 41.5622, -8.4306),
            _gap_club("casa_pia_ac", "Casa Pia A.C.", "por_lp", "Lisbon", 38.7169, -9.1931),
            _gap_club("gd_estoril_praia", "G.D. Estoril Praia", "por_lp", "Estoril", 38.7158, -9.4061),
            _gap_club("cf_estrela_da_amadora", "C.F. Estrela da Amadora", "por_lp", "Amadora", 38.7519, -9.2281),
            _gap_club("fc_famalicao", "F.C. Famalicão", "por_lp", "Vila Nova de Famalicão", 41.4044, -8.5214),
            _gap_club("gil_vicente_fc", "Gil Vicente F.C.", "por_lp", "Barcelos", 41.5514, -8.6228),
            _gap_club("cs_maritimo", "C.S. Marítimo", "por_lp", "Funchal", 32.6458, -16.9286),
            _gap_club("moreirense_fc", "Moreirense F.C.", "por_lp", "Moreira de Cónegos", 41.3786, -8.3550),
            _gap_club("cd_nacional", "C.D. Nacional", "por_lp", "Funchal", 32.6706, -16.8836),
            _gap_club("fc_porto", "FC Porto", "por_lp", "Porto", 41.1618, -8.5836),
            _gap_club("rio_ave_fc", "Rio Ave F.C.", "por_lp", "Vila do Conde", 41.3628, -8.7400),
            _gap_club("cd_santa_clara", "C.D. Santa Clara", "por_lp", "Ponta Delgada", 37.7469, -25.6578),
            _gap_club("sporting_cp", "Sporting CP", "por_lp", "Lisbon", 38.7612, -9.1608),
        ]
    )

    return clubs


def merge_batch_b(registry_path: Path) -> None:
    if not registry_path.exists():
        print(f"[Error] Registry not found: {registry_path}", file=sys.stderr)
        sys.exit(1)

    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    leagues: list[dict[str, Any]] = reg.setdefault("leagues", [])
    clubs: list[dict[str, Any]] = reg.setdefault("clubs", [])

    existing_league_ids = {lg["league_id"] for lg in leagues}
    existing_clubs_by_id = {c["club_id"]: c for c in clubs}

    added_leagues = 0
    for lg in BATCH_B_LEAGUES:
        if lg["league_id"] not in existing_league_ids:
            leagues.append(dict(lg))
            existing_league_ids.add(lg["league_id"])
            added_leagues += 1

    added_clubs = 0
    active_added = 0
    gap_added = 0
    for new_c in build_batch_b_clubs():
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

    backup = registry_path.with_name(registry_path.name + ".pre_batch_b.bak")
    if not backup.exists():
        shutil.copyfile(registry_path, backup)
        print(f"Created backup: {backup}")

    registry_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Merged Batch B into {registry_path}:")
    print(f"  + Leagues added : {added_leagues} (Total leagues: {len(leagues)})")
    print(f"  + Clubs added   : {added_clubs} ({active_added} active portals, {gap_added} tracked gaps) -> Total clubs: {len(clubs)}")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else REGISTRY_PATH
    merge_batch_b(target)
