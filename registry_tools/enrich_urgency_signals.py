#!/usr/bin/env python3
"""
Backfill Hiring Urgency & Club Cadence signals from data/scouting_history.db
into data/opportunities.json without re-scraping all 391 clubs.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "scouting_history.db"
OPPS_PATH = PROJECT_ROOT / "data" / "opportunities.json"


def compute_urgency_tier(days_open: int | float | None, repost_count: int) -> str:
    if repost_count > 0:
        return "reposted"
    if days_open is None:
        return "active"
    if days_open < 1:
        return "new_today"
    if days_open < 7:
        return "fresh"
    if days_open >= 30:
        return "evergreen"
    return "active"


def load_db_signals(db_path: Path) -> dict[str, dict[str, Any]]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cutoff_90d = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cadence_by_club: dict[str, tuple[int, int]] = {}
    for row in cur.execute(
        """
        SELECT club_id,
               COUNT(DISTINCT role_fingerprint) AS total_seen,
               COUNT(DISTINCT CASE WHEN first_seen_utc >= ? OR last_seen_utc >= ? THEN role_fingerprint END) AS cadence_90d
        FROM jobs_history
        GROUP BY club_id
        """,
        (cutoff_90d, cutoff_90d),
    ):
        cadence_by_club[row["club_id"]] = (int(row["cadence_90d"] or 0), int(row["total_seen"] or 0))

    by_id: dict[str, dict[str, Any]] = {}
    for r in cur.execute(
        "SELECT opportunity_id, club_id, days_open, repost_count FROM jobs_history"
    ):
        c90, tot = cadence_by_club.get(r["club_id"], (1, 1))
        rc = int(r["repost_count"] or 0)
        dopen = int(r["days_open"] or 0)
        by_id[r["opportunity_id"]] = {
            "days_open": dopen,
            "repost_count": rc,
            "is_reposted": rc > 0,
            "club_hiring_cadence_90d": c90,
            "club_total_roles_seen": tot,
            "urgency_tier": compute_urgency_tier(dopen, rc),
        }
    conn.close()
    return by_id


def enrich_opportunities(db_path: Path = DB_PATH, opps_path: Path = OPPS_PATH) -> None:
    if not db_path.exists() or not opps_path.exists():
        raise SystemExit(f"Missing required file: {db_path} or {opps_path}")

    by_id = load_db_signals(db_path)
    payload = json.loads(opps_path.read_text(encoding="utf-8"))
    items = payload.get("opportunities", []) if isinstance(payload, dict) else payload

    enriched = 0
    reposted_n = 0
    active_hirer_n = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        sig = by_id.get(item.get("id", ""))
        if sig:
            item.update(sig)
            enriched += 1
            if sig["is_reposted"]:
                reposted_n += 1
            if sig["club_hiring_cadence_90d"] >= 3:
                active_hirer_n += 1
        else:
            rc = int(item.get("repost_count") or 0)
            item.setdefault("repost_count", rc)
            item.setdefault("is_reposted", rc > 0)
            item.setdefault("urgency_tier", compute_urgency_tier(item.get("days_open"), rc))

    opps_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Enriched {enriched}/{len(items)} roles in {opps_path.name} "
        f"(reposted={reposted_n}, active_hirers_3plus_90d={active_hirer_n})."
    )


if __name__ == "__main__":
    enrich_opportunities()