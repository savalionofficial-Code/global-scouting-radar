#!/usr/bin/env python3
"""
Global Scouting Radar -- >99% Reliability Polish Patcher
========================================================
Applies 4 targeted reliability upgrades to registry_tools/direct_scraper.py:
  1. Adds "careers.cityfootballgroup.com" to SHARED_TEAMWORK_PATTERNS.
  2. Enables Playwright fallback for Workday specifically on HTTP 429.
  3. Bumps CLI --timeout default from 20 -> 30s.
  4. Adds 2.5s per-host throttle for *.hibob.com.
"""

from __future__ import annotations

import py_compile
import re
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")
    patched = norm
    changes: list[str] = []

    # 1. Add careers.cityfootballgroup.com to SHARED_TEAMWORK_PATTERNS
    if "careers.cityfootballgroup.com" not in patched:
        m = re.search(r"(SHARED_TEAMWORK_PATTERNS\s*=\s*\([^\)]*?)(\n\))", patched, re.S)
        if m:
            block = m.group(1)
            if not block.rstrip().endswith(","):
                block = block.rstrip() + ","
            replacement = block + '\n    "careers.cityfootballgroup.com",\n)'
            patched = patched[:m.start()] + replacement + patched[m.end():]
            changes.append("Added careers.cityfootballgroup.com to SHARED_TEAMWORK_PATTERNS (fixes Bahia & Troyes)")
        else:
            print("[Warn] Could not locate SHARED_TEAMWORK_PATTERNS block.")

    # 2. Allow Playwright fallback for Workday specifically on HTTP 429
    if "workday_429_pw_allowed" not in patched:
        fn_m = re.search(r"(def should_use_playwright_fallback\([^\)]*\).*?)(?=\ndef |\nclass |\Z)", patched, re.S)
        if fn_m:
            fn_body = fn_m.group(1)
            new_fn_body = fn_body
            p1 = re.compile(
                r'([ \t]+)if\s+provider\s*==\s*["\']workday["\']\s*:\s*\n\1[ \t]+return\s+False'
            )
            p2 = re.compile(
                r'([ \t]+)if\s+provider\s+in\s+[\(\{]([^\)\}]*["\']workday["\'][^\)\}]*)[\)\}]\s*:\s*\n\1[ \t]+return\s+False'
            )
            if p1.search(new_fn_body):
                new_fn_body = p1.sub(
                    r'\1# workday_429_pw_allowed: allow Playwright fallback when Workday CXS returns HTTP 429\n'
                    r'\1if provider == "workday" and outcome.http_status != 429:\n'
                    r'\1    return False',
                    new_fn_body,
                    count=1,
                )
            elif p2.search(new_fn_body):
                def _repl_in(match: re.Match[str]) -> str:
                    indent = match.group(1)
                    items = match.group(2)
                    return (
                        f'{indent}# workday_429_pw_allowed: allow Playwright fallback when Workday CXS returns HTTP 429\n'
                        f'{indent}if provider == "workday" and outcome.http_status == 429:\n'
                        f'{indent}    return True\n'
                        f'{indent}if provider in ({items}):\n'
                        f'{indent}    return False'
                    )
                new_fn_body = p2.sub(_repl_in, new_fn_body, count=1)

            if new_fn_body != fn_body:
                patched = patched[:fn_m.start()] + new_fn_body + patched[fn_m.end():]
                changes.append("Enabled Playwright fallback on Workday HTTP 429 (fixes PSG & Southampton on cloud runs)")
            else:
                print("[Warn] Could not find Workday exclusion inside should_use_playwright_fallback().")
        else:
            print("[Warn] Could not locate should_use_playwright_fallback().")

    # 3. Raise CLI --timeout default from 20 -> 30
    t_pat = re.compile(
        r'(["\']--timeout["\'][^\)]*?default\s*=\s*)20(\b[^\)]*\))',
        re.S,
    )
    if t_pat.search(patched):
        patched = t_pat.sub(r"\g<1>30\g<2>", patched, count=1)
        changes.append("Bumped CLI --timeout default 20s -> 30s (fixes Bayern Munich cloud read timeouts)")

    # 4. Add HiBob throttle (2.5s) in _min_interval_for_host() to curb Fulham HTTP 429s
    if '"hibob.com"' not in patched:
        wd_anchor = '        if h == "myworkdayjobs.com" or h.endswith(".myworkdayjobs.com"):\n            return "myworkdayjobs.com", 3.2'
        if wd_anchor in patched:
            patched = patched.replace(
                wd_anchor,
                wd_anchor + '\n        if h == "hibob.com" or h.endswith(".hibob.com"):\n            return "hibob.com", 2.5',
                1,
            )
            changes.append("Added 2.5s per-host throttle for *.hibob.com (curbs Fulham HTTP 429)")

    if not changes:
        print(f"No changes needed (already polished): {target}")
        return

    backup = target.with_name(target.name + ".pre_reliability_polish.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully applied {len(changes)} polish upgrade(s) to {target}:")
    for ch in changes:
        print(f"  + {ch}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    patch_scraper(p)