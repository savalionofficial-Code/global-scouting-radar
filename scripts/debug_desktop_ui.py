#!/usr/bin/env python3
"""
Global Scouting Radar -- Deep Desktop UI/UX Automated Debugging Harness
=======================================================================
Spins up a local static HTTP server over the repo root and drives headless
Playwright Chromium across 3 realistic Windows desktop viewports:
  - 1536x864  (15.6" 1080p laptop @ 125% Windows display scaling)
  - 1920x1080 (Full HD desktop monitor @ 100% scaling)
  - 1280x720  (Compact / split-screen desktop window)

Usage:
  python scripts/debug_desktop_ui.py
  python scripts/debug_desktop_ui.py --headed
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import socketserver
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = ROOT / "debug_artifacts"
REPORT_PATH = ROOT / "data" / "ui_debug_report.md"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


def start_local_server(root_dir: Path) -> tuple[socketserver.TCPServer, int, threading.Thread]:
    handler = functools.partial(_QuietHandler, directory=str(root_dir))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = int(httpd.server_address[1])
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port, t


def inspect_desktop_packaging() -> list[dict[str, str]]:
    """Static checks for pywebview / PyInstaller desktop gotchas."""
    findings: list[dict[str, str]] = []
    py_files = [
        p for p in ROOT.rglob("*.py")
        if not any(part in p.parts for part in (".venv", "venv", "build", "dist", "mobile", "node_modules", "__pycache__"))
    ]
    entry_files = []
    for p in py_files:
        try:
            txt = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if "import webview" in txt or "from webview import" in txt:
            entry_files.append((p, txt))

    if not entry_files:
        findings.append({
            "severity": "INFO",
            "area": "Desktop Wrapper",
            "detail": "No local .py file importing `webview` found in repo root.",
        })
        return findings

    for p, txt in entry_files:
        rel = p.relative_to(ROOT).as_posix()
        if "_MEIPASS" in txt and "executable" not in txt:
            findings.append({
                "severity": "HIGH",
                "area": f"Packaging ({rel})",
                "detail": "Uses `sys._MEIPASS` without checking live disk `data/` next to executable -- rebuilt `.exe` may serve stale snapshot JSON instead of updated feeds.",
            })
        if "webbrowser.open" not in txt and "new_window" not in txt:
            findings.append({
                "severity": "MEDIUM",
                "area": f"WebView Links ({rel})",
                "detail": "No explicit external-browser redirect hook detected -- `target=\"_blank\"` apply links inside pywebview/Edge WebView2 may open in trapped child windows.",
            })
        if "save_file" not in txt and "create_file_dialog" not in txt:
            findings.append({
                "severity": "MEDIUM",
                "area": f"Downloads ({rel})",
                "detail": "No pywebview `create_file_dialog` JS API bridge detected -- `Download .md` (Prep Dossier) and CRM Backup JSON blob downloads can silently fail or hide in WebView2.",
            })
    return findings


def run_browser_audit(port: int, headed: bool = False) -> dict[str, Any]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("Playwright is required. Install with: pip install playwright && python -m playwright install chromium")

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    url = f"http://127.0.0.1:{port}/frontend/global-scouting-map.html"
    results: dict[str, Any] = {
        "url": url,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "viewports": {},
        "interactions": {},
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)

        viewports = [
            ("laptop_1536x864", 1536, 864),
            ("desktop_1920x1080", 1920, 1080),
            ("compact_1280x720", 1280, 720),
        ]

        for label, vw, vh in viewports:
            ctx = browser.new_context(viewport={"width": vw, "height": vh})
            page = ctx.new_page()
            vp_console_err: list[str] = []
            vp_page_err: list[str] = []
            vp_failed_req: list[str] = []

            page.on("console", lambda msg: vp_console_err.append(f"[{msg.type}] {msg.text}") if msg.type in ("error",) else None)
            page.on("pageerror", lambda err: vp_page_err.append(str(err)))
            page.on(
                "response",
                lambda resp: vp_failed_req.append(f"HTTP {resp.status} {resp.url}")
                if resp.status >= 400 and "127.0.0.1" in resp.url
                else None,
            )

            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            page.wait_for_timeout(1600)

            metrics = page.evaluate(
                """() => {
                  const globals = {};
                  for (const g of [
                    "GSR_MAP", "GSR_STATE", "GSRPPP", "GSRDecision", "GSRCRM",
                    "GSRCommute", "GSRPWA", "GSRSuitability", "GSRPrepDossier", "GSRSeasonalCalendar"
                  ]) {
                    globals[g] = typeof window[g] !== "undefined";
                  }

                  const topbar = document.querySelector(".topbar");
                  const tbRect = topbar ? topbar.getBoundingClientRect() : null;
                  const tbButtons = topbar ? Array.from(topbar.querySelectorAll("button, a")).filter(el => el.offsetParent !== null) : [];
                  const tbRows = new Set(tbButtons.map(b => Math.round(b.getBoundingClientRect().top / 10)));
                  const tbOverflow = topbar ? (topbar.scrollWidth > topbar.clientWidth + 2) : false;

                  const sb = document.getElementById("sidebar");
                  const sbRect = sb ? sb.getBoundingClientRect() : null;
                  const hg = document.getElementById("gsrHardGatesPanel");
                  const hgRect = hg ? hg.getBoundingClientRect() : null;
                  const hgPassText = (document.getElementById("gsrHgPassCount") || {}).textContent || "";
                  const rcText = (document.getElementById("resultCount") || {}).textContent || "";

                  const cardSelectors = [".opp-card", ".role-card", ".job-card", ".card[data-id]", ".list-item", "#oppList > div", "#roleList > div", "#resultsList > div", "#list > div"];
                  let cards = [];
                  let matchedSelector = "";
                  for (const sel of cardSelectors) {
                    const found = sb ? Array.from(sb.querySelectorAll(sel)).filter(el => !el.closest("#gsrHardGatesPanel")) : [];
                    if (found.length > 0) { cards = found; matchedSelector = sel; break; }
                  }
                  const firstCardRect = cards.length ? cards[0].getBoundingClientRect() : null;
                  const cardsWithSuitStrip = cards.filter(c => c.querySelector(".gsr-suit-strip")).length;
                  const visibleCards = cards.filter(c => c.offsetParent !== null && c.getAttribute("data-gsr-gate-hidden") !== "1").length;

                  const mapEl = document.getElementById("map") || document.querySelector(".leaflet-container");
                  const mapRect = mapEl ? mapEl.getBoundingClientRect() : null;

                  return {
                    viewport: { w: window.innerWidth, h: window.innerHeight },
                    globals,
                    topbar: {
                      height: tbRect ? Math.round(tbRect.height) : 0,
                      visibleButtons: tbButtons.length,
                      wrappedRowCount: tbRows.size,
                      horizontalOverflow: tbOverflow
                    },
                    sidebar: {
                      width: sbRect ? Math.round(sbRect.width) : 0,
                      hardGatesHeight: hgRect ? Math.round(hgRect.height) : 0,
                      hardGatesBadge: hgPassText.trim(),
                      coreResultCount: rcText.trim(),
                      matchedCardSelector: matchedSelector,
                      totalCardsDOM: cards.length,
                      visibleCards,
                      cardsWithSuitStrip,
                      firstCardTopPx: firstCardRect ? Math.round(firstCardRect.top) : null,
                      firstCardBelowFold: firstCardRect ? (firstCardRect.top > window.innerHeight - 60) : null
                    },
                    map: {
                      width: mapRect ? Math.round(mapRect.width) : 0,
                      height: mapRect ? Math.round(mapRect.height) : 0
                    }
                  };
                }"""
            )

            page.screenshot(path=str(ARTIFACTS_DIR / f"01_{label}_initial.png"), full_page=False)
            results["viewports"][label] = {
                "metrics": metrics,
                "console_errors": vp_console_err,
                "page_errors": vp_page_err,
                "failed_requests": vp_failed_req,
            }

            if label == "laptop_1536x864":
                inter: dict[str, Any] = {}

                # A) Test Hard-Gate Filter -> Expand 1-line bar, filter Paid Full-Time, verify synced counter, reset & collapse
                try:
                    panel = page.locator("#gsrHardGatesPanel")
                    was_collapsed = panel.count() > 0 and "collapsed" in (panel.get_attribute("class") or "")
                    if was_collapsed:
                        page.locator("#gsrHgToggle").click()
                        page.wait_for_timeout(200)
                    btn_paid = page.locator('#gsrHardGatesPanel button[data-gate-group="paidGate"][data-gate-val="paid_ft_only"]')
                    if btn_paid.count() > 0:
                        btn_paid.first.click()
                        page.wait_for_timeout(350)
                        inter["hard_gate_paid_ft"] = page.evaluate(
                            """() => {
                              const hg = (document.getElementById("gsrHgPassCount") || {}).textContent || "";
                              const rc = (document.getElementById("resultCount") || {}).textContent || "";
                              const hidden = document.querySelectorAll('[data-gsr-gate-hidden="1"]').length;
                              const shown = document.querySelectorAll('[data-gsr-gate-hidden="0"]').length;
                              return { hg: hg.trim(), coreResultCount: rc.trim(), hidden, shown };
                            }"""
                        )
                        page.locator("#gsrHgResetBtn").click()
                        page.wait_for_timeout(250)
                    if was_collapsed:
                        page.locator("#gsrHgToggle").click()
                        page.wait_for_timeout(200)
                except Exception as exc:
                    inter["hard_gate_paid_ft"] = {"error": str(exc)}

                # B) Open a Map Pin Popup & Check Clipping + Suitability + Prep Dossier Button
                try:
                    clicked_card = False
                    card_sel = metrics["sidebar"]["matchedCardSelector"]
                    if card_sel:
                        loc = page.locator(f"#sidebar {card_sel}").first
                        if loc.count() > 0:
                            loc.scroll_into_view_if_needed()
                            loc.click()
                            clicked_card = True
                    if not clicked_card:
                        marker = page.locator(".leaflet-interactive, .leaflet-marker-icon").first
                        if marker.count() > 0:
                            marker.click(force=True)
                    page.wait_for_timeout(1100)

                    inter["popup_audit"] = page.evaluate(
                        """() => {
                          const pop = document.querySelector(".leaflet-popup");
                          if (!pop) return { opened: false };
                          const r = pop.getBoundingClientRect();
                          const tb = document.querySelector(".topbar");
                          const tbBottom = tb ? tb.getBoundingClientRect().bottom : 0;
                          return {
                            opened: true,
                            width: Math.round(r.width),
                            height: Math.round(r.height),
                            top: Math.round(r.top),
                            bottom: Math.round(r.bottom),
                            clippedTop: r.top < tbBottom,
                            clippedBottom: r.bottom > window.innerHeight,
                            hasSuitabilityBlock: Boolean(pop.querySelector(".gsr-popup-suit")),
                            hasDossierButton: Boolean(pop.querySelector(".gsr-pop-dossier-btn"))
                          };
                        }"""
                    )
                    page.screenshot(path=str(ARTIFACTS_DIR / "02_laptop_popup_open.png"), full_page=False)

                    # C) Click "Generate Prep Dossier (.md)" inside Popup
                    dos_btn = page.locator("#gsrRiDossierBtn").first if page.locator("#gsrRiDossierBtn").count() > 0 else page.locator(".gsr-pop-dossier-btn").first
                    if dos_btn.count() > 0:
                        dos_btn.click(force=True)
                        page.wait_for_timeout(450)
                        inter["prep_dossier_modal"] = page.evaluate(
                            """() => {
                              const bd = document.getElementById("gsrDossierBackdrop");
                              const pre = document.querySelector("#gsrDossierModal .gsr-md-pre");
                              return {
                                modalOpen: Boolean(bd && bd.classList.contains("open")),
                                markdownChars: pre ? pre.textContent.length : 0,
                                zIndex: bd ? getComputedStyle(bd).zIndex : null
                              };
                            }"""
                        )
                        page.screenshot(path=str(ARTIFACTS_DIR / "03_laptop_prep_dossier.png"), full_page=False)
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(250)
                except Exception as exc:
                    inter["popup_audit"] = {"error": str(exc)}

                # D) Open Market Intel -> Skills Tab -> Switch to Seasonal Hiring Waves (52w)
                try:
                    mi_btn = page.locator("#gsrMarketIntelTopBtn")
                    if mi_btn.count() > 0:
                        mi_btn.click()
                        page.wait_for_timeout(500)
                        skills_state = page.evaluate(
                            """() => {
                              const bd = document.getElementById("gsrTelemetryBackdrop");
                              const tabbar = document.querySelector("#gsrTelemetryModal .gsr-mi-tabbar");
                              const bars = document.querySelectorAll("#gsrTelemetryModal .gsr-bar-row").length;
                              return { open: Boolean(bd && bd.classList.contains("open")), hasTabbar: Boolean(tabbar), barRows: bars };
                            }"""
                        )
                        page.screenshot(path=str(ARTIFACTS_DIR / "04_laptop_market_intel_skills.png"), full_page=False)

                        w_tab = page.locator("#gsrMiTabWaves")
                        if w_tab.count() > 0:
                            w_tab.click()
                            page.wait_for_timeout(500)
                        waves_state = page.evaluate(
                            """() => {
                              const pane = document.getElementById("gsrSeasonalTabPane");
                              const svg = pane ? pane.querySelector(".gsr-wave-svg") : null;
                              const rows = pane ? pane.querySelectorAll(".gsr-hm-row").length : 0;
                              return { open: Boolean(pane && pane.classList.contains("open")), hasSvgChart: Boolean(svg), leagueHeatmapRows: rows };
                            }"""
                        )
                        inter["market_intel"] = {"skills": skills_state, "waves": waves_state}
                        page.screenshot(path=str(ARTIFACTS_DIR / "05_laptop_seasonal_waves.png"), full_page=False)
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(250)
                    else:
                        inter["market_intel"] = {"error": "#gsrMarketIntelTopBtn not mounted in .topbar"}
                except Exception as exc:
                    inter["market_intel"] = {"error": str(exc)}

                # E) Phase A Regression Suite: CRM click, multi-card Reset tiles, z-index, 1100px topbar
                try:
                    pa = {}
                    card_sel = metrics["sidebar"]["matchedCardSelector"]
                    if card_sel:
                        c0 = page.locator(f"#sidebar {card_sel}").nth(0)
                        c0.scroll_into_view_if_needed()
                        c0.click()
                        page.wait_for_timeout(900)
                        shortlist_btn = page.locator(".leaflet-popup-content button").filter(has_text="Shortlist").first
                        if shortlist_btn.count() > 0:
                            shortlist_btn.click(force=True)
                            page.wait_for_timeout(300)
                            pa["crm_pipeline_after_shortlist"] = page.evaluate(
                                "() => { const b = Array.from(document.querySelectorAll('.topbar button, #gsrTopbarOverflowMenu button')).find(x => (x.textContent || '').includes('Pipeline')); return b ? b.textContent.trim() : 'not_found'; }"
                            )
                            shortlist_btn.click(force=True)
                            page.wait_for_timeout(200)
                        for n_idx in (1, 2, 3):
                            cn = page.locator(f"#sidebar {card_sel}").nth(n_idx)
                            if cn.count() > 0:
                                cn.scroll_into_view_if_needed()
                                cn.click()
                                page.wait_for_timeout(450)
                    reset_btn = page.locator(".topbar button").filter(has_text="Reset").first
                    if reset_btn.count() > 0:
                        reset_btn.click()
                        page.wait_for_timeout(900)
                    pa["tiles_after_rapid_clicks_and_reset"] = page.evaluate(
                        "() => ({ loadedTiles: document.querySelectorAll('.leaflet-tile-loaded').length, stuckAnimatingZoom: Boolean(window.GSR_MAP && window.GSR_MAP._animatingZoom) })"
                    )
                    mi_btn = page.locator("#gsrMarketIntelTopBtn, #gsrTopbarOverflowMenu #gsrMarketIntelTopBtn").first
                    if mi_btn.count() > 0:
                        mi_btn.click(force=True)
                        page.wait_for_timeout(300)
                        pa["z_index_check"] = page.evaluate(
                            "() => { const bd = document.getElementById('gsrTelemetryBackdrop'); const pill = Array.from(document.querySelectorAll('button, div')).find(el => el.children.length <= 3 && (el.textContent || '').trim().startsWith('Coverage & Health')); const modalZ = bd ? parseInt(getComputedStyle(bd).zIndex || '0', 10) : 0; const pillZ = pill ? parseInt(getComputedStyle(pill).zIndex || '0', 10) : 0; return { modalZ, pillZ, modalAbovePill: modalZ > pillZ }; }"
                        )
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(200)
                    page.set_viewport_size({"width": 1100, "height": 760})
                    page.wait_for_timeout(450)
                    pa["narrow_1100_topbar"] = page.evaluate(
                        "() => { const tb = document.querySelector('.topbar'); const wrap = document.getElementById('gsrTopbarOverflowWrap'); const menu = document.getElementById('gsrTopbarOverflowMenu'); const ovBtn = document.getElementById('gsrTopbarOverflowBtn'); return { topbarOverflow: tb ? (tb.scrollWidth > tb.clientWidth + 2) : false, toolsDropdownVisible: Boolean(wrap && wrap.classList.contains('visible')), toolsLabel: ovBtn ? ovBtn.textContent.trim() : '', itemsInToolsMenu: menu ? menu.children.length : 0 }; }"
                    )
                    page.screenshot(path=str(ARTIFACTS_DIR / "06_narrow_1100_topbar_and_map.png"), full_page=False)
                    inter["phase_a_regression"] = pa
                except Exception as exc:
                    inter["phase_a_regression"] = {"error": str(exc)}

                # F) Phase B Verification: Role Inspector Drawer geometry, Next/Prev stepping & 1-click Actionable preset
                try:
                    page.set_viewport_size({"width": 1536, "height": 864})
                    page.wait_for_timeout(300)
                    pb = {}
                    act_btn = page.locator("#gsrActionablePresetBtn")
                    if act_btn.count() > 0:
                        act_btn.click()
                        page.wait_for_timeout(300)
                        pb["actionable_preset_on"] = page.evaluate(
                            "() => ({ active: Boolean(document.getElementById('gsrActionablePresetBtn') && document.getElementById('gsrActionablePresetBtn').classList.contains('active')), badge: (document.getElementById('gsrHgPassCount') || {}).textContent || '', counter: (document.getElementById('resultCount') || {}).textContent || '' })"
                        )
                        act_btn.click()
                        page.wait_for_timeout(250)
                    card_sel = metrics["sidebar"]["matchedCardSelector"]
                    if card_sel:
                        page.locator(f"#sidebar {card_sel}").first.click()
                        page.wait_for_timeout(500)
                        first_title = page.evaluate("() => (document.querySelector('#gsrRoleInspector .gsr-ri-title') || {}).textContent || ''")
                        page.screenshot(path=str(ARTIFACTS_DIR / "07_phase_b_role_inspector.png"), full_page=False)
                        nxt = page.locator("#gsrRiNextBtn")
                        if nxt.count() > 0:
                            nxt.click()
                            page.wait_for_timeout(350)
                        second_title = page.evaluate("() => (document.querySelector('#gsrRoleInspector .gsr-ri-title') || {}).textContent || ''")
                        pb["inspector"] = page.evaluate(
                            "() => { const d = document.getElementById('gsrRoleInspector'); const r = d ? d.getBoundingClientRect() : null; const pop = document.querySelector('.leaflet-popup'); const pr = pop ? pop.getBoundingClientRect() : null; return { open: Boolean(d && d.classList.contains('open')), width: r ? Math.round(r.width) : 0, top: r ? Math.round(r.top) : 0, bottom: r ? Math.round(r.bottom) : 0, fitsViewport: Boolean(r && r.top >= 54 && r.bottom <= window.innerHeight + 2 && r.right <= window.innerWidth + 2), hasDossierBtn: Boolean(document.getElementById('gsrRiDossierBtn')), slimPopupHeight: pr ? Math.round(pr.height) : 0 }; }"
                        )
                        pb["stepped_next_role"] = bool(first_title and second_title and first_title != second_title)
                        tab_live = page.locator("#gsrRiTabLive")
                        if tab_live.count() > 0:
                            tab_live.click()
                            page.wait_for_timeout(650)
                            ring_btn = page.locator("#gsrLhToggleRingsBtn")
                            if ring_btn.count() > 0:
                                ring_btn.click()
                                page.wait_for_timeout(550)
                            pb["live_here_explorer"] = page.evaluate(
                                "() => ({ loaded: Boolean(window.GSRRegionExplorer && window.GSRRegionExplorer.getState().loaded), ringsVisible: Boolean(window.GSRRegionExplorer && window.GSRRegionExplorer.getState().ringsVisible), photosRendered: document.querySelectorAll('#gsrRiBody .gsr-lh-photo-card').length, townPills: document.querySelectorAll('#gsrRiBody .gsr-lh-town-pill').length, portals: document.querySelectorAll('#gsrRiBody .gsr-lh-portal').length, mapCommuterPins: document.querySelectorAll('.gsr-commuter-pin').length })"
                            )
                            fam_btn = page.locator('#gsrRiBody [data-lh-hh="family"]')
                            if fam_btn.count() > 0:
                                fam_btn.click()
                                page.wait_for_timeout(300)
                            pb["migration_baseline_ui"] = page.evaluate(
                                "() => ({ householdMode: window.GSRRegionExplorer ? window.GSRRegionExplorer.getState().householdMode : null, kpis: document.querySelectorAll('#gsrLhMigrationKpis .gsr-lh-kpi').length, oecdBars: document.querySelectorAll('#gsrLhOecdCard .gsr-lh-oecd-item').length, familyPolicyRows: document.querySelectorAll('#gsrLhFamilyPolicyCard .gsr-lh-policy-row').length, hasStressTest: Boolean(document.querySelector('#gsrLhFamilyPolicyCard .gsr-lh-stress')) })"
                            )
                            page.screenshot(path=str(ARTIFACTS_DIR / "08_live_here_region_explorer.png"), full_page=False)
                            tab_fit = page.locator("#gsrRiTabFit")
                            if tab_fit.count() > 0:
                                tab_fit.click()
                                page.wait_for_timeout(200)
                        page.locator("#gsrRiCloseBtn").click()
                        page.wait_for_timeout(200)
                    inter["phase_b_inspector"] = pb
                except Exception as exc:
                    inter["phase_b_inspector"] = {"error": str(exc)}

                results["interactions"] = inter
                results["console_errors"] = vp_console_err
                results["page_errors"] = vp_page_err
                results["failed_requests"] = vp_failed_req

            ctx.close()

        browser.close()
    return results


def write_markdown_report(audit: dict[str, Any], pkg_findings: list[dict[str, str]]) -> str:
    lines: list[str] = []
    lines.append("# Global Scouting Radar -- Deep Desktop UI/UX Debug Report")
    lines.append(f"Generated: `{audit['generated_utc']}` | Target: `{audit['url']}`")
    lines.append("")

    lines.append("## 1. Runtime & Network Diagnostics")
    lines.append(f"- Console Errors: **{len(audit['console_errors'])}**")
    lines.append(f"- Uncaught Page Errors: **{len(audit['page_errors'])}**")
    lines.append(f"- Local 4xx/5xx Requests: **{len(audit['failed_requests'])}**")
    for label, errs in (
        ("Console Error", audit["console_errors"]),
        ("Page Error", audit["page_errors"]),
        ("Failed Request", audit["failed_requests"]),
    ):
        for e in errs[:15]:
            lines.append(f"  - `{label}`: {e}")
    lines.append("")

    lines.append("## 2. Viewport Geometry & Above-the-Fold Audit")
    lines.append("| Viewport | Topbar Height | Topbar Rows | Overflow | Sidebar 1st Card Y | Below Fold? | Cards w/ Badges | Hard-Gate Badge | Core Counter |")
    lines.append("| :--- | ---: | ---: | :---: | ---: | :---: | ---: | :--- | :--- |")
    for vp_name, vp_data in audit["viewports"].items():
        m = vp_data["metrics"]
        tb = m["topbar"]
        sb = m["sidebar"]
        lines.append(
            f"| `{vp_name}` | {tb['height']}px | {tb['wrappedRowCount']} | "
            f"{'YES' if tb['horizontalOverflow'] else 'No'} | "
            f"{sb['firstCardTopPx'] if sb['firstCardTopPx'] is not None else 'n/a'}px | "
            f"{'YES' if sb['firstCardBelowFold'] else 'No'} | "
            f"{sb['cardsWithSuitStrip']}/{sb['totalCardsDOM']} | "
            f"{sb['hardGatesBadge']} | {sb['coreResultCount']} |"
        )
    lines.append("")

    lines.append("## 3. Interactive Flow Verification (`1536x864` Laptop)")
    lines.append("```json")
    lines.append(json.dumps(audit["interactions"], indent=2))
    lines.append("```")
    lines.append("")

    lines.append("## 4. Desktop Wrapper (`pywebview` / PyInstaller) Checks")
    if not pkg_findings:
        lines.append("- No static packaging warnings detected.")
    else:
        for f in pkg_findings:
            lines.append(f"- **[{f['severity']}] {f['area']}:** {f['detail']}")
    lines.append("")

    lines.append("## 5. Saved Screenshots (`debug_artifacts/`)")
    for img in sorted(ARTIFACTS_DIR.glob("*.png")):
        lines.append(f"- `{img.relative_to(ROOT).as_posix()}`")

    md = "\n".join(lines) + "\n"
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(md, encoding="utf-8")
    return md


def main() -> None:
    ap = argparse.ArgumentParser(description="Deep UI/UX debugging harness for Global Scouting Radar desktop app.")
    ap.add_argument("--headed", action="store_true", help="Show the Chromium window while tests run.")
    args = ap.parse_args()

    httpd, port, _ = start_local_server(ROOT)
    try:
        print(f"[Debug] Serving repo on http://127.0.0.1:{port} ...")
        audit = run_browser_audit(port, headed=args.headed)
        pkg_findings = inspect_desktop_packaging()
        md = write_markdown_report(audit, pkg_findings)
        print("\n" + md)
        print(f"[Debug] Report -> {REPORT_PATH} | Screenshots -> {ARTIFACTS_DIR}/")
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    main()
