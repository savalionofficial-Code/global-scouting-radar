#!/usr/bin/env python3
"""
Global Scouting Radar -- Live Market Skill, Badge & Salary Telemetry Exporter
=============================================================================
Reads structured JD extractions from `data/scouting_history.db`
(`job_jd_enrichment`) and cross-references active roles in
`data/opportunities.json` to emit `data/market_telemetry.json`.

Usage:
  python registry_tools/export_market_telemetry.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "scouting_history.db"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"
DEFAULT_OUT = ROOT / "data" / "market_telemetry.json"

FX_TO_GBP: dict[str, float] = {
    "GBP": 1.0,
    "EUR": 0.85,
    "USD": 0.78,
    "CHF": 0.89,
    "CAD": 0.56,
    "AUD": 0.51,
    "SEK": 0.075,
    "DKK": 0.114,
    "NOK": 0.072,
}


def _make_opp_key(opp: dict[str, Any]) -> str:
    raw = str(opp.get("id") or opp.get("url") or f"{opp.get('org', '')}|{opp.get('title', '')}")
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:20]


def _infer_track(title: str, existing_track: str = "") -> str:
    if existing_track:
        low_t = existing_track.lower()
        if "data" in low_t or "quant" in low_t:
            return "Data / Quantitative"
        if "video" in low_t:
            return "Video Analysis"
        if "scout" in low_t or "talent" in low_t or "recruit" in low_t:
            return "Scouting / Talent ID"
    low = (title or "").lower()
    if any(k in low for k in ("data", "scientist", "engineer", "quant", "machine learning", "computer vision", "analytics", "bi ", "intelligence")):
        return "Data / Quantitative"
    if any(k in low for k in ("video", "performance analyst", "match analyst", "opposition analyst", "sportscode")):
        return "Video Analysis"
    return "Scouting / Talent ID"


def _percentile(sorted_vals: list[float], p: float) -> int:
    if not sorted_vals:
        return 0
    if len(sorted_vals) == 1:
        return int(round(sorted_vals[0]))
    k = (len(sorted_vals) - 1) * p
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return int(round(sorted_vals[f]))
    return int(round(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)))


def _summarize_salaries(values_gbp: list[float]) -> dict[str, Any]:
    if not values_gbp:
        return {"count": 0, "min_gbp": None, "p25_gbp": None, "median_gbp": None, "p75_gbp": None, "max_gbp": None}
    s = sorted(values_gbp)
    return {
        "count": len(s),
        "min_gbp": int(round(s[0])),
        "p25_gbp": _percentile(s, 0.25),
        "median_gbp": int(round(statistics.median(s))),
        "p75_gbp": _percentile(s, 0.75),
        "max_gbp": int(round(s[-1])),
    }


def _ranked_list(counter: Counter[str], denom: int, *, req_counter: Counter[str] | None = None, limit: int = 20) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    safe_denom = max(1, denom)
    for name, cnt in counter.most_common(limit):
        item: dict[str, Any] = {
            "name": name,
            "count": int(cnt),
            "pct": round((cnt / safe_denom) * 100.0, 1),
        }
        if req_counter is not None:
            rc = int(req_counter.get(name, 0))
            item["required_count"] = rc
            item["nice_count"] = max(0, int(cnt) - rc)
        out.append(item)
    return out


def _load_db_rows(db_path: Path) -> list[dict[str, Any]]:
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='job_jd_enrichment'"
        )
        if not cur.fetchone():
            return []
        rows = conn.execute(
            """
            SELECT opp_key, url, org, title, jd_char_count, http_status, extracted_json, fetched_utc, updated_utc
            FROM job_jd_enrichment
            """
        ).fetchall()
    finally:
        conn.close()

    parsed: list[dict[str, Any]] = []
    for r in rows:
        try:
            ext = json.loads(r[6]) if r[6] else {}
        except Exception:
            ext = {}
        if not isinstance(ext, dict):
            ext = {}
        parsed.append({
            "opp_key": str(r[0] or ""),
            "url": str(r[1] or ""),
            "org": str(r[2] or ""),
            "title": str(r[3] or ""),
            "jd_char_count": int(r[4] or 0),
            "http_status": int(r[5] or 0),
            "extracted": ext,
            "fetched_utc": str(r[7] or ""),
            "updated_utc": str(r[8] or ""),
        })
    return parsed


def _load_live_opps(opps_path: Path) -> list[dict[str, Any]]:
    if not opps_path.exists():
        return []
    raw = json.loads(opps_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("opportunities", [])
    elif isinstance(raw, list):
        items = raw
    else:
        items = []
    return [o for o in items if isinstance(o, dict)]


def _extract_annual_gbp(ext: dict[str, Any]) -> tuple[float | None, str | None]:
    cur = ext.get("salary_currency")
    lo = ext.get("salary_annual_min")
    hi = ext.get("salary_annual_max")
    if lo is None or not cur:
        return None, None
    fx = FX_TO_GBP.get(str(cur).upper(), 0.85)
    mid = (float(lo) + float(hi)) / 2.0 if hi is not None else float(lo)
    gbp = mid * fx
    if not (8_000 <= gbp <= 500_000):
        return None, None
    return gbp, str(cur).upper()


def _aggregate_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    conf_counts: Counter[str] = Counter()
    visa_counts: Counter[str] = Counter()
    comp_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    track_counts: Counter[str] = Counter()

    tools_all_c: Counter[str] = Counter()
    tools_req_c: Counter[str] = Counter()
    badges_c: Counter[str] = Counter()
    degrees_c: Counter[str] = Counter()
    langs_all_c: Counter[str] = Counter()
    langs_req_c: Counter[str] = Counter()

    driving_n = 0
    dbs_n = 0
    salaries_all_gbp: list[float] = []
    salaries_by_track: dict[str, list[float]] = defaultdict(list)
    salaries_by_currency: dict[str, list[float]] = defaultdict(list)
    salary_samples: list[dict[str, Any]] = []

    by_track_tools: dict[str, Counter[str]] = defaultdict(Counter)
    by_track_tools_req: dict[str, Counter[str]] = defaultdict(Counter)
    by_track_badges: dict[str, Counter[str]] = defaultdict(Counter)

    for rec in records:
        ext = rec.get("extracted") or {}
        track = rec.get("track") or _infer_track(str(rec.get("title") or ""))
        track_counts[track] += 1
        source_counts[str(rec.get("source_type") or "direct_club_scrape")] += 1

        conf = str(ext.get("jd_confidence") or "low").lower()
        conf_counts[conf] += 1

        visa = str(ext.get("visa_friction") or "unspecified").lower()
        visa_counts[visa] += 1

        comp = str(ext.get("comp_signal") or "unlisted").lower()
        comp_counts[comp] += 1

        if ext.get("driving_required"):
            driving_n += 1
        if ext.get("safeguarding_dbs_required"):
            dbs_n += 1

        req_t = list(dict.fromkeys(ext.get("tools_required") or []))
        all_t = list(dict.fromkeys(ext.get("tools_all") or req_t))
        for t in all_t:
            tools_all_c[t] += 1
            by_track_tools[track][t] += 1
        for t in req_t:
            tools_req_c[t] += 1
            by_track_tools_req[track][t] += 1

        for b in list(dict.fromkeys(ext.get("badges_required") or [])):
            badges_c[b] += 1
            by_track_badges[track][b] += 1

        for d in list(dict.fromkeys(ext.get("degrees_mentioned") or [])):
            degrees_c[d] += 1

        req_l = list(dict.fromkeys(ext.get("languages_required") or []))
        pref_l = list(dict.fromkeys(ext.get("languages_preferred") or []))
        for l in list(dict.fromkeys(req_l + pref_l)):
            langs_all_c[l] += 1
        for l in req_l:
            langs_req_c[l] += 1

        ann_gbp, cur = _extract_annual_gbp(ext)
        if ann_gbp is not None and cur:
            salaries_all_gbp.append(ann_gbp)
            salaries_by_track[track].append(ann_gbp)
            lo_nat = ext.get("salary_annual_min")
            hi_nat = ext.get("salary_annual_max")
            mid_nat = (float(lo_nat) + float(hi_nat)) / 2.0 if hi_nat is not None else float(lo_nat)
            salaries_by_currency[cur].append(mid_nat)
            salary_samples.append({
                "org": str(rec.get("org") or ""),
                "title": str(rec.get("title") or ""),
                "track": track,
                "raw": str(ext.get("salary_raw") or ""),
                "currency": cur,
                "annual_gbp_mid": int(round(ann_gbp)),
            })

    salary_samples.sort(key=lambda x: x["annual_gbp_mid"], reverse=True)

    tracks_detail: dict[str, Any] = {}
    for tr in ("Scouting / Talent ID", "Video Analysis", "Data / Quantitative"):
        tr_n = int(track_counts.get(tr, 0))
        tracks_detail[tr] = {
            "count": tr_n,
            "tools": _ranked_list(by_track_tools[tr], tr_n, req_counter=by_track_tools_req[tr], limit=12),
            "badges": _ranked_list(by_track_badges[tr], tr_n, limit=8),
            "salary_gbp": _summarize_salaries(salaries_by_track[tr]),
        }

    safe_total = max(1, total)
    return {
        "total_roles": total,
        "confidence": {
            "high": int(conf_counts.get("high", 0)),
            "medium": int(conf_counts.get("medium", 0)),
            "low": int(conf_counts.get("low", 0)),
            "high_or_medium_pct": round(((conf_counts.get("high", 0) + conf_counts.get("medium", 0)) / safe_total) * 100.0, 1),
        },
        "logistics": {
            "driving_required_count": driving_n,
            "driving_required_pct": round((driving_n / safe_total) * 100.0, 1),
            "dbs_required_count": dbs_n,
            "dbs_required_pct": round((dbs_n / safe_total) * 100.0, 1),
        },
        "visa_friction": dict(visa_counts),
        "comp_signals": dict(comp_counts),
        "source_mix": dict(source_counts),
        "tracks_count": dict(track_counts),
        "tools_top": _ranked_list(tools_all_c, total, req_counter=tools_req_c, limit=24),
        "badges_top": _ranked_list(badges_c, total, limit=14),
        "degrees_top": _ranked_list(degrees_c, total, limit=6),
        "languages_top": _ranked_list(langs_all_c, total, req_counter=langs_req_c, limit=12),
        "salary_summary": {
            "overall_gbp": _summarize_salaries(salaries_all_gbp),
            "explicit_salary_pct": round((len(salaries_all_gbp) / safe_total) * 100.0, 1),
            "by_currency_native_median": {
                c: int(round(statistics.median(vals))) for c, vals in sorted(salaries_by_currency.items()) if vals
            },
            "samples": salary_samples[:12],
        },
        "by_track": tracks_detail,
    }


def export_telemetry(db_path: Path, opps_path: Path, out_path: Path) -> dict[str, Any]:
    db_rows = _load_db_rows(db_path)
    live_opps = _load_live_opps(opps_path)

    db_by_key = {r["opp_key"]: r for r in db_rows if r.get("opp_key")}
    db_by_url = {r["url"]: r for r in db_rows if r.get("url")}

    live_records: list[dict[str, Any]] = []
    active_hirers: dict[str, dict[str, Any]] = {}

    for opp in live_opps:
        key = _make_opp_key(opp)
        url = str(opp.get("url") or opp.get("apply_url") or "").strip()

        ext = opp.get("jd_structured") if isinstance(opp.get("jd_structured"), dict) else None
        if not ext:
            db_hit = db_by_key.get(key) or (db_by_url.get(url) if url else None)
            ext = (db_hit.get("extracted") if db_hit else {}) or {}

        org = str(opp.get("org") or opp.get("club") or "").strip()
        title = str(opp.get("title") or "").strip()
        track = _infer_track(title, str(opp.get("track") or opp.get("category") or ""))

        live_records.append({
            "opp_key": key,
            "org": org,
            "title": title,
            "track": track,
            "source_type": str(opp.get("source_type") or "direct_club_scrape"),
            "extracted": ext,
        })

        cad = int(opp.get("club_hiring_cadence_90d") or 0)
        tot_seen = int(opp.get("club_total_roles_seen") or 0)
        if org and cad >= 2:
            prev = active_hirers.get(org)
            if not prev or cad > prev["cadence_90d"]:
                active_hirers[org] = {
                    "org": org,
                    "cadence_90d": cad,
                    "total_seen": tot_seen,
                    "live_count": sum(1 for o in live_opps if str(o.get("org") or o.get("club") or "").strip() == org),
                }

    all_time_records: list[dict[str, Any]] = []
    seen_all_keys: set[str] = set()
    for r in db_rows:
        k = r["opp_key"]
        seen_all_keys.add(k)
        all_time_records.append({
            "opp_key": k,
            "org": r["org"],
            "title": r["title"],
            "track": _infer_track(r["title"]),
            "source_type": "historical_db",
            "extracted": r["extracted"],
        })
    for lr in live_records:
        if lr["opp_key"] not in seen_all_keys:
            all_time_records.append(lr)

    top_hirers = sorted(active_hirers.values(), key=lambda x: (x["cadence_90d"], x["live_count"]), reverse=True)[:10]

    payload = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "sqlite_db": db_path.name,
            "sqlite_enriched_rows": len(db_rows),
            "live_opportunities": len(live_opps),
        },
        "live": _aggregate_records(live_records),
        "all_time": _aggregate_records(all_time_records),
        "top_active_hirers_90d": top_hirers,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Export live skill, badge & salary telemetry from scouting_history.db.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    data = export_telemetry(args.db, args.opps, args.out)
    live = data["live"]
    at = data["all_time"]
    top_tools = ", ".join(f"{t['name']} ({t['pct']}%)" for t in live["tools_top"][:5]) or "none yet"
    top_badges = ", ".join(f"{b['name']} ({b['count']})" for b in live["badges_top"][:4]) or "none yet"
    sal = live["salary_summary"]["overall_gbp"]
    sal_txt = f"median GBP {sal['median_gbp']:,} (n={sal['count']})" if sal["count"] else "no explicit posted salaries yet"

    print(f"[Market Telemetry] Exported {args.out}")
    print(f"  Live roles     : {live['total_roles']} (High/Med JD conf: {live['confidence']['high_or_medium_pct']}%)")
    print(f"  SQLite history : {at['total_roles']} enriched JDs tracked")
    print(f"  Top tools      : {top_tools}")
    print(f"  Top badges     : {top_badges}")
    print(f"  Posted salaries: {sal_txt}")


if __name__ == "__main__":
    main()
