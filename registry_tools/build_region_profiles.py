#!/usr/bin/env python3
"""
Global Scouting Radar -- Zero-Cost Regional Lifestyle & Commuter-Town Builder
=============================================================================
Builds `data/region_profiles.json` across all clubs in `data/clubs_registry.json`
(plus live Tier-2 / opportunity cities in `data/opportunities.json`) using 100%
free, open-source data sources with zero API keys.

Usage:
  python registry_tools/build_region_profiles.py
  python registry_tools/build_region_profiles.py --limit 15
  python registry_tools/build_region_profiles.py --offline
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import io
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = ROOT / "data" / "clubs_registry.json"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"
DEFAULT_OVERRIDES = ROOT / "data" / "region_media_overrides.json"
DEFAULT_OUT = ROOT / "data" / "region_profiles.json"
DEFAULT_CACHE_DIR = ROOT / "data" / "cache"

USER_AGENT = (
    "GlobalScoutingRadar/1.0 "
    "(https://github.com/savalionofficial-Code/global-scouting-radar; open-source regional lifestyle builder)"
)

GEONAMES_CITIES_ZIP_URL = "https://download.geonames.org/export/dump/cities15000.zip"
GEONAMES_ADMIN1_URL = "https://download.geonames.org/export/dump/admin1CodesASCII.txt"

LEAGUE_COUNTRY_CODE: dict[str, str] = {
    "eng_pl": "GB",
    "eng_champ": "GB",
    "eng_l1": "GB",
    "eng_l2": "GB",
    "eng_wsl": "GB",
    "sco_prem": "GB",
    "ger_bl1": "DE",
    "ger_bl2": "DE",
    "esp_ll1": "ES",
    "esp_ll2": "ES",
    "fra_l1": "FR",
    "fra_l2": "FR",
    "ita_sa": "IT",
    "ita_sb": "IT",
    "ned_ere": "NL",
    "ned_kkd": "NL",
    "bel_pro": "BE",
    "por_pl": "PT",
    "den_sl": "DK",
    "sui_sl": "CH",
    "aut_bl": "AT",
    "tur_sl": "TR",
    "usa_mls": "US",
    "usa_nwsl": "US",
    "usa_usl": "US",
    "swe_all": "SE",
    "nor_eli": "NO",
    "bra_s1": "BR",
    "jpn_j1": "JP",
    "kor_k1": "KR",
    "aus_al": "AU",
}

COUNTRY_NAMES: dict[str, str] = {
    "GB": "United Kingdom",
    "DE": "Germany",
    "ES": "Spain",
    "FR": "France",
    "IT": "Italy",
    "NL": "Netherlands",
    "BE": "Belgium",
    "PT": "Portugal",
    "DK": "Denmark",
    "CH": "Switzerland",
    "AT": "Austria",
    "TR": "Turkey",
    "US": "United States",
    "CA": "Canada",
    "SE": "Sweden",
    "NO": "Norway",
    "BR": "Brazil",
    "JP": "Japan",
    "KR": "South Korea",
    "AU": "Australia",
    "NZ": "New Zealand",
    "IE": "Ireland",
    "MC": "Monaco",
}

COUNTRY_NAME_TO_CC: dict[str, str] = {v.lower(): k for k, v in COUNTRY_NAMES.items()}
COUNTRY_NAME_TO_CC.update({
    "uk": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "usa": "US",
    "holland": "NL",
})

BAD_MEDIA_RE = re.compile(
    r"(?:\.(?:svg|pdf|ogg|ogv|webm|tif|tiff|djvu)$|"
    r"\b(?:coat[\s_]+of[\s_]+arms|wappen|blason|escudo|wapen|emblem|flag[\s_]+of|"
    r"locator|location[\s_]+map|map[\s_]+of|karte|kaart|plan[\s_]+de|logo|seal[\s_]+of|"
    r"signature|chart|graph|diagram|blank|icon|banner)\b)",
    re.I,
)

PROMO_VIDEO_RE = re.compile(
    r"\b(?:welcome|live|living|visit|discover|explore|move|relocat|guide|tour|lifestyle|quality\s+of\s+life|work\s+in)\b",
    re.I,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def normalize_key(city: str, cc: str) -> str:
    clean_city = re.sub(r"\s+", " ", (city or "").strip().lower())
    clean_city = re.sub(r"[^a-z0-9\s\-']", "", clean_city).strip()
    clean_cc = (cc or "xx").strip().lower()[:2]
    return f"{clean_city}|{clean_cc}"


def clean_html_text(s: str) -> str:
    txt = HTML_TAG_RE.sub("", s or "")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def http_get_bytes(url: str, timeout: int = 20, retries: int = 2) -> bytes | None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/xml, text/plain, */*",
        },
    )
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 502, 503, 504) and attempt < retries:
                time.sleep(1.2 * (attempt + 1))
                continue
            return None
        except Exception:
            if attempt < retries:
                time.sleep(0.8 * (attempt + 1))
                continue
            return None
    return None


def http_get_json(url: str, timeout: int = 20) -> dict[str, Any] | None:
    raw = http_get_bytes(url, timeout=timeout)
    if not raw:
        return None
    try:
        data = json.loads(raw.decode("utf-8", errors="ignore"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None



OURAIRPORTS_CSV_URL = "https://davidmegginson.github.io/ourairports-data/airports.csv"

# OECD Better Life Index (0-10 normalized country baselines: Education, Safety, Health, Environment)
OECD_WELLBEING_BY_COUNTRY: dict[str, dict[str, Any]] = {
    "GB": {"education": 7.6, "safety": 8.6, "health": 7.9, "environment": 7.6, "source": "OECD BLI"},
    "DE": {"education": 7.9, "safety": 8.4, "health": 7.6, "environment": 8.1, "source": "OECD BLI"},
    "ES": {"education": 6.8, "safety": 8.9, "health": 8.4, "environment": 7.3, "source": "OECD BLI"},
    "FR": {"education": 7.1, "safety": 8.1, "health": 8.0, "environment": 7.7, "source": "OECD BLI"},
    "IT": {"education": 6.6, "safety": 8.2, "health": 8.2, "environment": 6.4, "source": "OECD BLI"},
    "NL": {"education": 8.2, "safety": 8.9, "health": 8.4, "environment": 8.1, "source": "OECD BLI"},
    "BE": {"education": 7.7, "safety": 7.9, "health": 8.1, "environment": 7.2, "source": "OECD BLI"},
    "PT": {"education": 6.5, "safety": 8.6, "health": 7.2, "environment": 8.2, "source": "OECD BLI"},
    "DK": {"education": 8.3, "safety": 9.1, "health": 8.2, "environment": 8.6, "source": "OECD BLI"},
    "CH": {"education": 8.1, "safety": 9.2, "health": 8.9, "environment": 8.7, "source": "OECD BLI"},
    "AT": {"education": 7.8, "safety": 9.0, "health": 8.0, "environment": 8.0, "source": "OECD BLI"},
    "TR": {"education": 5.5, "safety": 7.0, "health": 7.0, "environment": 4.9, "source": "OECD BLI"},
    "US": {"education": 7.8, "safety": 7.4, "health": 8.2, "environment": 8.0, "source": "OECD BLI"},
    "CA": {"education": 8.2, "safety": 8.6, "health": 8.7, "environment": 8.6, "source": "OECD BLI"},
    "SE": {"education": 8.4, "safety": 8.6, "health": 8.5, "environment": 9.1, "source": "OECD BLI"},
    "NO": {"education": 8.1, "safety": 9.3, "health": 8.5, "environment": 9.2, "source": "OECD BLI"},
    "BR": {"education": 5.2, "safety": 4.5, "health": 6.7, "environment": 6.6, "source": "OECD BLI"},
    "JP": {"education": 8.5, "safety": 8.8, "health": 7.7, "environment": 7.5, "source": "OECD BLI"},
    "KR": {"education": 8.4, "safety": 8.5, "health": 6.8, "environment": 5.8, "source": "OECD BLI"},
    "AU": {"education": 8.4, "safety": 8.1, "health": 8.9, "environment": 8.8, "source": "OECD BLI"},
    "NZ": {"education": 7.9, "safety": 8.0, "health": 8.8, "environment": 8.9, "source": "OECD BLI"},
    "IE": {"education": 8.0, "safety": 8.6, "health": 8.6, "environment": 8.3, "source": "OECD BLI"},
    "MC": {"education": 7.5, "safety": 9.4, "health": 8.8, "environment": 7.8, "source": "Regional Est."},
}

# Family, Partner Visa, Healthcare & Childcare Policy Reference (2026 baseline)
FAMILY_POLICY_BY_COUNTRY: dict[str, dict[str, Any]] = {
    "GB": {
        "partner_work_rights": "Unrestricted (Skilled Worker Dependant)",
        "healthcare_model": "Universal NHS (+ GBP 1,035/yr adult & GBP 776/yr child IHS upfront)",
        "childcare_tier": "High cost (30h funded from 9m in England for eligible workers)",
        "pr_pathway": "5 yrs (ILR)",
        "partner_housing_mult": 1.28,
        "family_housing_mult": 1.72,
    },
    "DE": {
        "partner_work_rights": "Unrestricted (EU Blue Card / Work Permit spouse)",
        "healthcare_model": "Statutory public (~7.3% split w/ employer; covers family)",
        "childcare_tier": "Heavily subsidised Kita (free or low income-capped fee)",
        "pr_pathway": "21-33 mos (EU Blue Card)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.62,
    },
    "NL": {
        "partner_work_rights": "Unrestricted (Highly Skilled Migrant partner)",
        "healthcare_model": "Mandatory private basic (~EUR 150/mo/adult; kids free)",
        "childcare_tier": "High sticker price w/ income-based Kinderopvangtoeslag rebate",
        "pr_pathway": "5 yrs (PR; civic integration)",
        "partner_housing_mult": 1.26,
        "family_housing_mult": 1.68,
    },
    "FR": {
        "partner_work_rights": "Unrestricted (Passeport Talent Famille)",
        "healthcare_model": "Universal public (PUMa) + employer Mutuelle top-up",
        "childcare_tier": "Income-scaled public creche + free ecole maternelle from age 3",
        "pr_pathway": "5 yrs (Carte de resident)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.65,
    },
    "ES": {
        "partner_work_rights": "Unrestricted (Highly Qualified / EU Blue Card spouse)",
        "healthcare_model": "Universal public SNS via Social Security (covers family)",
        "childcare_tier": "Moderate-low; public infantil free from age 3",
        "pr_pathway": "5 yrs (Long-term residence)",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.60,
    },
    "IT": {
        "partner_work_rights": "Allowed (Family Reunification / EU Blue Card)",
        "healthcare_model": "Universal public SSN (covers registered dependants)",
        "childcare_tier": "Moderate; public scuola dell'infanzia free from age 3",
        "pr_pathway": "5 yrs (EU Long-term permit)",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.58,
    },
    "BE": {
        "partner_work_rights": "Unrestricted (Single Permit / EU Blue Card spouse)",
        "healthcare_model": "Statutory mutuelle (~low monthly fee; family covered)",
        "childcare_tier": "Income-scaled subsidised creche + free preschool at 2.5 yrs",
        "pr_pathway": "5 yrs (Long-term residence)",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.60,
    },
    "PT": {
        "partner_work_rights": "Unrestricted (D3 / Tech / Family Reunification)",
        "healthcare_model": "Universal public SNS + affordable private top-up",
        "childcare_tier": "Free creche expansion (Creche Feliz) for eligible infants",
        "pr_pathway": "5 yrs (PR / Citizenship eligible)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.62,
    },
    "DK": {
        "partner_work_rights": "Unrestricted (Accompanying Family Work Permit)",
        "healthcare_model": "Universal tax-funded public healthcare (CPR)",
        "childcare_tier": "Municipal guarantee; capped at <=25% of cost (~EUR 450/mo)",
        "pr_pathway": "8 yrs (4 yrs fast-track)",
        "partner_housing_mult": 1.26,
        "family_housing_mult": 1.64,
    },
    "SE": {
        "partner_work_rights": "Unrestricted (Work Permit dependant)",
        "healthcare_model": "Universal public healthcare (nominal copay; kids free)",
        "childcare_tier": "Maxtaxa cap (~1-3% income; ~EUR 150/mo max)",
        "pr_pathway": "4 yrs (Permanent residence)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.60,
    },
    "NO": {
        "partner_work_rights": "Unrestricted (Family Immigration w/ Skilled Worker)",
        "healthcare_model": "Universal public (annual deductible cap; kids free)",
        "childcare_tier": "National fee cap (~EUR 175/mo max for Barnehage)",
        "pr_pathway": "3 yrs (PR w/ language test)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.62,
    },
    "CH": {
        "partner_work_rights": "Allowed (B-Permit spouse; local market access)",
        "healthcare_model": "Mandatory private LAMal (~CHF 350-500/mo/adult + kids)",
        "childcare_tier": "Very high cost (Kita often CHF 2,000-2,800/mo full-time)",
        "pr_pathway": "5-10 yrs (C-Permit)",
        "partner_housing_mult": 1.30,
        "family_housing_mult": 1.85,
    },
    "AT": {
        "partner_work_rights": "Unrestricted (Red-White-Red Card Plus for spouse)",
        "healthcare_model": "Statutory public (OGK; non-working family co-insured)",
        "childcare_tier": "Heavily subsidised (free kindergarten in Vienna & several states)",
        "pr_pathway": "5 yrs (Long-term EU)",
        "partner_housing_mult": 1.25,
        "family_housing_mult": 1.60,
    },
    "US": {
        "partner_work_rights": "Visa-dependent (L-2/E-2 yes; O-3/P-4/H-4 mostly restricted)",
        "healthcare_model": "Employer-tied private insurance (~$400-$950/mo family + deductibles)",
        "childcare_tier": "Very high cost (private daycare often $1,200-$2,400/mo/child)",
        "pr_pathway": "Employer Green Card (2-5+ yrs)",
        "partner_housing_mult": 1.30,
        "family_housing_mult": 1.85,
    },
    "CA": {
        "partner_work_rights": "Open Work Permit (for eligible skilled work permit spouses)",
        "healthcare_model": "Universal provincial healthcare (after 0-3 mo wait)",
        "childcare_tier": "Federal $10/day subsidised childcare rollout (waitlists vary)",
        "pr_pathway": "1-3 yrs (Express Entry / PNP)",
        "partner_housing_mult": 1.28,
        "family_housing_mult": 1.72,
    },
    "AU": {
        "partner_work_rights": "Unrestricted (Skills in Demand 482 dependant)",
        "healthcare_model": "Private OVHC required on temporary visa (Medicare reciprocal for UK)",
        "childcare_tier": "High cost for non-PR (Child Care Subsidy mainly for PR/citizens)",
        "pr_pathway": "2-3 yrs (ENS 186)",
        "partner_housing_mult": 1.28,
        "family_housing_mult": 1.76,
    },
    "JP": {
        "partner_work_rights": "Restricted (Dependant visa capped at 28 hrs/wk w/ permit)",
        "healthcare_model": "Universal National/Employer Health Insurance (30% copay cap)",
        "childcare_tier": "Free preschool ages 3-5; municipal daycare income-scaled",
        "pr_pathway": "1-3 yrs (HSP) / 10 yrs standard",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.60,
    },
    "KR": {
        "partner_work_rights": "Restricted on F-3 dependant (separate work visa needed)",
        "healthcare_model": "Universal NHIS (covers dependants at low payroll rate)",
        "childcare_tier": "Moderate-low locally; international schools costly",
        "pr_pathway": "3-5 yrs (F-2 / F-5 points)",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.62,
    },
    "BR": {
        "partner_work_rights": "Allowed (Family Reunification residence permit)",
        "healthcare_model": "Universal public SUS + common employer private plan",
        "childcare_tier": "Private bilingual/international schools usually preferred by expats",
        "pr_pathway": "4 yrs (or 1 yr w/ Brazilian child)",
        "partner_housing_mult": 1.26,
        "family_housing_mult": 1.70,
    },
    "TR": {
        "partner_work_rights": "Requires separate work permit (not automatic on family permit)",
        "healthcare_model": "Public SGK (employer-paid) + affordable private clinics",
        "childcare_tier": "Affordable local options; international schools USD/EUR priced",
        "pr_pathway": "8 yrs (Long-term residence)",
        "partner_housing_mult": 1.24,
        "family_housing_mult": 1.62,
    },
    "IE": {
        "partner_work_rights": "Unrestricted (Critical Skills Stamp 1G spouse)",
        "healthcare_model": "Mixed public HSE + common employer private insurance",
        "childcare_tier": "High cost (NCS universal subsidy reduces hourly fee)",
        "pr_pathway": "2 yrs (Critical Skills -> Stamp 4)",
        "partner_housing_mult": 1.30,
        "family_housing_mult": 1.76,
    },
    "MC": {
        "partner_work_rights": "Allowed via local Monaco work permit / French cross-border",
        "healthcare_model": "Monaco CCSS social security (high quality)",
        "childcare_tier": "High local housing cost; many staff commute from Nice/Menton",
        "pr_pathway": "10 yrs residence card",
        "partner_housing_mult": 1.32,
        "family_housing_mult": 1.85,
    },
    "NZ": {
        "partner_work_rights": "Partner of a Worker Open Work Visa (role-tier dependent)",
        "healthcare_model": "Universal public healthcare (2+ yr work visa holders)",
        "childcare_tier": "20 hrs/wk free ECE for ages 3-5; infant care higher",
        "pr_pathway": "2 yrs (Green List / Straight to Residence)",
        "partner_housing_mult": 1.26,
        "family_housing_mult": 1.68,
    },
}


def ensure_airports_csv(cache_dir: Path, offline: bool = False) -> Path | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    csv_path = cache_dir / "airports.csv"
    if not csv_path.exists() and not offline:
        print("[Airports] Downloading OurAirports airports.csv into data/cache/ ...")
        blob = http_get_bytes(OURAIRPORTS_CSV_URL, timeout=45, retries=2)
        if blob:
            csv_path.write_bytes(blob)
            print(f"[Airports] Cached {csv_path.name} ({csv_path.stat().st_size:,} bytes).")
    return csv_path if csv_path.exists() else None


def load_commercial_airports(path: Path | None) -> list[dict[str, Any]]:
    airports: list[dict[str, Any]] = []
    if not path or not path.exists():
        return airports
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            atype = (row.get("type") or "").strip()
            if atype not in ("large_airport", "medium_airport"):
                continue
            if (row.get("scheduled_service") or "").strip().lower() != "yes":
                continue
            iata = (row.get("iata_code") or "").strip().upper()
            if len(iata) != 3 or not iata.isalpha():
                continue
            try:
                lat = float(row["latitude_deg"])
                lon = float(row["longitude_deg"])
            except (ValueError, KeyError, TypeError):
                continue
            name = (row.get("name") or "").strip()
            name = re.sub(r"\s+International\s+Airport$", " Intl", name, flags=re.I)
            name = re.sub(r"\s+Airport$", "", name, flags=re.I)
            airports.append({
                "iata": iata,
                "name": name[:52],
                "type": atype,
                "lat": lat,
                "lon": lon,
                "cc": (row.get("iso_country") or "").strip().upper(),
            })
    return airports


def find_nearest_airports(lat: float, lon: float, airports: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not airports:
        return None
    best_any: tuple[float, dict[str, Any]] | None = None
    best_large: tuple[float, dict[str, Any]] | None = None
    for ap in airports:
        if abs(ap["lat"] - lat) > 4.5 or abs(ap["lon"] - lon) > 8.0:
            continue
        d = haversine_miles(lat, lon, ap["lat"], ap["lon"])
        if best_any is None or d < best_any[0]:
            best_any = (d, ap)
        if ap["type"] == "large_airport" and (best_large is None or d < best_large[0]):
            best_large = (d, ap)

    if best_any is None:
        for ap in airports:
            d = haversine_miles(lat, lon, ap["lat"], ap["lon"])
            if best_any is None or d < best_any[0]:
                best_any = (d, ap)
            if ap["type"] == "large_airport" and (best_large is None or d < best_large[0]):
                best_large = (d, ap)

    if best_any is None:
        return None

    d_any, ap_any = best_any
    out: dict[str, Any] = {
        "iata": ap_any["iata"],
        "name": ap_any["name"],
        "distance_miles": round(d_any, 1),
        "is_major_hub": ap_any["type"] == "large_airport",
    }
    if best_large is not None and best_large[1]["iata"] != ap_any["iata"] and best_large[0] <= 180.0:
        out["major_hub"] = {
            "iata": best_large[1]["iata"],
            "name": best_large[1]["name"],
            "distance_miles": round(best_large[0], 1),
        }
    return out


def load_all_registry_clubs(registry_path: Path) -> list[dict[str, Any]]:
    if not registry_path.exists():
        return []
    try:
        reg = json.loads(registry_path.read_text(encoding="utf-8"))
        clubs = reg.get("clubs", reg) if isinstance(reg, dict) else reg
        out: list[dict[str, Any]] = []
        for c in clubs:
            if not isinstance(c, dict):
                continue
            lat, lon = c.get("lat"), c.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                out.append({
                    "club_id": str(c.get("club_id") or ""),
                    "name": str(c.get("name") or "").strip(),
                    "league_id": str(c.get("league_id") or ""),
                    "lat": float(lat),
                    "lon": float(lon),
                })
        return out
    except Exception:
        return []


def compute_club_cluster(
    lat: float,
    lon: float,
    all_clubs: list[dict[str, Any]],
    *,
    radius_miles: float = 35.0,
) -> dict[str, Any]:
    nearby: list[tuple[float, str]] = []
    seen_names: set[str] = set()
    for c in all_clubs:
        if abs(c["lat"] - lat) > 0.7 or abs(c["lon"] - lon) > 1.2:
            continue
        d = haversine_miles(lat, lon, c["lat"], c["lon"])
        if d <= radius_miles and c["name"] and c["name"] not in seen_names:
            seen_names.add(c["name"])
            nearby.append((d, c["name"]))
    nearby.sort(key=lambda x: x[0])
    cnt = len(nearby)
    tier = "High Density" if cnt >= 8 else ("Moderate" if cnt >= 3 else "Isolated")
    return {
        "count_35mi": cnt,
        "tier": tier,
        "sample_clubs": [f"{nm} ({d:.0f}m)" for d, nm in nearby[:5]],
    }


def ensure_geonames_files(cache_dir: Path, offline: bool = False) -> tuple[Path | None, Path | None]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    cities_txt = cache_dir / "cities15000.txt"
    admin1_txt = cache_dir / "admin1CodesASCII.txt"

    if not cities_txt.exists() and not offline:
        print("[GeoNames] Downloading cities15000.zip (~3 MB) into data/cache/ ...")
        blob = http_get_bytes(GEONAMES_CITIES_ZIP_URL, timeout=45, retries=2)
        if blob:
            try:
                with zipfile.ZipFile(io.BytesIO(blob)) as zf:
                    member = next((m for m in zf.namelist() if m.endswith("cities15000.txt")), None)
                    if member:
                        cities_txt.write_bytes(zf.read(member))
                        print(f"[GeoNames] Cached {cities_txt.name} ({cities_txt.stat().st_size:,} bytes).")
            except Exception as exc:
                print(f"[GeoNames WARN] Could not extract cities15000.zip: {exc}")

    if not admin1_txt.exists() and not offline:
        blob = http_get_bytes(GEONAMES_ADMIN1_URL, timeout=30, retries=2)
        if blob:
            admin1_txt.write_bytes(blob)
            print(f"[GeoNames] Cached {admin1_txt.name} ({admin1_txt.stat().st_size:,} bytes).")

    return (
        cities_txt if cities_txt.exists() else None,
        admin1_txt if admin1_txt.exists() else None,
    )


def load_geonames_admin1(path: Path | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path or not path.exists():
        return out
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = ln.split("\t")
        if len(parts) >= 2:
            out[parts[0].strip()] = parts[1].strip()
    return out


def load_geonames_cities(path: Path | None) -> list[dict[str, Any]]:
    cities: list[dict[str, Any]] = []
    if not path or not path.exists():
        return cities
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = ln.split("\t")
        if len(parts) < 15:
            continue
        try:
            lat = float(parts[4])
            lon = float(parts[5])
            pop = int(parts[14] or 0)
        except ValueError:
            continue
        cc = parts[8].strip().upper()
        admin1 = parts[10].strip()
        cities.append({
            "geoname_id": parts[0].strip(),
            "name": parts[1].strip(),
            "asciiname": parts[2].strip(),
            "lat": lat,
            "lon": lon,
            "cc": cc,
            "admin1_key": f"{cc}.{admin1}" if admin1 else "",
            "population": pop,
        })
    return cities


def find_nearest_and_commuter_towns(
    city_name: str,
    cc: str,
    lat: float,
    lon: float,
    geo_cities: list[dict[str, Any]],
    admin1_map: dict[str, str],
    *,
    min_miles: float = 5.0,
    max_miles: float = 35.0,
    max_towns: int = 5,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    if not geo_cities:
        return None, []

    lat_deg = (max_miles / 69.0) + 0.12
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    lon_deg = (max_miles / (69.0 * cos_lat)) + 0.15

    low_host = city_name.strip().lower()
    host_candidates: list[tuple[float, dict[str, Any]]] = []
    commuter_candidates: list[tuple[float, float, dict[str, Any]]] = []

    for gc in geo_cities:
        if abs(gc["lat"] - lat) > lat_deg or abs(gc["lon"] - lon) > lon_deg:
            continue
        d = haversine_miles(lat, lon, gc["lat"], gc["lon"])
        if d > max_miles:
            continue

        same_name = gc["name"].lower() == low_host or gc["asciiname"].lower() == low_host
        same_cc = (not cc) or (gc["cc"] == cc)

        if d <= 14.0 and (same_name or (same_cc and d <= 6.0)):
            score = d - (8.0 if same_name else 0.0) - (math.log10(max(1000, gc["population"])) * 0.4)
            host_candidates.append((score, gc))

        if min_miles <= d <= max_miles and not same_name:
            if not same_cc and d > 22.0:
                continue
            pop_bonus = math.log10(max(15000, gc["population"]))
            ring_penalty = abs(d - 16.0) * 0.07
            rank_score = pop_bonus - ring_penalty + (0.6 if same_cc else -0.4)
            commuter_candidates.append((rank_score, d, gc))

    host_match = min(host_candidates, key=lambda x: x[0])[1] if host_candidates else None

    commuter_candidates.sort(key=lambda x: (-x[0], x[1]))
    chosen: list[dict[str, Any]] = []
    seen_names: set[str] = {low_host}
    if host_match:
        seen_names.add(host_match["name"].lower())

    for _, dist_mi, gc in commuter_candidates:
        nm_low = gc["name"].lower()
        if nm_low in seen_names:
            continue
        if any(haversine_miles(gc["lat"], gc["lon"], c["lat"], c["lon"]) < 4.5 for c in chosen):
            continue
        seen_names.add(nm_low)
        t_cc = gc["cc"]
        t_admin = admin1_map.get(gc["admin1_key"], "")
        chosen.append({
            "key": normalize_key(gc["name"], t_cc),
            "name": gc["name"],
            "region_name": t_admin,
            "country_code": t_cc,
            "lat": round(gc["lat"], 4),
            "lon": round(gc["lon"], 4),
            "distance_miles": round(dist_mi, 1),
            "population": gc["population"],
        })
        if len(chosen) >= max_towns:
            break

    return host_match, chosen



RIGHTMOVE_CACHE_LOCK = threading.Lock()


def _clean_rm_city(city: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9\s-]", " ", city or "")
    return re.sub(r"\s+", " ", clean).strip()


def _rm_cache_key(city: str, region_name: str = "") -> str:
    return f"{_clean_rm_city(city).lower()}|{(region_name or '').strip().lower()}"


def resolve_rightmove_location_id(
    city: str,
    region_name: str = "",
    *,
    rm_cache: dict[str, str] | None = None,
    offline: bool = False,
) -> str:
    clean_city = _clean_rm_city(city)
    if not clean_city:
        return ""

    cache_key = _rm_cache_key(clean_city, region_name)
    if rm_cache is not None:
        with RIGHTMOVE_CACHE_LOCK:
            if cache_key in rm_cache:
                return rm_cache[cache_key]
    if offline:
        return ""

    def _query(q_str: str) -> list[dict[str, Any]]:
        url = "https://los.rightmove.co.uk/typeahead?query=" + urllib.parse.quote(q_str)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "Referer": "https://www.rightmove.co.uk/",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                if isinstance(data, dict) and isinstance(data.get("matches"), list):
                    return [m for m in data["matches"] if isinstance(m, dict)]
        except Exception:
            return []
        return []

    matches = _query(clean_city)
    if not matches and region_name:
        clean_reg = _clean_rm_city(region_name)
        if clean_reg:
            matches = _query(f"{clean_city} {clean_reg}")

    low_city = clean_city.lower()
    low_reg = (region_name or "").strip().lower()
    chosen_id = ""

    region_matches = [m for m in matches if str(m.get("type") or "").upper() == "REGION" and m.get("id")]
    if region_matches:
        scored: list[tuple[int, dict[str, Any]]] = []
        for m in region_matches:
            disp = str(m.get("displayName") or "").strip().lower()
            score = 0
            if disp == low_city or disp.startswith(low_city + ",") or disp.startswith(low_city + " "):
                score += 10
            elif low_city in disp:
                score += 5
            if low_reg and low_reg in disp:
                score += 4
            scored.append((score, m))
        scored.sort(key=lambda x: -x[0])
        top = scored[0][1]
        chosen_id = f"{str(top['type']).upper()}^{top['id']}"
    elif matches:
        for m in matches:
            if m.get("type") and m.get("id"):
                chosen_id = f"{str(m['type']).upper()}^{m['id']}"
                break

    if rm_cache is not None:
        with RIGHTMOVE_CACHE_LOCK:
            rm_cache[cache_key] = chosen_id
    return chosen_id


def build_rental_link(city: str, cc: str, rightmove_loc_id: str = "") -> tuple[str, str]:
    q = urllib.parse.quote_plus(city)
    slug = re.sub(r"[^a-z0-9]+", "-", city.lower()).strip("-")
    cc_u = (cc or "").upper()

    if cc_u == "GB":
        if rightmove_loc_id:
            loc_enc = urllib.parse.quote(rightmove_loc_id, safe="")
            return (
                f"https://www.rightmove.co.uk/property-to-rent/find.html?locationIdentifier={loc_enc}&searchLocation={q}",
                "Rightmove Rentals",
            )
        return (
            f"https://www.rightmove.co.uk/property-to-rent/search.html?searchLocation={q}&useLocationIdentifier=false&locationIdentifier=",
            "Rightmove Rentals",
        )
    if cc_u == "DE":
        return f"https://www.immobilienscout24.de/Suche/de/{slug}/wohnung-mieten", "ImmoScout24 Rentals"
    if cc_u == "NL":
        return f"https://www.funda.nl/en/zoeken/huur?selected_area=%5B%22{slug}%22%5D", "Funda Rentals"
    if cc_u == "FR":
        return f"https://www.seloger.com/list.htm?projects=1&types=1,2&places=%5B%7B%22label%22:%22{q}%22%7D%5D", "SeLoger Rentals"
    if cc_u == "ES":
        return f"https://www.idealista.com/en/alquiler-viviendas/{slug}/", "Idealista Rentals"
    if cc_u == "IT":
        return f"https://www.idealista.it/en/affitto-case/{slug}/", "Idealista Rentals"
    if cc_u == "PT":
        return f"https://www.idealista.pt/en/arrendar-casas/{slug}/", "Idealista Rentals"
    if cc_u == "BE":
        return f"https://www.immoweb.be/en/search/apartment/for-rent/{slug}", "Immoweb Rentals"
    if cc_u == "SE":
        return f"https://qasa.se/p2/en/find-home?searchAreas={q}", "Qasa Rentals"
    if cc_u == "DK":
        return f"https://www.boligportal.dk/en/rental-properties/{slug}/", "BoligPortal Rentals"
    if cc_u == "CH":
        return f"https://www.homegate.ch/rent/real-estate/city-{slug}/matching-list", "Homegate Rentals"
    if cc_u == "US":
        return f"https://www.zillow.com/homes/for_rent/{q}_rb/", "Zillow Rentals"
    if cc_u == "CA":
        return f"https://www.realtor.ca/map#view=list&TransactionTypeId=3&ReferenceName={q}", "Realtor.ca Rentals"
    if cc_u == "AU":
        return f"https://www.domain.com.au/rent/{slug}/", "Domain Rentals"
    if cc_u == "JP":
        return f"https://www.google.com/search?q={urllib.parse.quote_plus(city + ' Japan apartment rent')}", "Local Rental Search"
    if cc_u == "BR":
        return f"https://www.zapimoveis.com.br/aluguel/imoveis/{slug}/", "ZAP Imoveis Rentals"
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(city + ' 1 bedroom apartment rent')}", "Local Rental Search"


def build_practical_links(
    city: str,
    region_name: str,
    cc: str,
    lat: float,
    lon: float,
    *,
    council_url: str = "",
    council_label: str = "",
    region_portal_url: str = "",
    region_portal_label: str = "",
    wikivoyage_title: str = "",
    rightmove_loc_id: str = "",
) -> dict[str, str]:
    rental_url, rental_label = build_rental_link(city, cc, rightmove_loc_id=rightmove_loc_id)
    country_name = COUNTRY_NAMES.get(cc, "")
    vid_q = urllib.parse.quote_plus(f"Living in {city} {region_name or country_name}".strip())
    wv_url = (
        f"https://en.wikivoyage.org/wiki/{urllib.parse.quote(wikivoyage_title.replace(' ', '_'))}"
        if wikivoyage_title
        else ""
    )
    return {
        "council_url": council_url,
        "council_label": council_label or (f"{city} Council / City" if council_url else ""),
        "region_portal_url": region_portal_url,
        "region_portal_label": region_portal_label or (f"{region_name} Regional Portal" if region_portal_url and region_name else ""),
        "wikivoyage_url": wv_url,
        "street_level_url": f"https://www.mapillary.com/app/?lat={lat:.5f}&lng={lon:.5f}&z=15",
        "osm_url": f"https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lon:.5f}#map=13/{lat:.5f}/{lon:.5f}",
        "rental_url": rental_url,
        "rental_label": rental_label,
        "video_search_url": f"https://www.youtube.com/results?search_query={vid_q}",
        "intl_schools_url": (
            f"https://www.ibo.org/programmes/find-an-ib-school/?SearchFields.Country={urllib.parse.quote(cc.upper())}"
            if cc else "https://www.ibo.org/programmes/find-an-ib-school/"
        ),
    }


def _chunks(items: list[Any], size: int) -> list[list[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _candidate_wiki_titles(city: str, region_name: str, cc: str) -> list[str]:
    titles: list[str] = []
    country = COUNTRY_NAMES.get(cc, "")
    if cc in ("US", "CA", "AU") and region_name:
        titles.append(f"{city}, {region_name}")
    titles.append(city)
    if region_name:
        titles.append(f"{city}, {region_name}")
    if country:
        titles.append(f"{city}, {country}")
    return list(dict.fromkeys(t for t in titles if t.strip()))


def batch_resolve_wikipedia(places: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    resolved: dict[str, dict[str, Any]] = {}
    if not places:
        return resolved

    title_to_keys: dict[str, list[dict[str, Any]]] = {}
    for pl in places:
        t0 = _candidate_wiki_titles(pl["city"], pl.get("region_name", ""), pl.get("cc", ""))[0]
        title_to_keys.setdefault(t0, []).append(pl)

    def _query_titles(title_list: list[str]) -> dict[str, dict[str, Any]]:
        out_pages: dict[str, dict[str, Any]] = {}
        for batch in _chunks(title_list, 40):
            params = urllib.parse.urlencode({
                "action": "query",
                "format": "json",
                "redirects": "1",
                "prop": "coordinates|pageprops|pageimages|extracts",
                "ppprop": "wikibase_item",
                "piprop": "thumbnail",
                "pithumbsize": "640",
                "exintro": "1",
                "explaintext": "1",
                "exsentences": "3",
                "titles": "|".join(batch),
            })
            data = http_get_json(f"https://en.wikipedia.org/w/api.php?{params}")
            if not data or "query" not in data:
                continue
            q = data["query"]
            norm_map = {n["from"]: n["to"] for n in q.get("normalized", [])}
            redir_map = {r["from"]: r["to"] for r in q.get("redirects", [])}
            pages_by_title: dict[str, dict[str, Any]] = {}
            for pg in (q.get("pages") or {}).values():
                if not isinstance(pg, dict) or pg.get("missing") is not None:
                    continue
                pages_by_title[pg.get("title", "")] = pg

            for orig in batch:
                cur = redir_map.get(norm_map.get(orig, orig), norm_map.get(orig, orig))
                if cur in pages_by_title:
                    out_pages[orig] = pages_by_title[cur]
            time.sleep(0.08)
        return out_pages

    def _matches_coords(pg: dict[str, Any], lat: float, lon: float, max_mi: float = 45.0) -> bool:
        coords = pg.get("coordinates")
        if not isinstance(coords, list) or not coords:
            return False
        c0 = coords[0]
        if "lat" not in c0 or "lon" not in c0:
            return False
        return haversine_miles(lat, lon, float(c0["lat"]), float(c0["lon"])) <= max_mi

    def _extract_wiki_hit(pg: dict[str, Any]) -> dict[str, Any]:
        qid = (pg.get("pageprops") or {}).get("wikibase_item") or ""
        thumb = (pg.get("thumbnail") or {}).get("source") or ""
        if thumb and BAD_MEDIA_RE.search(thumb):
            thumb = ""
        extract = clean_html_text(pg.get("extract") or "")
        return {
            "wiki_title": pg.get("title") or "",
            "wikidata_id": qid,
            "wiki_thumb": thumb,
            "wiki_summary": extract[:460],
        }

    pass1 = _query_titles(list(title_to_keys.keys()))
    unresolved: list[dict[str, Any]] = []
    for title, pl_list in title_to_keys.items():
        pg = pass1.get(title)
        for pl in pl_list:
            if pg and _matches_coords(pg, pl["lat"], pl["lon"]):
                resolved[pl["key"]] = _extract_wiki_hit(pg)
            else:
                unresolved.append(pl)

    if unresolved:
        sec_map: dict[str, list[dict[str, Any]]] = {}
        for pl in unresolved:
            cands = _candidate_wiki_titles(pl["city"], pl.get("region_name", ""), pl.get("cc", ""))
            for alt in cands[1:]:
                sec_map.setdefault(alt, []).append(pl)
        pass2 = _query_titles(list(sec_map.keys()))
        still_unresolved: list[dict[str, Any]] = []
        for pl in unresolved:
            cands = _candidate_wiki_titles(pl["city"], pl.get("region_name", ""), pl.get("cc", ""))
            hit_pg = None
            for alt in cands[1:]:
                pg = pass2.get(alt)
                if pg and _matches_coords(pg, pl["lat"], pl["lon"]):
                    hit_pg = pg
                    break
            if hit_pg:
                resolved[pl["key"]] = _extract_wiki_hit(hit_pg)
            else:
                still_unresolved.append(pl)

        for pl in still_unresolved:
            country = COUNTRY_NAMES.get(pl.get("cc", ""), "")
            srq = f"{pl['city']} {pl.get('region_name', '')} {country}".strip()
            params = urllib.parse.urlencode({
                "action": "query",
                "format": "json",
                "list": "search",
                "srlimit": "3",
                "srsearch": srq,
            })
            sdata = http_get_json(f"https://en.wikipedia.org/w/api.php?{params}")
            cand_titles = [x.get("title", "") for x in ((sdata or {}).get("query") or {}).get("search", []) if x.get("title")]
            if cand_titles:
                p3 = _query_titles(cand_titles)
                for ct in cand_titles:
                    pg = p3.get(ct)
                    if pg and _matches_coords(pg, pl["lat"], pl["lon"], max_mi=60.0):
                        resolved[pl["key"]] = _extract_wiki_hit(pg)
                        break
            time.sleep(0.06)

    return resolved


def batch_fetch_wikidata_entities(qids: list[str]) -> dict[str, dict[str, Any]]:
    unique_qids = list(dict.fromkeys(q for q in qids if q and q.startswith("Q")))
    entities: dict[str, dict[str, Any]] = {}
    for batch in _chunks(unique_qids, 50):
        params = urllib.parse.urlencode({
            "action": "wbgetentities",
            "format": "json",
            "ids": "|".join(batch),
            "props": "claims|labels|sitelinks",
            "languages": "en",
        })
        data = http_get_json(f"https://www.wikidata.org/w/api.php?{params}")
        if data and isinstance(data.get("entities"), dict):
            for qid, ent in data["entities"].items():
                if isinstance(ent, dict) and "missing" not in ent:
                    entities[qid] = ent
        time.sleep(0.08)
    return entities


def _claim_strings(ent: dict[str, Any], prop: str) -> list[str]:
    vals: list[str] = []
    for cl in (ent.get("claims") or {}).get(prop, []):
        if cl.get("rank") == "deprecated":
            continue
        dv = (cl.get("mainsnak") or {}).get("datavalue") or {}
        if dv.get("type") == "string" and dv.get("value"):
            vals.append(str(dv["value"]).strip())
    return vals


def _claim_item_ids(ent: dict[str, Any], prop: str) -> list[str]:
    preferred: list[str] = []
    normal: list[str] = []
    for cl in (ent.get("claims") or {}).get(prop, []):
        if cl.get("rank") == "deprecated":
            continue
        dv = (cl.get("mainsnak") or {}).get("datavalue") or {}
        if dv.get("type") == "wikibase-entityid":
            qid = (dv.get("value") or {}).get("id")
            if qid:
                if cl.get("rank") == "preferred":
                    preferred.append(str(qid))
                else:
                    normal.append(str(qid))
    return preferred + normal


def _claim_latest_population(ent: dict[str, Any]) -> int | None:
    best_pref: int | None = None
    best_any: int | None = None
    for cl in (ent.get("claims") or {}).get("P1082", []):
        if cl.get("rank") == "deprecated":
            continue
        dv = (cl.get("mainsnak") or {}).get("datavalue") or {}
        if dv.get("type") == "quantity":
            amt = (dv.get("value") or {}).get("amount")
            try:
                num = int(float(str(amt).lstrip("+")))
                if num > 0:
                    if cl.get("rank") == "preferred":
                        best_pref = num
                    best_any = num
            except ValueError:
                pass
    return best_pref if best_pref is not None else best_any


def _entity_label(ent: dict[str, Any] | None) -> str:
    if not ent:
        return ""
    lbls = ent.get("labels") or {}
    if "en" in lbls and lbls["en"].get("value"):
        return str(lbls["en"]["value"]).strip()
    return ""


def _pick_best_url(urls: list[str]) -> str:
    for u in urls:
        if u.startswith(("https://", "http://")):
            return u
    return ""


def fetch_commons_photos(
    category_name: str,
    primary_file: str = "",
    *,
    max_photos: int = 4,
) -> list[dict[str, str]]:
    photos: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    def _append_from_pages(pages_dict: dict[str, Any]) -> None:
        for pg in pages_dict.values():
            if len(photos) >= max_photos:
                break
            if not isinstance(pg, dict) or pg.get("missing") is not None:
                continue
            title = str(pg.get("title") or "")
            if BAD_MEDIA_RE.search(title):
                continue
            ii = (pg.get("imageinfo") or [None])[0]
            if not isinstance(ii, dict):
                continue
            thumb = str(ii.get("thumburl") or "")
            if not thumb or thumb in seen_urls or BAD_MEDIA_RE.search(thumb):
                continue
            tw = int(ii.get("thumbwidth") or ii.get("width") or 0)
            th = int(ii.get("thumbheight") or ii.get("height") or 0)
            if tw > 0 and th > 0 and (th > tw * 1.25):
                continue
            meta = ii.get("extmetadata") or {}
            credit = clean_html_text(((meta.get("Artist") or {}).get("value")) or "")[:80]
            lic = clean_html_text(((meta.get("LicenseShortName") or {}).get("value")) or "Wikimedia Commons")[:40]
            caption = clean_html_text(((meta.get("ImageDescription") or {}).get("value")) or title.replace("File:", "").rsplit(".", 1)[0])[:110]
            seen_urls.add(thumb)
            photos.append({
                "thumb_url": thumb,
                "caption": caption,
                "credit": credit,
                "license": lic,
                "commons_url": str(ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"),
            })

    if primary_file and not BAD_MEDIA_RE.search(primary_file):
        file_title = primary_file if primary_file.startswith("File:") else f"File:{primary_file}"
        params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "titles": file_title,
            "prop": "imageinfo",
            "iiprop": "url|size|extmetadata",
            "iiurlwidth": "640",
        })
        data = http_get_json(f"https://commons.wikimedia.org/w/api.php?{params}")
        if data and isinstance((data.get("query") or {}).get("pages"), dict):
            _append_from_pages(data["query"]["pages"])

    if category_name and len(photos) < max_photos:
        cat_title = category_name if category_name.startswith("Category:") else f"Category:{category_name}"
        params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "generator": "categorymembers",
            "gcmtitle": cat_title,
            "gcmtype": "file",
            "gcmlimit": "18",
            "prop": "imageinfo",
            "iiprop": "url|size|extmetadata",
            "iiurlwidth": "640",
        })
        data = http_get_json(f"https://commons.wikimedia.org/w/api.php?{params}")
        if data and isinstance((data.get("query") or {}).get("pages"), dict):
            _append_from_pages(data["query"]["pages"])

    return photos


def batch_fetch_wikivoyage_summaries(titles: list[str]) -> dict[str, str]:
    unique = list(dict.fromkeys(t for t in titles if t))
    out: dict[str, str] = {}
    for batch in _chunks(unique, 20):
        params = urllib.parse.urlencode({
            "action": "query",
            "format": "json",
            "redirects": "1",
            "prop": "extracts",
            "exintro": "1",
            "explaintext": "1",
            "exchars": "520",
            "titles": "|".join(batch),
        })
        data = http_get_json(f"https://en.wikivoyage.org/w/api.php?{params}")
        if not data or "query" not in data:
            continue
        q = data["query"]
        norm_map = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir_map = {r["from"]: r["to"] for r in q.get("redirects", [])}
        by_title = {
            pg.get("title", ""): clean_html_text(pg.get("extract") or "")
            for pg in (q.get("pages") or {}).values()
            if isinstance(pg, dict) and pg.get("missing") is None
        }
        for orig in batch:
            cur = redir_map.get(norm_map.get(orig, orig), norm_map.get(orig, orig))
            if by_title.get(cur):
                out[orig] = by_title[cur]
        time.sleep(0.08)
    return out


def fetch_youtube_channel_latest_video(channel_id: str, source_level: str = "city") -> dict[str, Any] | None:
    cid = (channel_id or "").strip()
    if not cid or not re.fullmatch(r"UC[\w-]{16,32}", cid):
        return None
    raw = http_get_bytes(f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(cid)}", timeout=12, retries=1)
    if not raw:
        return None
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return None

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
    }
    ch_name_el = root.find("atom:title", ns)
    ch_name = ch_name_el.text.strip() if (ch_name_el is not None and ch_name_el.text) else "Official Channel"

    entries = root.findall("atom:entry", ns)
    if not entries:
        return None

    parsed: list[dict[str, Any]] = []
    for entry in entries[:10]:
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        if vid_el is None or not vid_el.text:
            continue
        vid = vid_el.text.strip()
        title = (title_el.text or "").strip() if title_el is not None else "Official City Video"
        parsed.append({
            "video_id": vid,
            "title": title[:120],
            "channel_name": ch_name[:80],
            "thumbnail_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "watch_url": f"https://www.youtube.com/watch?v={vid}",
            "source_level": source_level,
            "is_search_fallback": False,
        })

    if not parsed:
        return None
    for v in parsed:
        if PROMO_VIDEO_RE.search(v["title"]):
            return v
    return parsed[0]


def infer_club_cc(club: dict[str, Any]) -> str:
    lid = str(club.get("league_id") or "").lower()
    if lid in LEAGUE_COUNTRY_CODE:
        city_l = str(club.get("city") or "").lower()
        if lid == "usa_mls" and any(k in city_l for k in ("toronto", "montreal", "montr", "vancouver")):
            return "CA"
        if lid == "fra_l1" and "monaco" in city_l:
            return "MC"
        return LEAGUE_COUNTRY_CODE[lid]

    c_raw = str(club.get("country") or "").strip().lower()
    if c_raw in COUNTRY_NAME_TO_CC:
        return COUNTRY_NAME_TO_CC[c_raw]
    if len(c_raw) == 2 and c_raw.upper() in COUNTRY_NAMES:
        return c_raw.upper()
    return ""


def collect_unique_locations(
    registry_path: Path,
    opps_path: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    locations: dict[str, dict[str, Any]] = {}
    club_to_region: dict[str, str] = {}

    if registry_path.exists():
        reg = json.loads(registry_path.read_text(encoding="utf-8"))
        clubs = reg.get("clubs", reg) if isinstance(reg, dict) else reg
        for c in clubs:
            if not isinstance(c, dict):
                continue
            cid = str(c.get("club_id") or "").strip()
            city = str(c.get("city") or "").strip()
            lat, lon = c.get("lat"), c.get("lon")
            if not city or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
                continue
            cc = infer_club_cc(c)
            key = normalize_key(city, cc)
            if cid:
                club_to_region[cid] = key
            if key not in locations:
                locations[key] = {
                    "key": key,
                    "city": city,
                    "cc": cc,
                    "lat": float(lat),
                    "lon": float(lon),
                    "club_ids": [],
                }
            if cid and cid not in locations[key]["club_ids"]:
                locations[key]["club_ids"].append(cid)

    if opps_path.exists():
        raw_o = json.loads(opps_path.read_text(encoding="utf-8"))
        opps = raw_o.get("opportunities", []) if isinstance(raw_o, dict) else (raw_o if isinstance(raw_o, list) else [])
        for o in opps:
            if not isinstance(o, dict):
                continue
            lat = o.get("lat")
            lon = o.get("lon") if o.get("lon") is not None else o.get("lng")
            if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
                continue
            loc_str = str(o.get("location") or "").split(",")[0].strip()
            if not loc_str or loc_str.lower() in ("remote", "global", "europe", "uk", "usa"):
                continue
            cc = infer_club_cc(o)
            if not cc and 49.8 <= float(lat) <= 60.9 and -8.2 <= float(lon) <= 1.8:
                cc = "GB"
            key = normalize_key(loc_str, cc)
            if key not in locations:
                locations[key] = {
                    "key": key,
                    "city": loc_str,
                    "cc": cc,
                    "lat": float(lat),
                    "lon": float(lon),
                    "club_ids": [],
                }

    return locations, club_to_region


def load_overrides(overrides_path: Path) -> dict[str, Any]:
    if not overrides_path.exists():
        starter = {
            "_readme": (
                "Optional manual overrides merged into data/region_profiles.json by "
                "registry_tools/build_region_profiles.py. Key entries by 'city|cc' (lowercase, "
                "e.g. 'newcastle upon tyne|gb' or 'leeds|gb') to pin standout official relocation "
                "guides, council PDFs, YouTube video IDs, or extra local marketing links."
            ),
            "regions": {},
        }
        overrides_path.parent.mkdir(parents=True, exist_ok=True)
        overrides_path.write_text(json.dumps(starter, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return {}
    try:
        data = json.loads(overrides_path.read_text(encoding="utf-8"))
        return data.get("regions", {}) if isinstance(data, dict) else {}
    except Exception:
        return {}


def apply_region_override(profile: dict[str, Any], ov: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(ov, dict):
        return profile
    for k in ("summary", "climate", "region_name"):
        if ov.get(k):
            profile[k] = ov[k]
    if isinstance(ov.get("links"), dict):
        profile.setdefault("links", {}).update({k: v for k, v in ov["links"].items() if v})
    if isinstance(ov.get("extra_links"), list):
        profile["extra_links"] = ov["extra_links"]
    if isinstance(ov.get("photos"), list) and ov["photos"]:
        profile["photos"] = (ov["photos"] + profile.get("photos", []))[:5]
    if isinstance(ov.get("video"), dict) and ov["video"].get("video_id"):
        vid = ov["video"]["video_id"]
        profile["video"] = {
            "video_id": vid,
            "title": ov["video"].get("title") or f"Living in {profile['city']}",
            "channel_name": ov["video"].get("channel_name") or "Official Regional Guide",
            "thumbnail_url": ov["video"].get("thumbnail_url") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
            "watch_url": f"https://www.youtube.com/watch?v={vid}",
            "source_level": ov["video"].get("source_level") or "curated",
            "is_search_fallback": False,
        }
    return profile


def build_region_profiles(
    *,
    registry_path: Path,
    opps_path: Path,
    overrides_path: Path,
    out_path: Path,
    cache_dir: Path,
    offline: bool = False,
    limit: int = 0,
    skip_commuter_enrichment: bool = False,
    force_refresh: bool = False,
    workers: int = 4,
) -> dict[str, Any]:
    locations, club_to_region = collect_unique_locations(registry_path, opps_path)
    overrides = load_overrides(overrides_path)

    cities_txt, admin1_txt = ensure_geonames_files(cache_dir, offline=offline)
    admin1_map = load_geonames_admin1(admin1_txt)
    geo_cities = load_geonames_cities(cities_txt)
    airports_csv = ensure_airports_csv(cache_dir, offline=offline)
    commercial_airports = load_commercial_airports(airports_csv)
    all_registry_clubs = load_all_registry_clubs(registry_path)

    enrichment_cache_path = cache_dir / "region_enrichment_cache.json"
    enrichment_cache: dict[str, Any] = {}
    if enrichment_cache_path.exists() and not force_refresh:
        try:
            enrichment_cache = json.loads(enrichment_cache_path.read_text(encoding="utf-8"))
        except Exception:
            enrichment_cache = {}

    rm_cache_path = cache_dir / "rightmove_locations_cache.json"
    rm_cache: dict[str, str] = {}
    if rm_cache_path.exists() and not force_refresh:
        try:
            rm_cache = json.loads(rm_cache_path.read_text(encoding="utf-8"))
        except Exception:
            rm_cache = {}

    loc_keys = sorted(locations.keys())
    if limit > 0:
        loc_keys = loc_keys[:limit]

    host_places_to_enrich: list[dict[str, Any]] = []
    commuter_places_to_enrich: dict[str, dict[str, Any]] = {}
    geo_results: dict[str, tuple[dict[str, Any] | None, list[dict[str, Any]]]] = {}

    for key in loc_keys:
        loc = locations[key]
        host_geo, commuters = find_nearest_and_commuter_towns(
            loc["city"], loc["cc"], loc["lat"], loc["lon"], geo_cities, admin1_map
        )
        geo_results[key] = (host_geo, commuters)

        if host_geo and not loc["cc"]:
            loc["cc"] = host_geo["cc"]
        region_name = admin1_map.get(host_geo["admin1_key"], "") if host_geo else ""
        loc["region_name"] = region_name

        if not offline and key not in enrichment_cache:
            host_places_to_enrich.append({
                "key": key,
                "city": loc["city"],
                "region_name": region_name,
                "cc": loc["cc"],
                "lat": loc["lat"],
                "lon": loc["lon"],
            })

        if not offline and not skip_commuter_enrichment:
            for ct in commuters:
                ckey = ct["key"]
                if ckey not in enrichment_cache and ckey not in commuter_places_to_enrich:
                    commuter_places_to_enrich[ckey] = {
                        "key": ckey,
                        "city": ct["name"],
                        "region_name": ct.get("region_name", ""),
                        "cc": ct.get("country_code", loc["cc"]),
                        "lat": ct["lat"],
                        "lon": ct["lon"],
                    }

    all_to_resolve = host_places_to_enrich + list(commuter_places_to_enrich.values())
    if all_to_resolve and not offline:
        print(
            f"[Enrich] Resolving {len(host_places_to_enrich)} host cities + "
            f"{len(commuter_places_to_enrich)} commuter towns via batched Wikipedia/Wikidata..."
        )
        wiki_hits = batch_resolve_wikipedia(all_to_resolve)
        qids = [h["wikidata_id"] for h in wiki_hits.values() if h.get("wikidata_id")]
        print(f"[Enrich] Matched {len(wiki_hits)}/{len(all_to_resolve)} Wikipedia articles -> fetching {len(set(qids))} Wikidata entities...")
        wd_entities = batch_fetch_wikidata_entities(qids)

        parent_qids: list[str] = []
        climate_qids: list[str] = []
        for ent in wd_entities.values():
            p131 = _claim_item_ids(ent, "P131")
            if p131:
                parent_qids.append(p131[0])
            p2564 = _claim_item_ids(ent, "P2564")
            if p2564:
                climate_qids.append(p2564[0])

        extra_entities = batch_fetch_wikidata_entities(parent_qids + climate_qids)
        grandparent_qids: list[str] = []
        for pq in parent_qids:
            pent = extra_entities.get(pq)
            if pent and (not _claim_strings(pent, "P856") or not _claim_strings(pent, "P2397")):
                gp = _claim_item_ids(pent, "P131")
                if gp:
                    grandparent_qids.append(gp[0])
        if grandparent_qids:
            extra_entities.update(batch_fetch_wikidata_entities(grandparent_qids))

        wv_titles: list[str] = []
        for ent in wd_entities.values():
            wv = ((ent.get("sitelinks") or {}).get("enwikivoyage") or {}).get("title")
            if wv:
                wv_titles.append(str(wv))
        print(f"[Enrich] Fetching {len(set(wv_titles))} Wikivoyage summaries + Commons galleries & official YouTube RSS...")
        wv_summaries = batch_fetch_wikivoyage_summaries(wv_titles)

        host_key_set = {p["key"] for p in host_places_to_enrich}
        yt_channel_cache: dict[str, dict[str, Any] | None] = {}
        yt_lock = threading.Lock()
        done_hosts = 0
        done_lock = threading.Lock()

        def _enrich_one(pl: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            nonlocal done_hosts
            k = pl["key"]
            wh = wiki_hits.get(k) or {}
            qid = wh.get("wikidata_id") or ""
            ent = wd_entities.get(qid) or {}

            council_url = _pick_best_url(_claim_strings(ent, "P856"))
            p131_ids = _claim_item_ids(ent, "P131")
            p_ent = extra_entities.get(p131_ids[0]) if p131_ids else None
            gp_ids = _claim_item_ids(p_ent, "P131") if p_ent else []
            gp_ent = extra_entities.get(gp_ids[0]) if gp_ids else None

            region_portal_url = _pick_best_url(_claim_strings(p_ent or {}, "P856"))
            region_portal_label = _entity_label(p_ent)
            if not region_portal_url and gp_ent:
                region_portal_url = _pick_best_url(_claim_strings(gp_ent, "P856"))
                region_portal_label = _entity_label(gp_ent) or region_portal_label

            climate_ids = _claim_item_ids(ent, "P2564")
            climate_label = _entity_label(extra_entities.get(climate_ids[0])) if climate_ids else ""

            wv_title = str(((ent.get("sitelinks") or {}).get("enwikivoyage") or {}).get("title") or "")
            summary = wv_summaries.get(wv_title) or wh.get("wiki_summary") or ""
            summary_source = "wikivoyage" if wv_summaries.get(wv_title) else ("wikipedia" if wh.get("wiki_summary") else "")

            photos: list[dict[str, str]] = []
            video: dict[str, Any] | None = None

            if k in host_key_set:
                p18 = (_claim_strings(ent, "P18") or [""])[0]
                p373 = (_claim_strings(ent, "P373") or [""])[0]
                photos = fetch_commons_photos(p373, p18, max_photos=4)
                if not photos and wh.get("wiki_thumb"):
                    photos.append({
                        "thumb_url": wh["wiki_thumb"],
                        "caption": pl["city"],
                        "credit": "Wikimedia Commons",
                        "license": "CC",
                        "commons_url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(wh.get('wiki_title', pl['city']).replace(' ', '_'))}",
                    })

                yt_candidates: list[tuple[str, str]] = []
                for ch in _claim_strings(ent, "P2397"):
                    yt_candidates.append((ch, "city"))
                for ch in _claim_strings(p_ent or {}, "P2397"):
                    yt_candidates.append((ch, "region"))
                for ch in _claim_strings(gp_ent or {}, "P2397"):
                    yt_candidates.append((ch, "region"))

                for ch_id, lvl in yt_candidates:
                    with yt_lock:
                        cached_hit = ch_id in yt_channel_cache
                        cached_val = yt_channel_cache.get(ch_id)
                    if not cached_hit:
                        fetched_v = fetch_youtube_channel_latest_video(ch_id, source_level=lvl)
                        with yt_lock:
                            yt_channel_cache[ch_id] = fetched_v
                        cached_val = fetched_v
                    if cached_val:
                        video = dict(cached_val, source_level=lvl)
                        break

                with done_lock:
                    done_hosts += 1
                    if done_hosts % 40 == 0 or done_hosts == len(host_places_to_enrich):
                        print(f"  ...media enriched for {done_hosts}/{len(host_places_to_enrich)} host cities")
            else:
                if wh.get("wiki_thumb"):
                    photos.append({
                        "thumb_url": wh["wiki_thumb"],
                        "caption": pl["city"],
                        "credit": "Wikimedia Commons",
                        "license": "CC",
                        "commons_url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(wh.get('wiki_title', pl['city']).replace(' ', '_'))}",
                    })

            return k, {
                "wikidata_id": qid,
                "wiki_title": wh.get("wiki_title") or "",
                "region_label_wd": _entity_label(p_ent) or pl.get("region_name", ""),
                "population_wd": _claim_latest_population(ent),
                "climate": climate_label,
                "council_url": council_url,
                "region_portal_url": region_portal_url,
                "region_portal_label": region_portal_label,
                "wikivoyage_title": wv_title,
                "summary": summary,
                "summary_source": summary_source,
                "photos": photos,
                "video": video,
                "cached_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(6, workers))) as pool:
            for k, rec in pool.map(_enrich_one, all_to_resolve):
                enrichment_cache[k] = rec

        cache_dir.mkdir(parents=True, exist_ok=True)
        enrichment_cache_path.write_text(
            json.dumps(enrichment_cache, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"[Enrich] Saved {len(enrichment_cache)} cached places to {enrichment_cache_path}.")

    if not offline:
        gb_queries: list[tuple[str, str]] = []
        seen_gb: set[str] = set()
        for key in loc_keys:
            loc = locations[key]
            _, commuters = geo_results[key]
            ec = enrichment_cache.get(key) or {}
            cc = loc["cc"]
            geo_reg = loc.get("region_name") or ""
            wd_reg = ec.get("region_label_wd") or ""
            host_reg = wd_reg if (cc == "GB" and wd_reg and geo_reg.lower() in ("", "england", "scotland", "wales", "northern ireland")) else (geo_reg or wd_reg)
            if cc == "GB":
                ck = _rm_cache_key(loc["city"], host_reg)
                if ck not in seen_gb and ck not in rm_cache:
                    seen_gb.add(ck)
                    gb_queries.append((loc["city"], host_reg))
            for ct in commuters:
                ct_cc = ct.get("country_code") or cc
                if ct_cc == "GB":
                    cec = enrichment_cache.get(ct["key"]) or {}
                    ct_reg = cec.get("region_label_wd") or ct.get("region_name") or host_reg
                    ck = _rm_cache_key(ct["name"], ct_reg)
                    if ck not in seen_gb and ck not in rm_cache:
                        seen_gb.add(ck)
                        gb_queries.append((ct["name"], ct_reg))
        if gb_queries:
            print(f"[Rightmove] Resolving {len(gb_queries)} UK locations to exact Rightmove REGION IDs...")
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(6, workers))) as pool:
                list(pool.map(lambda item: resolve_rightmove_location_id(item[0], item[1], rm_cache=rm_cache, offline=False), gb_queries))
            cache_dir.mkdir(parents=True, exist_ok=True)
            rm_cache_path.write_text(json.dumps(rm_cache, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            matched_rm = sum(1 for v in rm_cache.values() if v)
            print(f"[Rightmove] Cached {matched_rm}/{len(rm_cache)} exact UK Rightmove location IDs.")

    regions_out: dict[str, Any] = {}
    total_commuters = 0

    for key in loc_keys:
        loc = locations[key]
        host_geo, commuters = geo_results[key]
        ec = enrichment_cache.get(key) or {}
        cc = loc["cc"]
        geo_reg = loc.get("region_name") or ""
        wd_reg = ec.get("region_label_wd") or ""
        if cc == "GB" and wd_reg and geo_reg.lower() in ("", "england", "scotland", "wales", "northern ireland"):
            region_name = wd_reg
        else:
            region_name = geo_reg or wd_reg

        pop = ec.get("population_wd") or (host_geo["population"] if host_geo else None)

        links = build_practical_links(
            loc["city"],
            region_name,
            cc,
            loc["lat"],
            loc["lon"],
            council_url=ec.get("council_url") or "",
            council_label=f"{loc['city']} Official Portal" if ec.get("council_url") else "",
            region_portal_url=ec.get("region_portal_url") or "",
            region_portal_label=ec.get("region_portal_label") or region_name,
            wikivoyage_title=ec.get("wikivoyage_title") or "",
            rightmove_loc_id=resolve_rightmove_location_id(loc["city"], region_name, rm_cache=rm_cache, offline=True) if cc == "GB" else "",
        )

        commuters_out: list[dict[str, Any]] = []
        for ct in commuters:
            cec = enrichment_cache.get(ct["key"]) or {}
            ct_cc = ct.get("country_code") or cc
            ct_reg = (cec.get("region_label_wd") or ct.get("region_name") or region_name) if ct_cc == "GB" else (ct.get("region_name") or region_name)
            ct_links = build_practical_links(
                ct["name"],
                ct_reg,
                ct_cc,
                ct["lat"],
                ct["lon"],
                council_url=cec.get("council_url") or "",
                region_portal_url=cec.get("region_portal_url") or links["region_portal_url"],
                region_portal_label=cec.get("region_portal_label") or links["region_portal_label"],
                wikivoyage_title=cec.get("wikivoyage_title") or "",
                rightmove_loc_id=resolve_rightmove_location_id(ct["name"], ct_reg, rm_cache=rm_cache, offline=True) if ct_cc == "GB" else "",
            )
            thumb = (cec.get("photos") or [{}])[0].get("thumb_url", "") if cec.get("photos") else ""
            commuters_out.append({
                "key": ct["key"],
                "name": ct["name"],
                "region_name": ct_reg,
                "country_code": ct_cc,
                "lat": ct["lat"],
                "lon": ct["lon"],
                "distance_miles": ct["distance_miles"],
                "population": cec.get("population_wd") or ct.get("population"),
                "summary": (cec.get("summary") or "")[:300],
                "thumb_url": thumb,
                "council_url": ct_links["council_url"],
                "wikivoyage_url": ct_links["wikivoyage_url"],
                "street_level_url": ct_links["street_level_url"],
                "rental_url": ct_links["rental_url"],
                "rental_label": ct_links["rental_label"],
                "club_cluster_35mi": compute_club_cluster(ct["lat"], ct["lon"], all_registry_clubs),
                "nearest_airport": find_nearest_airports(ct["lat"], ct["lon"], commercial_airports),
            })
        total_commuters += len(commuters_out)

        profile: dict[str, Any] = {
            "key": key,
            "city": loc["city"],
            "region_name": region_name,
            "country_code": cc,
            "country_name": COUNTRY_NAMES.get(cc, ""),
            "lat": round(loc["lat"], 4),
            "lon": round(loc["lon"], 4),
            "population": pop,
            "climate": ec.get("climate") or "",
            "wikidata_id": ec.get("wikidata_id") or "",
            "summary": ec.get("summary") or "",
            "summary_source": ec.get("summary_source") or "",
            "photos": ec.get("photos") or [],
            "video": ec.get("video"),
            "links": links,
            "migration_baseline": {
                "club_cluster_35mi": compute_club_cluster(loc["lat"], loc["lon"], all_registry_clubs),
                "nearest_airport": find_nearest_airports(loc["lat"], loc["lon"], commercial_airports),
                "oecd_wellbeing": OECD_WELLBEING_BY_COUNTRY.get(cc.upper()),
                "family_policy": FAMILY_POLICY_BY_COUNTRY.get(cc.upper()),
            },
            "commuter_towns": commuters_out,
        }

        if key in overrides:
            profile = apply_region_override(profile, overrides[key])

        regions_out[key] = profile

    stats = {
        "clubs_mapped": len(club_to_region),
        "unique_regions": len(regions_out),
        "with_photos": sum(1 for r in regions_out.values() if r.get("photos")),
        "with_council_url": sum(1 for r in regions_out.values() if (r.get("links") or {}).get("council_url")),
        "with_region_portal": sum(1 for r in regions_out.values() if (r.get("links") or {}).get("region_portal_url")),
        "with_video": sum(1 for r in regions_out.values() if r.get("video")),
        "with_wikivoyage": sum(1 for r in regions_out.values() if (r.get("links") or {}).get("wikivoyage_url")),
        "commuter_towns_total": total_commuters,
        "with_airports": sum(1 for r in regions_out.values() if (r.get("migration_baseline") or {}).get("nearest_airport")),
        "with_oecd_wellbeing": sum(1 for r in regions_out.values() if (r.get("migration_baseline") or {}).get("oecd_wellbeing")),
        "high_density_clusters": sum(1 for r in regions_out.values() if ((r.get("migration_baseline") or {}).get("club_cluster_35mi") or {}).get("tier") == "High Density"),
    }

    payload = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": stats,
        "club_to_region": club_to_region,
        "regions": regions_out,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Build zero-cost regional lifestyle & commuter-town profiles for all clubs.")
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--overrides", type=Path, default=DEFAULT_OVERRIDES)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--offline", action="store_true", help="Build strictly from local cache + GeoNames without network calls.")
    ap.add_argument("--limit", type=int, default=0, help="Process only the first N unique cities (useful for smoke tests).")
    ap.add_argument("--skip-commuter-enrichment", action="store_true", help="Skip Wikimedia calls for commuter towns (GeoNames coords/links still included).")
    ap.add_argument("--force-refresh", action="store_true", help="Ignore region_enrichment_cache.json and re-fetch.")
    ap.add_argument("--workers", type=int, default=4, help="Concurrent Wikimedia/YouTube media fetch workers (default: 4).")
    args = ap.parse_args()

    payload = build_region_profiles(
        registry_path=args.registry,
        opps_path=args.opps,
        overrides_path=args.overrides,
        out_path=args.out,
        cache_dir=args.cache_dir,
        offline=args.offline,
        limit=args.limit,
        skip_commuter_enrichment=args.skip_commuter_enrichment,
        force_refresh=args.force_refresh,
        workers=args.workers,
    )
    st = payload["stats"]
    print(f"[Region Profiles] Exported {args.out}")
    print(f"  Clubs mapped       : {st['clubs_mapped']} -> {st['unique_regions']} unique cities")
    print(f"  Photos             : {st['with_photos']}/{st['unique_regions']}")
    print(f"  City Council URLs  : {st['with_council_url']}/{st['unique_regions']}")
    print(f"  Region Portals     : {st['with_region_portal']}/{st['unique_regions']}")
    print(f"  Official Videos    : {st['with_video']}/{st['unique_regions']}")
    print(f"  Wikivoyage Guides  : {st['with_wikivoyage']}/{st['unique_regions']}")
    print(f"  Commuter Towns     : {st['commuter_towns_total']} linked across rings")
    print(f"  Airports Mapped    : {st['with_airports']}/{st['unique_regions']} | OECD: {st['with_oecd_wellbeing']}/{st['unique_regions']} | High-Density Clusters: {st['high_density_clusters']}")


if __name__ == "__main__":
    main()
