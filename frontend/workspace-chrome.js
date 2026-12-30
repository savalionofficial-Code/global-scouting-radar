/* ============================================================================
 * Global Scouting Radar -- Workspace Chrome, Topbar Declutter & Ctrl+K Palette
 * Persists modular visibility preferences to gsr_workspace_prefs_v1 (GSRStore).
 * ============================================================================ */
(function initGsrWorkspaceChrome() {
  "use strict";

  if (window.GSRWorkspace) return;

  const PREFS_KEY = "gsr_workspace_prefs_v1";

  const MODULES = [
    { id: "pipeline",    label: "Pipeline & Outreach",   group: "Core",     sel: "#gsrCrmTopBtn",           defaultOn: true  },
    { id: "cv_vault",    label: "CV Vault",              group: "Core",     sel: "#gsrCvVaultBtn",          defaultOn: true  },
    { id: "market_intel",label: "Market Intel",          group: "Core",     sel: "#gsrMarketIntelTopBtn",   defaultOn: true  },
    { id: "basemap",     label: "Basemap (Dark/Light/Street)", group: "Map", sel: "#basemapGroup",          defaultOn: false },
    { id: "globe",       label: "3D Globe Toggle",       group: "Map",      sel: null, matchText: /3d\s*globe|2d\s*map/i, defaultOn: false },
    { id: "reset",       label: "Reset Map View",        group: "Map",      sel: "#resetViewBtn",           defaultOn: false },
    { id: "commute",     label: "Commute Rings",         group: "Overlays", sel: "#gsrCommuteBtn",          defaultOn: false },
    { id: "ppp",         label: "After-Tax PPP",         group: "Overlays", sel: "#gsrPppBtn",              defaultOn: false },
    { id: "compare",     label: "Compare Roles",         group: "Tools",    sel: "#gsrCompareTopBtn",       defaultOn: false },
    { id: "cv_match",    label: "Quick CV Match Drawer", group: "Tools",    sel: "#cvDrawerBtn",            defaultOn: false },
    { id: "feed_sync",   label: "Feed Sync",             group: "Tools",    sel: "#feedModalBtn",           defaultOn: false },
    { id: "health_pill", label: "Coverage & Health Pill",group: "Canvas",   sel: "#gsrHealthBtn, #coverageHealthBtn", defaultOn: true }
  ];

  const PRESETS = {
    focused: {
      name: "Focused",
      desc: "Clean 6-button bar; secondary overlays tucked inside Tools",
      pinned: {
        pipeline: true, cv_vault: true, market_intel: true,
        basemap: false, globe: false, reset: false,
        commute: false, ppp: false, compare: false,
        cv_match: false, feed_sync: false, health_pill: true
      }
    },
    analyst: {
      name: "Analyst Cockpit",
      desc: "Core tools + Compare, Commute Rings, After-Tax PPP & 3D Globe",
      pinned: {
        pipeline: true, cv_vault: true, market_intel: true,
        basemap: false, globe: true, reset: false,
        commute: true, ppp: true, compare: true,
        cv_match: false, feed_sync: false, health_pill: true
      }
    },
    all: {
      name: "All Controls",
      desc: "Show every map, overlay, and utility button directly in the topbar",
      pinned: {
        pipeline: true, cv_vault: true, market_intel: true,
        basemap: true, globe: true, reset: true,
        commute: true, ppp: true, compare: true,
        cv_match: true, feed_sync: true, health_pill: true
      }
    }
  };

  let toolsOpen = false;
  let cmdOpen = false;
  let cmdQuery = "";
  let cmdSelectedIdx = 0;
  let layoutTimer = null;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function defaultPrefs() {
    return {
      preset: "focused",
      pinned: Object.assign({}, PRESETS.focused.pinned)
    };
  }

  function normalizePrefs(raw) {
    const base = defaultPrefs();
    if (!raw || typeof raw !== "object") return base;
    const preset = PRESETS[raw.preset] ? raw.preset : "custom";
    const srcPinned = (raw.pinned && typeof raw.pinned === "object") ? raw.pinned : {};
    const pinned = Object.assign({}, base.pinned);
    MODULES.forEach((m) => {
      if (typeof srcPinned[m.id] === "boolean") pinned[m.id] = srcPinned[m.id];
    });
    return { preset: preset, pinned: pinned };
  }

  function getPrefs() {
    try {
      if (window.GSRStore && typeof window.GSRStore.get === "function") {
        const stored = window.GSRStore.get(PREFS_KEY, null);
        if (stored && typeof stored === "object") return normalizePrefs(stored);
      }
      const raw = JSON.parse(localStorage.getItem(PREFS_KEY) || "null");
      return normalizePrefs(raw);
    } catch (_) {
      return defaultPrefs();
    }
  }

  function detectMatchingPreset(pinned) {
    const keys = Object.keys(PRESETS);
    for (let i = 0; i < keys.length; i++) {
      const k = keys[i];
      const p = PRESETS[k].pinned;
      let same = true;
      for (let j = 0; j < MODULES.length; j++) {
        const mid = MODULES[j].id;
        if (Boolean(pinned[mid]) !== Boolean(p[mid])) { same = false; break; }
      }
      if (same) return k;
    }
    return "custom";
  }

  function setPrefs(nextPrefs) {
    const norm = normalizePrefs(nextPrefs);
    norm.preset = detectMatchingPreset(norm.pinned);
    try {
      if (window.GSRStore && typeof window.GSRStore.set === "function") {
        window.GSRStore.set(PREFS_KEY, norm);
      } else {
        localStorage.setItem(PREFS_KEY, JSON.stringify(norm));
      }
    } catch (_) {}
    applyWorkspaceLayout();
    try {
      window.dispatchEvent(new CustomEvent("gsr-workspace-updated", { detail: norm }));
    } catch (_) {}
    return norm;
  }

  function applyPreset(presetKey) {
    const p = PRESETS[presetKey];
    if (!p) return getPrefs();
    return setPrefs({ preset: presetKey, pinned: Object.assign({}, p.pinned) });
  }

  function toggleModule(modId, forcedBool) {
    const cur = getPrefs();
    const nextPinned = Object.assign({}, cur.pinned);
    nextPinned[modId] = typeof forcedBool === "boolean" ? forcedBool : !nextPinned[modId];
    return setPrefs({ preset: "custom", pinned: nextPinned });
  }

  function resolveModuleEl(mod) {
    if (!mod) return null;
    if (mod.sel) {
      const el = document.querySelector(mod.sel);
      if (el) return el;
    }
    if (mod.matchText) {
      const btns = document.querySelectorAll(".topbar button, .top-actions button");
      for (let i = 0; i < btns.length; i++) {
        const b = btns[i];
        if (b.id === "gsrWsToolsBtn" || b.id === "gsrCmdPaletteBtn") continue;
        if (mod.matchText.test(String(b.textContent || ""))) return b;
      }
    }
    return null;
  }

  function injectStyles() {
    if (document.getElementById("gsrWorkspaceChromeStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrWorkspaceChromeStyles";
    st.textContent = `
      .gsr-ws-hidden { display: none !important; }

      .gsr-ws-tools-wrap { position: relative; display: inline-flex; align-items: center; }
      #gsrWsToolsBtn, #gsrCmdPaletteBtn {
        display: inline-flex; align-items: center; gap: 5px;
      }
      #gsrCmdPaletteBtn kbd {
        font-family: inherit; font-size: 9.5px; font-weight: 800;
        padding: 1px 5px; border-radius: 4px;
        background: var(--gsr-bg-input); border: 1px solid var(--gsr-border-subtle);
        color: var(--gsr-text-secondary);
      }

      #gsrWsToolsPopover {
        position: fixed; z-index: 10050; min-width: 256px; max-width: 310px;
        background-color: var(--gsr-bg-modal); background-image: var(--gsr-surface-overlay);
        border: 1.5px solid var(--gsr-border-strong); border-radius: var(--gsr-radius-card, 11px);
        box-shadow: var(--gsr-shadow-modal); color: var(--gsr-text-primary);
        padding: 8px; display: none; flex-direction: column; gap: 6px;
      }
      #gsrWsToolsPopover.open { display: flex; }
      .gsr-wst-sec {
        font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em;
        color: var(--gsr-text-muted); padding: 4px 6px 2px;
      }
      .gsr-wst-item {
        width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px;
        padding: 6px 8px; border-radius: var(--gsr-radius-btn, 7px); cursor: pointer;
        border: 1px solid transparent; background: transparent; color: var(--gsr-text-primary);
        font-size: 11.5px; font-weight: 700; text-align: left;
      }
      .gsr-wst-item:hover {
        background: var(--gsr-bg-surface); border-color: var(--gsr-border-subtle);
      }
      .gsr-wst-item.active {
        background: var(--gsr-accent-soft); border-color: var(--gsr-accent-border);
      }
      .gsr-wst-badge {
        font-size: 9.5px; font-weight: 800; padding: 1px 6px; border-radius: 999px;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border); color: var(--gsr-text-secondary);
      }
      .gsr-wst-item.active .gsr-wst-badge {
        background: var(--gsr-ok-bg); border-color: var(--gsr-ok-border); color: var(--gsr-ok-text);
      }
      .gsr-wst-seg {
        display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; padding: 2px 4px 4px;
      }
      .gsr-wst-seg button {
        padding: 5px 6px; border-radius: 6px; font-size: 10.5px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-pill-border); background: var(--gsr-pill-bg); color: var(--gsr-text-secondary);
      }
      .gsr-wst-seg button.active {
        background: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }
      .gsr-wst-foot {
        border-top: 1px solid var(--gsr-border-subtle); padding-top: 6px; margin-top: 2px;
        display: flex; justify-content: space-between; align-items: center; gap: 6px;
      }

      #gsrCmdPaletteBackdrop {
        position: fixed; inset: 0; z-index: 10300;
        background: rgba(5, 6, 12, 0.56); backdrop-filter: blur(4px);
        display: none; align-items: flex-start; justify-content: center; padding-top: 11vh;
      }
      #gsrCmdPaletteBackdrop.open { display: flex; }
      #gsrCmdPaletteModal {
        width: min(560px, 92vw); max-height: 70vh; overflow: hidden;
        display: flex; flex-direction: column;
        background-color: var(--gsr-bg-modal); background-image: var(--gsr-surface-overlay);
        border: 1.5px solid var(--gsr-border-strong); border-radius: var(--gsr-radius-card, 12px);
        box-shadow: var(--gsr-shadow-modal); color: var(--gsr-text-primary);
      }
      .gsr-cmd-top {
        padding: 10px 12px; border-bottom: 1px solid var(--gsr-border-subtle);
        display: flex; align-items: center; gap: 8px;
      }
      #gsrCmdInput {
        flex: 1; background: var(--gsr-bg-input); color: var(--gsr-text-primary);
        border: 1px solid var(--gsr-border-subtle); border-radius: 8px;
        padding: 8px 10px; font-size: 13px; font-weight: 600; outline: none;
      }
      #gsrCmdInput:focus { border-color: var(--gsr-accent-border); }
      .gsr-cmd-list {
        overflow-y: auto; padding: 8px; display: flex; flex-direction: column; gap: 3px;
      }
      .gsr-cmd-row {
        display: flex; align-items: center; justify-content: space-between; gap: 8px;
        padding: 7px 10px; border-radius: 8px; cursor: pointer;
        border: 1px solid transparent; background: transparent; color: var(--gsr-text-primary);
        text-align: left; width: 100%;
      }
      .gsr-cmd-row:hover, .gsr-cmd-row.selected {
        background: var(--gsr-accent-soft); border-color: var(--gsr-accent-border);
      }
      .gsr-cmd-lbl { font-size: 12px; font-weight: 700; color: var(--gsr-text-primary); }
      .gsr-cmd-sub { font-size: 10.5px; color: var(--gsr-text-secondary); margin-top: 1px; }
      .gsr-cmd-tag {
        font-size: 9.5px; font-weight: 800; padding: 2px 7px; border-radius: 999px; flex-shrink: 0;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border); color: var(--gsr-text-secondary);
      }

      .gsr-ds-tabs {
        display: flex; gap: 6px; padding: 8px 16px 0;
        border-bottom: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-elevated);
      }
      .gsr-ds-tab {
        padding: 6px 12px; border-radius: 8px 8px 0 0; font-size: 11.5px; font-weight: 800;
        cursor: pointer; border: 1px solid transparent; border-bottom: none;
        background: transparent; color: var(--gsr-text-secondary);
      }
      .gsr-ds-tab.active {
        background: var(--gsr-bg-modal); border-color: var(--gsr-border-subtle);
        color: var(--gsr-text-primary);
      }
      .gsr-ws-presets { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 8px; margin-bottom: 12px; }
      .gsr-ws-preset-card {
        padding: 9px 11px; border-radius: 9px; cursor: pointer; text-align: left;
        border: 1.5px solid var(--gsr-border-subtle); background: var(--gsr-bg-surface);
        color: var(--gsr-text-primary); display: flex; flex-direction: column; gap: 3px;
      }
      .gsr-ws-preset-card.active {
        border-color: var(--gsr-accent-border); background: var(--gsr-accent-soft);
      }
      .gsr-ws-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 7px; margin-bottom: 12px; }
      .gsr-ws-toggle-card {
        display: flex; align-items: center; justify-content: space-between; gap: 8px;
        padding: 7px 10px; border-radius: 8px; cursor: pointer;
        border: 1px solid var(--gsr-border-subtle); background: var(--gsr-bg-surface);
        color: var(--gsr-text-primary); font-size: 11.5px; font-weight: 700;
      }
      .gsr-ws-store-box {
        padding: 10px 12px; border-radius: 9px;
        border: 1px solid var(--gsr-border-subtle); background: var(--gsr-bg-surface);
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
      }
    `;
    document.head.appendChild(st);
  }

  function ensureTopbarControls() {
    const topbar = document.querySelector(".topbar");
    if (!topbar) return;

    let toolsBtn = document.getElementById("gsrWsToolsBtn");
    if (!toolsBtn) {
      toolsBtn = document.createElement("button");
      toolsBtn.type = "button";
      toolsBtn.id = "gsrWsToolsBtn";
      toolsBtn.className = "btn hide-widget";
      toolsBtn.title = "Open tucked Map Overlays & Workspace Tools";
      toolsBtn.textContent = "Tools \u25be";
      toolsBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        if (toolsOpen) closeToolsMenu();
        else openToolsMenu();
      });
    }

    let cmdBtn = document.getElementById("gsrCmdPaletteBtn");
    if (!cmdBtn) {
      cmdBtn = document.createElement("button");
      cmdBtn.type = "button";
      cmdBtn.id = "gsrCmdPaletteBtn";
      cmdBtn.className = "btn hide-widget";
      cmdBtn.title = "Quick Command Palette & Club Jump (Ctrl+K)";
      cmdBtn.innerHTML = "<span>Quick</span><kbd>Ctrl+K</kbd>";
      cmdBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openCommandPalette();
      });
    }

    const settingsBtn = document.getElementById("gsrDisplaySettingsBtn");
    if (settingsBtn && settingsBtn.parentElement) {
      if (toolsBtn.parentElement !== settingsBtn.parentElement) {
        settingsBtn.parentElement.insertBefore(toolsBtn, settingsBtn);
      }
      if (cmdBtn.parentElement !== settingsBtn.parentElement) {
        settingsBtn.parentElement.insertBefore(cmdBtn, settingsBtn);
      }
    } else {
      const host = topbar.querySelector(".top-actions") || topbar;
      if (!toolsBtn.isConnected) host.appendChild(toolsBtn);
      if (!cmdBtn.isConnected) host.appendChild(cmdBtn);
    }
  }

  function applyWorkspaceLayout() {
    injectStyles();
    ensureTopbarControls();
    const prefs = getPrefs();
    let tuckedCount = 0;

    MODULES.forEach((m) => {
      const el = resolveModuleEl(m);
      if (!el) return;
      const show = Boolean(prefs.pinned[m.id]);
      el.classList.toggle("gsr-ws-hidden", !show);
      if (!show && m.id !== "health_pill") tuckedCount++;
    });

    const toolsBtn = document.getElementById("gsrWsToolsBtn");
    if (toolsBtn) {
      toolsBtn.textContent = tuckedCount > 0 ? ("Tools (" + tuckedCount + ") \u25be") : "Tools \u25be";
    }

    if (toolsOpen) renderToolsPopover();
    if (window.GSRStability && typeof window.GSRStability.layoutTopbar === "function") {
      try { window.GSRStability.layoutTopbar(); } catch (_) {}
    }
  }

  function ensureToolsPopover() {
    let pop = document.getElementById("gsrWsToolsPopover");
    if (!pop) {
      pop = document.createElement("div");
      pop.id = "gsrWsToolsPopover";
      document.body.appendChild(pop);
    }
    return pop;
  }

  function renderToolsPopover() {
    const pop = ensureToolsPopover();
    const prefs = getPrefs();

    const bmGroup = document.getElementById("basemapGroup");
    const activeLayer = bmGroup
      ? ((bmGroup.querySelector(".seg-btn.active") || {}).getAttribute ? bmGroup.querySelector(".seg-btn.active").getAttribute("data-layer") : "dark")
      : "dark";

    let html = '<div class="gsr-wst-sec">Map Basemap</div>';
    html += '<div class="gsr-wst-seg">' +
      ["dark", "light", "street"].map((ly) =>
        '<button type="button" class="' + (activeLayer === ly ? "active" : "") + '" data-wst-layer="' + ly + '">' +
        ly.charAt(0).toUpperCase() + ly.slice(1) + "</button>"
      ).join("") +
      "</div>";

    const groups = ["Map", "Overlays", "Tools", "Core"];
    groups.forEach((grp) => {
      const items = MODULES.filter((m) => m.group === grp && m.id !== "basemap" && m.id !== "health_pill");
      if (!items.length) return;
      const rows = [];
      items.forEach((m) => {
        const el = resolveModuleEl(m);
        if (!el) return;
        const isAct = el.classList.contains("active") || el.classList.contains("has-active") || el.classList.contains("has-items");
        const liveTxt = String(el.textContent || m.label).trim().replace(/\s+/g, " ");
        const pinnedTag = prefs.pinned[m.id] ? "Pinned" : (isAct ? "Active" : "Open");
        rows.push(
          '<button type="button" class="gsr-wst-item' + (isAct ? " active" : "") + '" data-wst-mod="' + esc(m.id) + '">' +
            "<span>" + esc(liveTxt || m.label) + "</span>" +
            '<span class="gsr-wst-badge">' + esc(pinnedTag) + "</span>" +
          "</button>"
        );
      });
      if (rows.length) {
        html += '<div class="gsr-wst-sec">' + esc(grp) + "</div>" + rows.join("");
      }
    });

    html +=
      '<div class="gsr-wst-foot">' +
        '<span style="font-size:10px;color:var(--gsr-text-muted)">Preset: <b>' + esc((PRESETS[prefs.preset] || { name: "Custom" }).name) + "</b></span>" +
        '<button type="button" class="btn" id="gsrWstCustomizeBtn" style="padding:3px 8px;font-size:10.5px">Customize Bar\u2026</button>' +
      "</div>";

    pop.innerHTML = html;

    pop.querySelectorAll("[data-wst-layer]").forEach((b) => {
      b.onclick = () => {
        const ly = b.getAttribute("data-wst-layer");
        const real = document.querySelector('#basemapGroup [data-layer="' + ly + '"]');
        if (real) real.click();
        renderToolsPopover();
      };
    });

    pop.querySelectorAll("[data-wst-mod]").forEach((b) => {
      b.onclick = () => {
        const mid = b.getAttribute("data-wst-mod");
        const mod = MODULES.find((x) => x.id === mid);
        const real = resolveModuleEl(mod);
        closeToolsMenu();
        if (real) real.click();
      };
    });

    const custBtn = document.getElementById("gsrWstCustomizeBtn");
    if (custBtn) {
      custBtn.onclick = () => {
        closeToolsMenu();
        if (window.GSRDisplaySettings && typeof window.GSRDisplaySettings.openWorkspaceTab === "function") {
          window.GSRDisplaySettings.openWorkspaceTab();
        } else if (window.GSRDisplaySettings && typeof window.GSRDisplaySettings.open === "function") {
          window.GSRDisplaySettings.open();
        }
      };
    }
  }

  function openToolsMenu() {
    const btn = document.getElementById("gsrWsToolsBtn");
    const pop = ensureToolsPopover();
    toolsOpen = true;
    renderToolsPopover();
    pop.classList.add("open");
    if (btn) {
      const r = btn.getBoundingClientRect();
      const pw = pop.offsetWidth || 270;
      const left = Math.max(10, Math.min(window.innerWidth - pw - 10, r.right - pw));
      pop.style.left = Math.round(left) + "px";
      pop.style.top = Math.round(r.bottom + 6) + "px";
    }
  }

  function closeToolsMenu() {
    toolsOpen = false;
    const pop = document.getElementById("gsrWsToolsPopover");
    if (pop) pop.classList.remove("open");
  }

  function buildCommandItems(query) {
    const q = String(query || "").trim().toLowerCase();
    const cmds = [
      { id: "cmd_crm",      label: "Open Pipeline CRM",           sub: "Shortlisted, Applied & Interviewing roles", tag: "CRM",
        run: () => { if (window.GSRCRM) window.GSRCRM.openModal(); } },
      { id: "cmd_outreach", label: "Open Hiring-Manager Outreach", sub: "Contacts, follow-up cadence & grounded drafts", tag: "Outreach",
        run: () => { window.dispatchEvent(new CustomEvent("gsr-open-outreach-crm", { detail: { roleId: "", filter: "all" } })); } },
      { id: "cmd_vault",    label: "Open CV Vault (5 Slots)",     sub: "Manage real CVs & Future Skill Simulations", tag: "CV Vault",
        run: () => { const b = document.getElementById("gsrCvVaultBtn"); if (b) b.click(); } },
      { id: "cmd_intel",    label: "Open Market Intelligence",    sub: "Skill-Gap Roadmap & Market Telemetry", tag: "Intel",
        run: () => { const b = document.getElementById("gsrMarketIntelTopBtn"); if (b) b.click(); } },
      { id: "cmd_display",  label: "Settings: Appearance (5x5)",  sub: "Themes, Skins & Pattern Intensity", tag: "Settings",
        run: () => { if (window.GSRDisplaySettings) window.GSRDisplaySettings.open(); } },
      { id: "cmd_ws",       label: "Settings: Workspace & Tools", sub: "Pin/unpin topbar modules & Backup JSON", tag: "Settings",
        run: () => {
          if (window.GSRDisplaySettings && window.GSRDisplaySettings.openWorkspaceTab) window.GSRDisplaySettings.openWorkspaceTab();
          else if (window.GSRDisplaySettings) window.GSRDisplaySettings.open();
        } },
      { id: "cmd_globe",    label: "Toggle 3D Globe / 2D Map",    sub: "Switch MapLibre 3D globe view", tag: "Map",
        run: () => { const el = resolveModuleEl(MODULES.find((x) => x.id === "globe")); if (el) el.click(); } },
      { id: "cmd_commute",  label: "Toggle Commute Rings",        sub: "Distance rings from home coordinates", tag: "Overlay",
        run: () => { const b = document.getElementById("gsrCommuteBtn"); if (b) b.click(); } },
      { id: "cmd_ppp",      label: "Toggle After-Tax PPP Layer",  sub: "Regional purchasing power overlay", tag: "Overlay",
        run: () => { const b = document.getElementById("gsrPppBtn"); if (b) b.click(); } },
      { id: "cmd_compare",  label: "Open Role Comparison Tray",   sub: "Side-by-side multi-role offer matrix", tag: "Tool",
        run: () => { const b = document.getElementById("gsrCompareTopBtn"); if (b) b.click(); } },
      { id: "cmd_reset",    label: "Reset Map View",              sub: "Recenter map viewport", tag: "Map",
        run: () => { const b = document.getElementById("resetViewBtn"); if (b) b.click(); } },
      { id: "cmd_backup",   label: "Export Full Workspace Backup JSON", sub: "Download unified GSRStore snapshot", tag: "Store",
        run: () => exportWorkspaceBackupFile() }
    ];

    const matched = cmds.filter((c) => !q || (c.label + " " + c.sub + " " + c.tag).toLowerCase().includes(q));

    const opps = (window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities)) ? window.GSR_STATE.opportunities : [];
    const roleHits = [];
    for (let i = 0; i < opps.length; i++) {
      const o = opps[i];
      const hay = [o.title, o.org, o.location, o.competition, o.discipline].join(" ").toLowerCase();
      if (!q && roleHits.length >= 4) break;
      if (!q || hay.includes(q)) {
        roleHits.push({
          id: "role_" + o.id,
          label: (o.org || "Club") + " -- " + (o.title || "Role"),
          sub: (o.competition || "Football") + (o.location ? (" \u00b7 " + o.location) : ""),
          tag: "Role",
          run: () => {
            if (typeof window.GSR_FOCUS_OPP === "function") window.GSR_FOCUS_OPP(o.id);
          }
        });
        if (roleHits.length >= 8) break;
      }
    }

    return matched.concat(roleHits);
  }

  function ensureCmdPalette() {
    let bd = document.getElementById("gsrCmdPaletteBackdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gsrCmdPaletteBackdrop";
      bd.innerHTML =
        '<div id="gsrCmdPaletteModal">' +
          '<div class="gsr-cmd-top">' +
            '<input type="text" id="gsrCmdInput" placeholder="Jump to club, role, tool, or setting\u2026 (Esc to close)" autocomplete="off" />' +
            '<button type="button" class="btn" id="gsrCmdCloseBtn">\u00d7</button>' +
          "</div>" +
          '<div class="gsr-cmd-list" id="gsrCmdList"></div>' +
        "</div>";
      document.body.appendChild(bd);
      bd.addEventListener("click", (e) => { if (e.target === bd) closeCommandPalette(); });
      document.getElementById("gsrCmdCloseBtn").addEventListener("click", closeCommandPalette);
      const inp = document.getElementById("gsrCmdInput");
      inp.addEventListener("input", () => {
        cmdQuery = inp.value;
        cmdSelectedIdx = 0;
        renderCommandList();
      });
      inp.addEventListener("keydown", (e) => {
        const items = buildCommandItems(cmdQuery);
        if (e.key === "ArrowDown") {
          e.preventDefault();
          cmdSelectedIdx = Math.min(items.length - 1, cmdSelectedIdx + 1);
          renderCommandList();
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          cmdSelectedIdx = Math.max(0, cmdSelectedIdx - 1);
          renderCommandList();
        } else if (e.key === "Enter") {
          e.preventDefault();
          const chosen = items[cmdSelectedIdx];
          if (chosen) { closeCommandPalette(); chosen.run(); }
        } else if (e.key === "Escape") {
          e.preventDefault();
          closeCommandPalette();
        }
      });
    }
    return bd;
  }

  function renderCommandList() {
    const listEl = document.getElementById("gsrCmdList");
    if (!listEl) return;
    const items = buildCommandItems(cmdQuery);
    if (!items.length) {
      listEl.innerHTML = '<div style="padding:18px;text-align:center;color:var(--gsr-text-muted);font-size:12px">No matching commands or roles.</div>';
      return;
    }
    if (cmdSelectedIdx >= items.length) cmdSelectedIdx = 0;
    listEl.innerHTML = items.map((it, idx) =>
      '<button type="button" class="gsr-cmd-row' + (idx === cmdSelectedIdx ? " selected" : "") + '" data-cmd-idx="' + idx + '">' +
        "<div>" +
          '<div class="gsr-cmd-lbl">' + esc(it.label) + "</div>" +
          '<div class="gsr-cmd-sub">' + esc(it.sub) + "</div>" +
        "</div>" +
        '<span class="gsr-cmd-tag">' + esc(it.tag) + "</span>" +
      "</button>"
    ).join("");
    listEl.querySelectorAll("[data-cmd-idx]").forEach((btn) => {
      btn.onclick = () => {
        const idx = Number(btn.getAttribute("data-cmd-idx") || 0);
        const chosen = items[idx];
        if (chosen) { closeCommandPalette(); chosen.run(); }
      };
    });
  }

  function openCommandPalette() {
    closeToolsMenu();
    const bd = ensureCmdPalette();
    cmdOpen = true;
    cmdQuery = "";
    cmdSelectedIdx = 0;
    bd.classList.add("open");
    const inp = document.getElementById("gsrCmdInput");
    if (inp) { inp.value = ""; setTimeout(() => inp.focus(), 10); }
    renderCommandList();
  }

  function closeCommandPalette() {
    cmdOpen = false;
    const bd = document.getElementById("gsrCmdPaletteBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function exportWorkspaceBackupFile() {
    const bundle = (window.GSRStore && typeof window.GSRStore.exportBundle === "function")
      ? window.GSRStore.exportBundle()
      : { schema_version: "1.0", exported_utc: new Date().toISOString(), data: {} };
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "gsr-workspace-backup-" + new Date().toISOString().slice(0, 10) + ".json";
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 250);
  }

  function renderSettingsTabHtml() {
    const prefs = getPrefs();
    const presetCards = Object.keys(PRESETS).map((k) => {
      const p = PRESETS[k];
      return (
        '<button type="button" class="gsr-ws-preset-card' + (prefs.preset === k ? " active" : "") + '" data-ws-preset="' + k + '">' +
          '<span style="font-size:12px;font-weight:800">' + esc(p.name) + (prefs.preset === k ? " \u2713" : "") + "</span>" +
          '<span style="font-size:10.5px;color:var(--gsr-text-secondary)">' + esc(p.desc) + "</span>" +
        "</button>"
      );
    }).join("");

    const togglesHtml = MODULES.map((m) =>
      '<label class="gsr-ws-toggle-card">' +
        "<span>" + esc(m.label) + ' <span style="font-size:9.5px;color:var(--gsr-text-muted)">(' + esc(m.group) + ")</span></span>" +
        '<input type="checkbox" data-ws-mod-cb="' + esc(m.id) + '"' + (prefs.pinned[m.id] ? " checked" : "") + " />" +
      "</label>"
    ).join("");

    const keyCount = (window.GSRStore && typeof window.GSRStore.exportBundle === "function")
      ? Object.keys(window.GSRStore.exportBundle().data || {}).length
      : 0;

    return (
      '<div style="display:flex;flex-direction:column;gap:8px">' +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Topbar Presets</div>' +
        '<div class="gsr-ws-presets">' + presetCards + "</div>" +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Pinned Topbar Modules (Unchecked items live in Tools \u25be &amp; Ctrl+K)</div>' +
        '<div class="gsr-ws-grid">' + togglesHtml + "</div>" +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Unified Local Store (user_store.json)</div>' +
        '<div class="gsr-ws-store-box">' +
          '<div style="font-size:11px;color:var(--gsr-text-secondary)">' +
            '<b>' + keyCount + ' state module(s)</b> synced locally across Map &amp; Companion Widget.' +
            ' <span id="gsrWsImportStatus" style="color:var(--gsr-ok-text);font-weight:700"></span>' +
          "</div>" +
          '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
            '<button type="button" class="gsr-ds-btn" id="gsrWsExportBundleBtn">Export Workspace JSON</button>' +
            '<button type="button" class="gsr-ds-btn" id="gsrWsImportBundleBtn">Import Workspace JSON</button>' +
            '<input type="file" id="gsrWsImportBundleFile" accept=".json,application/json" style="display:none" />' +
          "</div>" +
        "</div>" +
      "</div>"
    );
  }

  function bindSettingsTabEvents(containerEl, onRerender) {
    if (!containerEl) return;
    containerEl.querySelectorAll("[data-ws-preset]").forEach((btn) => {
      btn.onclick = () => {
        applyPreset(btn.getAttribute("data-ws-preset"));
        if (typeof onRerender === "function") onRerender();
      };
    });
    containerEl.querySelectorAll("[data-ws-mod-cb]").forEach((cb) => {
      cb.onchange = () => {
        toggleModule(cb.getAttribute("data-ws-mod-cb"), Boolean(cb.checked));
        if (typeof onRerender === "function") onRerender();
      };
    });
    const expBtn = containerEl.querySelector("#gsrWsExportBundleBtn");
    if (expBtn) expBtn.onclick = exportWorkspaceBackupFile;

    const impBtn = containerEl.querySelector("#gsrWsImportBundleBtn");
    const impInp = containerEl.querySelector("#gsrWsImportBundleFile");
    if (impBtn && impInp) {
      impBtn.onclick = () => impInp.click();
      impInp.onchange = () => {
        const f = impInp.files && impInp.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
          try {
            const parsed = JSON.parse(String(reader.result || "{}"));
            const imported = (window.GSRStore && typeof window.GSRStore.importBundle === "function")
              ? window.GSRStore.importBundle(parsed)
              : [];
            applyWorkspaceLayout();
            const st = document.getElementById("gsrWsImportStatus");
            if (st) st.textContent = "Imported " + imported.length + " module(s).";
          } catch (_) {
            const st = document.getElementById("gsrWsImportStatus");
            if (st) st.textContent = "Invalid JSON backup.";
          }
        };
        reader.readAsText(f);
        impInp.value = "";
      };
    }
  }

  function scheduleLayout() {
    if (layoutTimer) clearTimeout(layoutTimer);
    layoutTimer = setTimeout(applyWorkspaceLayout, 60);
  }

  function init() {
    injectStyles();
    applyWorkspaceLayout();

    document.addEventListener("click", (ev) => {
      if (!toolsOpen) return;
      const pop = document.getElementById("gsrWsToolsPopover");
      const btn = document.getElementById("gsrWsToolsBtn");
      if (pop && !pop.contains(ev.target) && btn && !btn.contains(ev.target)) {
        closeToolsMenu();
      }
    });

    document.addEventListener("keydown", (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && String(ev.key || "").toLowerCase() === "k") {
        ev.preventDefault();
        if (cmdOpen) closeCommandPalette();
        else openCommandPalette();
      } else if (ev.key === "Escape") {
        if (cmdOpen) closeCommandPalette();
        if (toolsOpen) closeToolsMenu();
      }
    });

    window.addEventListener("gsr-store-hydrated", scheduleLayout);
    window.addEventListener("gsr-store-updated", (ev) => {
      const keys = (ev && ev.detail && ev.detail.keys) || [];
      if (keys.includes(PREFS_KEY)) scheduleLayout();
    });

    const topbar = document.querySelector(".topbar");
    if (topbar && typeof MutationObserver !== "undefined") {
      const mo = new MutationObserver(scheduleLayout);
      mo.observe(topbar, { childList: true, subtree: true });
    }
    let ticks = 0;
    const boot = setInterval(() => {
      ticks++;
      applyWorkspaceLayout();
      if (ticks >= 10) clearInterval(boot);
    }, 300);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.GSRWorkspace = {
    MODULES: MODULES,
    PRESETS: PRESETS,
    getPrefs: getPrefs,
    setPrefs: setPrefs,
    applyPreset: applyPreset,
    toggleModule: toggleModule,
    applyWorkspaceLayout: applyWorkspaceLayout,
    openToolsMenu: openToolsMenu,
    closeToolsMenu: closeToolsMenu,
    openCommandPalette: openCommandPalette,
    closeCommandPalette: closeCommandPalette,
    exportWorkspaceBackupFile: exportWorkspaceBackupFile,
    renderSettingsTabHtml: renderSettingsTabHtml,
    bindSettingsTabEvents: bindSettingsTabEvents
  };
})();
