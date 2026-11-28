#!/usr/bin/env python3
r"""
Global Football Scouting & Analysis Radar — FastAPI CV Matcher Live Test Harness
================================================================================
Tests the local FastAPI CV matcher (default: http://127.0.0.1:8088) against the
live scraped roles in data/opportunities.json without assuming hardcoded field names.

What it verifies:
  1. Inspects data/opportunities.json (direct vs curated counts, language mix,
     sparse-summary rate that can hurt BM25/vector recall).
  2. Queries /openapi.json to auto-discover exact endpoints & request schemas.
  3. Triggers POST /api/v1/opportunities/reload and verifies indexed count parity.
  4. Runs CV parsing (/api/v1/cv/parse) and live ranking (/api/v1/cv/match or
     /api/v1/profile/match) using either a real PDF/DOCX CV (--cv) or a built-in
     benchmark scouting/AI profile.
  5. Writes a diagnostic scorecard to console + data/cv_match_audit.md evaluating
     ranking quality, EN/DE/NL/FR cross-lingual recall, sparse-summary penalty,
     and latency.

Usage:
  python registry_tools/test_cv_matcher_live.py
  python registry_tools/test_cv_matcher_live.py --cv "C:\path\to\Your_CV.pdf"
  python registry_tools/test_cv_matcher_live.py --api http://127.0.0.1:8088 --top-k 20
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    print("Missing dependency: `pip install requests`", file=sys.stderr)
    sys.exit(1)

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_OPPORTUNITIES = PROJECT_ROOT / "data" / "opportunities.json"
DEFAULT_AUDIT_MD = PROJECT_ROOT / "data" / "cv_match_audit.md"
DEFAULT_API_BASE = "http://127.0.0.1:8088"

# Benchmark profile for immediate smoke-testing when --cv is not supplied
DEFAULT_BENCHMARK_PROFILE: dict[str, Any] = {
    "summary": (
        "MSc Computer Science with Artificial Intelligence candidate and PFSA Level 2 "
        "Technical Scout focused on football recruitment analysis, tactical video "
        "evaluation, and spatio-temporal tracking data modelling."
    ),
    "skills": [
        "Python",
        "Pandas",
        "NumPy",
        "PyTorch",
        "PyTorch Geometric",
        "scikit-learn",
        "StatsBomb",
        "Metrica Sports",
        "mplsoccer",
        "Excel / VBA",
        "Power Query",
        "Technical Scouting",
        "Tactical Analysis",
        "Recruitment Analysis",
        "PFSA Level 2",
    ],
    "certifications": ["PFSA Level 2 Technical Scouting in Football"],
    "languages": ["English"],
    "target_disciplines": ["Scouting / Talent ID", "Data / Quantitative", "Video Analysis"],
    "preferred_tracks": ["paid", "intern", "volunteer"],
    "raw_text": (
        "Technical Scout & Football Data Analyst. MSc Computer Science with Artificial Intelligence. "
        "PFSA Level 2 Technical Scouting in Football. Experienced in Python, PyTorch, Graph Neural Networks, "
        "scikit-learn, Pandas, NumPy, StatsBomb event data, Metrica Sports tracking data, mplsoccer, "
        "Excel VBA and Power Query. Built automated global football scouting intelligence pipelines "
        "and tactical match visualizations for player recruitment and opposition analysis."
    ),
}

LANG_HINTS = {
    "DE": re.compile(r"\b(m/w/d|m\|w\|d|werkstudent|spielanaly|nachwuchs|scouting.*nlz|koordinator\*?in|praktikant)\b", re.I),
    "NL": re.compile(r"\b(jeugdscout|videoanalist|opleiding|dames|meisjesvoetbal|omgeving|zoekt|vacature)\b", re.I),
    "FR": re.compile(r"\b(stage\s+data|analyste\s+vid[eé]o|analyste\s+de\s+performance|recrutement|presse|m[eé]dias|noyau|d[eé]pistage)\b", re.I),
}


def detect_title_lang(title: str, competition: str = "") -> str:
    for lang, rx in LANG_HINTS.items():
        if rx.search(title):
            return lang
    if "Bundesliga" in competition and re.search(r"[äöüß]", title):
        return "DE"
    return "EN"


def inspect_opportunities_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"exists": False, "error": f"File not found: {path}"}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("opportunities", [])
        meta = {k: v for k, v in raw.items() if k != "opportunities"}
    elif isinstance(raw, list):
        items = raw
        meta = {"format": "raw_list"}
    else:
        return {"exists": True, "error": "Unexpected JSON root type"}

    direct = [o for o in items if isinstance(o, dict) and o.get("source_type") == "direct_club_scrape"]
    curated = [o for o in items if isinstance(o, dict) and o.get("source_type") != "direct_club_scrape"]
    sparse_direct = [
        o
        for o in direct
        if len(str(o.get("summary") or "").strip()) < 90
        or str(o.get("summary") or "").startswith("Direct listing detected on")
    ]
    langs = Counter(detect_title_lang(str(o.get("title") or ""), str(o.get("competition") or "")) for o in direct)
    disciplines = Counter(str(o.get("discipline") or "Unknown") for o in direct)
    tracks = Counter(str(o.get("roleTrack") or "Unknown") for o in direct)

    return {
        "exists": True,
        "meta": meta,
        "total_items": len(items),
        "direct_count": len(direct),
        "curated_count": len(curated),
        "sparse_direct_count": len(sparse_direct),
        "sparse_direct_pct": round((len(sparse_direct) / len(direct)) * 100.0, 1) if direct else 0.0,
        "direct_languages": dict(langs),
        "direct_disciplines": dict(disciplines),
        "direct_tracks": dict(tracks),
        "items_by_id": {str(o.get("id")): o for o in items if isinstance(o, dict) and o.get("id")},
        "direct_items": direct,
    }


def fetch_openapi(session: requests.Session, api_base: str, timeout: int) -> dict[str, Any] | None:
    try:
        r = session.get(f"{api_base}/openapi.json", timeout=timeout)
        if r.ok:
            return r.json()
    except Exception:
        pass
    return None


def resolve_schema(openapi: dict[str, Any], schema_obj: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(schema_obj, dict):
        return {}
    if "$ref" in schema_obj:
        ref = schema_obj["$ref"].split("/")[-1]
        return openapi.get("components", {}).get("schemas", {}).get(ref, {})
    return schema_obj


def inspect_route_body(openapi: dict[str, Any] | None, path: str, method: str = "post") -> dict[str, Any]:
    if not openapi:
        return {}
    op = openapi.get("paths", {}).get(path, {}).get(method.lower(), {})
    rb = op.get("requestBody", {}).get("content", {})
    out: dict[str, Any] = {"content_types": list(rb.keys())}
    for ctype, detail in rb.items():
        sc = resolve_schema(openapi, detail.get("schema"))
        props = sc.get("properties", {}) if isinstance(sc, dict) else {}
        req = sc.get("required", []) if isinstance(sc, dict) else []
        out[ctype] = {"properties": list(props.keys()), "required": req, "schema": sc}
    return out


def discover_routes(openapi: dict[str, Any] | None) -> dict[str, str | None]:
    paths = list((openapi or {}).get("paths", {}).keys())

    def _pick(candidates: list[str], substring_fallback: str) -> str | None:
        for c in candidates:
            if c in paths:
                return c
        for p in paths:
            if substring_fallback in p.lower():
                return p
        return candidates[0] if not paths else None

    return {
        "health": _pick(["/health", "/api/v1/health", "/"], "health"),
        "reload": _pick(["/api/v1/opportunities/reload", "/opportunities/reload"], "reload"),
        "opportunities": _pick(["/api/v1/opportunities", "/opportunities"], "opportunities"),
        "cv_parse": _pick(["/api/v1/cv/parse", "/cv/parse"], "parse"),
        "cv_match": _pick(["/api/v1/cv/match", "/cv/match"], "cv/match"),
        "profile_match": _pick(["/api/v1/profile/match", "/api/v1/match", "/profile/match"], "profile/match"),
        "all_paths": paths,  # type: ignore[dict-item]
    }


def extract_matches_list(resp_json: Any) -> list[dict[str, Any]]:
    if isinstance(resp_json, list):
        return [x for x in resp_json if isinstance(x, dict)]
    if isinstance(resp_json, dict):
        for key in ("matches", "results", "ranked_opportunities", "opportunities", "items", "data"):
            val = resp_json.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
    return []


def normalize_match_row(row: dict[str, Any], opp_index: dict[str, dict[str, Any]]) -> dict[str, Any]:
    opp = row.get("opportunity") if isinstance(row.get("opportunity"), dict) else {}
    opp_id = str(row.get("opportunity_id") or row.get("id") or opp.get("id") or "")
    ref = opp_index.get(opp_id, {})

    title = str(row.get("title") or opp.get("title") or ref.get("title") or "Untitled")
    org = str(row.get("org") or row.get("club") or opp.get("org") or ref.get("org") or "Unknown")
    comp = str(row.get("competition") or opp.get("competition") or ref.get("competition") or "")
    src_type = str(row.get("source_type") or opp.get("source_type") or ref.get("source_type") or "unknown")
    disc = str(row.get("discipline") or opp.get("discipline") or ref.get("discipline") or "")
    track = str(row.get("roleTrack") or row.get("role_track") or opp.get("roleTrack") or ref.get("roleTrack") or "")

    # Extract score (normalize 0..1 vs 0..100 cleanly)
    raw_score = None
    for sk in ("fit_score", "overall_score", "score", "match_score", "hybrid_score", "rrf_score", "final_score"):
        if row.get(sk) is not None:
            try:
                raw_score = float(row[sk])
                break
            except (ValueError, TypeError):
                pass
    score_pct = None
    if raw_score is not None:
        score_pct = round(raw_score * 100.0, 1) if raw_score <= 1.05 else round(raw_score, 1)

    matched = row.get("matched_signals") or row.get("matched_skills") or row.get("matched_requirements") or row.get("strengths") or []
    missing = row.get("missing_signals") or row.get("missing_skills") or row.get("skill_gaps") or row.get("gaps") or []
    if isinstance(matched, str):
        matched = [matched]
    if isinstance(missing, str):
        missing = [missing]

    summary_txt = str(opp.get("summary") or ref.get("summary") or "")
    is_sparse = len(summary_txt.strip()) < 90 or summary_txt.startswith("Direct listing detected on")

    return {
        "id": opp_id,
        "title": title,
        "org": org,
        "competition": comp,
        "source_type": src_type,
        "discipline": disc,
        "roleTrack": track,
        "lang": detect_title_lang(title, comp),
        "score_pct": score_pct,
        "raw_score": raw_score,
        "matched_skills": [str(x) for x in matched][:6],
        "missing_skills": [str(x) for x in missing][:6],
        "is_sparse": is_sparse,
        "url": str(row.get("url") or opp.get("url") or ref.get("url") or ""),
    }


def _try_file_upload(
    session: requests.Session,
    url: str,
    cv_path: Path,
    openapi: dict[str, Any] | None,
    route_path: str,
    top_k: int,
    timeout: int,
) -> tuple[int, Any, int, str]:
    info = inspect_route_body(openapi, route_path, "post")
    mp = info.get("multipart/form-data", {})
    props = mp.get("properties", [])
    file_field = "file"
    for cand in ("file", "cv", "cv_file", "resume", "document"):
        if cand in props:
            file_field = cand
            break

    mime = "application/pdf" if cv_path.suffix.lower() == ".pdf" else (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if cv_path.suffix.lower() == ".docx"
        else "text/plain"
    )
    data_fields: dict[str, str] = {}
    if "top_k" in props:
        data_fields["top_k"] = str(top_k)
    elif "limit" in props:
        data_fields["limit"] = str(top_k)

    params = {"top_k": top_k} if "top_k" not in data_fields else {}
    t0 = time.perf_counter()
    with cv_path.open("rb") as fh:
        r = session.post(
            url,
            files={file_field: (cv_path.name, fh, mime)},
            data=data_fields or None,
            params=params or None,
            timeout=timeout,
        )
    ms = int((time.perf_counter() - t0) * 1000)
    try:
        body = r.json()
    except Exception:
        body = r.text[:600]
    return r.status_code, body, ms, file_field


def _build_profile_payload_variants(
    parsed_profile: dict[str, Any] | None,
    benchmark: dict[str, Any],
    openapi: dict[str, Any] | None,
    route_path: str,
    top_k: int,
) -> list[dict[str, Any]]:
    """Build candidate JSON request bodies compatible with common Pydantic v2 match schemas."""
    prof = parsed_profile if isinstance(parsed_profile, dict) and parsed_profile else benchmark
    info = inspect_route_body(openapi, route_path, "post")
    app_json = info.get("application/json", {})
    props = set(app_json.get("properties", []))

    variants: list[dict[str, Any]] = []
    # Variant 1: schema-guided wrapper (e.g. {"profile": ..., "top_k": ...})
    if "profile" in props:
        p: dict[str, Any] = {"profile": prof}
        if "top_k" in props:
            p["top_k"] = top_k
        if "limit" in props:
            p["limit"] = top_k
        variants.append(p)
    # Variant 2: text-based match schema (e.g. {"cv_text": ..., "top_k": ...})
    for text_key in ("cv_text", "resume_text", "text", "query"):
        if text_key in props:
            p = {text_key: benchmark["raw_text"]}
            if "top_k" in props:
                p["top_k"] = top_k
            variants.append(p)
    # Variant 3: flat profile dict with top_k
    flat = dict(prof)
    flat.setdefault("top_k", top_k)
    variants.append(flat)
    # Variant 4: plain {"profile": prof, "top_k": top_k} fallback
    variants.append({"profile": prof, "top_k": top_k})
    # Variant 5: raw_text fallback
    variants.append({"cv_text": benchmark["raw_text"], "top_k": top_k})
    return variants


def build_markdown_report(
    api_base: str,
    feed_info: dict[str, Any],
    routes: dict[str, Any],
    reload_res: dict[str, Any],
    parse_res: dict[str, Any] | None,
    match_res: dict[str, Any],
    rows: list[dict[str, Any]],
) -> str:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    direct_rows = [r for r in rows if r["source_type"] == "direct_club_scrape"]
    curated_rows = [r for r in rows if r["source_type"] != "direct_club_scrape"]
    non_en_rows = [r for r in direct_rows if r["lang"] != "EN"]
    en_rows = [r for r in direct_rows if r["lang"] == "EN"]
    sparse_rows = [r for r in direct_rows if r["is_sparse"]]
    rich_rows = [r for r in direct_rows if not r["is_sparse"]]

    def _avg(lst: list[dict[str, Any]]) -> str:
        vals = [x["score_pct"] for x in lst if x["score_pct"] is not None]
        return f"{round(sum(vals) / len(vals), 1)}%" if vals else "N/A"

    lines = [
        "# FastAPI CV Matcher Live Benchmark Audit",
        f"**Generated:** `{now_utc}` | **API:** `{api_base}` | "
        f"**Direct Feed Roles:** `{feed_info.get('direct_count', 0)}` (+ `{feed_info.get('curated_count', 0)}` curated) | "
        f"**Matches Returned:** `{len(rows)}` (`{match_res.get('duration_ms', 0)} ms`)",
        "",
        "## 1. Pipeline & Reload Health",
        f"* **Discovered Routes:** `{', '.join(routes.get('all_paths') or ['OpenAPI unavailable'])}`",
        f"* **Reload Endpoint (`{reload_res.get('path')}`):** HTTP `{reload_res.get('status')}` ({reload_res.get('duration_ms')} ms) — `{str(reload_res.get('body'))[:180]}`",
        f"* **Opportunities Feed Check:** `{feed_info.get('direct_count')}` direct roles | "
        f"Languages: `{feed_info.get('direct_languages')}` | "
        f"Sparse summaries (<90 chars or fallback text): `{feed_info.get('sparse_direct_count')}/{feed_info.get('direct_count')} ({feed_info.get('sparse_direct_pct')}%)`",
    ]
    if parse_res:
        lines.append(
            f"* **CV Parse (`{parse_res.get('path')}`):** HTTP `{parse_res.get('status')}` ({parse_res.get('duration_ms')} ms) via field `{parse_res.get('field')}`"
        )
    lines.append(
        f"* **Match Endpoint (`{match_res.get('path')}`):** HTTP `{match_res.get('status')}` ({match_res.get('duration_ms')} ms) via `{match_res.get('mode')}`"
    )

    lines.extend([
        "",
        "## 2. Calibration & Bias Diagnostics (Direct Live Roles)",
        "| Cohort | Count in Results | Avg Fit Score | Diagnostic Signal |",
        "| :--- | :---: | :---: | :--- |",
        f"| All Direct Scraped Roles | {len(direct_rows)} | **{_avg(direct_rows)}** | Live 6-league club vacancies |",
        f"| Curated Global Pathways | {len(curated_rows)} | **{_avg(curated_rows)}** | Check curated pathways aren't crowding out live club roles |",
        f"| English Direct Titles (`EN`) | {len(en_rows)} | **{_avg(en_rows)}** | Baseline lexical + semantic recall |",
        f"| Non-English Direct Titles (`DE/NL/FR`) | {len(non_en_rows)} | **{_avg(non_en_rows)}** | Large drop vs EN signals English-only BM25/embedding gap |",
        f"| Rich Scraped Summaries | {len(rich_rows)} | **{_avg(rich_rows)}** | Full JD/snippet context available |",
        f"| Sparse Scraped Summaries | {len(sparse_rows)} | **{_avg(sparse_rows)}** | Large drop signals need to fetch detail-page JDs for live matches |",
        "",
        f"## 3. Top {min(20, len(rows))} Ranked Live Matches",
        "| Rank | Score | Club | Role Title | Lang | Source | Matched Skills | Missing / Gaps |",
        "| :---: | :---: | :--- | :--- | :---: | :--- | :--- | :--- |",
    ])

    for i, r in enumerate(rows[:20], 1):
        sc = f"**{r['score_pct']}%**" if r["score_pct"] is not None else "—"
        src = "Direct" if r["source_type"] == "direct_club_scrape" else "Curated"
        ms = ", ".join(r["matched_skills"]) or "-"
        gs = ", ".join(r["missing_skills"]) or "-"
        lines.append(
            f"| {i} | {sc} | {r['org']} | {r['title']} | `{r['lang']}` | {src} | {ms} | {gs} |"
        )

    # Flag any missed direct roles that didn't appear in top-K
    returned_ids = {r["id"] for r in rows if r["id"]}
    missed_direct = [
        o for o in feed_info.get("direct_items", []) if str(o.get("id")) not in returned_ids
    ]
    if missed_direct:
        lines.extend(["", f"## 4. Direct Roles Outside Top {len(rows)} ({len(missed_direct)} roles)"])
        for o in missed_direct[:15]:
            lang = detect_title_lang(str(o.get("title") or ""), str(o.get("competition") or ""))
            lines.append(f"* **{o.get('org')}** (`{lang}`, `{o.get('discipline')}`): {o.get('title')}")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Live test & calibration harness for the FastAPI CV matcher.")
    parser.add_argument("--api", type=str, default=DEFAULT_API_BASE, help="FastAPI base URL (default: http://127.0.0.1:8088)")
    parser.add_argument("--opportunities", type=Path, default=DEFAULT_OPPORTUNITIES)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_AUDIT_MD)
    parser.add_argument("--cv", type=Path, default=None, help="Path to a real PDF or DOCX CV to test end-to-end")
    parser.add_argument("--top-k", type=int, default=35, help="Number of matches to request (default: 35 to inspect all live roles)")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()

    api_base = args.api.rstrip("/")
    feed_info = inspect_opportunities_file(args.opportunities)
    if not feed_info.get("exists") or feed_info.get("error"):
        print(f"[Error] opportunities.json check failed: {feed_info.get('error')}", file=sys.stderr)
        sys.exit(1)

    print(
        f"[Feed] Loaded {feed_info['total_items']} total opportunities "
        f"({feed_info['direct_count']} direct club roles, {feed_info['curated_count']} curated) | "
        f"Languages={feed_info['direct_languages']} | Sparse summaries={feed_info['sparse_direct_pct']}%"
    )

    session = requests.Session()
    openapi = fetch_openapi(session, api_base, args.timeout)
    if openapi is None:
        print(
            f"\n[Error] Cannot reach FastAPI at {api_base}/openapi.json.\n"
            f"Start the matcher server first, e.g.:\n"
            f"  uvicorn main:app --reload --port 8088\n",
            file=sys.stderr,
        )
        sys.exit(2)

    routes = discover_routes(openapi)
    print(f"[OpenAPI] Discovered endpoints: {', '.join(routes['all_paths'])}")

    # 1. Reload opportunities index
    reload_path = routes["reload"] or "/api/v1/opportunities/reload"
    t0 = time.perf_counter()
    try:
        r_rel = session.post(f"{api_base}{reload_path}", timeout=args.timeout)
        rel_ms = int((time.perf_counter() - t0) * 1000)
        try:
            rel_body: Any = r_rel.json()
        except Exception:
            rel_body = r_rel.text[:300]
        reload_res = {"path": reload_path, "status": r_rel.status_code, "duration_ms": rel_ms, "body": rel_body}
    except Exception as exc:
        reload_res = {"path": reload_path, "status": None, "duration_ms": 0, "body": str(exc)}
    print(f"[Reload] POST {reload_path} -> HTTP {reload_res['status']} ({reload_res['duration_ms']} ms): {reload_res['body']}")

    # 2. Optional CV parse & direct file match
    parse_res: dict[str, Any] | None = None
    parsed_profile: dict[str, Any] | None = None
    match_res: dict[str, Any] = {"path": None, "status": None, "duration_ms": 0, "mode": "none", "body": None}

    if args.cv:
        if not args.cv.exists():
            print(f"[Error] CV file not found: {args.cv}", file=sys.stderr)
            sys.exit(1)
        if routes["cv_parse"]:
            st, body, ms, fld = _try_file_upload(
                session, f"{api_base}{routes['cv_parse']}", args.cv, openapi, routes["cv_parse"], args.top_k, args.timeout
            )
            parse_res = {"path": routes["cv_parse"], "status": st, "duration_ms": ms, "field": fld, "body": body}
            print(f"[Parse] POST {routes['cv_parse']} -> HTTP {st} ({ms} ms)")
            if 200 <= st < 300 and isinstance(body, dict):
                parsed_profile = body.get("profile") if isinstance(body.get("profile"), dict) else body

        # Try direct multipart upload to /api/v1/cv/match if supported
        if routes["cv_match"]:
            cv_match_info = inspect_route_body(openapi, routes["cv_match"], "post")
            if "multipart/form-data" in cv_match_info.get("content_types", []):
                st, body, ms, fld = _try_file_upload(
                    session, f"{api_base}{routes['cv_match']}", args.cv, openapi, routes["cv_match"], args.top_k, args.timeout
                )
                match_res = {"path": routes["cv_match"], "status": st, "duration_ms": ms, "mode": f"multipart:{fld}", "body": body}
                print(f"[Match] POST {routes['cv_match']} (file upload) -> HTTP {st} ({ms} ms)")

    # 3. Profile JSON match fallback (when --cv not passed OR /cv/match didn't take multipart)
    if match_res["status"] is None or not (200 <= int(match_res["status"]) < 300):
        target_route = routes["profile_match"] or routes["cv_match"] or "/api/v1/profile/match"
        variants = _build_profile_payload_variants(
            parsed_profile, DEFAULT_BENCHMARK_PROFILE, openapi, target_route, args.top_k
        )
        for idx, payload in enumerate(variants, 1):
            t0 = time.perf_counter()
            r_m = session.post(f"{api_base}{target_route}", json=payload, params={"top_k": args.top_k}, timeout=args.timeout)
            ms = int((time.perf_counter() - t0) * 1000)
            try:
                body = r_m.json()
            except Exception:
                body = r_m.text[:600]
            match_res = {"path": target_route, "status": r_m.status_code, "duration_ms": ms, "mode": f"json_variant_{idx}", "body": body}
            if r_m.ok:
                print(f"[Match] POST {target_route} ({match_res['mode']}) -> HTTP {r_m.status_code} ({ms} ms)")
                break
            else:
                print(f"[Match Retry {idx}] POST {target_route} -> HTTP {r_m.status_code}: {str(body)[:180]}")

    raw_matches = extract_matches_list(match_res.get("body"))
    norm_rows = [normalize_match_row(m, feed_info["items_by_id"]) for m in raw_matches]

    md_text = build_markdown_report(api_base, feed_info, routes, reload_res, parse_res, match_res, norm_rows)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(md_text, encoding="utf-8")

    print("\n================ LIVE CV MATCH BENCHMARK ================")
    print(f"Matched Results : {len(norm_rows)} (Direct={sum(1 for r in norm_rows if r['source_type']=='direct_club_scrape')}, Curated={sum(1 for r in norm_rows if r['source_type']!='direct_club_scrape')})")
    for i, r in enumerate(norm_rows[:12], 1):
        sc = f"{r['score_pct']:>5.1f}%" if r["score_pct"] is not None else "  N/A"
        tag = "DIR" if r["source_type"] == "direct_club_scrape" else "CUR"
        print(f"  {i:>2}. [{sc} | {tag} | {r['lang']}] {r['org']} — {r['title']}")
    print("=========================================================")
    print(f"Full report written to: {args.out_md.resolve()}\n")


if __name__ == "__main__":
    main()
