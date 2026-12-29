#!/usr/bin/env python3
"""
Global Scouting Radar -- Post-Scrape ntfy.sh Push Notifier (Hard-Gate Filtered)
===============================================================================
Sends instant Android push alerts via ntfy.sh ONLY for high-signal roles that:
  1. Trigger on: New Today, Reposted/Urgent, OR Tier-2 Ecosystem (Vendor/Agency/Fed)
  2. Pass Hard-Gate Eligibility:
       - UK Right-to-Work compatible (UK roles pass; non-UK roles rejected if
         no_sponsorship / right_to_work_required / local_only_likely)
       - Paid filter (excludes volunteer/unpaid; casual/match-fee allowed only
         within local commute radius)
       - Commute OR Stack Fit (within 60 miles of Home Base OR matches core
         analytics/scouting stack & target role keywords)
  3. Have not already been alerted (deduplicated in `scouting_history.db` ->
     `ntfy_alerts_sent`, re-alerting only if `repost_count` increases).

Usage:
  python registry_tools/notify_ntfy.py --dry-run
  python registry_tools/notify_ntfy.py --test-ping
  python registry_tools/notify_ntfy.py --seed-existing
  python registry_tools/notify_ntfy.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "scouting_history.db"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"
RADAR_URL = "https://savalionofficial-code.github.io/global-scouting-radar/frontend/global-scouting-map.html"

DEFAULT_HOME_LAT = 54.9981
DEFAULT_HOME_LON = -1.4322
DEFAULT_COMMUTE_MILES = 60.0

DEFAULT_STACK_TOOLS = {
    "python",
    "sql",
    "pytorch",
    "pandas",
    "scikit-learn",
    "statsbomb",
    "metrica sports",
    "tracking data",
    "computer vision",
    "wyscout",
    "opta / stats perform",
    "skillcorner",
    "impect",
    "pfsa scouting",
}

TARGET_ROLE_RE = re.compile(
    r"\b(?:recruitment\s+analyst|technical\s+scout|scouting\s+analyst|data\s+scientist|"
    r"data\s+analyst|football\s+analyst|performance\s+analyst|quantitative|"
    r"machine\s+learning|computer\s+vision|research\s+scientist|tracking\s+data|"
    r"talent\s+id(?:entification)?|first\s+team\s+scout|opposition\s+analyst)\b",
    re.I,
)

VOLUNTEER_RE = re.compile(r"\b(?:volunteer|unpaid|expenses\s+only|vrijwillig|ehrenamt)\b", re.I)
CASUAL_RE = re.compile(r"\b(?:casual|part[\s-]?time|per\s+match|per\s+game|per\s+report|match\s+fee|zero[\s-]?hour)\b", re.I)

UK_TEXT_RE = re.compile(
    r"\b(?:united\s+kingdom|uk\b|england|scotland|wales|northern\s+ireland|britain|"
    r"premier\s+league|championship|league\s+one|league\s+two|efl|wsl|"
    r"london|manchester|liverpool|leeds|newcastle|sunderland|middlesbrough|gateshead|"
    r"birmingham|wolverhampton|sheffield|nottingham|bristol|cardiff|swansea|glasgow|"
    r"edinburgh|burton|stoke|ipswich|southampton|brighton|watford|bolton|preston|"
    r"blackburn|burnley|hull|derby|coventry|norwich|portsmouth|plymouth|exeter|lincoln)\b",
    re.I,
)


SPEC_FLAG_LABELS = {
    "years_lowered": "Exp Lowered",
    "essential_to_desirable": "Ess -> Des",
    "criteria_trimmed": "Criteria Trimmed",
    "hybrid_or_remote_unlocked": "Hybrid/Remote Added",
    "salary_disclosed_or_raised": "Salary Added/Up",
    "immediate_start": "Immediate Start",
    "rolling_interviews": "Rolling Interviews",
    "urgent_hire": "Urgent Hire",
    "closing_date_changed": "Deadline Shifted",
}


def _fmt_spec_flag(flag: str) -> str:
    k = str(flag or "").strip()
    return SPEC_FLAG_LABELS.get(k, k.replace("_", " ").title())


def _extract_spec_drift(opp: dict[str, Any]) -> tuple[list[str], list[str], str, str]:
    jd_intel = opp.get("jd_intel") if isinstance(opp.get("jd_intel"), dict) else {}
    si = jd_intel.get("spec_intel") if isinstance(jd_intel.get("spec_intel"), dict) else {}
    if not si and isinstance(opp.get("spec_intel"), dict):
        si = opp["spec_intel"]
    softening = [str(x).strip() for x in (si.get("softening_flags") or []) if str(x).strip()]
    urgency = [str(x).strip() for x in (si.get("urgency_flags") or []) if str(x).strip()]
    diff_summary = str(si.get("diff_summary") or "").strip()
    if softening or urgency:
        s_part = "|".join(sorted(set(softening)))
        u_part = "|".join(sorted(set(urgency)))
        d_part = hashlib.sha1(diff_summary.encode("utf-8", errors="ignore")).hexdigest()[:10] if diff_summary else ""
        spec_sig = f"{s_part}::{u_part}::{d_part}"
    else:
        spec_sig = ""
    return softening, urgency, diff_summary, spec_sig

def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_miles = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r_miles * math.asin(min(1.0, math.sqrt(a)))


def make_opp_key(opp: dict[str, Any]) -> str:
    raw = str(opp.get("role_fingerprint") or opp.get("id") or opp.get("url") or f"{opp.get('org', '')}|{opp.get('title', '')}")
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:20]


def is_uk_role(opp: dict[str, Any]) -> bool:
    country = str(opp.get("country") or "").strip().lower()
    if country in ("united kingdom", "uk", "england", "scotland", "wales", "northern ireland", "great britain"):
        return True
    if country and country not in ("", "unknown", "europe", "remote"):
        return False

    hay = " ".join(
        str(opp.get(k) or "")
        for k in ("location", "competition", "league", "league_id", "org")
    )
    if UK_TEXT_RE.search(hay):
        return True

    lat = opp.get("lat")
    lon = opp.get("lon") if opp.get("lon") is not None else opp.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        if 49.8 <= float(lat) <= 60.9 and -8.2 <= float(lon) <= 1.8:
            if not (float(lat) < 51.2 and float(lon) > 1.4):
                return True
    return False


def get_distance_miles(opp: dict[str, Any], home_lat: float, home_lon: float) -> float | None:
    lat = opp.get("lat")
    lon = opp.get("lon") if opp.get("lon") is not None else opp.get("lng")
    if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
        return round(haversine_miles(home_lat, home_lon, float(lat), float(lon)), 1)
    return None


def evaluate_alert_candidate(
    opp: dict[str, Any],
    *,
    home_lat: float,
    home_lon: float,
    commute_miles: float,
    stack_tools: set[str],
    allow_non_en_only: bool = False,
) -> dict[str, Any] | None:
    if not isinstance(opp, dict):
        return None

    title = str(opp.get("title") or "").strip()
    org = str(opp.get("org") or opp.get("club") or "").strip()
    if not title or not org:
        return None

    source_type = str(opp.get("source_type") or "")
    if source_type == "curated_pathway":
        return None

    jd = opp.get("jd_structured") if isinstance(opp.get("jd_structured"), dict) else {}
    summary = str(opp.get("summary") or "")
    combined_low = f"{title}\n{summary}".lower()

    # 1. Trigger Check: New Today | Reposted | Tier-2 Ecosystem
    days_open = opp.get("days_open")
    repost_count = int(opp.get("repost_count") or 0)
    is_reposted = bool(opp.get("is_reposted") or repost_count > 0 or str(opp.get("urgency_tier") or "").lower() == "reposted")
    is_new_today = bool(
        str(opp.get("urgency_tier") or "").lower() == "new_today"
        or (isinstance(days_open, (int, float)) and float(days_open) < 1.0)
    )
    is_tier2 = source_type == "ecosystem_tier2"

    softening_flags, urgency_flags, diff_summary, spec_sig = _extract_spec_drift(opp)
    has_softening = bool(softening_flags)
    has_urgency = bool(urgency_flags)
    has_spec_drift = has_softening or has_urgency

    triggers: list[str] = []
    if has_softening:
        triggers.append("Spec Softened: " + ", ".join(_fmt_spec_flag(f) for f in softening_flags[:2]))
    if has_urgency:
        triggers.append("Spec Urgent: " + ", ".join(_fmt_spec_flag(f) for f in urgency_flags[:2]))
    if is_reposted:
        triggers.append(f"Reposted ({max(1, repost_count)}x)")
    if is_new_today and not is_tier2:
        triggers.append("New Today")
    if is_tier2:
        cat = str(opp.get("org_category") or "vendor").replace("_", " ").title()
        triggers.append(f"Tier-2 {cat}")

    if not triggers:
        return None

    # 2. Hard Gate A: UK Right-to-Work & Language Gate
    uk_role = is_uk_role(opp)
    visa_friction = str(jd.get("visa_friction") or opp.get("visa_friction") or "unspecified").lower()
    if not uk_role and visa_friction in ("no_sponsorship", "right_to_work_required", "local_only_likely"):
        return None

    if not allow_non_en_only:
        req_langs = [str(x).lower() for x in (jd.get("languages_required") or opp.get("languages_required") or [])]
        non_en = [l for l in req_langs if l != "english"]
        if non_en and "english" not in req_langs:
            return None

    # 3. Hard Gate B: Paid Filter
    comp_signal = str(jd.get("comp_signal") or "").lower()
    if comp_signal == "volunteer_unpaid" or VOLUNTEER_RE.search(combined_low):
        return None

    dist_mi = get_distance_miles(opp, home_lat, home_lon)
    within_commute = dist_mi is not None and dist_mi <= commute_miles

    is_casual = comp_signal in ("casual_part_time", "match_fee") or bool(CASUAL_RE.search(title))
    if is_casual and not within_commute:
        return None

    # 4. Hard Gate C: Commute Radius OR Stack / Target-Role Fit
    tools_all = [str(t) for t in (jd.get("tools_all") or opp.get("tools_all") or [])]
    matched_tools = [t for t in tools_all if t.lower() in stack_tools]
    role_match = bool(TARGET_ROLE_RE.search(title))
    track_low = str(opp.get("track") or opp.get("roleTrack") or "").lower()
    is_data_track = any(k in track_low for k in ("data", "quant", "analytics", "scout"))

    if not (within_commute or matched_tools or (role_match and (uk_role or is_tier2 or visa_friction == "sponsorship_available"))):
        return None

    fit_reasons: list[str] = []
    if within_commute and dist_mi is not None:
        fit_reasons.append(f"{dist_mi:.0f} mi from Home")
    if matched_tools:
        fit_reasons.append("Stack: " + ", ".join(matched_tools[:4]))
    elif role_match and is_data_track:
        fit_reasons.append("Core Role Match")

    sal_raw = jd.get("salary_raw") or (opp.get("salary_extracted") or {}).get("raw")
    if sal_raw:
        fit_reasons.append(f"Salary: {sal_raw}")
    elif comp_signal == "intern_or_stipend":
        fit_reasons.append("Internship/Placement")
    elif is_casual:
        fit_reasons.append("Casual/Part-Time")

    if not uk_role and visa_friction == "sponsorship_available":
        fit_reasons.append("Visa Sponsorship Stated")
    elif uk_role:
        fit_reasons.append("UK RTW")

    priority = 4 if (within_commute or is_reposted or has_spec_drift) else 3
    score = (
        (40 if within_commute else 0)
        + (35 if has_softening else 0)
        + (20 if has_urgency else 0)
        + (25 if is_reposted else 0)
        + (20 if is_new_today else 0)
        + (15 if is_tier2 else 0)
        + min(20, len(matched_tools) * 6)
        + (10 if sal_raw else 0)
    )

    return {
        "opp_key": make_opp_key(opp),
        "opp_id": str(opp.get("id") or ""),
        "org": org,
        "title": title,
        "location": str(opp.get("location") or opp.get("country") or ""),
        "url": str(opp.get("url") or opp.get("apply_url") or RADAR_URL).strip(),
        "triggers": triggers,
        "fit_reasons": fit_reasons,
        "repost_count": repost_count,
        "distance_mi": dist_mi,
        "within_commute": within_commute,
        "priority": priority,
        "score": score,
        "is_tier2": is_tier2,
        "is_reposted": is_reposted,
        "softening_flags": softening_flags,
        "urgency_flags": urgency_flags,
        "has_softening": has_softening,
        "has_urgency": has_urgency,
        "has_spec_drift": has_spec_drift,
        "diff_summary": diff_summary,
        "spec_sig": spec_sig,
    }


def ensure_alert_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ntfy_alerts_sent (
            opp_key TEXT PRIMARY KEY,
            opp_id TEXT,
            org TEXT,
            title TEXT,
            last_repost_count INTEGER DEFAULT 0,
            last_spec_sig TEXT DEFAULT '',
            last_triggers TEXT,
            sent_utc TEXT NOT NULL
        )
        """
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(ntfy_alerts_sent)").fetchall()}
    if "last_spec_sig" not in cols:
        conn.execute("ALTER TABLE ntfy_alerts_sent ADD COLUMN last_spec_sig TEXT DEFAULT ''")
    conn.commit()


def filter_unsent_alerts(conn: sqlite3.Connection, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ensure_alert_schema(conn)
    unsent: list[dict[str, Any]] = []
    for cand in candidates:
        row = conn.execute(
            "SELECT last_repost_count, last_spec_sig FROM ntfy_alerts_sent WHERE opp_key = ?",
            (cand["opp_key"],),
        ).fetchone()
        if row is None:
            unsent.append(cand)
            continue
        prev_repost = int(row[0] or 0)
        prev_sig = str(row[1] or "")
        cur_sig = str(cand.get("spec_sig") or "")
        if int(cand.get("repost_count") or 0) > prev_repost or (cur_sig and cur_sig != prev_sig):
            unsent.append(cand)
    unsent.sort(key=lambda x: (-x["score"], x["org"], x["title"]))
    return unsent


def record_sent_alerts(conn: sqlite3.Connection, alerts: list[dict[str, Any]], now_iso: str) -> None:
    ensure_alert_schema(conn)
    for a in alerts:
        conn.execute(
            """
            INSERT INTO ntfy_alerts_sent (opp_key, opp_id, org, title, last_repost_count, last_spec_sig, last_triggers, sent_utc)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(opp_key) DO UPDATE SET
                opp_id = excluded.opp_id,
                org = excluded.org,
                title = excluded.title,
                last_repost_count = excluded.last_repost_count,
                last_spec_sig = CASE WHEN excluded.last_spec_sig != '' THEN excluded.last_spec_sig ELSE ntfy_alerts_sent.last_spec_sig END,
                last_triggers = excluded.last_triggers,
                sent_utc = excluded.sent_utc
            """,
            (
                a["opp_key"],
                a["opp_id"],
                a["org"],
                a["title"],
                int(a.get("repost_count") or 0),
                str(a.get("spec_sig") or ""),
                ", ".join(a["triggers"]),
                now_iso,
            ),
        )
    conn.commit()


def _ascii_header(val: str, max_len: int = 160) -> str:
    clean = val.encode("ascii", errors="ignore").decode("ascii")
    clean = re.sub(r"[\r\n]+", " ", clean).strip()
    return clean[:max_len]


def send_ntfy_message(
    *,
    server: str,
    topic: str,
    title: str,
    body: str,
    priority: int = 3,
    tags: str = "soccer",
    click_url: str = RADAR_URL,
    actions: str = "",
    token: str = "",
    timeout: int = 15,
) -> int:
    endpoint = f"{server.rstrip('/')}/{topic.strip().lstrip('/')}"
    headers = {
        "Title": _ascii_header(title),
        "Priority": str(min(5, max(1, priority))),
        "Tags": _ascii_header(tags),
        "Click": _ascii_header(click_url, max_len=400),
        "Content-Type": "text/plain; charset=utf-8",
    }
    if actions:
        headers["Actions"] = _ascii_header(actions, max_len=600)
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"

    req = urllib.request.Request(endpoint, data=body.encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(getattr(resp, "status", 200) or 200)


def dispatch_alerts(
    alerts: list[dict[str, Any]],
    *,
    server: str,
    topic: str,
    token: str = "",
    max_individual: int = 3,
) -> int:
    if not alerts:
        return 0

    sent_msgs = 0
    if len(alerts) <= max_individual:
        individual = alerts
        digest_rest: list[dict[str, Any]] = []
    else:
        individual = alerts[: max(1, max_individual - 1)]
        digest_rest = alerts[len(individual) :]

    for a in individual:
        trig_str = " | ".join(a["triggers"])
        hdr_title = f"[{trig_str}] {a['org']}"
        lines = [
            f"{a['title']}",
            f"Location: {a['location'] or 'Unspecified'}",
            "Fit: " + (" | ".join(a["fit_reasons"]) if a["fit_reasons"] else "Passed Hard Gates"),
        ]
        if a.get("has_spec_drift"):
            flag_bits = [_fmt_spec_flag(f) for f in (a.get("softening_flags") or []) + (a.get("urgency_flags") or [])]
            if flag_bits:
                lines.append("Signals: " + ", ".join(flag_bits[:4]))
            diff_sum = str(a.get("diff_summary") or "").strip()
            if diff_sum:
                lines.append("Diff: " + diff_sum[:220])
        tag_parts = ["soccer"]
        if a.get("has_softening") or a.get("has_urgency"):
            tag_parts.extend(["rotating_light", "zap"])
        elif a["is_reposted"]:
            tag_parts.append("rotating_light")
        elif a["within_commute"]:
            tag_parts.append("round_pushpin")
        elif a["is_tier2"]:
            tag_parts.append("chart_with_upwards_trend")
        else:
            tag_parts.append("sparkles")

        actions = f"view, Open JD, {a['url']}; view, Open Radar, {RADAR_URL}"
        send_ntfy_message(
            server=server,
            topic=topic,
            title=hdr_title,
            body="\n".join(lines),
            priority=a["priority"],
            tags=",".join(tag_parts),
            click_url=a["url"],
            actions=actions,
            token=token,
        )
        sent_msgs += 1

    if digest_rest:
        hdr_title = f"Scouting Radar: +{len(digest_rest)} more eligible role(s)"
        lines = []
        for a in digest_rest[:10]:
            trig = a["triggers"][0]
            why = a["fit_reasons"][0] if a["fit_reasons"] else a["location"]
            lines.append(f"- [{trig}] {a['org']}: {a['title']} ({why})")
        if len(digest_rest) > 10:
            lines.append(f"...and {len(digest_rest) - 10} more on the live Radar.")

        digest_prio = 4 if any(x.get("has_spec_drift") or x.get("is_reposted") for x in digest_rest) else 3
        send_ntfy_message(
            server=server,
            topic=topic,
            title=hdr_title,
            body="\n".join(lines),
            priority=digest_prio,
            tags="soccer,rotating_light" if digest_prio >= 4 else "soccer,bell",
            click_url=RADAR_URL,
            actions=f"view, Open Radar, {RADAR_URL}",
            token=token,
        )
        sent_msgs += 1

    return sent_msgs


def _env_float(name: str, default: float) -> float:
    raw = (os.environ.get(name) or "").strip()
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


def main() -> None:
    ap = argparse.ArgumentParser(description="Send Hard-Gate filtered ntfy.sh alerts for New Today, Reposted & Tier-2 scouting roles.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--topic", type=str, default=(os.environ.get("NTFY_TOPIC") or "").strip())
    ap.add_argument("--server", type=str, default=(os.environ.get("NTFY_SERVER") or "").strip() or "https://ntfy.sh")
    ap.add_argument("--token", type=str, default=(os.environ.get("NTFY_TOKEN") or "").strip())
    ap.add_argument("--home-lat", type=float, default=_env_float("GSR_HOME_LAT", DEFAULT_HOME_LAT))
    ap.add_argument("--home-lon", type=float, default=_env_float("GSR_HOME_LON", DEFAULT_HOME_LON))
    ap.add_argument("--commute-miles", type=float, default=_env_float("GSR_COMMUTE_MILES", DEFAULT_COMMUTE_MILES))
    ap.add_argument("--dry-run", action="store_true", help="Evaluate filters and print alerts without sending or updating SQLite.")
    ap.add_argument("--test-ping", action="store_true", help="Send a single verification ping to your phone via ntfy.sh.")
    ap.add_argument("--seed-existing", action="store_true", help="Mark current matching roles as already alerted in SQLite without sending.")
    args = ap.parse_args()

    if args.test_ping:
        if not args.topic:
            raise SystemExit("Set --topic or NTFY_TOPIC env var before running --test-ping.")
        code = send_ntfy_message(
            server=args.server,
            topic=args.topic,
            title="Global Scouting Radar -- Alerts Active",
            body=(
                f"Push alerts connected! Filtering for New Today, Reposted & Tier-2 roles passing "
                f"UK RTW + Paid + ({args.commute_miles:.0f} mi Commute OR Analytics/Scouting Stack)."
            ),
            priority=3,
            tags="soccer,white_check_mark",
            click_url=RADAR_URL,
            actions=f"view, Open Radar, {RADAR_URL}",
            token=args.token,
        )
        print(f"[ntfy] Test ping delivered cleanly (HTTP {code}) to {args.server.rstrip('/')}/{args.topic}.")
        return

    if not args.opps.exists():
        print(f"[ntfy] {args.opps} not found -- skipping.")
        return

    raw = json.loads(args.opps.read_text(encoding="utf-8"))
    items = raw.get("opportunities", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])

    env_stack = (os.environ.get("GSR_STACK_SKILLS") or "").strip()
    stack_tools = (
        {s.strip().lower() for s in env_stack.split(",") if s.strip()}
        if env_stack
        else set(DEFAULT_STACK_TOOLS)
    )

    candidates: list[dict[str, Any]] = []
    for opp in items:
        res = evaluate_alert_candidate(
            opp,
            home_lat=args.home_lat,
            home_lon=args.home_lon,
            commute_miles=args.commute_miles,
            stack_tools=stack_tools,
        )
        if res is not None:
            candidates.append(res)

    args.db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(args.db))
    try:
        unsent = filter_unsent_alerts(conn, candidates)
        print(f"[ntfy] Evaluated {len(items)} roles -> {len(candidates)} passed Hard Gates -> {len(unsent)} new unsent alert(s).")
        for a in unsent:
            print(f"  * [{' | '.join(a['triggers'])}] {a['org']} -- {a['title']} ({' | '.join(a['fit_reasons'])})")

        if args.seed_existing:
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            record_sent_alerts(conn, unsent, now_iso)
            print(f"[ntfy] Seeded {len(unsent)} existing role(s) into ntfy_alerts_sent.")
            return

        if args.dry_run:
            print("[ntfy] Dry run -- no push notifications sent and SQLite not modified.")
            return

        if not args.topic:
            print("[ntfy] NTFY_TOPIC secret not configured -- skipping push delivery.")
            return

        if not unsent:
            print("[ntfy] No new high-suitability roles to notify today.")
            return

        msg_count = dispatch_alerts(unsent, server=args.server, topic=args.topic, token=args.token)
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        record_sent_alerts(conn, unsent, now_iso)
        print(f"[ntfy] Dispatched {msg_count} push notification(s) covering {len(unsent)} role(s) and recorded in scouting_history.db.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
