"""Headless Chromium runtime smoke tests for Global Scouting Radar UI.

Exercises real browser execution across both frontend/global-scouting-map.html
and frontend/widget.html with a mocked pywebview.api desktop bridge:
  - Zero uncaught pageerror / runtime JS exceptions
  - Display Settings 5x5 gallery, live preview, header drag & revert
  - WCAG Light-skin contrast guard (sidebar, Role Inspector, Nearest Airport, Widget)
  - Hiring-Manager Outreach CRM logging, cadence, templates & pywebview sync
  - 5-slot CV Vault modal, Future Sim drawer & Role Inspector Multi-CV comparison
  - Companion Widget expand/collapse, set_widget_expanded call & overdue outreach triage
"""
from __future__ import annotations

import http.server
import json
import socketserver
import threading
import urllib.parse
from functools import partial
from pathlib import Path
from typing import Any

import pytest

playwright_sync = pytest.importorskip(
    "playwright.sync_api",
    reason="Playwright not installed; run `pip install playwright && python -m playwright install chromium`.",
)
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
DATA_DIR = ROOT / "data"

_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)

MOCK_VAULT_PAYLOAD: dict[str, Any] = {
    "ok": True,
    "max_slots": 5,
    "loaded_count": 2,
    "projected_count": 1,
    "slots": [
        {
            "slot_id": "slot_1",
            "order": 1,
            "discipline_id": "general",
            "display_name": "General / Hybrid CV",
            "bound_tracks": [],
            "has_viewable_file": True,
            "has_viewable_proj_file": False,
            "real": {
                "loaded": True,
                "original_filename": "General_CV.pdf",
                "file_ext": ".pdf",
                "direct_skill_count": 12,
                "adaptable_skill_count": 3,
                "bullet_count": 18,
            },
            "projection": {
                "enabled": True,
                "mode": "delta_overlay",
                "label": "General CV (Future)",
                "added_direct_skills": ["Wyscout", "FA Talent ID"],
                "promoted_from_adaptable": [],
                "hypothetical_bullets": [],
            },
        },
        {
            "slot_id": "slot_2",
            "order": 2,
            "discipline_id": "scouting",
            "display_name": "Scouting / Talent ID CV",
            "bound_tracks": ["Scouting / Talent ID"],
            "has_viewable_file": True,
            "has_viewable_proj_file": False,
            "real": {
                "loaded": True,
                "original_filename": "Scouting_CV.pdf",
                "file_ext": ".pdf",
                "direct_skill_count": 14,
                "adaptable_skill_count": 2,
                "bullet_count": 20,
            },
            "projection": {"enabled": False},
        },
        {
            "slot_id": "slot_3",
            "order": 3,
            "discipline_id": "video",
            "display_name": "Video Analysis CV",
            "bound_tracks": ["Video Analysis"],
            "has_viewable_file": False,
            "has_viewable_proj_file": False,
            "real": {"loaded": False},
            "projection": {"enabled": False},
        },
        {
            "slot_id": "slot_4",
            "order": 4,
            "discipline_id": "data",
            "display_name": "Data / Quantitative CV",
            "bound_tracks": ["Data / Quantitative"],
            "has_viewable_file": False,
            "has_viewable_proj_file": False,
            "real": {"loaded": False},
            "projection": {"enabled": False},
        },
        {
            "slot_id": "slot_5",
            "order": 5,
            "discipline_id": "custom",
            "display_name": "Custom / Emerging Track CV",
            "bound_tracks": [],
            "has_viewable_file": False,
            "has_viewable_proj_file": False,
            "real": {"loaded": False},
            "projection": {"enabled": False},
        },
    ],
}

MOCK_PYWEBVIEW_INIT_JS = f"""
(function() {{
  const calls = [];
  window.__gsrMockCalls = calls;
  let storedPrefs = {{
    schema_version: "1.0",
    theme: "plain",
    skin: "plain_purple",
    pattern_intensity: "balanced",
    sync_map_basemap: true,
    reduced_effects: false
  }};
  const mockVault = {json.dumps(MOCK_VAULT_PAYLOAD)};
  window.pywebview = {{
    api: {{
      minimize_full_window: async () => {{ calls.push(["minimize_full_window"]); return {{ ok: true }}; }},
      toggle_maximize_full_window: async () => {{ calls.push(["toggle_maximize_full_window"]); return {{ ok: true }}; }},
      start_full_window_resize: async (edge) => {{ calls.push(["start_full_window_resize", edge]); return {{ ok: true }}; }},
      start_full_window_drag: async () => {{ calls.push(["start_full_window_drag"]); return {{ ok: true }}; }},
      close_full_window: async () => {{ calls.push(["close_full_window"]); return {{ ok: true }}; }},
      preview_boot_splash: async (st) => {{ calls.push(["preview_boot_splash", st]); return {{ ok: true }}; }},
      get_user_store: async () => {{ calls.push(["get_user_store"]); return {{ ok: true, version: 1, data: {{}} }}; }},
      patch_user_store: async (patch, dels, src) => {{ calls.push(["patch_user_store", patch, dels, src]); return {{ ok: true, version: 2, applied: Object.keys(patch || {{}}) }}; }},
      seed_user_store: async (seed, src) => {{ calls.push(["seed_user_store", Object.keys(seed || {{}}), src]); return {{ ok: true, version: 2 }}; }},
      get_ui_prefs: async () => {{ calls.push(["get_ui_prefs"]); try {{ const s = JSON.parse(localStorage.getItem("gsr_display_prefs_v1") || "null"); if (s && s.skin) storedPrefs = s; }} catch (_) {{}} return {{ ok: true, prefs: storedPrefs }}; }},
      preview_ui_prefs: async (p) => {{ calls.push(["preview_ui_prefs", p]); return {{ ok: true, prefs: p }}; }},
      save_ui_prefs: async (p) => {{ calls.push(["save_ui_prefs", p]); storedPrefs = p; return {{ ok: true, prefs: p }}; }},
      reset_ui_prefs: async () => {{
        calls.push(["reset_ui_prefs"]);
        storedPrefs = {{ schema_version: "1.0", theme: "plain", skin: "plain_purple", pattern_intensity: "balanced", sync_map_basemap: true, reduced_effects: false }};
        return {{ ok: true, prefs: storedPrefs }};
      }},
      get_cv_vault: async () => {{ calls.push(["get_cv_vault"]); return mockVault; }},
      get_cv_status: async () => {{ calls.push(["get_cv_status"]); return {{ ok: true, loaded: true, filename: "Scouting_CV.pdf" }}; }},
      generate_application_pack: async (opp, saveAs, slotId, proj) => {{
        calls.push(["generate_application_pack", opp && opp.id, slotId, Boolean(proj)]);
        return {{ ok: true, saved: Boolean(saveAs), slot_id: slotId || "slot_2", is_projected: Boolean(proj), submission_locked: Boolean(proj), stats: {{ fit_pct: 82, matched: 5, transferable: 1, gap: 0, essential_covered: 5, essential_total: 6 }}, scorecard: [], top_bullets: [], cover_letter: "Draft", markdown: "# Pack" }};
      }},
      upload_cv_dialog: async () => {{ calls.push(["upload_cv_dialog"]); return {{ ok: true }}; }},
      save_text_file: async (fn) => {{ calls.push(["save_text_file", fn]); return {{ ok: true, saved: true }}; }},
      compare_role_across_vault: async (opp) => {{
        calls.push(["compare_role_across_vault", opp && opp.id]);
        return {{
          ok: true,
          best_slot_id: "slot_2",
          cross_track_surprise: false,
          slots: [
            {{ slot_id: "slot_1", order: 1, display_name: "General / Hybrid CV", fit_pct: 68, essential_covered: 4, essential_total: 6, projection_enabled: true, projected_fit_pct: 84, delta_pct: 16, flipped_criteria: ["Wyscout"] }},
            {{ slot_id: "slot_2", order: 2, display_name: "Scouting / Talent ID CV", fit_pct: 82, essential_covered: 5, essential_total: 6, projection_enabled: false, projected_fit_pct: 82, delta_pct: 0, flipped_criteria: [] }}
          ]
        }};
      }},
      get_skill_gap_roadmap: async () => {{
        calls.push(["get_skill_gap_roadmap"]);
        return {{
          ok: true, cv_loaded: true, cv_filename: "All Real CVs", direct_skills_count: 14, adaptable_skills_count: 2,
          total_roles: 49, roles_evaluated: 49, roles_with_spec: 42, avg_fit_pct: 74, zero_gap_roles: 11, almost_unlocked_roles: 9,
          gaps: [{{ name: "Wyscout", category: "Platform", status: "gap", is_tailoring_leak: false, roles_count: 14, pct_of_market: 28.6, unlock_1gap_count: 3, roles: [] }}],
          adaptable_skills: ["Hudl / SportsCode"],
          strengths: [], quick_wins: [], projection_impact: null
        }};
      }},
      set_widget_expanded: async (val) => {{ calls.push(["set_widget_expanded", Boolean(val)]); return {{ ok: true, widget_expanded: Boolean(val) }}; }},
      get_widget_status: async () => {{
        calls.push(["get_widget_status"]);
        return {{
          ok: true, health_pct: 95.0, health_color: "#10b981", health_label: "Health: 95.0%",
          total_roles: 49, direct_roles: 49, widget_on_top: true, widget_expanded: false,
          mute_sound: false, widget_start_expanded: false
        }};
      }},
      sync_widget_filters: async (p) => {{ calls.push(["sync_widget_filters", p]); return {{ ok: true }}; }},
      notify_crm_updated: async (src) => {{ calls.push(["notify_crm_updated", src]); return {{ ok: true }}; }},
      sync_outreach_schedule: async (items) => {{ calls.push(["sync_outreach_schedule", Array.isArray(items) ? items.length : 0]); return {{ ok: true }}; }},
      open_outreach_crm: async (rid, f) => {{ calls.push(["open_outreach_crm", rid, f]); return {{ ok: true }}; }},
      open_display_settings: async () => {{ calls.push(["open_display_settings"]); return {{ ok: true }}; }},
      open_full_app: async () => {{ calls.push(["open_full_app"]); return {{ ok: true }}; }},
      open_role_in_full_app: async (rid, tab) => {{ calls.push(["open_role_in_full_app", rid, tab]); return {{ ok: true }}; }},
      toggle_on_top: async () => {{ calls.push(["toggle_on_top"]); return {{ ok: true, widget_on_top: true }}; }},
      toggle_mute: async () => {{ calls.push(["toggle_mute"]); return {{ ok: true, mute_sound: false }}; }}
    }}
  }};
}})();
"""

WCAG_CONTRAST_HELPER_JS = r"""
(selectors) => {
  function parseColor(str) {
    if (!str || str === "transparent") return { r: 0, g: 0, b: 0, a: 0 };
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)/i);
    if (m) return { r: Number(m[1]), g: Number(m[2]), b: Number(m[3]), a: m[4] === undefined ? 1 : Number(m[4]) };
    const ms = str.match(/color\(\s*srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*\/\s*([\d.]+))?\s*\)/i);
    if (ms) return { r: Number(ms[1]) * 255, g: Number(ms[2]) * 255, b: Number(ms[3]) * 255, a: ms[4] === undefined ? 1 : Number(ms[4]) };
    return { r: 0, g: 0, b: 0, a: 0 };
  }
  function blend(fg, bg) {
    const a = fg.a + bg.a * (1 - fg.a);
    if (a <= 0) return { r: 255, g: 255, b: 255, a: 1 };
    return {
      r: (fg.r * fg.a + bg.r * bg.a * (1 - fg.a)) / a,
      g: (fg.g * fg.a + bg.g * bg.a * (1 - fg.a)) / a,
      b: (fg.b * fg.a + bg.b * bg.a * (1 - fg.a)) / a,
      a
    };
  }
  function effectiveBg(el) {
    const stack = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const c = parseColor(getComputedStyle(cur).backgroundColor);
      if (c.a > 0) stack.push(c);
      if (c.a >= 0.999) break;
      cur = cur.parentElement;
    }
    let acc = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = stack.length - 1; i >= 0; i--) {
      acc = blend(stack[i], acc);
    }
    return acc;
  }
  function relLum(c) {
    const ch = [c.r, c.g, c.b].map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }
  function contrast(fg, bg) {
    const fgFlat = blend(fg, bg);
    const l1 = relLum(fgFlat);
    const l2 = relLum(bg);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  const results = [];
  for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) continue;
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    const bg = effectiveBg(el);
    results.push({
      selector: sel,
      text: (el.textContent || "").trim().slice(0, 42),
      fg: cs.color,
      bg: `rgb(${Math.round(bg.r)}, ${Math.round(bg.g)}, ${Math.round(bg.b)})`,
      ratio: Math.round(contrast(fg, bg) * 100) / 100
    });
  }
  return results;
}
"""


class _SmokeHTTPHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".geojson": "application/geo+json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".svg": "image/svg+xml",
    }

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/api/v1/cv/status":
            self._send_json({"ok": True, "loaded": True, "filename": "Scouting_CV.pdf"})
            return
        if path.startswith("/api/v1/spec-intel"):
            self._send_json({"ok": True, "items": {}, "specs": {}, "count": 0})
            return
        if path.startswith("/api/v1/spec-diffs"):
            self._send_json({"ok": True, "diffs": []})
            return
        if path == "/api/v1/user-store":
            self._send_json({"ok": True, "version": 1, "data": {}})
            return
        if path == "/api/v1/ui-prefs":
            self._send_json({
                "ok": True,
                "prefs": {
                    "schema_version": "1.0",
                    "theme": "plain",
                    "skin": "plain_purple",
                    "pattern_intensity": "balanced",
                    "sync_map_basemap": True,
                    "reduced_effects": False,
                },
            })
            return
        if path == "/api/v1/cv/vault":
            self._send_json(MOCK_VAULT_PAYLOAD)
            return
        if path == "/api/v1/skill-gap":
            self._send_json({"ok": True, "cv_loaded": True, "gaps": [], "strengths": [], "quick_wins": []})
            return
        if path == "/health":
            self._send_json({"ok": True})
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        clen = int(self.headers.get("Content-Length") or "0")
        if clen > 0:
            self.rfile.read(clen)
        if path in ("/api/v1/user-store", "/api/v1/user-store/seed"):
            self._send_json({"ok": True, "version": 2, "data": {}})
            return
        self._send_json({"ok": False}, status=404)

    def translate_path(self, path: str) -> str:
        clean = urllib.parse.urlsplit(path).path
        if clean == "/data" or clean.startswith("/data/"):
            rel = clean[len("/data/"):] if clean.startswith("/data/") else ""
            return str((DATA_DIR / rel).resolve())
        rel = clean.lstrip("/") or "global-scouting-map.html"
        return str((FRONTEND_DIR / rel).resolve())


@pytest.fixture(scope="module")
def local_server_url() -> str:
    handler = partial(_SmokeHTTPHandler, directory=str(FRONTEND_DIR))

    class _ReusableTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    srv = _ReusableTCPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        try:
            yield b
        finally:
            b.close()


def _new_smoke_page(browser, width: int = 1440, height: int = 900):
    ctx = browser.new_context(viewport={"width": width, "height": height})
    page = ctx.new_page()
    page.add_init_script(MOCK_PYWEBVIEW_INIT_JS)

    def _intercept_tiles(route) -> None:
        url = route.request.url
        if "arcgisonline.com" in url or "wikimedia.org" in url or "ytimg.com" in url:
            route.fulfill(status=200, content_type="image/png", body=_TINY_PNG)
            return
        route.continue_()

    page.route("**/*", _intercept_tiles)

    page_errors: list[str] = []
    console_errors: list[str] = []

    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    failed_local_urls: list[str] = []
    page.on(
        "response",
        lambda resp: failed_local_urls.append(f"{resp.status} {resp.url}")
        if resp.status >= 400 and "127.0.0.1" in resp.url
        else None,
    )
    page.on(
        "console",
        lambda msg: console_errors.append(f"{msg.text} | failed={failed_local_urls}")
        if msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text and "net::ERR_" not in msg.text
        else None,
    )
    return ctx, page, page_errors, console_errors


def test_main_map_boots_with_zero_runtime_errors(browser, local_server_url: str) -> None:
    ctx, page, page_errors, console_errors = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector(".sidebar .card", timeout=12000)
        page.wait_for_selector("#gsrCrmTopBtn", timeout=8000)
        page.wait_for_selector("#gsrCvVaultBtn", timeout=8000)
        page.wait_for_selector("#gsrDisplaySettingsBtn", timeout=8000)

        card_count = page.locator(".sidebar .card").count()
        assert card_count >= 10, f"Expected live opportunity cards in sidebar, got {card_count}"
        assert page_errors == [], f"Uncaught pageerror(s) on boot: {page_errors}"
        assert console_errors == [], f"Console error(s) on boot: {console_errors}"
    finally:
        ctx.close()


def test_display_settings_5x5_preview_drag_and_revert(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrDisplaySettingsBtn", timeout=10000)
        page.click("#gsrDisplaySettingsBtn")
        page.wait_for_selector("#gsrDisplaySettingsModal", state="visible", timeout=5000)

        assert page.locator(".gsr-ds-row").count() == 5
        assert page.locator("[data-ds-skin]").count() == 25

        modal = page.locator("#gsrDisplaySettingsModal")
        hdr = page.locator("#gsrDisplaySettingsModal .gsr-ds-hdr")
        before = modal.bounding_box()
        hb = hdr.bounding_box()
        assert before and hb
        page.mouse.move(hb["x"] + hb["width"] * 0.4, hb["y"] + hb["height"] * 0.5)
        page.mouse.down()
        page.mouse.move(hb["x"] + hb["width"] * 0.4 + 110, hb["y"] + hb["height"] * 0.5 + 35, steps=6)
        page.mouse.up()
        after = modal.bounding_box()
        assert after and abs(after["x"] - before["x"]) >= 40, f"Expected Settings modal to drag: {before} -> {after}"

        page.click('[data-ds-skin="swirl_botanical"]')
        assert page.get_attribute("html", "data-gsr-skin") == "swirl_botanical"
        assert page.get_attribute("html", "data-gsr-polarity") == "light"

        page.click('[data-ds-pat="vivid"]')
        assert page.get_attribute("html", "data-gsr-pattern") == "vivid"

        calls = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "preview_ui_prefs" for c in calls), "Live preview did not forward to Companion Widget bridge"

        page.click("#gsrDsRevertBtn")
        assert page.get_attribute("html", "data-gsr-skin") == "plain_purple"
        assert page.get_attribute("html", "data-gsr-polarity") == "dark"
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()


def test_light_skin_wcag_contrast_guard_full_map_and_inspector(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector(".sidebar .card", timeout=12000)

        page.locator(".sidebar .card").first.click()
        page.wait_for_selector("#gsrRoleInspector.open", timeout=8000)

        for skin_id in ("plain_light", "swirl_botanical"):
            fit_tab = page.locator("#gsrRoleInspector .gsr-ri-tab-btn:not(.live-tab)")
            if fit_tab.count() > 0:
                fit_tab.first.click()
            page.evaluate(
                "(sid) => window.GSRThemeEngine.previewPrefs({ theme: sid.split('_')[0], skin: sid, pattern_intensity: 'balanced', sync_map_basemap: false })",
                skin_id,
            )
            page.wait_for_timeout(150)
            checks = page.evaluate(
                WCAG_CONTRAST_HELPER_JS,
                [
                    ".topbar .brand-title",
                    ".sidebar .card-title",
                    ".sidebar .card-org",
                    "#gsrRoleInspector .gsr-ri-title",
                    "#gsrRoleInspector .gsr-ri-org",
                ],
            )
            assert len(checks) >= 4, f"Expected contrast samples on {skin_id}, got {checks}"
            for item in checks:
                assert item["ratio"] >= 3.5, (
                    f"Low contrast on {skin_id} for {item['selector']} "
                    f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']}, text={item['text']!r})"
                )

            live_tab = page.locator("#gsrRoleInspector .gsr-ri-tab-btn.live-tab")
            if live_tab.count() > 0:
                live_tab.first.click()
                page.wait_for_timeout(200)
                lh_checks = page.evaluate(
                    WCAG_CONTRAST_HELPER_JS,
                    [
                        "#gsrRoleInspector .gsr-lh-place",
                        "#gsrRoleInspector .gsr-lh-kpi .k-val",
                        "#gsrRoleInspector .gsr-lh-kpi .k-sub",
                    ],
                )
                for item in lh_checks:
                    assert item["ratio"] >= 3.5, (
                        f"Low Live Here contrast on {skin_id} for {item['selector']} "
                        f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
                    )

        pin_bg = page.evaluate(
            "() => { const el = document.querySelector('.pin-paid'); return el ? getComputedStyle(el).backgroundColor : null; }"
        )
        if pin_bg is not None:
            assert pin_bg == "rgb(34, 211, 238)", f"Expected vivid cyan paid pin on Light skin, got {pin_bg}"
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()


def test_crm_outreach_tab_logging_cadence_drafts_and_sync(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrCrmTopBtn", timeout=10000)

        page.click("#gsrCrmTopBtn")
        page.wait_for_selector("#gsrCrmOutreachTabBtn", state="visible", timeout=5000)
        page.click("#gsrCrmOutreachTabBtn")
        page.click("#gsrOutNewBtn")
        page.wait_for_selector("#gsrOutreachForm", state="visible", timeout=5000)

        page.fill("#gsrOutName", "Alex Reid")
        page.fill("#gsrOutTitle", "Head of Recruitment")
        page.fill("#gsrOutOrg", "Bolton Wanderers")
        page.fill("#gsrOutRoleTitle", "First Team Recruitment Analyst")
        page.select_option("#gsrOutCvSlot", "slot_2")
        page.fill("#gsrOutNextDate", "2020-01-15")
        page.click('#gsrOutreachForm button[type="submit"]')

        page.wait_for_selector(".gsr-out-card.overdue", timeout=5000)
        assert "1 Due" in (page.locator("#gsrCrmTopBtn").text_content() or "")

        page.locator("[data-out-tpl]").first.click()
        page.wait_for_selector(".gsr-out-tpl-pre", timeout=4000)
        assert page.locator(".gsr-out-tpl-pre").count() == 3

        calls = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "sync_outreach_schedule" and c[1] == 1 for c in calls), (
            f"Expected sync_outreach_schedule(1) call, saw: {calls}"
        )
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()


def test_cv_vault_modal_and_role_inspector_multi_cv_comparison(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrCvVaultBtn", timeout=10000)

        page.click("#gsrCvVaultBtn")
        page.wait_for_selector("#gsrCvVaultModal", state="visible", timeout=5000)
        assert page.locator("#gsrCvVaultModal .gsr-v-card").count() == 5

        page.locator('[data-v-proj="slot_1"]').click()
        page.wait_for_selector("#gsrProjDrawer", state="visible", timeout=5000)
        assert "Non-Hallucination Guardrail" in (page.locator("#gsrProjDrawer").text_content() or "")
        page.keyboard.press("Escape")
        if page.locator("#gsrCvVaultBackdrop.open").count() > 0:
            page.keyboard.press("Escape")
        page.wait_for_selector("#gsrCvVaultBackdrop.open", state="hidden", timeout=4000)

        page.locator(".sidebar .card").first.click()
        page.wait_for_selector("#gsrRiVaultCompareRow .gsr-vc-chip", timeout=8000)
        assert page.locator("#gsrRiVaultCompareRow .gsr-vc-chip").count() == 2
        assert page.locator("#gsrRiOutreachBtn").is_visible()
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()


def test_companion_widget_expand_outreach_due_and_light_skin_contrast(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser, width=420, height=580)
    try:
        page.add_init_script(
            """
            localStorage.setItem("gsr_display_prefs_v1", JSON.stringify({
              schema_version: "1.0", theme: "plain", skin: "plain_light",
              pattern_intensity: "balanced", sync_map_basemap: true, reduced_effects: false
            }));
            localStorage.setItem("gsr_app_crm_v1", JSON.stringify({
              records: {},
              outreach: [{
                id: "out_smoke_1",
                contactName: "Jordan Patel",
                contactTitle: "Lead Scout",
                org: "Sunderland AFC",
                roleId: "",
                roleTitle: "Scouting Analyst",
                channel: "linkedin",
                status: "sent",
                cvSlotId: "slot_2",
                cvSlotLabel: "S2: Scouting / Talent ID CV",
                lastTouchDate: "2020-01-01",
                nextFollowUpDate: "2020-01-10",
                notes: "Follow up on scouting report."
              }],
              prefs: { hideDismissed: true }
            }));
            """
        )

        page.goto(f"{local_server_url}/widget.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrPillExpandBtn", state="visible", timeout=10000)
        page.wait_for_selector("#gsrPillSettingsBtn", state="visible", timeout=5000)
        assert "1 Overdue" in (page.locator("#gsrPillChip").text_content() or "")

        page.click("#gsrPillExpandBtn")
        page.wait_for_selector("body.expanded #gsrCockpitView", state="visible", timeout=5000)
        assert page.locator("#gsrCkSettingsBtn").is_visible()

        calls = page.evaluate("() => window.__gsrMockCalls")
        assert ["set_widget_expanded", True] in calls, f"Widget expand did not call set_widget_expanded(true): {calls}"
        assert page_errors == [], f"Uncaught pageerror(s) during widget expand: {page_errors}"

        pipe_tab = page.locator("#gsrTabPipeline")
        assert "1 Due" in (pipe_tab.text_content() or "")
        pipe_tab.click()
        page.wait_for_selector("#gsrWidgetOutreachDueBox", state="visible", timeout=5000)

        assert page.get_attribute("html", "data-gsr-skin") == "plain_light"
        w_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            [
                "#gsrCockpitView .ck-title",
                "#gsrWidgetOutreachDueBox .rc-title",
                "#gsrWidgetOutreachDueBox .rc-org",
                "#gsrWidgetOutreachDueBox .act-btn",
            ],
        )
        assert len(w_checks) >= 3, f"Expected widget contrast checks, got {w_checks}"
        for item in w_checks:
            assert item["ratio"] >= 3.5, (
                f"Low Widget Light-skin contrast for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        page.evaluate("() => window.GSRThemeEngine.previewPrefs({ theme: 'plain', skin: 'plain_purple', pattern_intensity: 'balanced' })")
        page.wait_for_timeout(80)
        dark_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            ["#gsrCockpitView .ck-title", "#gsrWidgetOutreachDueBox .rc-title", "#gsrWidgetOutreachDueBox .rc-org"],
        )
        for item in dark_checks:
            assert item["ratio"] >= 4.0, (
                f"Low Widget Dark-skin contrast for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        page.click('#gsrWidgetOutreachDueBox [data-oact="bump"]')
        page.wait_for_timeout(150)
        assert page.locator("#gsrWidgetOutreachDueBox").count() == 0
        calls_after = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "notify_crm_updated" and c[1] == "widget" for c in calls_after)
        assert any(c[0] == "sync_outreach_schedule" for c in calls_after)

        page.click("#gsrCkCollapseBtn")
        page.wait_for_selector("#gsrPillView", state="visible", timeout=5000)
        calls_final = page.evaluate("() => window.__gsrMockCalls")
        assert ["set_widget_expanded", False] in calls_final
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_unified_store_write_through_external_sync_and_backup_bundle(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector(".sidebar .card", timeout=12000)

        page.evaluate(
            '() => { localStorage.setItem("gsr_commute_home_v1", JSON.stringify({ label: "Newcastle", lat: 54.97, lon: -1.61 })); return window.GSRStore.flushNow(); }'
        )
        calls = page.evaluate("() => window.__gsrMockCalls")
        patch_calls = [c for c in calls if c[0] == "patch_user_store"]
        assert any("gsr_commute_home_v1" in (c[1] or {}) for c in patch_calls), (
            f"Expected write-through patch_user_store for gsr_commute_home_v1, got {patch_calls}"
        )

        before_patch_len = len(patch_calls)
        page.evaluate(
            '() => { window.dispatchEvent(new CustomEvent("gsr-store-external-update", { detail: { source: "widget", patch: { gsr_workspace_prefs_v1: { show_globe: false, compact_topbar: true } }, deleted: [] } })); }'
        )
        page.wait_for_timeout(120)
        ws_val = page.evaluate('() => window.GSRStore.get("gsr_workspace_prefs_v1")')
        assert ws_val == {"show_globe": False, "compact_topbar": True}
        after_patch_calls = [c for c in page.evaluate("() => window.__gsrMockCalls") if c[0] == "patch_user_store"]
        assert len(after_patch_calls) == before_patch_len, "External store update echoed back a redundant write!"

        bundle = page.evaluate("() => window.GSRStore.exportBundle()")
        assert bundle["data"]["gsr_commute_home_v1"]["label"] == "Newcastle"
        assert bundle["data"]["gsr_workspace_prefs_v1"]["compact_topbar"] is True
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_workspace_topbar_declutter_modular_settings_and_ctrl_k_palette(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrWsToolsBtn", state="visible", timeout=10000)
        page.wait_for_selector("#gsrCmdPaletteBtn", state="visible", timeout=5000)

        assert page.locator("#gsrCrmTopBtn").is_visible()
        assert page.locator("#gsrCvVaultBtn").is_visible()
        assert page.locator("#gsrDisplaySettingsBtn").is_visible()
        assert not page.locator("#basemapGroup").is_visible(), "Basemap group should be tucked in Focused preset"
        assert not page.locator("#gsrCommuteBtn").is_visible(), "Commute Rings should be tucked in Focused preset"

        page.click("#gsrWsToolsBtn")
        page.wait_for_selector("#gsrWsToolsPopover.open", state="visible", timeout=4000)
        assert page.locator('#gsrWsToolsPopover [data-wst-mod="commute"]').is_visible()
        page.click("#gsrWstCustomizeBtn")

        page.wait_for_selector("#gsrDisplaySettingsModal", state="visible", timeout=5000)
        assert page.locator("#gsrDsTabWorkspace.active").is_visible()
        page.click('[data-ws-preset="all"]')
        page.wait_for_timeout(120)
        assert page.locator("#basemapGroup").is_visible(), "All Controls preset should reveal basemap switcher"
        assert page.locator("#gsrCommuteBtn").is_visible(), "All Controls preset should reveal Commute Rings"

        page.click('[data-ws-preset="focused"]')
        page.wait_for_timeout(100)
        assert not page.locator("#basemapGroup").is_visible()
        page.click("#gsrDsCloseBtn")

        page.keyboard.press("Control+k")
        page.wait_for_selector("#gsrCmdPaletteBackdrop.open", state="visible", timeout=4000)
        page.fill("#gsrCmdInput", "Outreach")
        assert page.locator("#gsrCmdList .gsr-cmd-row").count() >= 1
        page.keyboard.press("Escape")
        page.wait_for_selector("#gsrCmdPaletteBackdrop.open", state="hidden", timeout=4000)

        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_tools_popover_150ms_human_hold_click_and_light_modals_wcag(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrWsToolsBtn", state="visible", timeout=10000)

        page.evaluate(
            "() => window.GSRThemeEngine.previewPrefs({ theme: 'plain', skin: 'plain_light', pattern_intensity: 'balanced', sync_map_basemap: false })"
        )
        page.wait_for_timeout(100)

        # 1. Prove Tools popover DOM nodes are NOT replaced over 260ms (zero 60ms thrash)
        page.click("#gsrWsToolsBtn")
        page.wait_for_selector("#gsrWsToolsPopover.open", state="visible", timeout=4000)
        page.evaluate('() => { window.__gsrToolsNodeRef = document.querySelector("#gsrWsToolsPopover [data-wst-mod=\\"commute\\"]"); }')
        page.wait_for_timeout(260)
        same_node = page.evaluate('() => window.__gsrToolsNodeRef === document.querySelector("#gsrWsToolsPopover [data-wst-mod=\\"commute\\"]")')
        assert same_node is True, "Tools popover DOM was recreated while open (60ms MutationObserver thrash regression!)"

        # 2. Simulate a real 160ms human mouse press-and-hold click on Commute Rings
        commute_item = page.locator('#gsrWsToolsPopover [data-wst-mod="commute"]')
        box = commute_item.bounding_box()
        assert box is not None
        page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        page.mouse.down()
        page.wait_for_timeout(160)
        page.mouse.up()
        page.wait_for_timeout(120)

        assert not page.locator("#gsrWsToolsPopover.open").is_visible(), "Tools popover did not respond to 160ms hold-click"
        page.wait_for_selector("#gsrCommutePanel", state="visible", timeout=4000)

        # 3. Light-skin WCAG contrast inside Commute Rings panel
        cm_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            ["#gsrCommutePanel select", "#gsrCommutePanel input", "#gsrCommutePanel button"],
        )
        for item in cm_checks:
            assert item["ratio"] >= 3.5, (
                f"Low Light-skin contrast in Commute Panel for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        # 4. Workspace & Tools Settings tab swaps footer away from Appearance Save/Revert
        page.click("#gsrWsToolsBtn")
        page.wait_for_selector("#gsrWstCustomizeBtn", state="visible", timeout=4000)
        page.click("#gsrWstCustomizeBtn")
        page.wait_for_selector("#gsrDsTabWorkspace.active", state="visible", timeout=4000)
        assert page.locator("#gsrDsWsResetBtn").is_visible()
        assert page.locator("#gsrDsWsDoneBtn").is_visible()
        assert not page.locator("#gsrDsSaveBtn").is_visible()
        page.click("#gsrDsWsDoneBtn")

        # 5. Light-skin WCAG contrast on CV Vault modal buttons (View, Future Sim, Remove)
        page.click("#gsrCvVaultBtn")
        page.wait_for_selector("#gsrCvVaultModal", state="visible", timeout=5000)
        cv_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            [
                "#gsrCvVaultModal button[data-v-view]",
                "#gsrCvVaultModal button[data-v-proj]",
                "#gsrCvVaultModal button[data-v-del]",
            ],
        )
        assert len(cv_checks) >= 2, f"Expected CV Vault button contrast checks, got {cv_checks}"
        for item in cv_checks:
            assert item["ratio"] >= 3.5, (
                f"Low Light-skin contrast in CV Vault for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_skill_learning_pathways_popup_progress_and_light_wcag(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrMarketIntelTopBtn", state="visible", timeout=10000)

        page.evaluate(
            "() => window.GSRThemeEngine.previewPrefs({ theme: 'plain', skin: 'plain_light', pattern_intensity: 'balanced', sync_map_basemap: false })"
        )
        page.wait_for_timeout(100)

        page.click("#gsrMarketIntelTopBtn")
        page.wait_for_selector("#gsrTelemetryBackdrop.open", state="visible", timeout=5000)

        bar_skill = page.locator("#gsrTelemetryModal [data-pathway-skill]").first
        if bar_skill.count() > 0 and bar_skill.is_visible():
            bar_skill.click()
        else:
            page.evaluate('() => window.GSRSkillPathways.open("Wyscout", { roles_count: 14, pct_of_market: 28.6, unlock_1gap_count: 3 })')

        page.wait_for_selector("#gsrSkillPathwayBackdrop.open", state="visible", timeout=5000)
        modal_txt = page.locator("#gsrSkillPathwayModal").text_content() or ""
        assert "Learning Pathway" in modal_txt
        assert "What Clubs Actually Test" in modal_txt
        assert "1-Weekend Portfolio Brief" in modal_txt

        page.click('#gsrSkillPathwayModal [data-sp-status="learning"]')
        page.evaluate("() => window.GSRStore.flushNow()")
        calls = page.evaluate("() => window.__gsrMockCalls")
        patch_calls = [c for c in calls if c[0] == "patch_user_store"]
        assert any("gsr_skill_pathways_v1" in (c[1] or {}) for c in patch_calls), (
            f"Expected patch_user_store for gsr_skill_pathways_v1, got {patch_calls}"
        )

        sp_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            [
                "#gsrSkillPathwayModal .gsr-sp-title",
                "#gsrSkillPathwayModal .gsr-sp-summary",
                "#gsrSkillPathwayModal .gsr-sp-list li",
                "#gsrSkillPathwayModal .gsr-sp-link",
                "#gsrSkillPathwayModal #gsrSpDoneBtn",
            ],
        )
        assert len(sp_checks) >= 4, f"Expected Skill Pathway contrast samples, got {sp_checks}"
        for item in sp_checks:
            assert item["ratio"] >= 3.5, (
                f"Low Light-skin contrast in Skill Pathway modal for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        page.click("#gsrSpDoneBtn")
        page.wait_for_selector("#gsrSkillPathwayBackdrop.open", state="hidden", timeout=4000)
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_boot_splash_renders_dark_and_light_with_wcag_contrast(browser, local_server_url: str) -> None:
    for skin_id in ("plain_purple", "plain_light"):
        ctx, page, page_errors, console_errors = _new_smoke_page(browser, width=420, height=250)
        try:
            page.goto(f"{local_server_url}/splash.html?skin={skin_id}", wait_until="domcontentloaded")
            page.wait_for_selector("#gsrSplashShell", state="visible", timeout=5000)
            assert page.get_attribute("html", "data-gsr-skin") == skin_id

            page.evaluate('() => window.GSRSplash.setStage("Syncing user store...", 75)')
            assert "Syncing user store" in (page.locator("#gsrSplashStage").text_content() or "")
            assert (page.locator("#gsrSplashPct").text_content() or "").strip() == "75%"

            checks = page.evaluate(
                WCAG_CONTRAST_HELPER_JS,
                [
                    "#gsrSplashShell .brand-title",
                    "#gsrSplashShell .brand-sub",
                    "#gsrSplashShell .brand-kicker",
                    "#gsrSplashStage",
                    "#gsrSplashPct",
                ],
            )
            assert len(checks) >= 4, f"Expected splash contrast checks on {skin_id}, got {checks}"
            for item in checks:
                assert item["ratio"] >= 3.5, (
                    f"Low splash contrast on {skin_id} for {item['selector']} "
                    f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
                )

            page.evaluate("() => window.GSRSplash.fadeOut()")
            assert "fading" in (page.get_attribute("body", "class") or "")
            assert page_errors == [], f"Uncaught pageerror(s) on splash ({skin_id}): {page_errors}"
            assert console_errors == [], f"Console error(s) on splash ({skin_id}): {console_errors}"
        finally:
            ctx.close()

def test_motion_engine_cuboid_entrance_settings_tab_and_extensibility(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrDisplaySettingsBtn", state="visible", timeout=10000)

        reg_ok = page.evaluate(
            '() => window.GSRMotion.registerEntrancePack("custom_test_pack", { name: "Custom Pulse", desc: "Plugin test", durationMs: 300, render: () => ({ revealDelayMs: 60, totalMs: 120 }) })'
        )
        assert reg_ok is True

        page.click("#gsrDisplaySettingsBtn")
        page.wait_for_selector("#gsrDsTabMotion", state="visible", timeout=5000)
        page.click("#gsrDsTabMotion")
        page.wait_for_selector('[data-mo-entrance="cuboid_monolith"]', state="visible", timeout=4000)
        assert page.locator('[data-mo-entrance="custom_test_pack"]').is_visible()

        page.click("#gsrMoPreviewBtn")
        page.wait_for_selector('#gsrMotionStage[data-motion-pack="prism_wave"] .gsr-mp-ribbon', timeout=3000)
        rib_count = page.locator("#gsrMotionStage .gsr-mp-ribbon").count()
        assert rib_count >= 6, f"Expected >=6 prism ribbons on Full Map, got {rib_count}"
        page.wait_for_selector("#gsrMotionStage", state="detached", timeout=3500)

        page.click('[data-mo-entrance="radar_iris"]')
        page.evaluate("() => window.GSRStore.flushNow()")
        calls = page.evaluate("() => window.__gsrMockCalls")
        patch_calls = [c for c in calls if c[0] == "patch_user_store"]
        assert any("gsr_motion_prefs_v1" in (c[1] or {}) for c in patch_calls), (
            f"Expected patch_user_store for gsr_motion_prefs_v1, got {patch_calls}"
        )

        page.click("#gsrDsMoResetBtn")
        assert page.evaluate("() => window.GSRMotion.getPrefs().entrance_style") == "prism_wave"
        page.click("#gsrDsWsDoneBtn")

        wctx, wpage, w_errors, _ = _new_smoke_page(browser, width=320, height=62)
        try:
            wpage.goto(f"{local_server_url}/widget.html?cutout=1", wait_until="domcontentloaded")
            wpage.wait_for_selector("#gsrWidgetFrame", state="visible", timeout=6000)
            assert "transparent-cutout" in (wpage.get_attribute("body", "class") or "")
            wpage.evaluate('() => window.dispatchEvent(new CustomEvent("gsr-play-entrance", { detail: { target: "widget", force: true } }))')
            wpage.wait_for_selector('#gsrMotionStage[data-motion-target="widget"] .gsr-mp-ribbon', timeout=3000)
            assert wpage.locator("#gsrMotionStage .gsr-mp-ribbon").count() >= 4
            wpage.wait_for_selector("#gsrMotionStage", state="detached", timeout=3500)
            assert w_errors == [], f"Uncaught pageerror(s) on cutout widget: {w_errors}"
        finally:
            wctx.close()

        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_experimental_motion_packs_and_frameless_topbar_controls(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrWinControls", state="visible", timeout=10000)

        page.click("#gsrWinMinBtn")
        page.click("#gsrWinMaxBtn")
        calls = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "minimize_full_window" for c in calls)
        assert any(c[0] == "toggle_maximize_full_window" for c in calls)

        page.click("#gsrDisplaySettingsBtn")
        page.wait_for_selector("#gsrDsTabMotion", state="visible", timeout=5000)
        page.click("#gsrDsTabMotion")

        page.click("#gsrWinCloseBtn")
        page.wait_for_selector('#gsrResizeHandles [data-resize-edge="se"]', state="attached", timeout=4000)
        page.locator('#gsrResizeHandles [data-resize-edge="se"]').dispatch_event("mousedown", {"button": 0})
        rcalls = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "close_full_window" for c in rcalls)
        assert any(c[0] == "start_full_window_resize" and c[1] == "se" for c in rcalls)

        for pack_id, inner_sel in (
            ("prism_wave", ".gsr-mp-ribbon"),
            ("velocity_curtain", ".gsr-vc-wing"),
            ("horizon_scan", ".gsr-hs-beam"),
            ("cuboid_monolith", ".gsr-mc-bar"),
            ("radar_iris", ".gsr-ov-arc"),
            ("kinetic_louvers", ".gsr-sg-plate"),
        ):
            assert page.locator(f'[data-mo-entrance="{pack_id}"]').is_visible(), f"Missing card for {pack_id}"
            page.evaluate(
                "(pid) => window.GSRMotion.playEntrance('map', { force: true, styleId: pid, speed: 'brisk' })",
                pack_id,
            )
            page.wait_for_selector(f'#gsrMotionStage[data-motion-pack="{pack_id}"] {inner_sel}', timeout=2500)
            page.wait_for_selector("#gsrMotionStage", state="detached", timeout=3500)

        page.click("#gsrMoPreviewSplashBtn")
        calls2 = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "preview_boot_splash" for c in calls2), f"Expected preview_boot_splash call, got {calls2}"

        page.set_viewport_size({"width": 960, "height": 680})
        page.wait_for_timeout(120)
        wc_box = page.locator("#gsrWinControls").bounding_box()
        assert wc_box is not None and wc_box["y"] < 24 and (wc_box["x"] + wc_box["width"]) > 925, (
            f"Expected #gsrWinControls pinned permanently top-right at 960px width, got {wc_box}"
        )
        health_trig = page.locator("#gsr-health-trigger")
        if health_trig.count() > 0:
            assert not health_trig.is_visible(), "Redundant floating #gsr-health-trigger pill should stay hidden by default"


        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_compact_topbar_tight_row2_and_widget_expand_collapse_morph(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser, width=980, height=700)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrDisplaySettingsBtn", state="visible", timeout=10000)
        page.wait_for_timeout(160)

        gap_js = (
            "() => {"
            "  const btns = Array.from(document.querySelectorAll('.topbar > button, .topbar > .seg-group, .topbar .top-actions > button, .topbar .top-actions > .seg-group')).filter((el) => !el.closest('#gsrWinControls'))"
            "    .filter((el) => { const r = el.getBoundingClientRect(); return r.width > 10 && r.height > 10 && getComputedStyle(el).display !== 'none'; })"
            "    .map((el) => ({ id: el.id, r: el.getBoundingClientRect() }));"
            "  const byRow = {};"
            "  btns.forEach((b) => { const rk = Math.round(b.r.top / 20); (byRow[rk] = byRow[rk] || []).push(b); });"
            "  let maxGap = 0;"
            "  Object.values(byRow).forEach((row) => { row.sort((a, b) => a.r.left - b.r.left); for (let i = 1; i < row.length; i++) { const g = row[i].r.left - row[i - 1].r.right; if (g > maxGap) maxGap = g; } });"
            "  return { count: btns.length, maxGap: Math.round(maxGap) };"
            "}"
        )
        gap_info = page.evaluate(gap_js)
        assert gap_info["count"] >= 4 and gap_info["maxGap"] <= 28, (
            f"Expected tightly packed row-2 topbar buttons (<=28px gap), got {gap_info}"
        )

        page.click("#gsrDisplaySettingsBtn")
        page.wait_for_selector("#gsrDsTabMotion", state="visible", timeout=5000)
        page.click("#gsrDsTabMotion")
        page.wait_for_selector("#gsrMoApplyToggleCb", state="visible", timeout=4000)
        assert page.is_checked("#gsrMoApplyToggleCb")

        wctx, wpage, w_errors, _ = _new_smoke_page(browser, width=408, height=560)
        try:
            wpage.goto(f"{local_server_url}/widget.html", wait_until="domcontentloaded")
            wpage.wait_for_selector("#gsrWidgetFrame", state="visible", timeout=6000)

            wpage.evaluate('() => window.dispatchEvent(new CustomEvent("gsr-widget-morph", { detail: { direction: "expand", force: true } }))')
            wpage.wait_for_selector('#gsrMotionStage[data-motion-target="widget"]', timeout=3000)
            wpage.wait_for_selector("#gsrMotionStage", state="detached", timeout=3500)

            wpage.evaluate('() => window.dispatchEvent(new CustomEvent("gsr-widget-morph", { detail: { direction: "collapse", force: true } }))')
            wpage.wait_for_selector('#gsrMotionStage[data-motion-pack="widget_collapse"] .gsr-wm-collapse', timeout=3000)
            wpage.wait_for_selector("#gsrMotionStage", state="detached", timeout=2500)

            wpage.evaluate('() => window.dispatchEvent(new CustomEvent("gsr-widget-morph", { detail: { direction: "collapse_settle", force: true } }))')
            wpage.wait_for_selector('#gsrMotionStage[data-motion-pack="widget_collapse_settle"] .gsr-wm-shimmer', timeout=3000)
            wpage.wait_for_selector("#gsrMotionStage", state="detached", timeout=2500)

            assert w_errors == [], f"Uncaught pageerror(s) on widget morph: {w_errors}"
        finally:
            wctx.close()

        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()

def test_basemap_persistence_single_row_unwrap_and_toolbar_studio(browser, local_server_url: str) -> None:
    ctx, page, page_errors, _ = _new_smoke_page(browser, width=1420, height=860)
    try:
        page.goto(f"{local_server_url}/global-scouting-map.html", wait_until="domcontentloaded")
        page.wait_for_selector("#gsrToolbarEditTopBtn", state="visible", timeout=10000)

        page.evaluate(
            "() => window.GSRThemeEngine.previewPrefs({ theme: 'plain', skin: 'plain_light', pattern_intensity: 'balanced', sync_map_basemap: true })"
        )
        page.evaluate("() => window.GSR_SET_BASEMAP && window.GSR_SET_BASEMAP('dark', { persist: true, userChosen: true })")
        page.evaluate("() => window.GSRStore.flushNow()")
        assert page.get_attribute("html", "data-gsr-basemap") == "dark"
        calls = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "patch_user_store" and "gsr_basemap_v1" in (c[1] or {}) for c in calls), (
            f"Expected gsr_basemap_v1 persisted to user_store, got {calls}"
        )

        page.set_viewport_size({"width": 960, "height": 700})
        page.wait_for_timeout(180)
        page.set_viewport_size({"width": 1480, "height": 860})
        page.wait_for_timeout(220)
        tb_h = page.locator(".topbar").bounding_box()["height"]
        assert tb_h <= 66, f"Expected .topbar to collapse back to single row at 1480px, got height={tb_h}"

        page.click("#gsrToolbarEditTopBtn")
        page.wait_for_selector("#gsrToolbarStudioPanel.open", state="visible", timeout=5000)
        page.evaluate("() => window.GSRToolbarStudio.moveEntryToDock('market_intel', 'left')")
        assert page.locator("#gsrDockLeft #gsrMarketIntelTopBtn").is_visible()

        fid = page.evaluate("() => window.GSRToolbarStudio.createFolder('My Scouting', 'top')")
        page.evaluate("(f) => window.GSRToolbarStudio.moveItemToFolder('commute', f)", fid)
        page.evaluate("() => window.GSRStore.flushNow()")
        calls2 = page.evaluate("() => window.__gsrMockCalls")
        assert any(c[0] == "patch_user_store" and "gsr_toolbar_layout_v1" in (c[1] or {}) for c in calls2), (
            f"Expected gsr_toolbar_layout_v1 persisted to user_store, got {calls2}"
        )

        hdr_box = page.locator("#gsrToolbarStudioPanel .gsr-ts-hdr").bounding_box()
        p_before = page.locator("#gsrToolbarStudioPanel").bounding_box()
        assert hdr_box and p_before
        page.mouse.move(hdr_box["x"] + 30, hdr_box["y"] + hdr_box["height"] / 2)
        page.mouse.down()
        page.mouse.move(hdr_box["x"] + 150, hdr_box["y"] - 80, steps=6)
        page.mouse.up()
        p_after = page.locator("#gsrToolbarStudioPanel").bounding_box()
        assert abs(p_after["x"] - p_before["x"]) > 40 or abs(p_after["y"] - p_before["y"]) > 30, (
            f"Expected Customize Toolbar panel to drag cleanly, before={p_before}, after={p_after}"
        )

        rename_inp = page.locator(f'[data-ts-rename-fid="{fid}"]')
        rename_inp.fill("Elite Scouts")
        page.wait_for_timeout(80)
        assert "Elite Scouts" in (page.locator(f'[data-ts-folder-id="{fid}"]').text_content() or "")

        page.evaluate('(f) => { window.__gsrFolderRef = document.querySelector(`[data-ts-folder-id="${f}"]`); }', fid)
        page.wait_for_timeout(320)
        same_node = page.evaluate('(f) => window.__gsrFolderRef === document.querySelector(`[data-ts-folder-id="${f}"]`)', fid)
        assert same_node is True, "Folder button DOM node was torn down & recreated (button flashing bug!)"

        page.click("#gsrCvVaultBtn")
        page.wait_for_timeout(100)
        assert not page.locator("#gsrCvVaultBackdrop.open").is_visible(), "Edit Mode click should not trigger CV Vault modal"

        page.click("#gsrTsDoneBtn")
        page.wait_for_selector("#gsrToolbarStudioPanel.open", state="hidden", timeout=4000)
        page.click(f'[data-ts-folder-id="{fid}"]')
        page.wait_for_selector("#gsrTsFolderPopover.open #gsrCommuteBtn", state="visible", timeout=4000)

        # 4. Verify Top Row 2 dock (#gsrDockTop2) hosts Compare, After-Tax PPP & 3D Globe cleanly
        page.evaluate("() => { window.GSRToolbarStudio.moveEntryToDock('compare', 'top2'); window.GSRToolbarStudio.moveEntryToDock('ppp', 'top2'); window.GSRToolbarStudio.moveEntryToDock('globe', 'top2'); }")
        page.wait_for_selector("#gsrDockTop2.has-items #gsrCompareTopBtn", state="visible", timeout=4000)
        assert page.locator("#gsrDockTop2 #gsrPppBtn").is_visible()
        assert page.locator("#gsrDockTop2 #gsrGlobeToggleBtn").is_visible()

        # 5. Verify Settings cog is docked inside #gsrWinControls alongside window controls
        assert page.locator("#gsrWinControls #gsrDisplaySettingsBtn").is_visible()

        # 6. Verify Top Row 1 (.top-actions) NEVER overlaps .brand logo/title
        brand_box = page.locator(".topbar .brand").bounding_box()
        acts_box = page.locator(".topbar .top-actions").bounding_box()
        assert brand_box and acts_box and acts_box["x"] >= (brand_box["x"] + brand_box["width"] - 2), (
            f"Topbar actions overlapped .brand! brand={brand_box}, actions={acts_box}"
        )

        # 7. Verify dragging/clicking inside .top-actions or in Edit Mode NEVER triggers start_full_window_drag
        page.evaluate("() => { window.__gsrMockCalls.length = 0; }")
        page.locator(".topbar .top-actions").dispatch_event("mousedown", {"button": 0})
        page.click("#gsrToolbarEditTopBtn")
        page.locator(".topbar .brand").dispatch_event("mousedown", {"button": 0})
        drag_calls = [c for c in page.evaluate("() => window.__gsrMockCalls") if c[0] == "start_full_window_drag"]
        assert drag_calls == [], f"Unexpected window drag triggered during toolbar interaction/edit: {drag_calls}"
        page.click("#gsrTsDoneBtn")

        # 8. Verify Light-skin WCAG contrast (>= 4.5:1) on 3D Globe, Compare, After-Tax PPP & Settings cog
        page.evaluate(
            "() => window.GSRThemeEngine.previewPrefs({ theme: 'plain', skin: 'plain_light', pattern_intensity: 'balanced', sync_map_basemap: false })"
        )
        page.wait_for_timeout(160)
        btn_checks = page.evaluate(
            WCAG_CONTRAST_HELPER_JS,
            [
                "#gsrGlobeToggleBtn",
                "#gsrCompareTopBtn",
                "#gsrPppBtn",
                "#gsrDisplaySettingsBtn",
            ],
        )
        assert len(btn_checks) >= 4, f"Expected 4 button contrast checks on plain_light, got {btn_checks}"
        for item in btn_checks:
            assert item["ratio"] >= 4.5, (
                f"Unreadable Light-skin button contrast for {item['selector']} "
                f"({item['ratio']}:1, fg={item['fg']} on bg={item['bg']})"
            )

        page.evaluate("() => window.GSRToolbarStudio.resetLayout()")
        assert page_errors == [], f"Uncaught pageerror(s): {page_errors}"
    finally:
        ctx.close()
