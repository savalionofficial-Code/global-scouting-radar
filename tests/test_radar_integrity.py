"""
Global Scouting Radar -- Repository, Frontend, PWA, Android & Feed Integrity Gate
=================================================================================
Runs locally (`pytest -v tests/test_radar_integrity.py`) and automatically in
GitHub Actions on every push and pull request.
"""
from __future__ import annotations

import json
import os
import py_compile
import re
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = REPO_ROOT / "frontend"
MOBILE_DIR = REPO_ROOT / "mobile"
DATA_DIR = REPO_ROOT / "data"
SCRIPTS_DIR = REPO_ROOT / "scripts"
REGISTRY_DIR = REPO_ROOT / "registry_tools"

HTML_ENTRY = FRONTEND_DIR / "global-scouting-map.html"
MANIFEST_PATH = FRONTEND_DIR / "manifest.json"
SW_PATH = FRONTEND_DIR / "sw.js"
BRIDGE_PATH = MOBILE_DIR / "capacitor-bridge.js"
OPPS_PATH = DATA_DIR / "opportunities.json"
PPP_GEOJSON_PATH = DATA_DIR / "regional_purchasing_power.geojson"

CORE_FRONTEND_MODULES = [
    "purchasing-power-overlay.js",
    "decision-suite.js",
    "application-crm.js",
    "urgency-signals.js",
    "commute-radius.js",
    "priority-ranker.js",
    "stack-lang-filter.js",
    "suitability-gates.js",
    "prep-dossier.js",
    "seasonal-calendar.js",
    "desktop-stability.js",
    "region-explorer.js",
    "role-inspector.js",
    "globe-view.js",
    "mobile-pwa.js",
]

NODE_BIN = shutil.which("node")
CONFLICT_MARKER_RE = re.compile(r"(?m)^(?:<<<<<<<|=======|>>>>>>>)\b")


def _extract_local_script_srcs(html_text: str) -> list[str]:
    srcs = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html_text, flags=re.IGNORECASE)
    return [
        s.split("?", 1)[0].split("#", 1)[0]
        for s in srcs
        if not re.match(r"^(?:https?:)?//", s, flags=re.IGNORECASE)
    ]


def _check_js_file(js_path: Path) -> None:
    assert js_path.exists(), f"Missing JS file: {js_path.relative_to(REPO_ROOT)}"
    txt = js_path.read_text(encoding="utf-8")
    assert len(txt.strip()) > 50, f"JS file appears empty or truncated: {js_path.relative_to(REPO_ROOT)}"
    assert not CONFLICT_MARKER_RE.search(txt), f"Unresolved Git conflict marker in {js_path.relative_to(REPO_ROOT)}"

    if NODE_BIN:
        res = subprocess.run([NODE_BIN, "--check", str(js_path)], capture_output=True, text=True)
        assert res.returncode == 0, f"`node --check {js_path.relative_to(REPO_ROOT)}` failed:\n{res.stderr}"
    elif os.environ.get("CI"):
        pytest.fail("Node.js must be installed in CI to run `node --check` on JS modules.")


def _read_png_dimensions(png_path: Path) -> tuple[int, int]:
    header = png_path.read_bytes()[:24]
    assert len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n", f"{png_path} is not a valid PNG file."
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def _load_opportunities_payload() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    assert OPPS_PATH.exists(), f"Missing {OPPS_PATH}"
    raw = json.loads(OPPS_PATH.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("opportunities", [])
        meta = raw.get("metadata", {}) if isinstance(raw.get("metadata"), dict) else {}
    elif isinstance(raw, list):
        items = raw
        meta = {}
    else:
        pytest.fail(f"Unexpected root JSON type in {OPPS_PATH}: {type(raw).__name__}")
    assert isinstance(items, list), "`opportunities` must be a JSON list."
    return meta, items


# =============================================================================
# 1. Frontend HTML & 8+ JS Modules Integrity
# =============================================================================


def test_html_entry_exists_and_loads_all_core_modules() -> None:
    assert HTML_ENTRY.exists(), "Missing frontend/global-scouting-map.html"
    html = HTML_ENTRY.read_text(encoding="utf-8")
    assert not CONFLICT_MARKER_RE.search(html), "Unresolved Git conflict marker in frontend/global-scouting-map.html"

    local_scripts = _extract_local_script_srcs(html)
    assert len(local_scripts) >= 8, (
        f"Expected at least 8 local JS modules in global-scouting-map.html, found {len(local_scripts)}: {local_scripts}"
    )

    missing_tags = [m for m in CORE_FRONTEND_MODULES if m not in local_scripts]
    assert not missing_tags, f"Core modules missing <script> tags in global-scouting-map.html: {missing_tags}"

    for rel_src in local_scripts:
        resolved = (FRONTEND_DIR / rel_src).resolve()
        assert resolved.exists(), f"Script referenced by HTML does not exist on disk: frontend/{rel_src}"
        assert resolved.stat().st_size > 100, f"Script appears empty or truncated: frontend/{rel_src}"


@pytest.mark.parametrize("module_name", CORE_FRONTEND_MODULES)
def test_core_frontend_module_syntax(module_name: str) -> None:
    _check_js_file(FRONTEND_DIR / module_name)


def test_all_html_referenced_frontend_scripts_syntax() -> None:
    html = HTML_ENTRY.read_text(encoding="utf-8")
    for rel_src in _extract_local_script_srcs(html):
        js_path = (FRONTEND_DIR / rel_src).resolve()
        if js_path.suffix.lower() in {".js", ".mjs"} and js_path.exists():
            _check_js_file(js_path)


def test_frontend_cross_module_hooks_are_wired() -> None:
    """Ensures key `window.GSR*` namespaces consumed across modules are defined."""
    all_js = ""
    for js_path in sorted(FRONTEND_DIR.glob("*.js")):
        if js_path.name == "sw.js":
            continue
        all_js += "\n" + js_path.read_text(encoding="utf-8", errors="replace")

    for expected_global in ("GSRPPP", "GSRDecision", "GSRCRM", "GSRCommute", "GSRPWA", "GSRSuitability", "GSRPrepDossier", "GSRSeasonalCalendar", "GSRStability", "GSRInspector", "GSRRegionExplorer", "GSRGlobeView"):
        defined = re.search(rf"\bwindow\.{expected_global}\s*=", all_js)
        assert defined, f"Expected namespace `window.{expected_global}` is not assigned in any frontend/*.js module."


# =============================================================================
# 2. PWA Manifest, Icons & Service Worker Validation
# =============================================================================


def test_pwa_manifest_schema_and_icons() -> None:
    assert MANIFEST_PATH.exists(), "Missing frontend/manifest.json"
    mf = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    for key in ("name", "short_name", "start_url", "display", "background_color", "theme_color", "icons"):
        assert mf.get(key), f"manifest.json missing required field: `{key}`"

    assert mf["display"] in {"standalone", "fullscreen", "minimal-ui"}, (
        f"manifest.json display should be standalone/fullscreen/minimal-ui, got: {mf['display']}"
    )

    start_clean = str(mf["start_url"]).lstrip("./").split("?", 1)[0]
    assert (FRONTEND_DIR / start_clean).exists(), f"manifest.json start_url target missing: frontend/{start_clean}"

    icons = mf["icons"]
    assert isinstance(icons, list) and len(icons) >= 2, "manifest.json must declare at least 192x192 and 512x512 icons."

    found_sizes: set[str] = set()
    for icon in icons:
        src = str(icon.get("src", "")).lstrip("./")
        sizes = str(icon.get("sizes", ""))
        icon_path = FRONTEND_DIR / src
        assert icon_path.exists(), f"Manifest icon missing on disk: frontend/{src}"
        w, h = _read_png_dimensions(icon_path)
        assert w > 0 and h > 0, f"Invalid PNG dimensions for {icon_path}"
        if "x" in sizes:
            ew, eh = (int(x) for x in sizes.lower().split("x", 1))
            assert (w, h) == (ew, eh), f"Icon {src} declares {sizes} but actual PNG is {w}x{h}"
        found_sizes.add(sizes.lower())

    assert "192x192" in found_sizes, "manifest.json must include a 192x192 icon."
    assert "512x512" in found_sizes, "manifest.json must include a 512x512 icon."


def test_html_declares_pwa_manifest_and_meta_tags() -> None:
    html = HTML_ENTRY.read_text(encoding="utf-8")
    assert 'rel="manifest"' in html and "manifest.json" in html, "HTML missing <link rel='manifest' href='manifest.json'>"
    assert 'name="theme-color"' in html, "HTML missing <meta name='theme-color'>"
    assert "apple-touch-icon" in html, "HTML missing apple-touch-icon link."


def test_service_worker_syntax_and_shell_assets() -> None:
    _check_js_file(SW_PATH)

    sw_txt = SW_PATH.read_text(encoding="utf-8")
    assert "APP_SHELL_URLS" in sw_txt, "frontend/sw.js missing APP_SHELL_URLS precache list."
    for core_mod in CORE_FRONTEND_MODULES:
        assert core_mod in sw_txt, f"Core module `{core_mod}` is not precached in frontend/sw.js."


# =============================================================================
# 3. Native Android Capacitor Bridge & Packaging Config
# =============================================================================


def test_capacitor_bridge_syntax_and_required_hooks() -> None:
    _check_js_file(BRIDGE_PATH)

    txt = BRIDGE_PATH.read_text(encoding="utf-8")
    required_tokens = [
        "window.GSR_IS_ANDROID_APP",
        "window.GSRAndroidUpdate",
        "opportunities.json",
        "backButton",
        "releases/tags/android-latest",
        "gsrApkUpdateBanner",
    ]
    for tok in required_tokens:
        assert tok in txt, f"mobile/capacitor-bridge.js missing expected feature hook: `{tok}`"


def test_capacitor_project_configs() -> None:
    pkg_path = MOBILE_DIR / "package.json"
    cfg_path = MOBILE_DIR / "capacitor.config.json"
    assert pkg_path.exists(), "Missing mobile/package.json"
    assert cfg_path.exists(), "Missing mobile/capacitor.config.json"

    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    deps = pkg.get("dependencies", {})
    assert "@capacitor/android" in deps, "mobile/package.json missing @capacitor/android"
    assert "@capacitor/app" in deps, "mobile/package.json missing @capacitor/app"
    assert "@capacitor/core" in deps, "mobile/package.json missing @capacitor/core"

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert cfg.get("appId") == "com.gsr.scoutingradar", f"Unexpected appId: {cfg.get('appId')}"
    assert cfg.get("webDir") == "www", f"Unexpected webDir: {cfg.get('webDir')}"


# =============================================================================
# 4. Data Feed Schema Validation (`opportunities.json` & PPP GeoJSON)
# =============================================================================


def test_opportunities_json_schema_and_quality() -> None:
    _meta, items = _load_opportunities_payload()
    assert len(items) > 0, "data/opportunities.json contains 0 opportunities."

    seen_ids: set[str] = set()

    for idx, opp in enumerate(items):
        assert isinstance(opp, dict), f"Opportunity at index {idx} is not a JSON object."

        title = str(opp.get("title") or "").strip()
        org = str(opp.get("org") or opp.get("club") or "").strip()
        assert title, f"Opportunity #{idx} missing non-empty `title`."
        assert org, f"Opportunity #{idx} ({title}) missing non-empty `org`/`club`."

        opp_id = opp.get("id")
        if opp_id is not None:
            sid = str(opp_id).strip()
            assert sid, f"Opportunity #{idx} has blank `id`."
            assert sid not in seen_ids, f"Duplicate opportunity `id` detected: {sid}"
            seen_ids.add(sid)

        url = opp.get("url") or opp.get("apply_url")
        if url:
            assert str(url).startswith(("http://", "https://")), (
                f"Opportunity `{org} - {title}` has invalid URL: {url}"
            )

        lat = opp.get("lat")
        lon = opp.get("lon") if opp.get("lon") is not None else opp.get("lng")
        if lat is not None or lon is not None:
            assert isinstance(lat, (int, float)) and -90.0 <= float(lat) <= 90.0, (
                f"Invalid latitude for `{org} - {title}`: {lat}"
            )
            assert isinstance(lon, (int, float)) and -180.0 <= float(lon) <= 180.0, (
                f"Invalid longitude for `{org} - {title}`: {lon}"
            )

        if "days_open" in opp and opp["days_open"] is not None:
            assert isinstance(opp["days_open"], (int, float)) and opp["days_open"] >= 0, (
                f"Invalid `days_open` for `{org} - {title}`: {opp['days_open']}"
            )
        if "repost_count" in opp and opp["repost_count"] is not None:
            assert isinstance(opp["repost_count"], int) and opp["repost_count"] >= 0, (
                f"Invalid `repost_count` for `{org} - {title}`: {opp['repost_count']}"
            )
        if "is_reposted" in opp and opp["is_reposted"] is not None:
            assert isinstance(opp["is_reposted"], bool), (
                f"`is_reposted` must be bool for `{org} - {title}`, got {type(opp['is_reposted']).__name__}"
            )
        if "club_hiring_cadence_90d" in opp and opp["club_hiring_cadence_90d"] is not None:
            assert isinstance(opp["club_hiring_cadence_90d"], int) and opp["club_hiring_cadence_90d"] >= 0
        if "club_total_roles_seen" in opp and opp["club_total_roles_seen"] is not None:
            assert isinstance(opp["club_total_roles_seen"], int) and opp["club_total_roles_seen"] >= 0
        if "urgency_tier" in opp and opp["urgency_tier"] is not None:
            tier = str(opp["urgency_tier"]).strip().lower()
            assert re.match(r"^[a-z0-9_-]{2,32}$", tier), (
                f"Unexpected `urgency_tier` for `{org} - {title}`: {opp['urgency_tier']}"
            )

    direct_items = [o for o in items if o.get("source_type") == "direct_club_scrape"]
    if direct_items:
        req_urgency = (
            "days_open",
            "repost_count",
            "is_reposted",
            "club_hiring_cadence_90d",
            "club_total_roles_seen",
            "urgency_tier",
        )
        for fld in req_urgency:
            present = sum(1 for o in direct_items if fld in o and o[fld] is not None)
            assert present == len(direct_items), (
                f"Direct scrape urgency field `{fld}` populated on {present}/{len(direct_items)} roles."
            )


def test_purchasing_power_geojson_is_valid() -> None:
    if not PPP_GEOJSON_PATH.exists():
        pytest.skip("data/regional_purchasing_power.geojson not present.")
    geo = json.loads(PPP_GEOJSON_PATH.read_text(encoding="utf-8"))
    assert geo.get("type") == "FeatureCollection", "PPP GeoJSON root type must be FeatureCollection."
    features = geo.get("features", [])
    assert isinstance(features, list) and len(features) > 0, "PPP GeoJSON must contain features."


# =============================================================================
# 5. Python Pipeline & Packaging Script Compile Checks
# =============================================================================


@pytest.mark.parametrize(
    "rel_py",
    [
        "registry_tools/direct_scraper.py",
        "registry_tools/jd_intelligence.py",
        "registry_tools/jd_archive.py",
        "registry_tools/cv_matcher.py",
        "registry_tools/ecosystem_scraper.py",
        "registry_tools/export_market_telemetry.py",
        "registry_tools/export_seasonal_hiring.py",
        "registry_tools/notify_ntfy.py",
        "registry_tools/build_region_profiles.py",
        "registry_tools/enrich_uk_schools.py",
        "registry_tools/enrich_uk_imd.py",
        "scripts/sync_android_assets.py",
        "scripts/dev_server.py",
        "desktop/desktop_app.py",
    ],
)
def test_core_python_scripts_compile_cleanly(rel_py: str) -> None:
    py_path = REPO_ROOT / rel_py
    if not py_path.exists():
        pytest.skip(f"{rel_py} not present.")
    py_compile.compile(str(py_path), doraise=True)


def test_direct_scraper_imports_timedelta_if_used() -> None:
    """Regression guard for the `NameError: name 'timedelta' is not defined` CI failure."""
    scraper = REGISTRY_DIR / "direct_scraper.py"
    if not scraper.exists():
        pytest.skip("registry_tools/direct_scraper.py not present.")
    txt = scraper.read_text(encoding="utf-8")
    if "timedelta(" in txt:
        assert re.search(r"\bimport\b[^\n]*\btimedelta\b", txt), (
            "registry_tools/direct_scraper.py calls timedelta() without importing it."
        )


def test_market_telemetry_json_is_valid() -> None:
    tel_path = DATA_DIR / "market_telemetry.json"
    if not tel_path.exists():
        pytest.skip("data/market_telemetry.json not generated yet.")
    tel = json.loads(tel_path.read_text(encoding="utf-8"))
    assert isinstance(tel.get("live"), dict) and isinstance(tel.get("all_time"), dict)
    assert isinstance(tel["live"].get("tools_top"), list)
    assert isinstance(tel["live"].get("badges_top"), list)
    assert isinstance(tel["live"].get("salary_summary"), dict)


def test_seasonal_hiring_json_is_valid() -> None:
    sh_path = DATA_DIR / "seasonal_hiring.json"
    if not sh_path.exists():
        pytest.skip("data/seasonal_hiring.json not generated yet.")
    sh = json.loads(sh_path.read_text(encoding="utf-8"))
    assert isinstance(sh.get("overall"), dict) and len(sh["overall"].get("weeks", [])) == 52
    assert isinstance(sh.get("leagues"), list)


def test_region_profiles_json_is_valid() -> None:
    rp_path = DATA_DIR / "region_profiles.json"
    if not rp_path.exists():
        pytest.skip("data/region_profiles.json not generated yet.")
    rp = json.loads(rp_path.read_text(encoding="utf-8"))
    assert isinstance(rp.get("regions"), dict) and len(rp["regions"]) > 0
    assert isinstance(rp.get("club_to_region"), dict)
    sample = next(iter(rp["regions"].values()))
    assert isinstance(sample.get("links"), dict)
    assert isinstance(sample.get("commuter_towns"), list)
    mb = sample.get("migration_baseline")
    if isinstance(mb, dict):
        assert isinstance(mb.get("club_cluster_35mi"), dict)
        assert "count_35mi" in mb["club_cluster_35mi"]


def test_companion_widget_files_exist_and_syntax() -> None:
    import shutil, subprocess
    w_html = FRONTEND_DIR / "widget.html"
    w_js = FRONTEND_DIR / "widget-cockpit.js"
    assert w_html.exists() and "widget-cockpit.js" in w_html.read_text(encoding="utf-8")
    assert w_js.exists()
    js_txt = w_js.read_text(encoding="utf-8")
    assert "window.GSRWidget" in js_txt and "__GSR_CRM_" not in js_txt
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(w_js)], check=True)

# =============================================================================
# Regression Unit Tests: cv_matcher v2.1, Skill-Gap Roadmap, jd_archive Guards
# & Non-Null Competition Schema
# =============================================================================


def _ensure_repo_root() -> None:
    import sys as _sys
    from pathlib import Path as _Path

    root_str = str(_Path(__file__).resolve().parent.parent)
    if root_str not in _sys.path:
        _sys.path.insert(0, root_str)


def test_cv_matcher_v21_pdf_reflow_and_adaptable_guard() -> None:
    _ensure_repo_root()
    from registry_tools import cv_matcher

    wrapped = (
        "EXPERIENCE\n"
        "- Built an end-to-end Python and StatsBomb\n"
        "tactical analysis pipeline for match reporting.\n"
        "- Quick learner, adaptable to Hudl and Wyscout\n"
        "within club recruitment workflows.\n"
    )
    reflowed = cv_matcher.reflow_pdf_lines(wrapped)
    assert "StatsBomb tactical analysis pipeline" in reflowed

    direct, adaptable = cv_matcher.extract_cv_skills_with_context(reflowed)
    direct_lc = {s.lower() for s in direct}
    adapt_lc = {s.lower() for s in adaptable}
    assert "python" in direct_lc
    assert "statsbomb" in direct_lc
    assert not any("hudl" in s for s in direct_lc)
    assert any("hudl" in s for s in adapt_lc)

    bank = cv_matcher.parse_cv_evidence_bank(wrapped, source_filename="unit_test_cv.md")
    hudl_score = cv_matcher._score_rubric_item("Proficiency with Hudl video analysis suite", bank)
    assert hudl_score["status"] == "Transferable"
    py_score = cv_matcher._score_rubric_item("Strong Python programming for football data analysis", bank)
    assert py_score["status"] == "Matched"


def test_cv_matcher_v21_cross_club_warning_and_pack_preview(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    import sqlite3 as _sqlite3
    from registry_tools import cv_matcher, jd_archive

    sample_cv = (
        "Connor Hartley\n"
        "Newcastle upon Tyne, UK\n"
        "EXPERIENCE\n"
        "- Prepared First Team recruitment dossiers for Bolton Wanderers using Python and StatsBomb.\n"
        "- Completed PFSA Level 2 Technical Scouting in Football certification.\n"
        "- Adaptable to Hudl and Wyscout video scouting platforms.\n"
    )
    bank = cv_matcher.parse_cv_evidence_bank(sample_cv, source_filename="connor_test.md")
    cv_path = tmp_path / "candidate_cv.json"
    cv_path.write_text(_json.dumps(bank), encoding="utf-8")

    arch_path = tmp_path / "jd_archive.db"
    conn = _sqlite3.connect(str(arch_path))
    jd_archive.ensure_archive_schema(conn)
    spec_text = (
        "Head of Academy Analysis\n"
        "Essential:\n"
        "- Strong Python and football data analytics background.\n"
        "- Experience with Hudl video analysis workflows.\n"
        "Desirable:\n"
        "- PFSA Level 2 Technical Scouting certification.\n"
    )
    sections = jd_archive.parse_sections(spec_text)
    conn.execute(
        "INSERT INTO jd_snapshots ("
        "role_key, role_id, org, title, url, captured_utc, source_kind, "
        "attachment_urls, content_hash, word_count, clean_html_text, "
        "attachment_text, combined_text, sections_json, signals_json"
        ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "heart_of_midlothian|head of academy analysis|edinburgh",
            "hearts-test-1",
            "Heart of Midlothian",
            "Head of Academy Analysis",
            "https://example.com/hearts-jd",
            "2026-12-28T12:00:00Z",
            "html+pdf",
            _json.dumps(["https://example.com/hearts-pack.pdf"]),
            "hash123",
            42,
            spec_text,
            "",
            spec_text,
            _json.dumps(sections),
            _json.dumps({}),
        ),
    )
    conn.commit()
    conn.close()

    opp = {
        "id": "hearts-test-1",
        "org": "Heart of Midlothian",
        "title": "Head of Academy Analysis",
        "location": "Edinburgh, UK",
        "url": "https://example.com/hearts-jd",
    }
    pack = cv_matcher.build_application_pack(
        opp,
        cv_bank_path=cv_path,
        archive_db_path=arch_path,
        profiles_path=tmp_path / "missing_profiles.json",
    )
    assert pack["ok"] is True
    assert pack["stats"]["cv_loaded"] is True
    assert pack["stats"]["spec_archived"] is True
    assert pack["scorecard"]
    assert pack["top_bullets"]
    assert pack["cover_letter"].startswith("Dear Heart of Midlothian Recruitment Team,")
    assert "STRICT RULES:" in pack["polish_prompt"]
    assert pack["attachment_urls"] == ["https://example.com/hearts-pack.pdf"]
    assert any("bolton" in c.lower() for c in pack["other_clubs"])

    same_club_mentions = cv_matcher._detect_other_club_mentions(bank.get("bullets") or [], "Bolton Wanderers")
    assert not any("bolton" in c.lower() for c in same_club_mentions)


def test_cv_matcher_skill_gap_roadmap_ranking(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    from registry_tools import cv_matcher

    sample_cv = (
        "Connor Hartley\n"
        "SKILLS & PROJECTS\n"
        "- Built football analytics models in Python using StatsBomb Open Data.\n"
        "- Completed PFSA Level 2 Technical Scouting certification.\n"
        "- Adaptable to Hudl video analysis platforms.\n"
    )
    bank = cv_matcher.parse_cv_evidence_bank(sample_cv, source_filename="roadmap_cv.md")
    cv_path = tmp_path / "candidate_cv.json"
    cv_path.write_text(_json.dumps(bank), encoding="utf-8")

    opps_path = tmp_path / "opportunities.json"
    opps_path.write_text(
        _json.dumps(
            {
                "opportunities": [
                    {
                        "id": "r-zero",
                        "org": "Data FC",
                        "title": "Football Data Analyst",
                        "location": "London",
                        "competition": "Premier League",
                        "jd_intel": {"tools_required": ["Python"]},
                    },
                    {
                        "id": "r-one",
                        "org": "Scout United",
                        "title": "Regional Scout",
                        "location": "Midlands",
                        "competition": "EFL Championship",
                        "jd_intel": {"tools_required": ["Catapult GPS"], "badges_required": ["PFSA Level 2"]},
                    },
                    {
                        "id": "r-two",
                        "org": "Tactics City",
                        "title": "Academy Analyst",
                        "location": "Edinburgh",
                        "competition": "Scottish Premiership",
                        "jd_intel": {
                            "tools_required": ["Python", "Catapult GPS", "Hudl"],
                            "badges_required": ["BASES Accreditation"],
                        },
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    sg = cv_matcher.build_skill_gap_roadmap(
        opps_path=opps_path,
        cv_bank_path=cv_path,
        archive_db_path=tmp_path / "no_archive.db",
    )
    assert sg["ok"] is True
    assert sg["cv_loaded"] is True
    assert sg["total_roles"] == 3
    assert sg["zero_gap_roles"] == 1
    assert sg["almost_unlocked_roles"] == 2
    assert sg["gaps"][0]["name"] == "Catapult GPS"
    assert sg["gaps"][0]["roles_count"] == 2
    assert sg["gaps"][0]["unlock_1gap_count"] == 1
    assert any("hudl" in g["name"].lower() and g["status"] == "adaptable" for g in sg["gaps"])
    assert any(s["name"] == "Python" and s["roles_count"] == 2 for s in sg["strengths"])


def test_jd_archive_challenge_and_invalid_page_guards() -> None:
    _ensure_repo_root()
    from registry_tools import jd_archive

    cf_text = (
        "Just a moment... www.teamworkonline.com Performing security verification. "
        "Waiting for www.teamworkonline.com to respond"
    )
    assert jd_archive._is_challenge_page(cf_text) is True
    assert jd_archive._is_challenge_page("First Team Performance Analyst. Responsibilities: match analysis.") is False

    hibob_dir = (
        "Careers | Current openings | Total: 30 | Sort by | Goalkeeper Coach Developer | "
        "Posted on Nov 20, 2026 | Academy Therapist | Qualification required | Posted on Aug 5, 2026 | "
        "Lead Academy Coach | Salary competitive | Posted on Oct 7, 2026"
    )
    assert (
        jd_archive._is_invalid_spec_page(
            hibob_dir,
            role_title="Introduction to Talent Identification",
            org_name="Fulham",
        )
        == "directory_index"
    )

    cercle_news = (
        "TEAMS | FANS | Nieuws & Media | ARTIKELS | "
        "0-1! Cercle head into the winter break and 2027 with three points | Read more | December 26, 2026 | "
        "Spectacular clash between Cercle and Zulte Waregem ends in a 3-3 draw | December 19, 2026"
    )
    assert (
        jd_archive._is_invalid_spec_page(
            cercle_news,
            role_title="Cercle is looking for an intern Performance Analyst",
            org_name="Cercle Brugge K.S.V.",
            requested_url="https://cerclebrugge.be/en/news/articles/stageperformanceanalyst",
            final_url="https://cerclebrugge.be/en/news/articles/stageperformanceanalyst",
        )
        == "generic_news_feed"
    )

    assert (
        jd_archive._is_invalid_spec_page(
            "Sorry, this vacancy is no longer available. Browse other careers.",
            role_title="First Team Analyst",
        )
        == "soft_404_or_expired"
    )

    assert (
        jd_archive._is_invalid_spec_page(
            "Local Academy Scout | Welcome | Thank you for applying to Birmingham City FC.",
            role_title="Local Academy Scout",
            org_name="Birmingham City",
        )
        == ""
    )


def test_jd_archive_hibob_api_resolver(monkeypatch) -> None:
    _ensure_repo_root()
    from registry_tools import jd_archive

    assert jd_archive._hibob_company_from_url("https://fulhamfc.careers.hibob.com/jobs") == ("fulhamfc", "")
    assert jd_archive._hibob_company_from_url("https://fulhamfc.careers.hibob.com/jobs/abc-123") == ("fulhamfc", "abc-123")
    assert jd_archive._hibob_company_from_url("https://example.com/jobs") == ("", "")

    mock_payload = {
        "filterGroups": [],
        "jobAdDetails": [
            {
                "id": "fulham-scout-1",
                "title": "Casual Academy Scout (Midlands)",
                "department": "Academy",
                "site": "Motspur Park",
                "employmentType": "Casual",
                "description": "<p>The National Academy scouting team identifies and monitors talented youth players across regional grassroots and Academy fixtures.</p>",
                "requirements": "<ul><li>FA Talent ID Level 1 qualification</li><li>Strong live scouting reporting skills</li></ul>",
                "benefits": "Applications close Friday 15 January.",
                "sectionLabels": {"benefits": "Closing Date"},
                "payTransparencyMinSalary": 25000,
                "payTransparencyMaxSalary": 32000,
                "payTransparencySalaryCurrency": "GBP",
                "payTransparencySalaryPayPeriod": "Annual",
            }
        ],
    }
    assert len(jd_archive._hibob_extract_items(mock_payload)) == 1

    monkeypatch.setattr(jd_archive, "_hibob_api_get_json", lambda api_url, company, timeout=18: mock_payload)

    hit = jd_archive._fetch_hibob_spec(
        "https://fulhamfc.careers.hibob.com/jobs",
        role_title="Casual Academy Scout (Midlands)",
    )
    assert hit is not None
    assert hit["status"] == 200
    assert hit["source_kind"] == "hibob_api"
    assert "FA Talent ID Level 1" in hit["combined_text"]
    assert "Closing Date:" in hit["combined_text"]
    assert "Compensation:" in hit["combined_text"]

    miss = jd_archive._fetch_hibob_spec(
        "https://fulhamfc.careers.hibob.com/jobs",
        role_title="Introduction to Talent Identification",
    )
    assert miss is not None
    assert miss["status"] == 404
    assert "no longer listed" in str(miss.get("error") or "")


def test_opportunities_competition_non_null_and_map_guard() -> None:
    import json as _json
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    opps_path = root / "data" / "opportunities.json"
    assert opps_path.exists()
    payload = _json.loads(opps_path.read_text(encoding="utf-8"))
    opps = payload.get("opportunities", payload) if isinstance(payload, dict) else payload
    assert isinstance(opps, list) and len(opps) > 0

    bad = [
        (o.get("org"), o.get("title"), o.get("competition"))
        for o in opps
        if not isinstance(o.get("competition"), str)
        or not o["competition"].strip()
        or o["competition"].strip().lower() in ("null", "none")
    ]
    assert not bad, f"Found opportunities with null/empty competition: {bad[:5]}"

    html_path = root / "frontend" / "global-scouting-map.html"
    assert html_path.exists()
    html_txt = html_path.read_text(encoding="utf-8", errors="replace")
    assert "Football Ecosystem / Vendor" in html_txt

def test_notify_ntfy_spec_drift_high_priority_and_dedup(tmp_path) -> None:
    _ensure_repo_root()
    import sqlite3 as _sqlite3
    from registry_tools import notify_ntfy

    base_opp = {
        "id": "drift-role-1",
        "org": "Heart of Midlothian",
        "title": "Recruitment Analyst",
        "location": "Edinburgh, UK",
        "country": "United Kingdom",
        "days_open": 12,
        "repost_count": 0,
        "url": "https://example.com/hearts-ra",
        "jd_structured": {"tools_all": ["Python", "Wyscout"], "visa_friction": "unspecified"},
        "jd_intel": {
            "spec_intel": {
                "softening_flags": ["years_lowered", "essential_to_desirable"],
                "urgency_flags": [],
                "diff_summary": "Experience lowered from 3+ to 1+ years; Hudl moved to Desirable.",
            }
        },
    }

    cand = notify_ntfy.evaluate_alert_candidate(
        base_opp,
        home_lat=notify_ntfy.DEFAULT_HOME_LAT,
        home_lon=notify_ntfy.DEFAULT_HOME_LON,
        commute_miles=notify_ntfy.DEFAULT_COMMUTE_MILES,
        stack_tools=set(notify_ntfy.DEFAULT_STACK_TOOLS),
    )
    assert cand is not None
    assert cand["priority"] == 4
    assert cand["has_softening"] is True
    assert cand["has_spec_drift"] is True
    assert any("Spec Softened" in t for t in cand["triggers"])
    assert cand["spec_sig"]

    blocked = dict(
        base_opp,
        id="drift-blocked",
        country="United States",
        location="Austin, TX",
        jd_structured={"tools_all": ["Python"], "visa_friction": "no_sponsorship"},
    )
    assert notify_ntfy.evaluate_alert_candidate(
        blocked,
        home_lat=notify_ntfy.DEFAULT_HOME_LAT,
        home_lon=notify_ntfy.DEFAULT_HOME_LON,
        commute_miles=notify_ntfy.DEFAULT_COMMUTE_MILES,
        stack_tools=set(notify_ntfy.DEFAULT_STACK_TOOLS),
    ) is None

    db_p = tmp_path / "alerts.db"
    conn = _sqlite3.connect(str(db_p))
    try:
        conn.execute(
            "CREATE TABLE ntfy_alerts_sent ("
            "opp_key TEXT PRIMARY KEY, opp_id TEXT, org TEXT, title TEXT, "
            "last_repost_count INTEGER DEFAULT 0, last_triggers TEXT, sent_utc TEXT NOT NULL)"
        )
        conn.commit()

        u1 = notify_ntfy.filter_unsent_alerts(conn, [cand])
        assert len(u1) == 1
        notify_ntfy.record_sent_alerts(conn, u1, "2026-12-29T12:00:00Z")

        u2 = notify_ntfy.filter_unsent_alerts(conn, [cand])
        assert len(u2) == 0

        opp_urg = dict(base_opp)
        opp_urg["jd_intel"] = {
            "spec_intel": {
                "softening_flags": ["years_lowered", "essential_to_desirable"],
                "urgency_flags": ["urgent_hire"],
                "diff_summary": "Marked urgent hire with rolling interviews.",
            }
        }
        cand2 = notify_ntfy.evaluate_alert_candidate(
            opp_urg,
            home_lat=notify_ntfy.DEFAULT_HOME_LAT,
            home_lon=notify_ntfy.DEFAULT_HOME_LON,
            commute_miles=notify_ntfy.DEFAULT_COMMUTE_MILES,
            stack_tools=set(notify_ntfy.DEFAULT_STACK_TOOLS),
        )
        assert cand2 is not None and cand2["priority"] == 4
        u3 = notify_ntfy.filter_unsent_alerts(conn, [cand2])
        assert len(u3) == 1
        notify_ntfy.record_sent_alerts(conn, u3, "2026-12-30T00:00:00Z")
        assert len(notify_ntfy.filter_unsent_alerts(conn, [cand2])) == 0
    finally:
        conn.close()


def test_notify_ntfy_dispatch_formats_spec_drift_payload(monkeypatch) -> None:
    _ensure_repo_root()
    from registry_tools import notify_ntfy

    sent: list[dict] = []
    monkeypatch.setattr(notify_ntfy, "send_ntfy_message", lambda **kw: sent.append(kw) or 200)

    alert = {
        "opp_key": "k1",
        "opp_id": "id1",
        "org": "Fulham",
        "title": "Recruitment Analyst",
        "location": "London, UK",
        "url": "https://example.com/fulham",
        "triggers": ["Spec Softened: Exp Lowered"],
        "fit_reasons": ["Stack: Python", "UK RTW"],
        "repost_count": 0,
        "within_commute": False,
        "priority": 4,
        "score": 80,
        "is_tier2": False,
        "is_reposted": False,
        "softening_flags": ["years_lowered"],
        "urgency_flags": ["rolling_interviews"],
        "has_softening": True,
        "has_urgency": True,
        "has_spec_drift": True,
        "diff_summary": "Lowered min experience and enabled rolling interviews.",
        "spec_sig": "years_lowered::rolling_interviews::abc123",
    }
    cnt = notify_ntfy.dispatch_alerts([alert], server="https://ntfy.sh", topic="test-topic")
    assert cnt == 1
    assert len(sent) == 1
    assert sent[0]["priority"] == 4
    assert "rotating_light" in sent[0]["tags"]
    assert "Exp Lowered" in sent[0]["body"]
    assert "Diff: Lowered min experience" in sent[0]["body"]

def test_cv_matcher_false_positive_guards_and_alias_dedup(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    from registry_tools import cv_matcher

    scouting_jd = (
        "Regional Academy Scout: build a strong youth talent pipeline across local fixtures, "
        "reporting directly to the Head of Academy Recruitment with weekly match reports."
    )
    extracted = cv_matcher.extract_skills_from_text(scouting_jd)
    assert "Git / Software Engineering" not in extracted
    assert "Staff Leadership" not in extracted

    eng_jd = "Maintain our data pipeline in Git and GitHub; line manage a team of 3 analysts."
    extracted_eng = cv_matcher.extract_skills_from_text(eng_jd)
    assert "Git / Software Engineering" in extracted_eng
    assert "Staff Leadership" in extracted_eng

    cv_txt = (
        "Connor Hartley\n"
        "SKILLS\n"
        "- Completed PFSA Level 2 Technical Scouting in Football certification.\n"
        "- Strong Python and tactical analysis background.\n"
    )
    bank = cv_matcher.parse_cv_evidence_bank(cv_txt, source_filename="alias_test_cv.md")
    cv_path = tmp_path / "cv.json"
    cv_path.write_text(_json.dumps(bank), encoding="utf-8")

    opps_path = tmp_path / "opps.json"
    opps_path.write_text(
        _json.dumps(
            {
                "opportunities": [
                    {
                        "id": "t1",
                        "org": "Club A",
                        "title": "Academy Analyst",
                        "competition": "Premier League",
                        "jd_structured": {
                            "tools_required": ["Git", "Git / Software Engineering", "Performance Environment"],
                            "badges_required": ["UEFA Licence"],
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    sg = cv_matcher.build_skill_gap_roadmap(
        opps_path=opps_path,
        cv_bank_path=cv_path,
        archive_db_path=tmp_path / "none.db",
    )
    gap_names = [g["name"] for g in sg["gaps"]]
    assert "Performance Environment" not in gap_names
    assert gap_names.count("Git / Software Engineering") == 1
    assert "Git" not in gap_names
    assert any(g["name"] == "UEFA Licence" and g["status"] == "adaptable" for g in sg["gaps"])

# =============================================================================
# Phase 1 Regression Tests: Multi-CV Vault (5 Slots), Per-Slot Projections,
# Cross-CV Role Comparison, Union vs Tailoring Leaks & Submission Safety Lock
# =============================================================================


def test_docs_multi_cv_vault_design_exists() -> None:
    from pathlib import Path as _Path

    doc_p = _Path(__file__).resolve().parent.parent / "docs" / "MULTI_CV_VAULT_DESIGN.md"
    assert doc_p.exists()
    content = doc_p.read_text(encoding="utf-8")
    assert "Orthogonal Discipline x Reality" in content
    assert "Hard Non-Hallucination Guardrail" in content


def test_cv_vault_migration_and_five_slot_cap(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    import pytest as _pytest
    from registry_tools import cv_matcher

    legacy_p = tmp_path / "candidate_cv.json"
    bank = cv_matcher.parse_cv_evidence_bank(
        "Connor Hartley\nSKILLS\n- Python and PFSA Level 2 Technical Scouting.\n",
        source_filename="legacy_scout.pdf",
    )
    legacy_p.write_text(_json.dumps(bank), encoding="utf-8")

    vault_dir = tmp_path / "cv_vault"
    st = cv_matcher.get_cv_vault_status(vault_dir=vault_dir, legacy_bank_path=legacy_p)
    assert st["ok"] is True
    assert st["max_slots"] == 5
    assert len(st["slots"]) == 5
    assert st["migrated_from_legacy"] is True
    assert st["loaded_count"] == 1
    assert st["slots"][0]["slot_id"] == "slot_1"
    assert st["slots"][0]["real"]["loaded"] is True
    assert st["slots"][0]["real"]["original_filename"] == "legacy_scout.pdf"

    sample_file = tmp_path / "extra.md"
    sample_file.write_text("Python", encoding="utf-8")
    with _pytest.raises(ValueError):
        cv_matcher.upload_cv_to_slot("slot_6", sample_file, vault_dir=vault_dir, legacy_bank_path=legacy_p)


def test_cv_vault_upload_rename_view_and_delete_crud(tmp_path) -> None:
    _ensure_repo_root()
    from registry_tools import cv_matcher

    vault_dir = tmp_path / "cv_vault"
    legacy_p = tmp_path / "candidate_cv.json"

    src_cv = tmp_path / "scout_v1.md"
    src_cv.write_text(
        "Connor Hartley\nEXPERIENCE\n- Live scouting dossiers and PFSA Level 2 certification.\n",
        encoding="utf-8",
    )
    up = cv_matcher.upload_cv_to_slot(
        "slot_2",
        src_cv,
        display_name="EFL Scout Master",
        vault_dir=vault_dir,
        legacy_bank_path=legacy_p,
    )
    assert up["ok"] is True
    slot2 = [s for s in up["slots"] if s["slot_id"] == "slot_2"][0]
    assert slot2["display_name"] == "EFL Scout Master"
    assert slot2["real"]["loaded"] is True
    assert slot2["has_viewable_file"] is True

    src_cv.unlink()
    stored_p = cv_matcher.get_cv_slot_file_path("slot_2", kind="real", vault_dir=vault_dir, legacy_bank_path=legacy_p)
    assert stored_p is not None and stored_p.exists()

    ren = cv_matcher.rename_cv_slot(
        "slot_2",
        "Antwerp & EFL Scout CV",
        vault_dir=vault_dir,
        legacy_bank_path=legacy_p,
    )
    slot2_r = [s for s in ren["slots"] if s["slot_id"] == "slot_2"][0]
    assert slot2_r["display_name"] == "Antwerp & EFL Scout CV"

    dl = cv_matcher.delete_cv_slot("slot_2", kind="real", vault_dir=vault_dir, legacy_bank_path=legacy_p)
    slot2_d = [s for s in dl["slots"] if s["slot_id"] == "slot_2"][0]
    assert slot2_d["real"]["loaded"] is False
    assert slot2_d["has_viewable_file"] is False
    assert cv_matcher.get_cv_slot_file_path("slot_2", kind="real", vault_dir=vault_dir, legacy_bank_path=legacy_p) is None


def test_cv_vault_cross_role_comparison_and_cross_track_winner(tmp_path) -> None:
    _ensure_repo_root()
    from registry_tools import cv_matcher

    vault_dir = tmp_path / "cv_vault"
    legacy_p = tmp_path / "candidate_cv.json"

    scout_cv = tmp_path / "scout.md"
    scout_cv.write_text(
        "EXPERIENCE\n- Live scouting and player identification across academy fixtures.\n"
        "- PFSA Level 2 Technical Scouting.\n",
        encoding="utf-8",
    )
    data_cv = tmp_path / "data.md"
    data_cv.write_text(
        "EXPERIENCE\n- Built Python, PyTorch STGNN, SQL and Metrica tracking data models.\n"
        "- MSc Computer Science with Artificial Intelligence.\n",
        encoding="utf-8",
    )
    cv_matcher.upload_cv_to_slot("slot_2", scout_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)
    cv_matcher.upload_cv_to_slot("slot_4", data_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)

    opp = {
        "id": "hybrid-1",
        "org": "Brighton & Hove Albion",
        "title": "Technical Recruitment Scout (Data)",
        "roleTrack": "Scouting / Talent ID",
        "requirements": [
            "Strong Python and PyTorch machine learning modelling",
            "SQL database querying and Metrica tracking data pipelines",
            "MSc Computer Science or Artificial Intelligence degree",
        ],
        "jd_structured": {
            "tools_required": ["Python", "PyTorch", "SQL", "Metrica Tracking"],
            "degrees_required": ["MSc / Postgraduate Degree"],
        },
    }
    cmp_res = cv_matcher.compare_vault_against_role(
        opp,
        vault_dir=vault_dir,
        archive_db_path=tmp_path / "none.db",
        legacy_bank_path=legacy_p,
    )
    assert cmp_res["ok"] is True
    assert len(cmp_res["slots"]) == 2
    assert cmp_res["best_slot_id"] == "slot_4"
    assert cmp_res["cross_track_surprise"] is True
    assert "Data / Quantitative CV" in cmp_res["surprise_note"]


def test_cv_vault_union_vs_single_slot_tailoring_leak(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    from registry_tools import cv_matcher

    vault_dir = tmp_path / "cv_vault"
    legacy_p = tmp_path / "candidate_cv.json"

    scout_cv = tmp_path / "scout.md"
    scout_cv.write_text("SKILLS\n- Live scouting and PFSA Level 2 Technical Scouting.\n", encoding="utf-8")
    data_cv = tmp_path / "data.md"
    data_cv.write_text("SKILLS\n- Python, StatsBomb, SQL, PyTorch.\n", encoding="utf-8")
    cv_matcher.upload_cv_to_slot("slot_2", scout_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)
    cv_matcher.upload_cv_to_slot("slot_4", data_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)

    opps_p = tmp_path / "opps.json"
    opps_p.write_text(
        _json.dumps({
            "opportunities": [
                {
                    "id": "r1",
                    "org": "Club X",
                    "title": "Data Scout",
                    "competition": "Premier League",
                    "jd_structured": {
                        "tools_required": ["Python", "Catapult GPS"],
                        "badges_required": ["PFSA Level 2"],
                    },
                }
            ]
        }),
        encoding="utf-8",
    )

    union_sg = cv_matcher.build_skill_gap_roadmap(
        opps_path=opps_p,
        scope="portfolio_union",
        vault_dir=vault_dir,
        cv_bank_path=legacy_p,
        archive_db_path=tmp_path / "none.db",
    )
    assert union_sg["scope"] == "portfolio_union"
    union_gap_names = [g["name"] for g in union_sg["gaps"]]
    assert "Python" not in union_gap_names
    assert "Catapult GPS" in union_gap_names

    slot2_sg = cv_matcher.build_skill_gap_roadmap(
        opps_path=opps_p,
        scope="slot_2",
        vault_dir=vault_dir,
        cv_bank_path=legacy_p,
        archive_db_path=tmp_path / "none.db",
    )
    py_gap = next((g for g in slot2_sg["gaps"] if g["name"] == "Python"), None)
    assert py_gap is not None
    assert py_gap["is_tailoring_leak"] is True
    assert any(h["slot_id"] == "slot_4" for h in py_gap["covered_in_slots"])


def test_cv_vault_per_slot_projection_delta_and_newly_unlocked_roles(tmp_path) -> None:
    _ensure_repo_root()
    import json as _json
    from registry_tools import cv_matcher

    vault_dir = tmp_path / "cv_vault"
    legacy_p = tmp_path / "candidate_cv.json"

    scout_cv = tmp_path / "scout.md"
    scout_cv.write_text(
        "SKILLS\n- Live scouting and PFSA Level 2 Technical Scouting.\n- Adaptable to Wyscout.\n",
        encoding="utf-8",
    )
    cv_matcher.upload_cv_to_slot("slot_2", scout_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)
    cv_matcher.save_slot_projection(
        "slot_2",
        {
            "enabled": True,
            "label": "2027 Target Scout",
            "added_direct_skills": ["Catapult GPS"],
            "promoted_from_adaptable": ["Wyscout"],
            "hypothetical_bullets": ["Managed Catapult GPS workload benchmarks and Wyscout shortlists."],
        },
        vault_dir=vault_dir,
        legacy_bank_path=legacy_p,
    )

    opps_p = tmp_path / "opps.json"
    opp = {
        "id": "unlock-1",
        "org": "Unlock FC",
        "title": "Academy Scout",
        "competition": "EFL Championship",
        "requirements": [
            "Experience with Catapult GPS metrics",
            "Proficiency using Wyscout scouting platform",
        ],
        "jd_structured": {"tools_required": ["Catapult GPS", "Wyscout"]},
    }
    opps_p.write_text(_json.dumps({"opportunities": [opp]}), encoding="utf-8")

    cmp_res = cv_matcher.compare_vault_against_role(
        opp,
        vault_dir=vault_dir,
        archive_db_path=tmp_path / "none.db",
        legacy_bank_path=legacy_p,
    )
    s2 = cmp_res["slots"][0]
    assert s2["projection_enabled"] is True
    assert s2["projected_fit_pct"] > s2["fit_pct"]
    assert s2["delta_pct"] > 0
    assert len(s2["flipped_criteria"]) >= 1

    sg = cv_matcher.build_skill_gap_roadmap(
        opps_path=opps_p,
        scope="slot_2",
        include_projection=True,
        vault_dir=vault_dir,
        cv_bank_path=legacy_p,
        archive_db_path=tmp_path / "none.db",
    )
    imp = sg["projection_impact"]
    assert imp is not None and imp["enabled"] is True
    assert imp["projected_avg_fit_pct"] > imp["real_avg_fit_pct"]
    assert imp["zero_gap_delta"] == 1
    assert any(r["id"] == "unlock-1" for r in imp["newly_unlocked_roles"])


def test_cv_vault_projection_pack_hard_submission_lock(tmp_path) -> None:
    _ensure_repo_root()
    from registry_tools import cv_matcher

    vault_dir = tmp_path / "cv_vault"
    legacy_p = tmp_path / "candidate_cv.json"

    scout_cv = tmp_path / "scout.md"
    scout_cv.write_text("Connor Hartley\nSKILLS\n- Live scouting.\n", encoding="utf-8")
    cv_matcher.upload_cv_to_slot("slot_2", scout_cv, vault_dir=vault_dir, legacy_bank_path=legacy_p)
    cv_matcher.save_slot_projection(
        "slot_2",
        {"enabled": True, "label": "Future UEFA B", "added_direct_skills": ["UEFA Licence"]},
        vault_dir=vault_dir,
        legacy_bank_path=legacy_p,
    )

    opp = {
        "id": "lock-1",
        "org": "Safety FC",
        "title": "Lead Scout",
        "location": "Newcastle, UK",
        "requirements": ["UEFA Licence coaching qualification", "Live scouting"],
        "jd_structured": {"badges_required": ["UEFA Licence"], "tools_required": ["Live Scouting"]},
    }
    sim_pack = cv_matcher.build_application_pack(
        opp,
        slot_id="slot_2",
        use_projection=True,
        vault_dir=vault_dir,
        cv_bank_path=legacy_p,
        archive_db_path=tmp_path / "none.db",
        profiles_path=tmp_path / "no_prof.json",
    )
    assert sim_pack["ok"] is True
    assert sim_pack["is_projected"] is True
    assert sim_pack["submission_locked"] is True
    assert "DO NOT SUBMIT" in sim_pack["projection_warning"]
    assert sim_pack["cover_letter"] == ""
    assert sim_pack["polish_prompt"] == ""
    assert sim_pack["filename"].startswith("simulation-plan-")
    assert "Dear Safety FC Recruitment Team" not in sim_pack["markdown"]

def test_cv_vault_frontend_module_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    vault_js = root / "frontend" / "cv-vault.js"
    assert vault_js.exists()
    js_txt = vault_js.read_text(encoding="utf-8")
    assert "window.GSRCVVault" in js_txt
    assert "/api/v1/cv/vault/" in js_txt
    assert "open_cv_slot_external" in js_txt
    assert "save_slot_projection" in js_txt
    assert "Non-Hallucination Guardrail" in js_txt

    html_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "cv-vault.js" in html_txt

    sw_txt = (root / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert "cv-vault.js" in sw_txt

def test_cv_vault_phase3_role_inspector_and_skill_gap_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ri_txt = (root / "frontend" / "role-inspector.js").read_text(encoding="utf-8")
    assert "compare_role_across_vault" in ri_txt
    assert "renderVaultCompareStrip" in ri_txt
    assert "submission_locked" in ri_txt
    assert "SIMULATED PROJECTION" in ri_txt
    assert "gsrPpModeSimBtn" in ri_txt

    pd_txt = (root / "frontend" / "prep-dossier.js").read_text(encoding="utf-8")
    assert "portfolio_union" in pd_txt
    assert "is_tailoring_leak" in pd_txt
    assert "projection_impact" in pd_txt
    assert "data-sg-scope" in pd_txt

# =============================================================================
# Phase 1 Regression Tests: 5x5 Theme & Skin Engine, Persistence & Widget Sync
# =============================================================================


def test_docs_theme_and_display_settings_design_exists() -> None:
    from pathlib import Path as _Path

    doc_p = _Path(__file__).resolve().parent.parent / "docs" / "THEME_AND_DISPLAY_SETTINGS_DESIGN.md"
    assert doc_p.exists()
    content = doc_p.read_text(encoding="utf-8")
    assert "Orthogonal `Theme x Skin` Token Engine" in content
    assert "Cross-Window Companion Widget Transfer" in content


def test_theme_engine_catalog_25_skins_and_tokens() -> None:
    import re as _re
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    css_p = root / "frontend" / "theme-tokens.css"
    js_p = root / "frontend" / "theme-engine.js"
    assert css_p.exists() and js_p.exists()

    css_txt = css_p.read_text(encoding="utf-8")
    for th in ("plain", "gloss", "swirl", "tactical", "carbon"):
        assert f'data-gsr-theme="{th}"' in css_txt
    assert 'data-gsr-polarity="light"' in css_txt
    assert 'data-gsr-density="widget"' in css_txt
    assert 'data-gsr-red-family="1"' in css_txt

    js_txt = js_p.read_text(encoding="utf-8")
    assert "window.GSRThemeEngine" in js_txt
    assert "gsr-theme-updated" in js_txt
    skins_found = _re.findall(r'makeSkin\(\s*"([a-z0-9_]+)"\s*,\s*"([a-z]+)"', js_txt)
    assert len(skins_found) == 25, f"Expected 25 skins (5x5), found {len(skins_found)}"
    per_theme: dict[str, int] = {}
    for _sid, _th in skins_found:
        per_theme[_th] = per_theme.get(_th, 0) + 1
    assert per_theme == {"plain": 5, "gloss": 5, "swirl": 5, "tactical": 5, "carbon": 5}

    html_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "theme-tokens.css" in html_txt
    assert "theme-engine.js" in html_txt

    sw_txt = (root / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert "theme-tokens.css" in sw_txt
    assert "theme-engine.js" in sw_txt


def test_desktop_ui_prefs_persistence_and_widget_broadcast(tmp_path) -> None:
    import json as _json
    from pathlib import Path as _Path

    da_p = _Path(__file__).resolve().parent.parent / "desktop" / "desktop_app.py"
    da_txt = da_p.read_text(encoding="utf-8")
    assert "def _broadcast_ui_prefs(" in da_txt
    assert "full_window" in da_txt and "widget_window" in da_txt
    assert '"/api/v1/ui-prefs"' in da_txt

    # Execute pure-stdlib ui_prefs slice directly so test runs cleanly on ubuntu-latest without pywebview
    s0 = da_txt.index("# === GSR_UI_PREFS_START ===")
    s1 = da_txt.index("# === GSR_UI_PREFS_END ===")
    ns = {"json": _json, "Path": _Path, "Any": object, "cv_matcher": None}
    exec("from __future__ import annotations\n" + da_txt[s0:s1], ns)

    assert len(ns["VALID_UI_SKINS"]) == 25
    prefs_p = tmp_path / "ui_prefs.json"

    d0 = ns["load_ui_prefs_file"](prefs_p)
    assert d0["theme"] == "plain"
    assert d0["skin"] == "plain_purple"

    saved = ns["save_ui_prefs_file"](
        {
            "theme": "plain",
            "skin": "swirl_aurora",
            "pattern_intensity": "vivid",
            "sync_map_basemap": False,
            "reduced_effects": True,
        },
        prefs_p,
    )
    assert saved["theme"] == "swirl"
    assert saved["skin"] == "swirl_aurora"
    assert saved["pattern_intensity"] == "vivid"
    assert saved["sync_map_basemap"] is False
    assert saved["reduced_effects"] is True
    assert ns["load_ui_prefs_file"](prefs_p) == saved

    bad = ns["normalize_ui_prefs"]({"skin": "nonexistent_skin", "pattern_intensity": "extreme"})
    assert bad["theme"] == "plain"
    assert bad["skin"] == "plain_purple"
    assert bad["pattern_intensity"] == "balanced"

def test_display_settings_5x5_modal_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ds_p = root / "frontend" / "display-settings.js"
    assert ds_p.exists()
    js_txt = ds_p.read_text(encoding="utf-8")
    assert "window.GSRDisplaySettings" in js_txt
    assert "gsr-ds-grid5" in js_txt
    assert "gsr-ds-item-name" in js_txt
    assert "previewPrefs" in js_txt
    assert "savePrefs" in js_txt
    assert "revertPreview" in js_txt
    assert "resetToDefault" in js_txt
    assert "gsrDsSyncMapCb" in js_txt
    assert "gsrDsReducedCb" in js_txt

    html_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "display-settings.js" in html_txt

    sw_txt = (root / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert "display-settings.js" in sw_txt

def test_theme_phase3_widget_gear_basemap_sync_and_harmonization() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    css_txt = (root / "frontend" / "theme-tokens.css").read_text(encoding="utf-8")
    for sel in (
        "#gsrRoleInspector",
        "#gsrCrmModal",
        "#gsrCompareModal",
        "#gsrPillView",
        "#gsrCockpitView",
        ".topbar",
        ".sidebar",
        ".leaflet-popup-content-wrapper",
    ):
        assert sel in css_txt, f"Missing Phase 3 selector {sel} in theme-tokens.css"

    wh_txt = (root / "frontend" / "widget.html").read_text(encoding="utf-8")
    assert 'data-gsr-density="widget"' in wh_txt
    assert "var(--gsr-bg-canvas" in wh_txt

    wc_txt = (root / "frontend" / "widget-cockpit.js").read_text(encoding="utf-8")
    assert "gsrPillSettingsBtn" in wc_txt
    assert "gsrCkSettingsBtn" in wc_txt
    assert "open_display_settings" in wc_txt

    te_txt = (root / "frontend" / "theme-engine.js").read_text(encoding="utf-8")
    assert "syncLeafletBasemap" in te_txt
    assert "basemapGroup" in te_txt

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert "def open_display_settings(" in da_txt
    assert "_is_light_doc" in da_txt

def test_theme_light_skin_clarity_draggable_settings_and_widget_live_preview() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    html_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "--bg: var(--gsr-bg-canvas" in html_txt
    assert "--text: var(--gsr-text-primary" in html_txt

    css_txt = (root / "frontend" / "theme-tokens.css").read_text(encoding="utf-8")
    for sel in (
        ".ck-head",
        ".ck-tabs",
        ".rc-title",
        ".rc-org",
        ".rchip.fresh",
        ".act-btn",
        ".sidebar .card-title",
        ".sidebar .card-org",
        ".sidebar .badge-paid",
    ):
        assert sel in css_txt, f"Missing clarity selector {sel} in theme-tokens.css"

    ds_txt = (root / "frontend" / "display-settings.js").read_text(encoding="utf-8")
    assert "pointer-events: none" in ds_txt
    assert "bindHeaderDrag" in ds_txt
    assert "onpointerdown" in ds_txt
    assert "gsrDsCenterBtn" in ds_txt

    te_txt = (root / "frontend" / "theme-engine.js").read_text(encoding="utf-8")
    assert "preview_ui_prefs" in te_txt
    assert "gsr-theme-preview" in te_txt

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert "def preview_ui_prefs(" in da_txt
    assert "gsr-theme-preview" in da_txt

def test_theme_phase36_inspector_light_bright_pins_and_pattern_intensity() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    css_txt = (root / "frontend" / "theme-tokens.css").read_text(encoding="utf-8")
    assert ".pin-paid" in css_txt and "#22d3ee" in css_txt
    assert '.gsr-lh-town-pill' in css_txt
    assert '[data-gsr-pattern="vivid"]' in css_txt
    assert '[data-gsr-pattern="subtle"]' in css_txt

    te_txt = (root / "frontend" / "theme-engine.js").read_text(encoding="utf-8")
    assert "function scaleRgbaAlpha(" in te_txt
    assert "patMult" in te_txt and "gridMult" in te_txt

    html_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "--cyan: #22d3ee;" in html_txt

def test_theme_phase37_leaflet_popup_and_live_here_kpis() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    sg_txt = (root / "frontend" / "suitability-gates.js").read_text(encoding="utf-8")
    assert "background: var(--gsr-bg-modal, #0d0d14) !important;" in sg_txt
    assert "background: #0d0d14 !important;" not in sg_txt

    css_txt = (root / "frontend" / "theme-tokens.css").read_text(encoding="utf-8")
    for sel in (
        "html[data-gsr-skin] .leaflet-popup-content-wrapper",
        ".gsr-commute-popup",
        ".gsr-lh-kpi .k-val",
        ".gsr-lh-kpi .k-sub",
        ".gsr-lh-school-row",
    ):
        assert sel in css_txt, f"Missing Phase 3.7 selector {sel} in theme-tokens.css"

def test_hiring_manager_outreach_crm_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    crm_txt = (root / "frontend" / "application-crm.js").read_text(encoding="utf-8")
    for token in (
        "OUTREACH_STATUS_META",
        "OUTREACH_CHANNELS",
        "saveOutreachEntry",
        "countDueOutreach",
        "openOutreachForRole",
        "exportOutreachCSV",
        "buildOutreachTemplates",
        "gsrCrmOutreachTabBtn",
        "gsr-crm-updated",
    ):
        assert token in crm_txt, f"Missing outreach symbol {token} in application-crm.js"

    ri_txt = (root / "frontend" / "role-inspector.js").read_text(encoding="utf-8")
    assert "gsrRiOutreachBtn" in ri_txt
    assert "openOutreachForRole" in ri_txt

def test_companion_widget_outreach_followups_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    wc_txt = (root / "frontend" / "widget-cockpit.js").read_text(encoding="utf-8")
    for token in (
        "getWidgetDueOutreach",
        "updateWidgetOutreach",
        "gsrWidgetOutreachDueBox",
        "gsrWkOpenOutreachBtn",
        "open_outreach_crm",
        "notify_crm_updated",
        "gsr-crm-external-sync",
    ):
        assert token in wc_txt, f"Missing widget outreach token {token} in widget-cockpit.js"

    crm_txt = (root / "frontend" / "application-crm.js").read_text(encoding="utf-8")
    assert "gsr-open-outreach-crm" in crm_txt
    assert "gsr-crm-external-sync" in crm_txt

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert "def open_outreach_crm(" in da_txt
    assert "def notify_crm_updated(" in da_txt

def test_widget_expand_has_no_undefined_outdue_in_inbox() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    wc_txt = (root / "frontend" / "widget-cockpit.js").read_text(encoding="utf-8")
    i_inbox = wc_txt.index("function renderInbox(")
    i_pipe = wc_txt.index("function renderPipeline(")
    i_pulse = wc_txt.index("function renderPulse(")

    inbox_src = wc_txt[i_inbox:i_pipe]
    pipe_src = wc_txt[i_pipe:i_pulse]
    assert "outDue" not in inbox_src, "renderInbox() must not reference outDue (only declared in renderPipeline)"
    assert "const outDue = getWidgetDueOutreach();" in pipe_src
    assert "roleDueCnt" in pipe_src
    assert 'const resizePromise = apiCall("set_widget_expanded", next);' in wc_txt
    assert "const outDueTab = getWidgetDueOutreach();" in wc_txt

def test_outreach_windows_notifications_and_morning_digest(tmp_path) -> None:
    import json as _json
    from datetime import date as _date, datetime as _datetime, timezone as _timezone
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert "Send Outreach Digest Now" in da_txt
    assert "Outreach Follow-Up Alerts" in da_txt
    assert "def sync_outreach_schedule(" in da_txt
    assert "self.check_outreach_alerts(force_digest=False)" in da_txt

    crm_txt = (root / "frontend" / "application-crm.js").read_text(encoding="utf-8")
    wc_txt = (root / "frontend" / "widget-cockpit.js").read_text(encoding="utf-8")
    assert "sync_outreach_schedule" in crm_txt
    assert "sync_outreach_schedule" in wc_txt

    s0 = da_txt.index("# === GSR_OUTREACH_ALERTS_START ===")
    s1 = da_txt.index("# === GSR_OUTREACH_ALERTS_END ===")
    sync_file = tmp_path / "outreach_sync.json"
    ns = {
        "json": _json,
        "Path": _Path,
        "Any": object,
        "date": _date,
        "datetime": _datetime,
        "timezone": _timezone,
        "OUTREACH_SYNC_PATH": sync_file,
    }
    exec("from __future__ import annotations\n" + da_txt[s0:s1], ns)

    sample = [
        {"id": "c1", "contactName": "Alex Reid", "org": "Bolton", "roleTitle": "Analyst", "status": "sent", "nextFollowUpDate": "2026-12-28"},
        {"id": "c2", "contactName": "Sam Lee", "org": "Sunderland", "roleTitle": "Scout", "status": "sent", "nextFollowUpDate": "2026-12-29"},
        {"id": "c3", "contactName": "Done Person", "org": "Fulham", "roleTitle": "Lead", "status": "replied", "nextFollowUpDate": "2026-12-20"},
    ]
    saved = ns["save_outreach_sync_file"](sample, sync_file)
    assert len(saved) == 3
    assert len(ns["load_outreach_sync_file"](sync_file)) == 3

    t_early = _datetime(2026, 12, 29, 8, 15)
    toasts1, st1, sum1 = ns["evaluate_outreach_alerts"](saved, {}, now_dt=t_early, digest_hour=9)
    assert sum1["overdue"] == 1 and sum1["due_today"] == 1 and sum1["total_due"] == 2
    assert len(toasts1) == 1 and "2 Outreach Follow-Ups Due" in toasts1[0]["title"]

    toasts2, st2, _ = ns["evaluate_outreach_alerts"](saved, st1, now_dt=_datetime(2026, 12, 29, 8, 45), digest_hour=9)
    assert toasts2 == []

    toasts3, st3, _ = ns["evaluate_outreach_alerts"](saved, st2, now_dt=_datetime(2026, 12, 29, 9, 5), digest_hour=9)
    assert len(toasts3) == 1 and "Outreach Digest: 1 Overdue, 1 Due Today" in toasts3[0]["title"]
    assert st3["last_digest_date"] == "2026-12-29"

    toasts4, st4, _ = ns["evaluate_outreach_alerts"](saved, st3, now_dt=_datetime(2026, 12, 29, 9, 35), digest_hour=9)
    assert toasts4 == []

    toasts5, st5, sum5 = ns["evaluate_outreach_alerts"](saved, st4, now_dt=_datetime(2026, 12, 30, 0, 5), digest_hour=9)
    assert sum5["overdue"] == 2 and len(toasts5) == 1

    toasts_empty, _, _ = ns["evaluate_outreach_alerts"]([], st5, now_dt=_datetime(2026, 12, 30, 10, 0), force_digest=True)
    assert len(toasts_empty) == 1 and "All Caught Up" in toasts_empty[0]["title"]

def test_unified_local_store_backend_and_frontend_wired(tmp_path) -> None:
    import json as _json
    from datetime import datetime as _datetime, timezone as _timezone
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ss_p = root / "frontend" / "state-store.js"
    assert ss_p.exists(), "frontend/state-store.js missing"
    ss_txt = ss_p.read_text(encoding="utf-8")
    for tok in ("window.GSRStore", "MANAGED_KEYS", "gsr_workspace_prefs_v1", "patch_user_store", "gsr-store-external-update", "exportBundle", "importBundle"):
        assert tok in ss_txt, f"Missing {tok} in frontend/state-store.js"

    for html_name in ("global-scouting-map.html", "widget.html"):
        htxt = (root / "frontend" / html_name).read_text(encoding="utf-8")
        assert 'src="state-store.js"' in htxt
        assert htxt.index('src="state-store.js"') < htxt.index('src="theme-engine.js"')

    sw_txt = (root / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert '"./state-store.js"' in sw_txt

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert '"/api/v1/user-store"' in da_txt
    bridge_src = da_txt[da_txt.index("class DesktopJSBridge:"):]
    for method in ("def get_user_store(", "def patch_user_store(", "def seed_user_store(", "def sync_outreach_schedule(", "def trigger_outreach_digest("):
        assert method in bridge_src, f"Missing {method} on DesktopJSBridge"

    s0 = da_txt.index("# === GSR_USER_STORE_START ===")
    s1 = da_txt.index("# === GSR_USER_STORE_END ===")
    store_file = tmp_path / "user_store.json"
    ui_prefs_file = tmp_path / "ui_prefs.json"
    outreach_file = tmp_path / "outreach_sync.json"

    ui_prefs_file.write_text(_json.dumps({"theme": "swirl", "skin": "swirl_botanical"}), encoding="utf-8")
    outreach_file.write_text(_json.dumps({"outreach": [{"id": "o1", "org": "Bolton", "contactName": "Alex"}]}), encoding="utf-8")

    ns = {
        "json": _json,
        "Path": _Path,
        "Any": object,
        "datetime": _datetime,
        "timezone": _timezone,
        "APP_DATA_DIR": tmp_path,
        "USER_STORE_PATH": store_file,
        "OUTREACH_SYNC_PATH": outreach_file,
    }
    exec("from __future__ import annotations\n" + da_txt[s0:s1], ns)

    doc1 = ns["load_user_store_file"](store_file, ui_prefs_file, outreach_file)
    assert store_file.exists()
    assert doc1["data"]["gsr_display_prefs_v1"]["skin"] == "swirl_botanical"
    assert doc1["data"]["gsr_app_crm_v1"]["outreach"][0]["org"] == "Bolton"

    doc2, added = ns["seed_user_store_file"](
        {
            "gsr_display_prefs_v1": {"skin": "SHOULD_NOT_OVERWRITE"},
            "gsr_commute_home_v1": {"label": "Newcastle", "lat": 54.97, "lon": -1.61},
            "evil_unlisted_key": "ignored",
        },
        store_file,
        ui_prefs_file,
        outreach_file,
    )
    assert "gsr_commute_home_v1" in added
    assert "gsr_display_prefs_v1" not in added
    assert "evil_unlisted_key" not in doc2["data"]
    assert doc2["data"]["gsr_display_prefs_v1"]["skin"] == "swirl_botanical"

    doc3, applied, deleted = ns["patch_user_store_file"](
        {"gsr_workspace_prefs_v1": {"show_globe": False}},
        ["gsr_commute_home_v1"],
        store_file,
        ui_prefs_file,
        outreach_file,
    )
    assert "gsr_workspace_prefs_v1" in applied
    assert "gsr_commute_home_v1" in deleted
    assert "gsr_commute_home_v1" not in doc3["data"]
    assert doc3["version"] > doc2["version"]

def test_workspace_declutter_command_palette_and_modular_settings_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    wc_p = root / "frontend" / "workspace-chrome.js"
    assert wc_p.exists(), "frontend/workspace-chrome.js missing"
    wc_txt = wc_p.read_text(encoding="utf-8")
    for tok in (
        "window.GSRWorkspace",
        "gsr_workspace_prefs_v1",
        "gsrWsToolsBtn",
        "gsrWsToolsPopover",
        "gsrCmdPaletteBtn",
        "gsrCmdPaletteBackdrop",
        "renderSettingsTabHtml",
        "exportWorkspaceBackupFile",
    ):
        assert tok in wc_txt, f"Missing {tok} in frontend/workspace-chrome.js"

    ds_txt = (root / "frontend" / "display-settings.js").read_text(encoding="utf-8")
    assert "gsrDsTabWorkspace" in ds_txt
    assert "openWorkspaceTab" in ds_txt

    map_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert 'src="workspace-chrome.js"' in map_txt

    sw_txt = (root / "frontend" / "sw.js").read_text(encoding="utf-8")
    assert '"./workspace-chrome.js"' in sw_txt

def test_workspace_tools_no_mutation_thrash_and_ux_polish() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    wc_txt = (root / "frontend" / "workspace-chrome.js").read_text(encoding="utf-8")
    assert "topbarObserver.disconnect()" in wc_txt
    assert "toolsBtn.textContent !== nextLabel" in wc_txt
    assert "subtree: true" not in wc_txt, "MutationObserver on .topbar must not use subtree: true (causes 60ms DOM thrash)"
    assert "gsrCommuteGlobeNotice" in wc_txt
    assert 'const badgeTxt = isAct ? "Active" :' in wc_txt

    css_txt = (root / "frontend" / "theme-tokens.css").read_text(encoding="utf-8")
    for sel in (
        "#gsrCvVaultModal button[data-v-view]",
        "#gsrCommutePanel select",
        "#gsrRiVaultCompareRow .gsr-vc-chip",
    ):
        assert sel in css_txt, f"Missing Phase 3.10 polish selector {sel}"

    ds_txt = (root / "frontend" / "display-settings.js").read_text(encoding="utf-8")
    assert "gsrDsWsResetBtn" in ds_txt
    assert "gsrDsWsDoneBtn" in ds_txt

def test_skill_learning_pathways_catalog_store_and_wiring() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    sp_p = root / "frontend" / "skill-pathways.js"
    assert sp_p.exists(), "frontend/skill-pathways.js missing"
    sp_txt = sp_p.read_text(encoding="utf-8")
    for tok in (
        "window.GSRSkillPathways",
        "gsr_skill_pathways_v1",
        "gsrSkillPathwayModal",
        "What Clubs Actually Test",
        "1-Weekend Portfolio Brief",
        '"Wyscout"',
        '"Hudl / SportsCode"',
        '"StatsBomb"',
        '"Python"',
        '"SQL"',
        '"Tableau"',
        '"Power BI"',
        '"FA Talent ID"',
        '"PFSA Scouting"',
        '"UEFA Licence"',
        '"Metrica Tracking"',
    ):
        assert tok in sp_txt, f"Missing {tok} in frontend/skill-pathways.js"

    assert '"gsr_skill_pathways_v1"' in (root / "frontend" / "state-store.js").read_text(encoding="utf-8")
    assert '"gsr_skill_pathways_v1"' in (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    assert "data-pathway-skill" in (root / "frontend" / "prep-dossier.js").read_text(encoding="utf-8")
    assert 'src="skill-pathways.js"' in (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert '"./skill-pathways.js"' in (root / "frontend" / "sw.js").read_text(encoding="utf-8")

def test_boot_splash_and_brand_assets_wired() -> None:
    import sys as _sys
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    splash_p = root / "frontend" / "splash.html"
    svg_p = root / "frontend" / "icons" / "brand-emblem.svg"
    gen_p = root / "scripts" / "generate_brand_assets.py"
    ico_p = root / "desktop" / "radar.ico"

    assert splash_p.exists(), "frontend/splash.html missing"
    assert svg_p.exists(), "frontend/icons/brand-emblem.svg missing"
    assert gen_p.exists(), "scripts/generate_brand_assets.py missing"
    assert ico_p.exists() and ico_p.stat().st_size > 10000, "desktop/radar.ico missing or too small"

    sp_txt = splash_p.read_text(encoding="utf-8")
    for tok in ("window.GSRSplash", "gsrRadarSweep", "theme-tokens.css", "theme-engine.js", "Global Scouting Radar"):
        assert tok in sp_txt, f"Missing {tok} in frontend/splash.html"

    map_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "icons/brand-emblem.svg" in map_txt

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    for tok in ('"show_boot_splash": True', '"boot_splash_min_ms": 3350', "def coordinate_boot_splash(", "controller.splash_window = webview.create_window("):
        assert tok in da_txt, f"Missing {tok} in desktop/desktop_app.py"

    s0 = da_txt.index("# === GSR_BOOT_SPLASH_START ===")
    s1 = da_txt.index("# === GSR_BOOT_SPLASH_END ===")
    ns = {"sys": _sys, "Any": object}
    exec("from __future__ import annotations\n" + da_txt[s0:s1], ns)

    assert ns["resolve_splash_bg_hex"]({"skin": "plain_light"}) == "#f4f6fb"
    assert ns["resolve_splash_bg_hex"]({"skin": "plain_purple"}) == "#0b0b11"
    assert ns["compute_splash_position"](420, 250, screen_w=1920, screen_h=1080) == (750, 415)

    p_early = ns["compute_splash_timing"](500, min_ms=1200, max_ms=4500, widget_ready=True)
    assert p_early["ready_to_close"] is False and p_early["remaining_ms"] == 700

    p_done = ns["compute_splash_timing"](1250, min_ms=1200, max_ms=4500, widget_ready=True)
    assert p_done["ready_to_close"] is True and p_done["reason"] == "min_and_ready"

    p_max = ns["compute_splash_timing"](4600, min_ms=1200, max_ms=4500, widget_ready=False)
    assert p_max["ready_to_close"] is True and p_max["reason"] == "max_timeout"

def test_pluggable_motion_engine_cutout_and_settings_tab_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    mo_p = root / "frontend" / "motion-engine.js"
    assert mo_p.exists(), "frontend/motion-engine.js missing"
    mo_txt = mo_p.read_text(encoding="utf-8")
    for tok in (
        "window.GSRMotion",
        "gsr_motion_prefs_v1",
        "registerEntrancePack",
        "registerSplashPack",
        '"cuboid_monolith"',
        '"radar_iris"',
        '"velocity_curtain"',
        '"horizon_scan"',
        '"radar_discovery"',
        "NODE_KEY_PALETTE",
        "gsrPrismSweep",
        "renderSettingsTabHtml",
    ):
        assert tok in mo_txt, f"Missing {tok} in frontend/motion-engine.js"

    assert '"gsr_motion_prefs_v1"' in (root / "frontend" / "state-store.js").read_text(encoding="utf-8")
    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    for tok in ('"gsr_motion_prefs_v1"', "apply_dwm_rounded_corners", "run_native_layered_splash", "gsr-play-entrance", "def preview_motion_entrance("):
        assert tok in da_txt, f"Missing {tok} in desktop/desktop_app.py"

    sp_txt = (root / "frontend" / "splash.html").read_text(encoding="utf-8")
    assert "gsrDiscoveryCanvas" in sp_txt and "#22d3ee" in sp_txt and "#e879f9" in sp_txt

    w_txt = (root / "frontend" / "widget.html").read_text(encoding="utf-8")
    assert 'src="motion-engine.js"' in w_txt and "transparent-cutout" in w_txt and "gsrWidgetFrame" in w_txt

    ds_txt = (root / "frontend" / "display-settings.js").read_text(encoding="utf-8")
    assert "gsrDsTabMotion" in ds_txt and "openMotionTab" in ds_txt

    assert 'src="motion-engine.js"' in (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert '"./motion-engine.js"' in (root / "frontend" / "sw.js").read_text(encoding="utf-8")

def test_native_3pulse_splash_frameless_topbar_and_8_motion_packs() -> None:
    import importlib.util as _ilu
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ns_p = root / "desktop" / "native_splash.py"
    assert ns_p.exists(), "desktop/native_splash.py missing"
    spec = _ilu.spec_from_file_location("gsr_native_splash_test", ns_p)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)

    st0 = mod.compute_pulse_state(0.45, total_s=3.35, pulse_count=3)
    assert st0["eye_open"] == 0.0 and st0["pulse_active"] is False and st0["node_reveal_frac"] > 0.4
    st1 = mod.compute_pulse_state(1.15, total_s=3.35, pulse_count=3)
    st2 = mod.compute_pulse_state(2.15, total_s=3.35, pulse_count=3)
    st3 = mod.compute_pulse_state(3.20, total_s=3.35, pulse_count=3)
    assert st1["eye_open"] > 0.5 and st1["pulse_index"] == 0
    assert st2["eye_open"] == 1.0 and st2["pulse_index"] == 1
    assert st3["pulse_index"] == 2 and st3["converge"] > 0.5
    assert mod.compute_resized_rect((100, 100, 1460, 960), "se", 60, 40) == (100, 100, 1420, 900)

    if getattr(mod, "np", None) is not None:
        renderer = mod.ThreePulseFrameRenderer(size=160, is_light=False, style="radar_discovery")
        frame = renderer.render_bgra_premultiplied(1.35, total_s=2.85)
        assert len(frame) == 160 * 160 * 4

    mo_txt = (root / "frontend" / "motion-engine.js").read_text(encoding="utf-8")
    for pack_id in (
        '"cuboid_monolith"',
        '"prism_wave"',
        '"kinetic_louvers"',
        '"radar_iris"',
        '"velocity_curtain"',
        '"horizon_scan"',
        '"instant"',
    ):
        assert pack_id in mo_txt, f"Missing motion pack {pack_id} in motion-engine.js"

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    for tok in ("def minimize_full_window(", "def toggle_maximize_full_window(", "def close_full_window(", "def start_full_window_resize(", "def start_full_window_drag(", "def preview_boot_splash("):
        assert tok in da_txt, f"Missing {tok} in desktop/desktop_app.py"

    wc_txt = (root / "frontend" / "workspace-chrome.js").read_text(encoding="utf-8")
    assert "gsrWinControls" in wc_txt and "gsrWinCloseBtn" in wc_txt
    assert "gsr-has-win-controls" in wc_txt and "padding-right: 148px !important" in wc_txt
    ns_txt = ns_p.read_text(encoding="utf-8")
    assert "def _configure_win32_apis(" in ns_txt and "HWND_TOPMOST" in ns_txt and "_SPLASH_RUN_LOCK" in ns_txt
    ch_txt = (root / "frontend" / "coverage-health.js").read_text(encoding="utf-8")
    assert "data-gsr-show-health-pill" in ch_txt

def test_window_bounds_memory_resize_antiflash_and_widget_morph() -> None:
    import importlib.util as _ilu
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ns_p = root / "desktop" / "native_splash.py"
    spec = _ilu.spec_from_file_location("gsr_ns_bounds_test", ns_p)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert mod.clamp_window_bounds(None, (0, 0, 1920, 1040)) == {
        "x": 280, "y": 90, "width": 1360, "height": 860, "maximized": False
    }
    assert mod.clamp_window_bounds(
        {"x": 140, "y": 95, "width": 1120, "height": 740, "maximized": False},
        (0, 0, 1920, 1040),
    ) == {"x": 140, "y": 95, "width": 1120, "height": 740, "maximized": False}
    assert mod.clamp_window_bounds(
        {"x": 3000, "y": 1400, "width": 1200, "height": 720, "maximized": True},
        (0, 0, 1920, 1040),
    ) == {"x": 720, "y": 320, "width": 1200, "height": 720, "maximized": True}

    da_txt = (root / "desktop" / "desktop_app.py").read_text(encoding="utf-8")
    for tok in ("def save_full_window_bounds(", "full_window_bounds", "animate_window_bounds", "gsr-widget-morph"):
        assert tok in da_txt, f"Missing {tok} in desktop/desktop_app.py"

    gm_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "body.gsr-resizing .leaflet-tile" in gm_txt and "keepBuffer: 6" in gm_txt

    wc_txt = (root / "frontend" / "workspace-chrome.js").read_text(encoding="utf-8")
    assert "justify-content: flex-start !important;" in wc_txt and 'classList.add("gsr-resizing")' in wc_txt

    mo_txt = (root / "frontend" / "motion-engine.js").read_text(encoding="utf-8")
    for tok in ("apply_widget_toggle", "playWidgetMorph", "gsr-widget-morph", "gsrMoApplyToggleCb"):
        assert tok in mo_txt, f"Missing {tok} in frontend/motion-engine.js"

def test_basemap_persistence_no_redraw_flash_and_toolbar_studio_wired() -> None:
    from pathlib import Path as _Path

    root = _Path(__file__).resolve().parent.parent
    ts_p = root / "frontend" / "toolbar-studio.js"
    assert ts_p.exists(), "frontend/toolbar-studio.js missing"
    ts_txt = ts_p.read_text(encoding="utf-8")
    for tok in (
        "window.GSRToolbarStudio",
        "gsr_toolbar_layout_v1",
        "moveEntryToDock",
        "moveItemToFolder",
        "createFolder",
        "applyPreset",
        "gsrDockTop2",
        "#gsrCompareTopBtn",
        "#gsrPppBtn",
        "#gsrGlobeTopGroup",
        "gsrDockLeft",
        "gsrDockRight",
        "gsrDockBottom",
        "gsrToolbarStudioPanel",
    ):
        assert tok in ts_txt, f"Missing {tok} in frontend/toolbar-studio.js"

    ds_txt = (root / "frontend" / "desktop-stability.js").read_text(encoding="utf-8")
    assert "invalidateMap: (redrawTiles) => safeInvalidateMap(Boolean(redrawTiles))" in ds_txt

    for fp in (root / "frontend" / "state-store.js", root / "desktop" / "desktop_app.py"):
        ft = fp.read_text(encoding="utf-8")
        assert '"gsr_basemap_v1"' in ft and '"gsr_toolbar_layout_v1"' in ft

    gm_txt = (root / "frontend" / "global-scouting-map.html").read_text(encoding="utf-8")
    assert "gsr_basemap_v1" in gm_txt and 'data-gsr-basemap="dark"' in gm_txt and 'src="toolbar-studio.js"' in gm_txt
    assert "gsr_basemap_v1" in (root / "frontend" / "theme-engine.js").read_text(encoding="utf-8")
    assert '"./toolbar-studio.js"' in (root / "frontend" / "sw.js").read_text(encoding="utf-8")
