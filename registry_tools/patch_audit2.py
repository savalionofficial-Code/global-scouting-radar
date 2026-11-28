#!/usr/bin/env python3
"""
Apply Audit #2 verified endpoint fixes to data/clubs_registry.json:
  Moves the 4 MLS clubs blocked by Cloudflare on TeamWork Online's
  `/multiple-properties/...` routes onto verified `/soccer-jobs/...` routes:
    - Real Salt Lake -> /soccer-jobs/real-salt-lake/real-salt-lake
    - Charlotte FC, Colorado Rapids, LA Galaxy -> /soccer-jobs/mls/mls-league-office-soccer-united-marketing
"""

from __future__ import annotations

import json
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "data" / "clubs_registry.json"
MLS_SHARED = "https://www.teamworkonline.com/soccer-jobs/mls/mls-league-office-soccer-united-marketing"

UPDATES = {
    "charlotte_fc": {
        "career_url": MLS_SHARED,
        "feed_endpoint": MLS_SHARED,
        "company_filter": "Charlotte FC",
        "notes": "Routed via official MLS /soccer-jobs/ directory (avoids Cloudflare 403 on /multiple-properties/).",
    },
    "colorado_rapids": {
        "career_url": MLS_SHARED,
        "feed_endpoint": MLS_SHARED,
        "company_filter": "Colorado Rapids",
        "notes": "Routed via official MLS /soccer-jobs/ directory (avoids Cloudflare 403 on /multiple-properties/).",
    },
    "la_galaxy": {
        "career_url": MLS_SHARED,
        "feed_endpoint": MLS_SHARED,
        "company_filter": "LA Galaxy",
        "notes": "Routed via official MLS /soccer-jobs/ directory (avoids Cloudflare 403 on /multiple-properties/).",
    },
    "real_salt_lake": {
        "career_url": "https://www.teamworkonline.com/soccer-jobs/real-salt-lake/real-salt-lake",
        "feed_endpoint": "https://www.teamworkonline.com/soccer-jobs/real-salt-lake/real-salt-lake",
        "company_filter": "Real Salt Lake",
        "notes": "Verified dedicated /soccer-jobs/real-salt-lake/real-salt-lake board (avoids /multiple-properties/ 403).",
    },
}


def main() -> None:
    data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    changed = 0
    for club in data.get("clubs", []):
        cid = club.get("club_id")
        if cid in UPDATES:
            club.update(UPDATES[cid])
            changed += 1
            print(f"Updated {cid} -> {club['feed_endpoint']}")

    REGISTRY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {REGISTRY_PATH} ({changed} MLS clubs updated).")


if __name__ == "__main__":
    main()
