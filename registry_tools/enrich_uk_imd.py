#!/usr/bin/env python3
"""
Global Scouting Radar -- Deep Domestic Layer (UK: MHCLG IoD 2025 Neighbourhood IMD)
===================================================================================
Enriches every UK (`GB`) host city AND commuter town inside
`data/region_profiles.json` with neighbourhood-level Indices of Multiple
Deprivation context using free, official UK government open datasets (zero API keys):

  1. MHCLG English Indices of Deprivation 2025 (IoD25 File 7 CSV, 33,755 LSOA
     2021 areas) auto-discovered from GOV.UK and cached in `data/cache/`.
  2. ONS LSOA (December 2021) centroids fetched attribute-only (`returnGeometry=false`)
     from ONS Open Geography ArcGIS REST and cached in `data/cache/lsoa2021_centroids.csv`.
  3. Spatial aggregation per English host city & commuter town (3.5 mi radius,
     expanding to 5.0 mi if < 12 LSOAs): Median Decile (1-10), % Least Deprived
     (D7-10), % Most Deprived (D1-2), and domain medians (Crime, Living Env,
     Education, Housing Access, Health, Income).
  4. Graceful national context & map links for Scotland (SIMD 2020) and Wales (WIMD 2025).

Usage:
  python registry_tools/enrich_uk_imd.py
  python registry_tools/enrich_uk_imd.py --offline
  python registry_tools/enrich_uk_imd.py --force-refresh
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILES = ROOT / "data" / "region_profiles.json"
DEFAULT_CACHE_DIR = ROOT / "data" / "cache"

USER_AGENT = (
    "GlobalScoutingRadar/1.0 "
    "(https://github.com/savalionofficial-Code/global-scouting-radar; UK open IMD enricher)"
)

IOD25_PAGE_URL = "https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025"
IOD19_PAGE_URL = "https://www.gov.uk/government/statistics/english-indices-of-deprivation-2019"
LOCAL_DEPRIVATION_EXPLORER_URL = "https://deprivation.communities.gov.uk/"

ONS_LSOA21_SERVICES = [
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Lower_layer_Super_Output_Areas_December_2021_Boundaries_EW_BGC_V5/FeatureServer/0/query",
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Lower_layer_Super_Output_Areas_December_2021_Boundaries_EW_BSC_V4/FeatureServer/0/query",
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/LLSOA_Dec_2021_PWC_for_England_and_Wales_2022/FeatureServer/0/query",
]

SCOTLAND_HINTS = {
    "scotland", "glasgow", "edinburgh", "aberdeen", "dundee", "falkirk", "paisley",
    "motherwell", "livingston", "kilmarnock", "perth", "inverness", "stirling",
    "hamilton", "ayr", "cumbernauld", "dunfermline", "kirkcaldy", "east kilbride",
    "coatbridge", "greenock", "midlothian", "lanarkshire", "renfrewshire", "fife",
}

WALES_HINTS = {
    "wales", "cardiff", "swansea", "newport", "wrexham", "barry", "bridgend",
    "neath", "port talbot", "cwmbran", "merthyr tydfil", "caerphilly", "pontypridd",
    "llanelli", "bangor", "rhyl", "colwyn bay", "glamorgan", "gwent", "clwyd",
}


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def osgb36_to_wgs84(easting: float, northing: float) -> tuple[float, float]:
    a = 6377563.396
    b = 6356256.909
    f0 = 0.9996012717
    lat0 = math.radians(49.0)
    lon0 = math.radians(-2.0)
    n0 = -100000.0
    e0 = 400000.0
    e2 = 1.0 - (b * b) / (a * a)
    n = (a - b) / (a + b)
    n2 = n * n
    n3 = n * n * n

    lat = lat0
    m = 0.0
    for _ in range(12):
        lat = (northing - n0 - m) / (a * f0) + lat
        ma = (1.0 + n + (5.0 / 4.0) * n2 + (5.0 / 4.0) * n3) * (lat - lat0)
        mb = (3.0 * n + 3.0 * n2 + (21.0 / 8.0) * n3) * math.sin(lat - lat0) * math.cos(lat + lat0)
        mc = ((15.0 / 8.0) * n2 + (15.0 / 8.0) * n3) * math.sin(2.0 * (lat - lat0)) * math.cos(2.0 * (lat + lat0))
        md = (35.0 / 24.0) * n3 * math.sin(3.0 * (lat - lat0)) * math.cos(3.0 * (lat + lat0))
        m = b * f0 * (ma - mb + mc - md)
        if abs(northing - n0 - m) < 1e-5:
            break

    cos_lat = math.cos(lat)
    sin_lat = math.sin(lat)
    nu = a * f0 / math.sqrt(1.0 - e2 * sin_lat * sin_lat)
    rho = a * f0 * (1.0 - e2) / ((1.0 - e2 * sin_lat * sin_lat) ** 1.5)
    eta2 = nu / rho - 1.0

    tan_lat = math.tan(lat)
    tan2 = tan_lat * tan_lat
    tan4 = tan2 * tan2
    tan6 = tan4 * tan2
    sec_lat = 1.0 / cos_lat
    nu3 = nu ** 3
    nu5 = nu ** 5
    nu7 = nu ** 7

    vii = tan_lat / (2.0 * rho * nu)
    viii = tan_lat / (24.0 * rho * nu3) * (5.0 + 3.0 * tan2 + eta2 - 9.0 * tan2 * eta2)
    ix = tan_lat / (720.0 * rho * nu5) * (61.0 + 90.0 * tan2 + 45.0 * tan4)
    x = sec_lat / nu
    xi = sec_lat / (6.0 * nu3) * (nu / rho + 2.0 * tan2)
    xii = sec_lat / (120.0 * nu5) * (5.0 + 28.0 * tan2 + 24.0 * tan4)
    xiia = sec_lat / (5040.0 * nu7) * (61.0 + 662.0 * tan2 + 1320.0 * tan4 + 720.0 * tan6)

    de = easting - e0
    lat_osgb = lat - vii * (de ** 2) + viii * (de ** 4) - ix * (de ** 6)
    lon_osgb = lon0 + x * de - xi * (de ** 3) + xii * (de ** 5) - xiia * (de ** 7)

    sin_p, cos_p = math.sin(lat_osgb), math.cos(lat_osgb)
    sin_l, cos_l = math.sin(lon_osgb), math.cos(lon_osgb)
    nu_h = a / math.sqrt(1.0 - e2 * sin_p * sin_p)
    x1 = nu_h * cos_p * cos_l
    y1 = nu_h * cos_p * sin_l
    z1 = (1.0 - e2) * nu_h * sin_p

    tx, ty, tz = 446.448, -125.157, 542.060
    s = -20.4894e-6
    rx = math.radians(0.1502 / 3600.0)
    ry = math.radians(0.2470 / 3600.0)
    rz = math.radians(0.8421 / 3600.0)

    x2 = tx + (1.0 + s) * x1 - rz * y1 + ry * z1
    y2 = ty + rz * x1 + (1.0 + s) * y1 - rx * z1
    z2 = tz - ry * x1 + rx * y1 + (1.0 + s) * z1

    a2 = 6378137.0
    b2 = 6356752.3141
    e2_w = 1.0 - (b2 * b2) / (a2 * a2)
    p = math.hypot(x2, y2)
    lat_w = math.atan2(z2, p * (1.0 - e2_w))
    for _ in range(10):
        nu_w = a2 / math.sqrt(1.0 - e2_w * (math.sin(lat_w) ** 2))
        lat_w = math.atan2(z2 + e2_w * nu_w * math.sin(lat_w), p)
    lon_w = math.atan2(y2, x2)
    return round(math.degrees(lat_w), 5), round(math.degrees(lon_w), 5)


def http_get_bytes(url: str, timeout: int = 45, retries: int = 2) -> bytes | None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/csv, text/html, */*",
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


def _is_cache_fresh(path: Path, max_age_days: int = 90) -> bool:
    if not path.exists() or path.stat().st_size < 100_000:
        return False
    return (time.time() - path.stat().st_mtime) < (max_age_days * 86400)


def ensure_imd_file7_csv(cache_dir: Path, *, offline: bool = False, force_refresh: bool = False) -> tuple[Path | None, str]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_25 = cache_dir / "imd2025_file7.csv"
    if not force_refresh and _is_cache_fresh(out_25, max_age_days=120):
        return out_25, "2025"
    if offline:
        return (out_25, "2025") if out_25.exists() else (None, "")

    for release_year, page_url, target_path in (
        ("2025", IOD25_PAGE_URL, out_25),
        ("2019", IOD19_PAGE_URL, cache_dir / "imd2019_file7.csv"),
    ):
        print(f"[UK IMD] Discovering IoD {release_year} File 7 CSV from GOV.UK ...")
        html_bytes = http_get_bytes(page_url, timeout=30, retries=2)
        if not html_bytes:
            continue
        html = html_bytes.decode("utf-8", errors="ignore")
        csv_urls = re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^\s"\'<>]+\.csv', html, flags=re.I)
        ranked_urls = sorted(
            dict.fromkeys(csv_urls),
            key=lambda u: (0 if ("file_7" in u.lower() or "file7" in u.lower() or "all_ranks" in u.lower()) else 1, len(u)),
        )
        for u in ranked_urls[:4]:
            print(f"[UK IMD] Downloading {u.rsplit('/', 1)[-1]} ...")
            blob = http_get_bytes(u, timeout=60, retries=1)
            if blob and len(blob) > 1_000_000 and b"LSOA" in blob[:4096]:
                target_path.write_bytes(blob)
                print(f"[UK IMD] Cached {target_path.name} ({target_path.stat().st_size:,} bytes, IoD {release_year}).")
                return target_path, release_year

    return (out_25, "2025") if out_25.exists() else (None, "")


def ensure_lsoa21_centroids_csv(cache_dir: Path, *, offline: bool = False, force_refresh: bool = False) -> Path | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / "lsoa2021_centroids.csv"
    if not force_refresh and _is_cache_fresh(out_path, max_age_days=180):
        return out_path
    if offline:
        return out_path if out_path.exists() else None

    for base_url in ONS_LSOA21_SERVICES:
        rows: list[tuple[str, float, float]] = []
        offset = 0
        page_size = 2000
        svc_name = base_url.split("/services/")[1].split("/FeatureServer")[0]
        print(f"[ONS LSOA21] Fetching English LSOA 2021 centroids from {svc_name} ...")

        ok = True
        while True:
            params = urllib.parse.urlencode({
                "where": "LSOA21CD LIKE 'E01%'",
                "outFields": "LSOA21CD,LAT,LONG,BNG_E,BNG_N",
                "returnGeometry": "false",
                "f": "json",
                "resultOffset": str(offset),
                "resultRecordCount": str(page_size),
                "orderByFields": "LSOA21CD",
            })
            blob = http_get_bytes(f"{base_url}?{params}", timeout=30, retries=2)
            if not blob:
                ok = False
                break
            try:
                data = json.loads(blob.decode("utf-8", errors="ignore"))
            except Exception:
                ok = False
                break
            if "error" in data or not isinstance(data.get("features"), list):
                ok = False
                break

            feats = data["features"]
            if not feats:
                break

            for feat in feats:
                attrs = feat.get("attributes") or {}
                code = str(attrs.get("LSOA21CD") or "").strip().upper()
                if not code.startswith("E01"):
                    continue
                lat_v = attrs.get("LAT")
                lon_v = attrs.get("LONG")
                if isinstance(lat_v, (int, float)) and isinstance(lon_v, (int, float)) and -10.0 <= lon_v <= 3.0 and 49.0 <= lat_v <= 61.0:
                    rows.append((code, round(float(lat_v), 5), round(float(lon_v), 5)))
                else:
                    be = attrs.get("BNG_E")
                    bn = attrs.get("BNG_N")
                    if isinstance(be, (int, float)) and isinstance(bn, (int, float)) and be > 0 and bn > 0:
                        la, lo = osgb36_to_wgs84(float(be), float(bn))
                        rows.append((code, la, lo))

            offset += len(feats)
            if not data.get("exceededTransferLimit") and len(feats) < page_size:
                break
            if offset > 50000:
                break

        if ok and len(rows) >= 30000:
            with out_path.open("w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["lsoa_code", "lat", "lon"])
                w.writerows(rows)
            print(f"[ONS LSOA21] Cached {len(rows):,} English LSOA centroids to {out_path.name}.")
            return out_path

    print("[ONS LSOA21 WARN] Could not download LSOA 2021 centroids from ONS ArcGIS REST.")
    return out_path if out_path.exists() else None


def _norm_col(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").lstrip("\ufeff").strip().lower())


def _find_col(cols: dict[str, str], *must_have: str, exclude: tuple[str, ...] = ()) -> str | None:
    for norm, orig in cols.items():
        if all(tok in norm for tok in must_have) and not any(ex in norm for ex in exclude):
            return orig
    return None


def _to_int_decile(raw: str | None) -> int | None:
    if not raw:
        return None
    s = raw.strip().replace(",", "")
    try:
        v = int(float(s))
        return v if 1 <= v <= 10 else None
    except ValueError:
        return None


def load_lsoa_centroids(path: Path | None) -> dict[str, tuple[float, float]]:
    out: dict[str, tuple[float, float]] = {}
    if not path or not path.exists():
        return out
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            code = (row.get("lsoa_code") or "").strip().upper()
            try:
                lat = float(row["lat"])
                lon = float(row["lon"])
            except (ValueError, KeyError, TypeError):
                continue
            if code:
                out[code] = (lat, lon)
    return out


def load_imd_records(imd_csv: Path | None, centroids: dict[str, tuple[float, float]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not imd_csv or not imd_csv.exists() or not centroids:
        return records

    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with imd_csv.open("r", encoding=enc, errors="replace", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames:
                    return records
                col_map = {_norm_col(f): f for f in reader.fieldnames if f}

                c_code = _find_col(col_map, "lsoa", "code")
                c_imd = _find_col(col_map, "index of multiple deprivation", "decile")
                c_crime = _find_col(col_map, "crime", "decile")
                c_env = _find_col(col_map, "living environment", "decile", exclude=("sub-domain", "indoors", "outdoors"))
                c_edu = _find_col(col_map, "education", "decile", exclude=("sub-domain", "children", "adult"))
                c_hous = _find_col(col_map, "barriers to housing", "decile", exclude=("sub-domain", "geographical", "wider"))
                c_hlth = _find_col(col_map, "health", "decile")
                c_inc = _find_col(col_map, "income", "decile", exclude=("children", "older", "idaci", "idaopi"))

                if not c_code or not c_imd:
                    return records

                for row in reader:
                    code = (row.get(c_code) or "").strip().upper()
                    coords = centroids.get(code)
                    if not coords:
                        continue
                    imd_d = _to_int_decile(row.get(c_imd))
                    if imd_d is None:
                        continue
                    records.append({
                        "code": code,
                        "lat": coords[0],
                        "lon": coords[1],
                        "imd": imd_d,
                        "crime": _to_int_decile(row.get(c_crime)) if c_crime else None,
                        "living_env": _to_int_decile(row.get(c_env)) if c_env else None,
                        "education": _to_int_decile(row.get(c_edu)) if c_edu else None,
                        "housing_services": _to_int_decile(row.get(c_hous)) if c_hous else None,
                        "health": _to_int_decile(row.get(c_hlth)) if c_hlth else None,
                        "income": _to_int_decile(row.get(c_inc)) if c_inc else None,
                    })
            break
        except UnicodeDecodeError:
            continue
    return records


def build_spatial_grid(records: list[dict[str, Any]], cell_deg: float = 0.1) -> dict[tuple[int, int], list[dict[str, Any]]]:
    grid: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for rec in records:
        key = (int(math.floor(rec["lat"] / cell_deg)), int(math.floor(rec["lon"] / cell_deg)))
        grid.setdefault(key, []).append(rec)
    return grid


def _detect_devolved_nation(city: str, region_name: str, lat: float, lon: float) -> str:
    hay = f"{city} {region_name}".lower()
    if any(k in hay for k in SCOTLAND_HINTS) or lat >= 55.35:
        return "scotland"
    if any(k in hay for k in WALES_HINTS) or (51.35 <= lat <= 53.45 and lon <= -3.15):
        return "wales"
    return "england"


def _median_decile(vals: list[int | None]) -> int | None:
    clean = [v for v in vals if isinstance(v, int)]
    if not clean:
        return None
    return int(round(statistics.median(clean)))


def _band_label(med: int) -> str:
    if med >= 8:
        return "Low Deprivation"
    if med >= 6:
        return "Above Average"
    if med >= 4:
        return "Mixed / Balanced"
    return "Higher Deprivation"


def summarize_imd_near(
    city: str,
    region_name: str,
    lat: float,
    lon: float,
    grid: dict[tuple[int, int], list[dict[str, Any]]],
    *,
    release_year: str = "2025",
    cell_deg: float = 0.1,
) -> dict[str, Any]:
    def _query(radius_mi: float) -> list[dict[str, Any]]:
        lat_cells = int(math.ceil((radius_mi / 69.0) / cell_deg)) + 1
        lon_cells = int(math.ceil((radius_mi / (69.0 * max(0.3, math.cos(math.radians(lat))))) / cell_deg)) + 1
        cy = int(math.floor(lat / cell_deg))
        cx = int(math.floor(lon / cell_deg))
        hits: list[dict[str, Any]] = []
        for dy in range(-lat_cells, lat_cells + 1):
            for dx in range(-lon_cells, lon_cells + 1):
                for rec in grid.get((cy + dy, cx + dx), ()):
                    if haversine_miles(lat, lon, rec["lat"], rec["lon"]) <= radius_mi:
                        hits.append(rec)
        return hits

    used_radius = 3.5
    nearby = _query(3.5)
    if len(nearby) < 12:
        used_radius = 5.0
        nearby = _query(5.0)

    if not nearby:
        nation = _detect_devolved_nation(city, region_name, lat, lon)
        if nation == "scotland":
            return {
                "country_framework": "Scotland (SIMD 2020)",
                "lsoas_analyzed": 0,
                "note": "Scotland uses the Scottish Index of Multiple Deprivation (6,976 data zones; separate national scale).",
                "explorer_url": "https://simd.scot/",
                "explorer_label": "Official SIMD Map",
            }
        if nation == "wales":
            return {
                "country_framework": "Wales (WIMD 2025)",
                "lsoas_analyzed": 0,
                "note": "Wales uses the Welsh Index of Multiple Deprivation (1,939 LSOAs; separate national scale).",
                "explorer_url": "https://datamap.gov.wales/",
                "explorer_label": "DataMapWales WIMD",
            }
        return {
            "country_framework": f"England (MHCLG IoD {release_year or '2025'})",
            "lsoas_analyzed": 0,
            "explorer_url": LOCAL_DEPRIVATION_EXPLORER_URL,
            "explorer_label": "GOV.UK Deprivation Explorer",
        }

    n = len(nearby)
    med = _median_decile([r["imd"] for r in nearby]) or 5
    least_pct = round((sum(1 for r in nearby if r["imd"] >= 7) / n) * 100)
    most_pct = round((sum(1 for r in nearby if r["imd"] <= 2) / n) * 100)

    domains = {
        "crime": _median_decile([r["crime"] for r in nearby]),
        "living_env": _median_decile([r["living_env"] for r in nearby]),
        "education": _median_decile([r["education"] for r in nearby]),
        "housing_services": _median_decile([r["housing_services"] for r in nearby]),
        "health": _median_decile([r["health"] for r in nearby]),
        "income": _median_decile([r["income"] for r in nearby]),
    }

    return {
        "country_framework": f"England (MHCLG IoD {release_year or '2025'})",
        "radius_miles": used_radius,
        "lsoas_analyzed": n,
        "median_decile": med,
        "profile_band": _band_label(med),
        "least_deprived_pct": least_pct,
        "most_deprived_pct": most_pct,
        "domains": domains,
        "explorer_url": LOCAL_DEPRIVATION_EXPLORER_URL,
        "explorer_label": "GOV.UK Deprivation Explorer",
    }


def enrich_profiles_with_uk_imd(
    *,
    profiles_path: Path,
    cache_dir: Path,
    offline: bool = False,
    force_refresh: bool = False,
) -> dict[str, int]:
    if not profiles_path.exists():
        raise SystemExit(f"{profiles_path} not found -- run build_region_profiles.py first.")

    imd_csv, rel_year = ensure_imd_file7_csv(cache_dir, offline=offline, force_refresh=force_refresh)
    centroids_csv = ensure_lsoa21_centroids_csv(cache_dir, offline=offline, force_refresh=force_refresh)

    centroids = load_lsoa_centroids(centroids_csv)
    records = load_imd_records(imd_csv, centroids)
    grid = build_spatial_grid(records)
    print(f"[UK IMD] Loaded {len(records):,} English LSOA IoD {rel_year or '2025'} records ({len(centroids):,} ONS centroids).")

    payload = json.loads(profiles_path.read_text(encoding="utf-8"))
    regions = payload.get("regions") or {}

    host_gb = 0
    host_rated = 0
    town_gb = 0
    town_rated = 0

    for r in regions.values():
        if not isinstance(r, dict):
            continue
        if str(r.get("country_code") or "").upper() == "GB":
            lat, lon = r.get("lat"), r.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                imd = summarize_imd_near(
                    str(r.get("city") or ""),
                    str(r.get("region_name") or ""),
                    float(lat),
                    float(lon),
                    grid,
                    release_year=rel_year or "2025",
                )
                r["domestic_imd"] = imd
                host_gb += 1
                if imd.get("lsoas_analyzed", 0) > 0:
                    host_rated += 1

        for ct in r.get("commuter_towns") or []:
            if not isinstance(ct, dict):
                continue
            ct_cc = str(ct.get("country_code") or r.get("country_code") or "").upper()
            if ct_cc != "GB":
                continue
            lat, lon = ct.get("lat"), ct.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                imd = summarize_imd_near(
                    str(ct.get("name") or ""),
                    str(ct.get("region_name") or r.get("region_name") or ""),
                    float(lat),
                    float(lon),
                    grid,
                    release_year=rel_year or "2025",
                )
                ct["domestic_imd"] = imd
                town_gb += 1
                if imd.get("lsoas_analyzed", 0) > 0:
                    town_rated += 1

    stats = payload.setdefault("stats", {})
    stats["uk_hosts_with_imd"] = host_rated
    stats["uk_commuters_with_imd"] = town_rated
    stats["uk_imd_lsoas_indexed"] = len(records)
    payload["generated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    profiles_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "lsoas_indexed": len(records),
        "host_gb_total": host_gb,
        "host_england_rated": host_rated,
        "town_gb_total": town_gb,
        "town_england_rated": town_rated,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Enrich UK host cities & commuter towns in region_profiles.json with MHCLG IoD 2025 IMD.")
    ap.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--offline", action="store_true", help="Use only already-cached IoD25 & LSOA centroid CSVs in data/cache/.")
    ap.add_argument("--force-refresh", action="store_true", help="Re-download fresh IoD25 File 7 & ONS LSOA centroids.")
    args = ap.parse_args()

    res = enrich_profiles_with_uk_imd(
        profiles_path=args.profiles,
        cache_dir=args.cache_dir,
        offline=args.offline,
        force_refresh=args.force_refresh,
    )
    print(f"[UK IMD] Updated {args.profiles}")
    print(f"  UK Host Cities     : {res['host_england_rated']}/{res['host_gb_total']} England IoD25 + Scotland/Wales national links")
    print(f"  UK Commuter Towns  : {res['town_england_rated']}/{res['town_gb_total']} England IoD25 + Scotland/Wales national links")


if __name__ == "__main__":
    main()
