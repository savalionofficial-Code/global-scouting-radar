#!/usr/bin/env python3
"""
Apply Audit #1 verified endpoint fixes to data/clubs_registry.json:
  1. FC Bayern Munich -> SAP SuccessFactors RMK static HTML table
     (https://careers.fcbayern.com/go/Alle-Jobangebote-anzeigen/8774701/)
  2. Real Salt Lake -> Dedicated Miller Sports & Entertainment TeamWork Online slug
     (https://www.teamworkonline.com/multiple-properties/miller-sports-entertainment/real-salt-lake)
"""

from __future__ import annotations

import json
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parent.parent / "data" / "clubs_registry.json"

UPDATES = {
    "bayern_munich": {
        "career_url": "https://careers.fcbayern.com/go/Alle-Jobangebote-anzeigen/8774701/",
        "feed_endpoint": "https://careers.fcbayern.com/go/Alle-Jobangebote-anzeigen/8774701/",
        "notes": "Verified SAP SuccessFactors RMK static HTML job table (replaces fcbayern.com/de/karriere redirect).",
    },
    "real_salt_lake": {
        "career_url": "https://www.teamworkonline.com/multiple-properties/miller-sports-entertainment/real-salt-lake",
        "feed_endpoint": "https://www.teamworkonline.com/multiple-properties/miller-sports-entertainment/real-salt-lake",
        "company_filter": "Real Salt Lake",
        "notes": "Verified dedicated Miller Sports & Entertainment TeamWork Online board.",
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
    print(f"Saved {REGISTRY_PATH} ({changed} clubs updated).")


if __name__ == "__main__":
    main()
