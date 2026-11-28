#!/usr/bin/env python3
"""
Safely injects <script src="coverage-health.js" defer></script> into
frontend/global-scouting-map.html without modifying any existing map,
CV matcher, or Feed Sync code. Creates a one-time .bak backup first.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAP_HTML = PROJECT_ROOT / "frontend" / "global-scouting-map.html"
SCRIPT_TAG = '<script src="coverage-health.js" defer></script>'


def main() -> None:
    if not MAP_HTML.exists():
        print(f"Could not find {MAP_HTML}", file=sys.stderr)
        sys.exit(1)

    content = MAP_HTML.read_text(encoding="utf-8")
    if "coverage-health.js" in content:
        print(f"Already wired: {MAP_HTML} already loads coverage-health.js.")
        return

    backup = MAP_HTML.with_suffix(".html.bak")
    if not backup.exists():
        shutil.copyfile(MAP_HTML, backup)
        print(f"Created backup: {backup}")

    if "</body>" in content:
        updated = content.replace("</body>", f"  {SCRIPT_TAG}\n</body>", 1)
    else:
        updated = content + f"\n{SCRIPT_TAG}\n"

    MAP_HTML.write_text(updated, encoding="utf-8")
    print(f"Injected {SCRIPT_TAG} into {MAP_HTML}.")


if __name__ == "__main__":
    main()
