#!/usr/bin/env python3
"""
Batch A Scraper & UI Support Patcher
====================================
Applies two lightweight, idempotent upgrades:
  1. registry_tools/direct_scraper.py:
     - Recognizes NWSL & USL Championship TeamWork Online directories as cached
       shared league boards (1 HTTP request per league instead of 41).
     - Adds `usa_uslc` to SPRING_AUTUMN_LEAGUES.
     - Expands STRONG_POSITIVE_RE so roles like "First Team Analyst",
       "Academy Analyst", and "Performance Internship" match cleanly.
     - Adds club-name aliases for NWSL, USL Championship, and EFL League One
       in apply_company_filter().
  2. frontend/coverage-health.js:
     - Replaces hardcoded "128-Club Matrix" and "All 6 Leagues" labels with
       dynamic live counts from coverage_summary.json.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRAPER_PATH = PROJECT_ROOT / "registry_tools" / "direct_scraper.py"
HEALTH_JS_PATH = PROJECT_ROOT / "frontend" / "coverage-health.js"


def patch_scraper(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Missing {target}", file=sys.stderr)
        sys.exit(1)

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    if "SHARED_TEAMWORK_PATTERNS" in norm:
        print(f"Already patched: {target} already has Batch A shared-board & alias support.")
        return

    # 1. Add usa_uslc + SHARED_TEAMWORK_PATTERNS constant
    old_spring = 'SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "bra_s1", "jpn_j1", "swe_all"}'
    new_spring = (
        'SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "usa_uslc", "bra_s1", "jpn_j1", "swe_all"}\n'
        'SHARED_TEAMWORK_PATTERNS = (\n'
        '    "mls-league-office-soccer-united-marketing",\n'
        '    "nwslsoccer/nwsl-league-office",\n'
        '    "nwslsoccer/nwsl-jobs",\n'
        '    "usl-soccer-jobs/usl-championship-jobs",\n'
        '    "usl-soccer-jobs/usl-team-jobs",\n'
        ')'
    )
    assert old_spring in norm, "Could not locate SPRING_AUTUMN_LEAGUES"
    patched = norm.replace(old_spring, new_spring, 1)

    # 2. Expand STRONG_POSITIVE_RE for First Team / Academy Analyst & Performance Internship
    old_pos = '    r"analysis\\s+(?:intern|placement|student)|"'
    new_pos = (
        '    r"analysis\\s+(?:intern|placement|student)|"\n'
        '    r"first\\s+team\\s+analy\\w*|academy\\s+analy\\w*|lead\\s+academy\\s+analy\\w*|"\n'
        '    r"club\\s+analy\\w*|performance\\s+intern\\w*|"'
    )
    assert old_pos in patched, "Could not locate STRONG_POSITIVE_RE anchor"
    patched = patched.replace(old_pos, new_pos, 1)

    # 3. Update is_shared_league_board() to recognize MLS + NWSL + USL shared TeamWork Online boards
    old_shared = (
        '    if provider == "teamwork_online" and "mls-league-office-soccer-united-marketing" in ep:\n'
        '        return True'
    )
    new_shared = (
        '    if provider == "teamwork_online" and any(p in ep for p in SHARED_TEAMWORK_PATTERNS):\n'
        '        return True'
    )
    assert old_shared in patched, "Could not locate is_shared_league_board anchor"
    patched = patched.replace(old_shared, new_shared, 1)

    # 4. Update adapter_teamwork_online() cache flag
    old_two = '    use_cache = "mls-league-office-soccer-united-marketing" in endpoint'
    new_two = '    use_cache = any(p in endpoint.lower() for p in SHARED_TEAMWORK_PATTERNS)'
    assert old_two in patched, "Could not locate adapter_teamwork_online use_cache anchor"
    patched = patched.replace(old_two, new_two, 1)

    # 5. Update main() shared directory pre-warmer
    old_prewarm = '        and "mls-league-office-soccer-united-marketing" in c["feed_endpoint"]'
    new_prewarm = '        and any(p in c["feed_endpoint"].lower() for p in SHARED_TEAMWORK_PATTERNS)'
    assert old_prewarm in patched, "Could not locate main() pre-warm anchor"
    patched = patched.replace(old_prewarm, new_prewarm, 1)

    # 6. Expand company_filter aliases for NWSL, USL Championship, and EFL League One
    old_alias = '        "rb_leipzig": ("leipzig", "rb leipzig"),'
    new_alias = (
        '        "rb_leipzig": ("leipzig", "rb leipzig"),\n'
        '        "kansas_city_current": ("kc current", "kansas city current"),\n'
        '        "gotham_fc": ("nj/ny gotham", "gotham fc"),\n'
        '        "seattle_reign_fc": ("reign fc", "seattle reign"),\n'
        '        "orlando_pride": ("orlando pride", "orlando city sc & orlando pride"),\n'
        '        "chicago_stars_fc": ("chicago stars", "chicago red stars"),\n'
        '        "north_carolina_courage": ("nc courage", "north carolina courage"),\n'
        '        "san_diego_wave_fc": ("san diego wave", "wave fc"),\n'
        '        "portland_thorns_fc": ("portland thorns", "thorns fc"),\n'
        '        "racing_louisville_fc": ("racing louisville",),\n'
        '        "sporting_club_jacksonville": ("sporting jax", "sporting club jacksonville"),\n'
        '        "pittsburgh_riverhounds_sc": ("pittsburgh riverhounds", "riverhounds"),\n'
        '        "colorado_springs_switchbacks_fc": ("switchbacks", "colorado springs switchbacks"),\n'
        '        "afc_wimbledon": ("wimbledon", "afc wimbledon"),\n'
        '        "milton_keynes_dons": ("mk dons", "milton keynes dons"),\n'
        '        "peterborough_united": ("peterborough", "posh"),\n'
        '        "sheffield_wednesday": ("sheff wed", "sheffield wednesday"),\n'
        '        "wycombe_wanderers": ("wycombe",),\n'
        '        "stockport_county": ("stockport",),'
    )
    assert old_alias in patched, "Could not locate aliases anchor in apply_company_filter"
    patched = patched.replace(old_alias, new_alias, 1)

    backup = target.with_name(target.name + ".pre_batch_a.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


def patch_health_js(target: Path) -> None:
    if not target.exists():
        print(f"[Warn] Skipped missing {target}")
        return

    raw = target.read_text(encoding="utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    norm = raw.replace("\r\n", "\n")

    patched = norm
    patched = patched.replace(
        'Open live 128-club Coverage & Scraper Health telemetry',
        'Open live global Coverage & Scraper Health telemetry',
    )
    patched = patched.replace(
        '<option value="ALL">All 6 Leagues (${clubs.length})</option>',
        '<option value="ALL">All ${leagues.length} Leagues (${clubs.length})</option>',
    )
    patched = patched.replace(
        '>128-Club Matrix</button>',
        '>${d && d.headline ? `${esc(d.headline.total_clubs)}-Club Matrix` : "Club Matrix"}</button>',
    )

    if patched == norm:
        print(f"Already dynamic: {target}")
        return

    target.write_text(patched.replace("\n", eol), encoding="utf-8")
    print(f"Successfully updated dynamic club/league counters in: {target}")


if __name__ == "__main__":
    s_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRAPER_PATH
    j_path = Path(sys.argv[2]) if len(sys.argv) > 2 else HEALTH_JS_PATH
    patch_scraper(s_path)
    patch_health_js(j_path)
