#!/usr/bin/env python3
"""
Global Scouting Radar -- Deep Domestic Layer (UK: DfE GIAS + Ofsted Schools)
=============================================================================
Enriches every UK (`GB`) host city AND commuter town inside
`data/region_profiles.json` with local state-funded school inspection metrics
from free, official UK government open datasets (zero API keys):

  1. DfE GIAS (`edubasealldata{YYYYMMDD}.csv`) -> open Primary, Secondary &
     All-through schools with OSGB36 Easting/Northing converted to exact WGS84.
  2. Ofsted Monthly Management Information (`latest inspections` CSV) -> joined
     on URN, supporting BOTH Nov 2025+ Renewed Report Card grades AND legacy
     OEIF inspections.
  3. Graceful national inspection links for Scotland (Education Scotland) and
     Wales (Estyn).

Usage:
  python registry_tools/enrich_uk_schools.py
  python registry_tools/enrich_uk_schools.py --offline
  python registry_tools/enrich_uk_schools.py --force-refresh
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROFILES = ROOT / "data" / "region_profiles.json"
DEFAULT_CACHE_DIR = ROOT / "data" / "cache"

USER_AGENT = (
    "GlobalScoutingRadar/1.0 "
    "(https://github.com/savalionofficial-Code/global-scouting-radar; UK open education enricher)"
)

GIAS_URL_TEMPLATE = "https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata{ymd}.csv"
OFSTED_DATASET_PAGE = "https://www.gov.uk/government/statistical-data-sets/monthly-management-information-ofsteds-school-inspections-outcomes"
GOVUK_PERF_URL = "https://www.find-school-performance-data.service.gov.uk/"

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

REPORT_CARD_GRADES: dict[str, float] = {
    "exceptional": 4.0,
    "strong standard": 3.5,
    "strong": 3.5,
    "expected standard": 3.0,
    "expected": 3.0,
    "needs attention": 2.0,
    "urgent improvement": 1.0,
}

OEIF_GRADES: dict[str, float] = {
    "1": 4.0,
    "outstanding": 4.0,
    "2": 3.0,
    "good": 3.0,
    "3": 2.0,
    "requires improvement": 2.0,
    "4": 1.0,
    "inadequate": 1.0,
    "serious weaknesses": 1.0,
    "special measures": 1.0,
}


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def osgb36_to_wgs84(easting: float, northing: float) -> tuple[float, float]:
    """Convert British National Grid (OSGB36) to WGS84 (lat, lon) within ~5m."""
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
            "Accept": "text/csv, text/html, application/octet-stream, */*",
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


def _is_cache_fresh(path: Path, max_age_days: int = 14) -> bool:
    if not path.exists() or path.stat().st_size < 10_000:
        return False
    return (time.time() - path.stat().st_mtime) < (max_age_days * 86400)


def ensure_gias_csv(cache_dir: Path, *, offline: bool = False, force_refresh: bool = False) -> Path | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / "gias_schools.csv"
    if not force_refresh and _is_cache_fresh(out_path, max_age_days=14):
        return out_path
    if offline:
        return out_path if out_path.exists() else None

    today = datetime.now(timezone.utc).date()
    for delta in range(0, 8):
        ymd = (today - timedelta(days=delta)).strftime("%Y%m%d")
        url = GIAS_URL_TEMPLATE.format(ymd=ymd)
        print(f"[DfE GIAS] Trying {url} ...")
        blob = http_get_bytes(url, timeout=60, retries=1)
        if blob and len(blob) > 1_000_000 and b"URN" in blob[:2048]:
            out_path.write_bytes(blob)
            print(f"[DfE GIAS] Cached {out_path.name} ({out_path.stat().st_size:,} bytes, date={ymd}).")
            return out_path
    print("[DfE GIAS WARN] Could not download latest GIAS CSV.")
    return out_path if out_path.exists() else None


def ensure_ofsted_csv(cache_dir: Path, *, offline: bool = False, force_refresh: bool = False) -> Path | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / "ofsted_latest.csv"
    if not force_refresh and _is_cache_fresh(out_path, max_age_days=21):
        return out_path
    if offline:
        return out_path if out_path.exists() else None

    print("[Ofsted] Discovering latest monthly inspections CSV from GOV.UK ...")
    html_bytes = http_get_bytes(OFSTED_DATASET_PAGE, timeout=30, retries=2)
    if not html_bytes:
        print("[Ofsted WARN] Could not reach GOV.UK Ofsted dataset page.")
        return out_path if out_path.exists() else None

    html = html_bytes.decode("utf-8", errors="ignore")
    csv_urls = re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^\s"\'<>]+\.csv', html, flags=re.I)
    latest_urls = [u for u in csv_urls if "latest_inspections" in u.lower() and "all_inspections" not in u.lower()]
    if not latest_urls:
        latest_urls = [u for u in csv_urls if "latest" in u.lower()]

    for csv_url in latest_urls[:3]:
        print(f"[Ofsted] Downloading {csv_url.rsplit('/', 1)[-1]} ...")
        blob = http_get_bytes(csv_url, timeout=60, retries=1)
        if blob and len(blob) > 500_000 and b"URN" in blob[:4096]:
            out_path.write_bytes(blob)
            print(f"[Ofsted] Cached {out_path.name} ({out_path.stat().st_size:,} bytes).")
            return out_path

    print("[Ofsted WARN] Could not download Ofsted CSV; falling back to GIAS ratings where available.")
    return out_path if out_path.exists() else None


def _norm_col(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").lstrip("\ufeff").strip().lower())


def parse_ofsted_row_score(row_lc: dict[str, str]) -> tuple[float | None, str, str]:
    rc_cols = (
        "inclusion",
        "curriculum and teaching",
        "achievement",
        "attendance and behaviour",
        "personal development and wellbeing",
        "leadership and governance",
    )
    rc_vals: list[float] = []
    for col in rc_cols:
        raw = (row_lc.get(col) or "").strip().lower()
        if raw in REPORT_CARD_GRADES:
            rc_vals.append(REPORT_CARD_GRADES[raw])

    if rc_vals:
        sg = (row_lc.get("safeguarding standards") or "").strip().lower()
        if sg == "not met":
            return 1.0, "Safeguarding Not Met", "Report Card"
        mean_rc = sum(rc_vals) / len(rc_vals)
        if mean_rc >= 3.8:
            lbl = "Exceptional"
        elif mean_rc >= 3.35:
            lbl = "Strong"
        elif mean_rc >= 2.85:
            lbl = "Expected"
        elif mean_rc >= 1.8:
            lbl = "Needs Attention"
        else:
            lbl = "Urgent Improvement"
        return round(mean_rc, 2), lbl, "Report Card"

    oe_raw = (row_lc.get("overall effectiveness") or "").strip().lower()
    if oe_raw in OEIF_GRADES:
        sc = OEIF_GRADES[oe_raw]
        lbl = "Outstanding" if sc >= 3.8 else ("Good" if sc >= 2.8 else ("Requires Imp." if sc >= 1.8 else "Inadequate"))
        return sc, lbl, "OEIF"

    oeif_sub_cols = (
        "quality of education",
        "behaviour and attitudes",
        "personal development",
        "effectiveness of leadership and management",
    )
    sub_vals: list[float] = []
    for col in oeif_sub_cols:
        raw = (row_lc.get(col) or "").strip().lower()
        if raw in OEIF_GRADES:
            sub_vals.append(OEIF_GRADES[raw])
    if sub_vals:
        mean_sub = sum(sub_vals) / len(sub_vals)
        lbl = "Outstanding" if mean_sub >= 3.75 else ("Good" if mean_sub >= 2.85 else ("Requires Imp." if mean_sub >= 1.8 else "Inadequate"))
        return round(mean_sub, 2), lbl, "OEIF Sub"

    for col, val in row_lc.items():
        if "overall outcome" in col and val:
            vl = val.lower()
            if "remains outstanding" in vl:
                return 4.0, "Outstanding", "Ofsted S8"
            if "remains good" in vl:
                return 3.0, "Good", "Ofsted S8"

    cat_concern = (row_lc.get("category of concern") or "").strip().lower()
    if cat_concern in ("sm", "sw", "special measures", "serious weaknesses"):
        return 1.0, "Inadequate", "OEIF"

    return None, "", ""


def load_ofsted_index(path: Path | None) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    if not path or not path.exists():
        return index

    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with path.open("r", encoding=enc, errors="replace", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames:
                    return index
                for row in reader:
                    row_lc = {_norm_col(k): (v or "").strip() for k, v in row.items() if k}
                    urn = row_lc.get("urn") or ""
                    if not urn or not urn.isdigit():
                        continue
                    score, label, fw = parse_ofsted_row_score(row_lc)
                    web_link = row_lc.get("web link") or f"https://reports.ofsted.gov.uk/provider/21/{urn}"
                    if web_link.startswith("http://"):
                        web_link = "https://" + web_link[7:]
                    index[urn] = {
                        "score": score,
                        "label": label,
                        "framework": fw,
                        "url": web_link,
                    }
            break
        except UnicodeDecodeError:
            continue
    return index


def _classify_phase(phase_raw: str) -> str:
    pl = (phase_raw or "").strip().lower()
    if "primary" in pl or "middle deemed primary" in pl:
        return "Primary"
    if "secondary" in pl or "middle deemed secondary" in pl:
        return "Secondary"
    if "all-through" in pl or "all through" in pl:
        return "All-through"
    return ""


def load_gias_schools(gias_path: Path | None, ofsted_idx: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    schools: list[dict[str, Any]] = []
    if not gias_path or not gias_path.exists():
        return schools

    for enc in ("cp1252", "utf-8-sig", "latin-1"):
        try:
            with gias_path.open("r", encoding=enc, errors="replace", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames:
                    return schools
                for row in reader:
                    row_lc = {_norm_col(k): (v or "").strip() for k, v in row.items() if k}
                    status = row_lc.get("establishmentstatus (name)", "").lower()
                    if not status.startswith("open"):
                        continue

                    phase = _classify_phase(row_lc.get("phaseofeducation (name)", ""))
                    if not phase:
                        continue

                    grp = row_lc.get("establishmenttypegroup (name)", "").lower()
                    if "independent" in grp or "special" in grp:
                        continue

                    urn = row_lc.get("urn", "")
                    name = row_lc.get("establishmentname", "")
                    if not urn or not name:
                        continue

                    try:
                        easting = float(row_lc.get("easting") or "")
                        northing = float(row_lc.get("northing") or "")
                    except ValueError:
                        continue
                    if easting <= 0 or northing <= 0:
                        continue

                    lat, lon = osgb36_to_wgs84(easting, northing)
                    of = ofsted_idx.get(urn)
                    score = of["score"] if of else None
                    rating_lbl = of["label"] if of else ""
                    url = of["url"] if of else f"https://reports.ofsted.gov.uk/provider/21/{urn}"

                    if score is None:
                        g_rat = row_lc.get("ofstedrating (name)", "").strip().lower()
                        if g_rat in OEIF_GRADES:
                            score = OEIF_GRADES[g_rat]
                            rating_lbl = "Outstanding" if score >= 3.8 else ("Good" if score >= 2.8 else ("Requires Imp." if score >= 1.8 else "Inadequate"))

                    schools.append({
                        "urn": urn,
                        "name": name[:68],
                        "phase": phase,
                        "lat": lat,
                        "lon": lon,
                        "score": score,
                        "rating": rating_lbl,
                        "url": url,
                    })
            break
        except UnicodeDecodeError:
            continue
    return schools


def build_spatial_grid(schools: list[dict[str, Any]], cell_deg: float = 0.1) -> dict[tuple[int, int], list[dict[str, Any]]]:
    grid: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for sc in schools:
        key = (int(math.floor(sc["lat"] / cell_deg)), int(math.floor(sc["lon"] / cell_deg)))
        grid.setdefault(key, []).append(sc)
    return grid


def _summarize_phase(items: list[tuple[float, dict[str, Any]]]) -> dict[str, Any]:
    total = len(items)
    rated_list = [s for _, s in items if s["score"] is not None]
    rated = len(rated_list)
    good_plus = sum(1 for s in rated_list if s["score"] >= 3.0)
    top_tier = sum(1 for s in rated_list if s["score"] >= 3.5)
    return {
        "total": total,
        "rated": rated,
        "good_or_better_pct": round((good_plus / rated) * 100) if rated else None,
        "top_tier_count": top_tier,
    }


def _detect_devolved_nation(city: str, region_name: str, lat: float, lon: float) -> str:
    hay = f"{city} {region_name}".lower()
    if any(k in hay for k in SCOTLAND_HINTS) or lat >= 55.35:
        return "scotland"
    if any(k in hay for k in WALES_HINTS) or (51.35 <= lat <= 53.45 and lon <= -3.15):
        return "wales"
    return "england"


def summarize_schools_near(
    city: str,
    region_name: str,
    lat: float,
    lon: float,
    grid: dict[tuple[int, int], list[dict[str, Any]]],
    *,
    cell_deg: float = 0.1,
) -> dict[str, Any]:
    def _query_radius(radius_mi: float) -> list[tuple[float, dict[str, Any]]]:
        lat_cells = int(math.ceil((radius_mi / 69.0) / cell_deg)) + 1
        lon_cells = int(math.ceil((radius_mi / (69.0 * max(0.3, math.cos(math.radians(lat))))) / cell_deg)) + 1
        cy = int(math.floor(lat / cell_deg))
        cx = int(math.floor(lon / cell_deg))
        hits: list[tuple[float, dict[str, Any]]] = []
        for dy in range(-lat_cells, lat_cells + 1):
            for dx in range(-lon_cells, lon_cells + 1):
                for sc in grid.get((cy + dy, cx + dx), ()):
                    d = haversine_miles(lat, lon, sc["lat"], sc["lon"])
                    if d <= radius_mi:
                        hits.append((d, sc))
        return hits

    used_radius = 3.5
    nearby = _query_radius(3.5)
    if len(nearby) < 6:
        used_radius = 5.0
        nearby = _query_radius(5.0)

    if not nearby:
        nation = _detect_devolved_nation(city, region_name, lat, lon)
        if nation == "scotland":
            return {
                "country_framework": "Scotland (Education Scotland)",
                "total_schools": 0,
                "rated_schools": 0,
                "note": "Scottish state schools are inspected by Education Scotland (HMIE) rather than Ofsted.",
                "finder_url": "https://education.gov.scot/inspection-and-review/find-an-inspection-report/",
                "finder_label": "Education Scotland Reports",
            }
        if nation == "wales":
            return {
                "country_framework": "Wales (Estyn)",
                "total_schools": 0,
                "rated_schools": 0,
                "note": "Welsh state schools are inspected by Estyn rather than Ofsted.",
                "finder_url": "https://estyn.gov.wales/inspection-reports",
                "finder_label": "Estyn Inspection Reports",
            }
        return {
            "country_framework": "England (DfE GIAS + Ofsted)",
            "total_schools": 0,
            "rated_schools": 0,
            "finder_url": (
                f"https://reports.ofsted.gov.uk/search?q=&location={urllib.parse.quote_plus(city)}"
                f"&lat={lat:.5f}&lon={lon:.5f}&radius=5&level_1_types=1"
            ),
            "finder_label": "Ofsted Reports (5 mi)",
            "perf_url": GOVUK_PERF_URL,
        }

    prim = [(d, s) for d, s in nearby if s["phase"] in ("Primary", "All-through")]
    sec = [(d, s) for d, s in nearby if s["phase"] in ("Secondary", "All-through")]

    all_rated = [(d, s) for d, s in nearby if s["score"] is not None]
    good_plus = sum(1 for _, s in all_rated if s["score"] >= 3.0)
    top_tier = sum(1 for _, s in all_rated if s["score"] >= 3.5)

    # Highlight up to 3 closest schools rated Good / Expected+ (aiming for Secondary + Primary mix)
    ranked = sorted([(d, s) for d, s in all_rated if s["score"] >= 3.0], key=lambda x: (-x[1]["score"], x[0]))
    top_pick: list[dict[str, Any]] = []
    seen_urns: set[str] = set()

    for want_phase in ("Secondary", "Primary"):
        for d, s in ranked:
            if s["urn"] in seen_urns:
                continue
            if s["phase"] == want_phase:
                seen_urns.add(s["urn"])
                top_pick.append({
                    "name": s["name"],
                    "phase": s["phase"],
                    "rating": s["rating"],
                    "dist_mi": round(d, 1),
                    "url": s["url"],
                })
                break

    for d, s in ranked:
        if len(top_pick) >= 3:
            break
        if s["urn"] in seen_urns:
            continue
        seen_urns.add(s["urn"])
        top_pick.append({
            "name": s["name"],
            "phase": s["phase"],
            "rating": s["rating"],
            "dist_mi": round(d, 1),
            "url": s["url"],
        })

    return {
        "country_framework": "England (DfE GIAS + Ofsted)",
        "radius_miles": used_radius,
        "total_schools": len(nearby),
        "rated_schools": len(all_rated),
        "good_or_better_pct": round((good_plus / len(all_rated)) * 100) if all_rated else None,
        "top_tier_count": top_tier,
        "primary": _summarize_phase(prim),
        "secondary": _summarize_phase(sec),
        "top_schools": top_pick,
        "finder_url": (
            f"https://reports.ofsted.gov.uk/search?q=&location={urllib.parse.quote_plus(city)}"
            f"&lat={lat:.5f}&lon={lon:.5f}&radius=5&level_1_types=1"
        ),
        "finder_label": "Ofsted Reports (5 mi)",
        "perf_url": GOVUK_PERF_URL,
    }


def enrich_profiles_with_uk_schools(
    *,
    profiles_path: Path,
    cache_dir: Path,
    offline: bool = False,
    force_refresh: bool = False,
) -> dict[str, int]:
    if not profiles_path.exists():
        raise SystemExit(f"{profiles_path} not found -- run build_region_profiles.py first.")

    gias_csv = ensure_gias_csv(cache_dir, offline=offline, force_refresh=force_refresh)
    ofsted_csv = ensure_ofsted_csv(cache_dir, offline=offline, force_refresh=force_refresh)

    ofsted_idx = load_ofsted_index(ofsted_csv)
    schools = load_gias_schools(gias_csv, ofsted_idx)
    grid = build_spatial_grid(schools)
    print(f"[UK Schools] Loaded {len(schools):,} open English state schools ({len(ofsted_idx):,} Ofsted inspection records joined).")

    payload = json.loads(profiles_path.read_text(encoding="utf-8"))
    regions = payload.get("regions") or {}

    host_enriched = 0
    host_england = 0
    town_enriched = 0
    town_england = 0

    for r in regions.values():
        if not isinstance(r, dict):
            continue
        if str(r.get("country_code") or "").upper() == "GB":
            lat, lon = r.get("lat"), r.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                ds = summarize_schools_near(
                    str(r.get("city") or ""),
                    str(r.get("region_name") or ""),
                    float(lat),
                    float(lon),
                    grid,
                )
                r["domestic_schools"] = ds
                host_enriched += 1
                if ds.get("rated_schools", 0) > 0:
                    host_england += 1

        for ct in r.get("commuter_towns") or []:
            if not isinstance(ct, dict):
                continue
            ct_cc = str(ct.get("country_code") or r.get("country_code") or "").upper()
            if ct_cc != "GB":
                continue
            lat, lon = ct.get("lat"), ct.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                ds = summarize_schools_near(
                    str(ct.get("name") or ""),
                    str(ct.get("region_name") or r.get("region_name") or ""),
                    float(lat),
                    float(lon),
                    grid,
                )
                ct["domestic_schools"] = ds
                town_enriched += 1
                if ds.get("rated_schools", 0) > 0:
                    town_england += 1

    stats = payload.setdefault("stats", {})
    stats["uk_hosts_with_schools"] = host_england
    stats["uk_commuters_with_schools"] = town_england
    stats["uk_schools_indexed"] = len(schools)
    payload["generated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    profiles_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "schools_indexed": len(schools),
        "ofsted_records": len(ofsted_idx),
        "host_gb_total": host_enriched,
        "host_england_rated": host_england,
        "town_gb_total": town_enriched,
        "town_england_rated": town_england,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Enrich UK host cities & commuter towns in region_profiles.json with DfE GIAS + Ofsted schools.")
    ap.add_argument("--profiles", type=Path, default=DEFAULT_PROFILES)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--offline", action="store_true", help="Use only already-cached GIAS & Ofsted CSVs in data/cache/.")
    ap.add_argument("--force-refresh", action="store_true", help="Re-download fresh DfE GIAS & Ofsted CSVs.")
    args = ap.parse_args()

    res = enrich_profiles_with_uk_schools(
        profiles_path=args.profiles,
        cache_dir=args.cache_dir,
        offline=args.offline,
        force_refresh=args.force_refresh,
    )
    print(f"[UK Schools] Updated {args.profiles}")
    print(f"  UK Host Cities     : {res['host_england_rated']}/{res['host_gb_total']} rated (England) + Scotland/Wales national links")
    print(f"  UK Commuter Towns  : {res['town_england_rated']}/{res['town_gb_total']} rated (England) + Scotland/Wales national links")


if __name__ == "__main__":
    main()
