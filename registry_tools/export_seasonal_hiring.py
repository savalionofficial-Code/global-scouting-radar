#!/usr/bin/env python3
"""
Global Scouting Radar -- Historical Weekly Hiring Waves Exporter
================================================================
Reads `jobs_history` from `data/scouting_history.db` (with automatic schema
introspection and optional backfill from `data/opportunities.json`) to emit
`data/seasonal_hiring.json`.

Usage:
  python registry_tools/export_seasonal_hiring.py
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "scouting_history.db"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"
DEFAULT_OUT = ROOT / "data" / "seasonal_hiring.json"

LEAGUE_META: dict[str, tuple[str, str]] = {
    "eng_pl":    ("Premier League (ENG)", "autumn_spring"),
    "eng_champ": ("EFL Championship (ENG)", "autumn_spring"),
    "eng_l1":    ("EFL League One (ENG)", "autumn_spring"),
    "eng_l2":    ("EFL League Two (ENG)", "autumn_spring"),
    "eng_wsl":   ("Women's Super League (ENG)", "autumn_spring"),
    "sco_prem":  ("Scottish Premiership (SCO)", "autumn_spring"),
    "ger_bl1":   ("Bundesliga (GER)", "autumn_spring"),
    "ger_bl2":   ("2. Bundesliga (GER)", "autumn_spring"),
    "esp_ll1":   ("La Liga (ESP)", "autumn_spring"),
    "esp_ll2":   ("Segunda Division (ESP)", "autumn_spring"),
    "fra_l1":    ("Ligue 1 (FRA)", "autumn_spring"),
    "fra_l2":    ("Ligue 2 (FRA)", "autumn_spring"),
    "ita_sa":    ("Serie A (ITA)", "autumn_spring"),
    "ita_sb":    ("Serie B (ITA)", "autumn_spring"),
    "ned_ere":   ("Eredivisie (NED)", "autumn_spring"),
    "ned_kkd":   ("Eerste Divisie (NED)", "autumn_spring"),
    "bel_pro":   ("Belgian Pro League (BEL)", "autumn_spring"),
    "por_pl":    ("Primeira Liga (POR)", "autumn_spring"),
    "den_sl":    ("Danish Superliga (DEN)", "autumn_spring"),
    "sui_sl":    ("Swiss Super League (SUI)", "autumn_spring"),
    "aut_bl":    ("Austrian Bundesliga (AUT)", "autumn_spring"),
    "tur_sl":    ("Super Lig (TUR)", "autumn_spring"),
    "usa_mls":   ("MLS (USA / CAN)", "spring_autumn"),
    "usa_nwsl":  ("NWSL (USA)", "spring_autumn"),
    "usa_usl":   ("USL Championship (USA)", "spring_autumn"),
    "swe_all":   ("Allsvenskan (SWE)", "spring_autumn"),
    "nor_eli":   ("Eliteserien (NOR)", "spring_autumn"),
    "bra_s1":    ("Brasileirao Serie A (BRA)", "spring_autumn"),
    "jpn_j1":    ("J1 League (JPN)", "spring_autumn"),
    "kor_k1":    ("K League 1 (KOR)", "spring_autumn"),
    "aus_al":    ("A-League (AUS)", "autumn_spring"),
    "tier2_eco": ("Tier-2 Vendors & Agencies", "year_round"),
}

SPRING_AUTUMN_PREFIXES = ("usa_", "can_", "swe_", "nor_", "fin_", "isl_", "bra_", "arg_", "jpn_", "kor_", "chn_", "irl_")
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEK_TO_MONTH = [min(12, max(1, int(((w - 1) * 12) // 52) + 1)) for w in range(1, 53)]


def _parse_iso_date(val: Any) -> date | None:
    if not val:
        return None
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m_compact = re.search(r"(\d{4})(\d{2})(\d{2})T", s)
    if m_compact:
        try:
            return date(int(m_compact.group(1)), int(m_compact.group(2)), int(m_compact.group(3)))
        except ValueError:
            return None
    return None


def _parse_iso_week(raw_week: Any, dt: date | None) -> int | None:
    if raw_week is not None and str(raw_week).strip() != "":
        s = str(raw_week).strip()
        m_w = re.search(r"W(\d{1,2})\b", s, re.I)
        if m_w:
            return min(52, max(1, int(m_w.group(1))))
        if re.fullmatch(r"\d{1,2}", s):
            w = int(s)
            if 1 <= w <= 53:
                return min(52, w)
    if dt is not None:
        return min(52, int(dt.isocalendar().week))
    return None


def _normalize_league(raw_league: Any, source_type: str = "") -> tuple[str, str, str]:
    if source_type == "ecosystem_tier2":
        lbl, cal = LEAGUE_META["tier2_eco"]
        return "tier2_eco", lbl, cal
    raw = str(raw_league or "").strip()
    key = raw.lower()
    if key in LEAGUE_META:
        lbl, cal = LEAGUE_META[key]
        return key, lbl, cal
    for code, (lbl, cal) in LEAGUE_META.items():
        if key and (key == lbl.lower() or key in lbl.lower()):
            return code, lbl, cal
    if not key:
        return "other", "Other / Unclassified", "autumn_spring"
    cal = "spring_autumn" if key.startswith(SPRING_AUTUMN_PREFIXES) else "autumn_spring"
    pretty = raw.replace("_", " ").upper() if "_" in raw else raw
    return key, pretty, cal


def _normalize_calendar_type(raw_cal: Any, fallback_cal: str) -> str:
    low = str(raw_cal or "").strip().lower().replace("-", "_").replace(" ", "_")
    if not low:
        return fallback_cal
    if low in ("autumn_spring", "fall_spring", "european", "winter"):
        return "autumn_spring"
    if low in ("spring_autumn", "spring_fall", "calendar_year", "summer", "mls"):
        return "spring_autumn"
    if low in ("year_round", "all_year", "vendor", "ecosystem"):
        return "year_round"
    if low.startswith("autumn") or low.startswith("fall") or "euro" in low:
        return "autumn_spring"
    if low.startswith("spring") or "calendar" in low or "mls" in low or "nordic" in low:
        return "spring_autumn"
    return fallback_cal


def _infer_track(title: str, raw_track: Any = "") -> str:
    t_str = str(raw_track or "").lower()
    if t_str:
        if "data" in t_str or "quant" in t_str:
            return "Data / Quantitative"
        if "video" in t_str:
            return "Video Analysis"
        if "scout" in t_str or "talent" in t_str or "recruit" in t_str:
            return "Scouting / Talent ID"
    low = (title or "").lower()
    if any(k in low for k in ("data", "scientist", "engineer", "quant", "machine learning", "computer vision", "analytics", "bi ", "intelligence")):
        return "Data / Quantitative"
    if any(k in low for k in ("video", "performance analyst", "match analyst", "opposition analyst", "sportscode")):
        return "Video Analysis"
    return "Scouting / Talent ID"


def _circular_week_distance(from_week: int, to_week: int) -> int:
    return (to_week - from_week) % 52


def _load_jobs_history_rows(db_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not db_path.exists():
        return [], {"table_found": False, "columns": [], "raw_rows": 0}

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs_history'")
        if not cur.fetchone():
            return [], {"table_found": False, "columns": [], "raw_rows": 0}

        cols = [r[1] for r in conn.execute("PRAGMA table_info(jobs_history)").fetchall()]
        col_low = {c.lower(): c for c in cols}

        def pick(*names: str) -> str | None:
            for n in names:
                if n.lower() in col_low:
                    return col_low[n.lower()]
            return None

        c_first = pick("first_seen_utc", "first_seen", "first_seen_at", "created_at", "date_first_seen", "scraped_utc", "last_seen_utc", "last_seen")
        c_week = pick("iso_week", "first_seen_iso_week", "week_num", "week")
        c_year = pick("iso_year", "year")
        c_league = pick("league_id", "league_code", "league", "competition")
        c_cal = pick("league_calendar_type", "calendar_type", "season_type")
        c_org = pick("club_name", "org", "club", "organization")
        c_title = pick("title", "role_title", "job_title")
        c_track = pick("track", "category", "role_track", "department")
        c_repost = pick("repost_count", "reposted_count")
        c_is_rep = pick("is_reposted",)
        c_source = pick("source_type",)
        c_url = pick("url", "apply_url", "job_url")

        selected = [c for c in [c_first, c_week, c_year, c_league, c_cal, c_org, c_title, c_track, c_repost, c_is_rep, c_source, c_url] if c]
        if not selected:
            return [], {"table_found": True, "columns": cols, "raw_rows": 0}

        sql = "SELECT " + ", ".join(f'"{c}"' for c in selected) + " FROM jobs_history"
        raw_rows = conn.execute(sql).fetchall()
    finally:
        conn.close()

    idx = {c: i for i, c in enumerate(selected)}

    def val(row: tuple[Any, ...], col: str | None) -> Any:
        return row[idx[col]] if col and col in idx else None

    records: list[dict[str, Any]] = []
    for row in raw_rows:
        dt = _parse_iso_date(val(row, c_first))
        wk = _parse_iso_week(val(row, c_week), dt)
        if wk is None:
            continue

        yr_raw = val(row, c_year)
        if yr_raw and str(yr_raw).isdigit():
            yr = int(yr_raw)
        elif dt is not None:
            yr = int(dt.isocalendar().year)
        else:
            yr = datetime.now(timezone.utc).year

        src_type = str(val(row, c_source) or "direct_club_scrape")
        l_code, l_label, l_cal_default = _normalize_league(val(row, c_league), src_type)
        cal_type = _normalize_calendar_type(val(row, c_cal), l_cal_default)
        title = str(val(row, c_title) or "").strip()
        org = str(val(row, c_org) or "").strip()
        track = _infer_track(title, val(row, c_track))
        repost_n = int(val(row, c_repost) or 0)
        is_rep = bool(val(row, c_is_rep) or repost_n > 0)

        records.append({
            "date": dt.isoformat() if dt else None,
            "iso_year": yr,
            "iso_week": wk,
            "month": dt.month if dt else WEEK_TO_MONTH[wk - 1],
            "league_id": l_code,
            "league_label": l_label,
            "calendar_type": cal_type,
            "org": org,
            "title": title,
            "track": track,
            "is_reposted": is_rep,
            "url": str(val(row, c_url) or "").strip(),
            "source_type": src_type,
        })

    return records, {"table_found": True, "columns": cols, "raw_rows": len(raw_rows)}


def _load_live_opps_fallback(opps_path: Path, existing_urls: set[str]) -> list[dict[str, Any]]:
    if not opps_path.exists():
        return []
    raw = json.loads(opps_path.read_text(encoding="utf-8"))
    items = raw.get("opportunities", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])

    added: list[dict[str, Any]] = []
    today_dt = datetime.now(timezone.utc).date()
    for o in items:
        if not isinstance(o, dict):
            continue
        if str(o.get("source_type") or "") == "curated_pathway" or str(o.get("status") or "") in ("Ongoing Pathway", "Benchmark / Target"):
            continue
        url = str(o.get("url") or o.get("apply_url") or "").strip()
        if url and url in existing_urls:
            continue
        dt = _parse_iso_date(o.get("first_seen_utc") or o.get("first_seen") or o.get("date_posted"))
        if dt is None:
            dt = today_dt
        wk = min(52, int(dt.isocalendar().week))
        src_type = str(o.get("source_type") or "direct_club_scrape")
        l_code, l_label, l_cal = _normalize_league(o.get("league_id") or o.get("league") or o.get("league_code") or o.get("competition"), src_type)
        cal_type = _normalize_calendar_type(o.get("league_calendar_type"), l_cal)
        title = str(o.get("title") or "").strip()
        added.append({
            "date": dt.isoformat(),
            "iso_year": int(dt.isocalendar().year),
            "iso_week": wk,
            "month": dt.month,
            "league_id": l_code,
            "league_label": l_label,
            "calendar_type": cal_type,
            "org": str(o.get("org") or o.get("club") or "").strip(),
            "title": title,
            "track": _infer_track(title, o.get("track") or o.get("category")),
            "is_reposted": bool(o.get("is_reposted") or int(o.get("repost_count") or 0) > 0),
            "url": url,
            "source_type": src_type,
        })
    return added


def _build_52w_series(records: list[dict[str, Any]]) -> dict[str, Any]:
    weeks = [0] * 52
    months = [0] * 12
    by_track = {
        "Scouting / Talent ID": [0] * 52,
        "Video Analysis": [0] * 52,
        "Data / Quantitative": [0] * 52,
    }
    reposts = [0] * 52

    for r in records:
        w_idx = min(51, max(0, int(r["iso_week"]) - 1))
        m_idx = min(11, max(0, int(r["month"]) - 1))
        weeks[w_idx] += 1
        months[m_idx] += 1
        tr = r["track"]
        if tr in by_track:
            by_track[tr][w_idx] += 1
        if r.get("is_reposted"):
            reposts[w_idx] += 1

    max_w = max(weeks) if weeks else 0
    peak_weeks = [i + 1 for i, v in enumerate(weeks) if v > 0 and v == max_w]
    max_m = max(months) if months else 0
    peak_month_idx = months.index(max_m) if max_m > 0 else None

    return {
        "total_roles": len(records),
        "weeks": weeks,
        "months": months,
        "by_track_weeks": by_track,
        "repost_weeks": reposts,
        "max_week_count": max_w,
        "peak_weeks": peak_weeks[:4],
        "peak_month": MONTH_LABELS[peak_month_idx] if peak_month_idx is not None else None,
    }


def export_seasonal_hiring(db_path: Path, opps_path: Path, out_path: Path) -> dict[str, Any]:
    records, schema_info = _load_jobs_history_rows(db_path)
    existing_urls = {r["url"] for r in records if r.get("url")}
    extra_live = _load_live_opps_fallback(opps_path, existing_urls)
    all_records = records + extra_live

    now_utc = datetime.now(timezone.utc)
    cur_week = min(52, int(now_utc.isocalendar().week))
    cur_year = int(now_utc.isocalendar().year)

    dates = sorted(r["date"] for r in all_records if r.get("date"))
    earliest_date = dates[0] if dates else None
    latest_date = dates[-1] if dates else None
    date_span_days = 0
    if earliest_date and latest_date:
        d0 = _parse_iso_date(earliest_date)
        d1 = _parse_iso_date(latest_date)
        if d0 and d1:
            date_span_days = max(0, (d1 - d0).days)

    observed_year_weeks = sorted({f"{r['iso_year']}-W{r['iso_week']:02d}" for r in all_records})
    observed_unique_weeks = sorted({int(r["iso_week"]) for r in all_records})

    by_cal_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_league_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    league_info_map: dict[str, tuple[str, str]] = {}

    for r in all_records:
        by_cal_records[r["calendar_type"]].append(r)
        lid = r["league_id"]
        by_league_records[lid].append(r)
        if lid not in league_info_map:
            league_info_map[lid] = (r["league_label"], r["calendar_type"])

    leagues_out: list[dict[str, Any]] = []
    for lid, recs in sorted(by_league_records.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        lbl, cal = league_info_map[lid]
        series = _build_52w_series(recs)
        clubs = sorted({r["org"] for r in recs if r.get("org")})
        primary_peak = series["peak_weeks"][0] if series["peak_weeks"] else None

        prep_status = "monitoring"
        weeks_until_peak = None
        if primary_peak is not None:
            dist = _circular_week_distance(cur_week, primary_peak)
            weeks_until_peak = dist
            if dist == 0 or dist >= 51:
                prep_status = "peak_now"
            elif 1 <= dist <= 5:
                prep_status = "prep_now"

        leagues_out.append({
            "league_id": lid,
            "label": lbl,
            "calendar_type": cal,
            "total_roles": series["total_roles"],
            "unique_clubs": len(clubs),
            "weeks": series["weeks"],
            "months": series["months"],
            "by_track_weeks": series["by_track_weeks"],
            "max_week_count": series["max_week_count"],
            "peak_weeks": series["peak_weeks"],
            "peak_month": series["peak_month"],
            "weeks_until_peak": weeks_until_peak,
            "prep_status": prep_status,
        })

    benchmarks = {
        "autumn_spring": {
            "label": "Autumn-Spring Leagues (Europe)",
            "windows": [
                {"name": "Pre-Summer Window / Academy Intake", "start_week": 16, "end_week": 26, "months": "Apr-Jun"},
                {"name": "Autumn Term & Winter Window Prep", "start_week": 43, "end_week": 50, "months": "Oct-Dec"},
            ],
        },
        "spring_autumn": {
            "label": "Spring-Autumn Leagues (MLS / Nordic / LatAm / J-League)",
            "windows": [
                {"name": "Pre-Season Analytics & Intern Intake", "start_week": 2, "end_week": 11, "months": "Jan-Mar"},
                {"name": "End-of-Season Staff Restructuring", "start_week": 39, "end_week": 48, "months": "Sep-Nov"},
            ],
        },
    }

    payload = {
        "schema_version": "1.0",
        "generated_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "current_iso_year": cur_year,
        "current_iso_week": cur_week,
        "month_labels": MONTH_LABELS,
        "coverage": {
            "db_table_found": schema_info["table_found"],
            "db_history_rows": len(records),
            "live_supplement_rows": len(extra_live),
            "total_records": len(all_records),
            "earliest_date": earliest_date,
            "latest_date": latest_date,
            "date_span_days": date_span_days,
            "observed_weeks_count": len(observed_unique_weeks),
            "observed_year_weeks": observed_year_weeks,
            "is_sparse": len(observed_unique_weeks) < 12,
        },
        "overall": _build_52w_series(all_records),
        "by_calendar": {
            "autumn_spring": _build_52w_series(by_cal_records["autumn_spring"]),
            "spring_autumn": _build_52w_series(by_cal_records["spring_autumn"]),
            "year_round": _build_52w_series(by_cal_records["year_round"]),
        },
        "leagues": leagues_out,
        "benchmarks": benchmarks,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Export 52-week seasonal hiring waves across leagues from scouting_history.db.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    data = export_seasonal_hiring(args.db, args.opps, args.out)
    cov = data["coverage"]
    ov = data["overall"]
    top_leagues = ", ".join(f"{l['label']} ({l['total_roles']}, peak W{l['peak_weeks'][0]:02d})" for l in data["leagues"][:4] if l["peak_weeks"]) or "none"

    print(f"[Seasonal Hiring] Exported {args.out}")
    print(f"  Records analyzed : {cov['total_records']} (jobs_history={cov['db_history_rows']}, live_extra={cov['live_supplement_rows']})")
    print(f"  History span     : {cov['earliest_date'] or '?'} -> {cov['latest_date'] or '?'} ({cov['observed_weeks_count']} unique ISO weeks)")
    print(f"  Overall peak     : W{ov['peak_weeks'][0]:02d} ({ov['peak_month']})" if ov["peak_weeks"] else "  Overall peak     : n/a")
    print(f"  Top leagues      : {top_leagues}")


if __name__ == "__main__":
    main()
