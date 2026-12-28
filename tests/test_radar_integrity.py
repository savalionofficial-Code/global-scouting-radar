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
