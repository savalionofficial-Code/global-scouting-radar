/* ============================================================================
 * Global Scouting Radar -- Custom Toolbar & Dock Studio (v3)
 * 5-Dock Customizable Workspace (Top 1, Top 2, Left Rail, Right Rail, Bottom):
 *  - Complete live button catalog (incl. Compare #gsrCompareTopBtn, After-Tax PPP #gsrPppBtn, 3D Globe #gsrGlobeTopGroup)
 *  - Protected .brand zone so top buttons NEVER overlap logo, title, or subtitle
 *  - Dedicated 2nd Top Layer (#gsrDockTop2) directly beneath .topbar
 *  - Global Light & Dark WCAG contrast enforcement across all docked & module buttons
 *  - Draggable Customize panel, inline folder creation/renaming & zero-thrash layout sync
 *  - Full persistence via gsr_toolbar_layout_v1 (GSRStore / user_store.json)
 * ============================================================================ */
(function initGsrToolbarStudio() {
  "use strict";

  if (window.GSRToolbarStudio) return;

  const STORE_KEY = "gsr_toolbar_layout_v1";
  const DOCK_IDS = ["top", "top2", "left", "right", "bottom"];
  const DOCK_LABELS = {
    top: "Top 1",
    top2: "Top 2",
    left: "Left",
    right: "Right",
    bottom: "Bottom"
  };

  const ITEM_CATALOG = [
    { id: "crm",          sel: "#gsrCrmTopBtn",         label: "Pipeline",      short: "CRM" },
    { id: "cv_vault",     sel: "#gsrCvVaultBtn",        label: "CV Vault",      short: "CV" },
    { id: "market_intel", sel: "#gsrMarketIntelTopBtn", label: "Market Intel",  short: "Intel" },
    { id: "compare",      sel: "#gsrCompareTopBtn",     label: "Compare",       short: "Cmp" },
    { id: "ppp",          sel: "#gsrPppBtn",            label: "After-Tax PPP", short: "PPP" },
    { id: "basemap",      sel: "#basemapGroup",         label: "Map Style",     short: "Map" },
    { id: "globe",        sel: "#gsrGlobeTopGroup",     label: "3D Globe",      short: "3D" },
    { id: "commute",      sel: "#gsrCommuteBtn",        label: "Commute",       short: "Comm" },
    { id: "stack_filter", sel: "#gsrStackFilterBtn",    label: "Stack Filter",  short: "Stack" },
    { id: "calendar",     sel: "#gsrCalTopBtn",         label: "Hiring Cal",    short: "Cal" },
    { id: "priority",     sel: "#gsrPriorityToggleBtn", label: "Priority",      short: "Prio" },
    { id: "fit_gates",    sel: "#gsrGatesBtn",          label: "Fit Gates",     short: "Gates" },
    { id: "tools_menu",   sel: "#gsrWsToolsBtn",        label: "Tools Menu",    short: "Tools" },
    { id: "cmd_palette",  sel: "#gsrCmdPaletteBtn",     label: "Quick Cmd",     short: "Cmd" }
  ];

  const LEGACY_ITEM_ALIASES = {
    pp_overlay: "ppp"
  };

  const ITEM_BY_ID = {};
  ITEM_CATALOG.forEach((it) => { ITEM_BY_ID[it.id] = it; });

  const DEFAULT_LAYOUT = {
    version: 2,
    customized: false,
    docks: {
      top: ["crm", "cv_vault", "market_intel", "tools_menu", "cmd_palette"],
      top2: [],
      left: [],
      right: [],
      bottom: []
    },
    folders: {}
  };

  const STUDIO_PRESETS = {
    single_row: {
      name: "Single-Row Clean",
      docks: {
        top: ["crm", "cv_vault", "market_intel", "tools_menu", "cmd_palette"],
        top2: [],
        left: [],
        right: [],
        bottom: []
      },
      folders: {}
    },
    two_top_rows: {
      name: "Dual Top Bar",
      docks: {
        top: ["crm", "cv_vault", "market_intel", "compare", "cmd_palette"],
        top2: ["basemap", "globe", "ppp", "commute", "stack_filter", "calendar", "fit_gates"],
        left: [],
        right: [],
        bottom: []
      },
      folders: {}
    },
    photoshop_left: {
      name: "Studio Left Rail",
      docks: {
        top: ["crm", "cv_vault", "market_intel", "compare", "cmd_palette"],
        top2: [],
        left: ["basemap", "globe", "ppp", "commute", "stack_filter"],
        right: [],
        bottom: []
      },
      folders: {}
    },
    dual_rail: {
      name: "Dual Tool Rails",
      docks: {
        top: ["crm", "cv_vault", "cmd_palette"],
        top2: [],
        left: ["basemap", "globe", "ppp", "commute"],
        right: ["market_intel", "compare", "stack_filter", "calendar", "fit_gates"],
        bottom: []
      },
      folders: {}
    },
    browser_folders: {
      name: "Compact Folders",
      docks: {
        top: ["crm", "cv_vault", "folder_analytics", "folder_layers", "cmd_palette"],
        top2: [],
        left: [],
        right: [],
        bottom: []
      },
      folders: {
        folder_analytics: { id: "folder_analytics", name: "Analytics",  items: ["market_intel", "compare", "calendar", "priority", "fit_gates"] },
        folder_layers:    { id: "folder_layers",    name: "Map Layers", items: ["basemap", "globe", "ppp", "commute", "stack_filter"] }
      }
    }
  };

  let editMode = false;
  let dragPayload = null;
  let openFolderId = null;
  let applyTimer = null;
  let lastAppliedSig = "";
  let isApplying = false;
  let panelPos = null;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function cloneLayout(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function resolveItemId(rawId) {
    const k = String(rawId || "").trim();
    return LEGACY_ITEM_ALIASES[k] || k;
  }

  function normalizeLayout(raw) {
    const src = (raw && typeof raw === "object") ? raw : {};
    const out = {
      version: 2,
      customized: Boolean(src.customized),
      docks: { top: [], top2: [], left: [], right: [], bottom: [] },
      folders: {}
    };

    const rawFolders = (src.folders && typeof src.folders === "object") ? src.folders : {};
    const seenItems = new Set();

    Object.keys(rawFolders).forEach((fid) => {
      const f = rawFolders[fid];
      if (!f || typeof f !== "object") return;
      const cleanId = String(fid).startsWith("folder_") ? String(fid) : ("folder_" + String(fid));
      const cleanItems = [];
      (Array.isArray(f.items) ? f.items : []).forEach((rawIid) => {
        const iid = resolveItemId(rawIid);
        if (ITEM_BY_ID[iid] && !seenItems.has(iid)) {
          seenItems.add(iid);
          cleanItems.push(iid);
        }
      });
      out.folders[cleanId] = {
        id: cleanId,
        name: String(f.name || "Folder").trim().slice(0, 24) || "Folder",
        items: cleanItems
      };
    });

    const rawDocks = (src.docks && typeof src.docks === "object") ? src.docks : {};
    const seenEntries = new Set();
    DOCK_IDS.forEach((did) => {
      const arr = Array.isArray(rawDocks[did]) ? rawDocks[did] : [];
      arr.forEach((rawEid) => {
        const key = resolveItemId(rawEid);
        if (!key || seenEntries.has(key)) return;
        if (ITEM_BY_ID[key] && !seenItems.has(key)) {
          seenEntries.add(key);
          seenItems.add(key);
          out.docks[did].push(key);
        } else if (out.folders[key]) {
          seenEntries.add(key);
          out.docks[did].push(key);
        }
      });
    });

    if (!out.customized && DOCK_IDS.every((d) => out.docks[d].length === 0)) {
      return cloneLayout(DEFAULT_LAYOUT);
    }
    return out;
  }

  function getLayout() {
    try {
      if (window.GSRStore && typeof window.GSRStore.get === "function") {
        const stored = window.GSRStore.get(STORE_KEY, null);
        if (stored && typeof stored === "object") return normalizeLayout(stored);
      }
      const raw = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
      if (raw && typeof raw === "object") return normalizeLayout(raw);
    } catch (_) {}
    return cloneLayout(DEFAULT_LAYOUT);
  }

  function isCustomized() {
    return Boolean(editMode || getLayout().customized);
  }

  function saveLayout(nextLayout, opts) {
    const options = (opts && typeof opts === "object") ? opts : {};
    const norm = normalizeLayout(nextLayout);
    try {
      if (window.GSRStore && typeof window.GSRStore.set === "function") {
        window.GSRStore.set(STORE_KEY, norm);
      } else {
        localStorage.setItem(STORE_KEY, JSON.stringify(norm));
      }
    } catch (_) {}
    if (options.skipDomApply) {
      lastAppliedSig = computeSig(norm);
    } else {
      applyLayout(norm, { force: true, skipPanelRerender: Boolean(options.skipPanelRerender) });
    }
    try {
      window.dispatchEvent(new CustomEvent("gsr-toolbar-layout-updated", { detail: norm }));
    } catch (_) {}
    return norm;
  }

  function resetLayout() {
    const def = cloneLayout(DEFAULT_LAYOUT);
    def.customized = false;
    lastAppliedSig = "";
    const out = saveLayout(def);
    const topHost = document.querySelector(".topbar .top-actions") || document.querySelector(".topbar");
    if (topHost) {
      ITEM_CATALOG.forEach((spec) => {
        const node = resolveItemEl(spec.id);
        if (node) {
          clearHiddenFlags(node);
          topHost.appendChild(node);
        }
      });
    }
    if (window.GSRWorkspace && typeof window.GSRWorkspace.apply === "function") {
      setTimeout(() => window.GSRWorkspace.apply(), 20);
    }
    return out;
  }

  function applyPreset(presetKey) {
    const p = STUDIO_PRESETS[presetKey];
    if (!p) return getLayout();
    return saveLayout({
      version: 2,
      customized: presetKey !== "single_row" || editMode,
      docks: cloneLayout(p.docks),
      folders: cloneLayout(p.folders || {})
    });
  }

  function clearHiddenFlags(node) {
    if (!node) return;
    node.classList.remove("gsr-ws-hidden");
    node.style.display = "";
    node.querySelectorAll(".gsr-ws-hidden").forEach((ch) => {
      ch.classList.remove("gsr-ws-hidden");
    });
  }

  function resolveItemEl(id) {
    const spec = ITEM_BY_ID[resolveItemId(id)];
    if (!spec) return null;
    return document.querySelector(spec.sel);
  }

  function removeEntryFromEverywhere(layout, entryId) {
    DOCK_IDS.forEach((d) => {
      layout.docks[d] = layout.docks[d].filter((x) => x !== entryId);
    });
    Object.keys(layout.folders).forEach((fid) => {
      layout.folders[fid].items = layout.folders[fid].items.filter((x) => x !== entryId);
    });
  }

  function findFolderDock(layout, folderId) {
    for (let i = 0; i < DOCK_IDS.length; i++) {
      if (layout.docks[DOCK_IDS[i]].includes(folderId)) return DOCK_IDS[i];
    }
    return "top";
  }

  function moveEntryToDock(entryId, targetDock, insertIndex) {
    if (!DOCK_IDS.includes(targetDock)) return getLayout();
    const layout = getLayout();
    const cleanId = resolveItemId(entryId);
    if (!ITEM_BY_ID[cleanId] && !layout.folders[cleanId]) return layout;
    layout.customized = true;
    removeEntryFromEverywhere(layout, cleanId);
    const list = layout.docks[targetDock];
    if (typeof insertIndex === "number" && insertIndex >= 0 && insertIndex <= list.length) {
      list.splice(insertIndex, 0, cleanId);
    } else {
      list.push(cleanId);
    }
    return saveLayout(layout);
  }

  function moveItemToFolder(itemId, folderId) {
    const layout = getLayout();
    const cleanId = resolveItemId(itemId);
    if (!ITEM_BY_ID[cleanId] || !layout.folders[folderId]) return layout;
    layout.customized = true;
    removeEntryFromEverywhere(layout, cleanId);
    layout.folders[folderId].items.push(cleanId);
    return saveLayout(layout);
  }

  function removeItemFromFolder(itemId, folderId) {
    const layout = getLayout();
    const cleanId = resolveItemId(itemId);
    if (!layout.folders[folderId]) return layout;
    layout.customized = true;
    layout.folders[folderId].items = layout.folders[folderId].items.filter((x) => x !== cleanId);
    return saveLayout(layout);
  }

  function removeItemToTray(entryId) {
    const layout = getLayout();
    const cleanId = resolveItemId(entryId);
    layout.customized = true;
    if (layout.folders[cleanId]) {
      delete layout.folders[cleanId];
    }
    removeEntryFromEverywhere(layout, cleanId);
    return saveLayout(layout);
  }

  function createFolder(name, dockId) {
    const layout = getLayout();
    const cleanName = String(name || "").trim().slice(0, 24) || ("Folder " + (Object.keys(layout.folders).length + 1));
    const fid = "folder_" + Date.now().toString(36) + "_" + Math.floor(Math.random() * 999);
    layout.customized = true;
    layout.folders[fid] = { id: fid, name: cleanName, items: [] };
    const targetDock = DOCK_IDS.includes(dockId) ? dockId : "top";
    layout.docks[targetDock].push(fid);
    saveLayout(layout);
    return fid;
  }

  function renameFolder(folderId, newName, opts) {
    const layout = getLayout();
    if (!layout.folders[folderId]) return layout;
    const clean = String(newName || "").trim().slice(0, 24);
    if (!clean) return layout;
    layout.customized = true;
    layout.folders[folderId].name = clean;
    const liveBtn = document.querySelector('.gsr-ts-folder-btn[data-ts-folder-id="' + folderId + '"]');
    if (liveBtn) {
      const lblSpan = liveBtn.querySelector(".gsr-ts-folder-lbl");
      if (lblSpan) lblSpan.textContent = "\uD83D\uDCC1 " + clean;
      liveBtn.title = clean + " (" + layout.folders[folderId].items.length + " tools)";
    }
    return saveLayout(layout, { skipDomApply: Boolean(opts && opts.inlineLive) });
  }

  function deleteFolder(folderId) {
    const layout = getLayout();
    const f = layout.folders[folderId];
    if (!f) return layout;
    layout.customized = true;
    delete layout.folders[folderId];
    removeEntryFromEverywhere(layout, folderId);
    return saveLayout(layout);
  }

  function getPlacedItemsSet(layout) {
    const s = new Set();
    DOCK_IDS.forEach((d) => {
      layout.docks[d].forEach((eid) => {
        if (ITEM_BY_ID[eid]) s.add(eid);
        else if (layout.folders[eid]) layout.folders[eid].items.forEach((ii) => s.add(ii));
      });
    });
    return s;
  }

  function computeSig(layout) {
    return JSON.stringify(layout) + "|edit=" + (editMode ? "1" : "0");
  }

  function injectStyles() {
    if (document.getElementById("gsrToolbarStudioStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrToolbarStudioStyles";
    st.textContent = `
      .topbar {
        height: auto !important;
        min-height: 52px !important;
        padding-top: 6px !important;
        padding-bottom: 6px !important;
      }
      .topbar .brand {
        flex: 0 0 auto !important;
        min-width: 215px !important;
        max-width: 340px !important;
        position: relative;
        z-index: 6;
        margin-right: 10px;
      }
      .topbar .top-actions {
        flex: 1 1 auto !important;
        min-width: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-end !important;
        gap: 6px !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        overflow-y: hidden !important;
        scrollbar-width: none;
      }
      .topbar .top-actions::-webkit-scrollbar { display: none; }
      body.gsr-toolbar-customized .topbar .top-actions {
        justify-content: flex-start !important;
      }

      /* Global WCAG Contrast Guard for ALL Module & Docked Buttons (Light & Dark) */
      .topbar button.btn,
      .topbar #gsrCompareTopBtn,
      .topbar #gsrPppBtn,
      .topbar #gsrGlobeToggleBtn,
      .topbar #gsrGlobeSpinBtn,
      .topbar #gsrCommuteBtn,
      .topbar #gsrStackFilterBtn,
      .topbar #gsrCalTopBtn,
      .topbar #gsrPriorityToggleBtn,
      .topbar #gsrGatesBtn,
      .gsr-dock-rail button,
      #gsrTsFolderPopover button {
        color: var(--gsr-text-primary, #f8fafc) !important;
        background-color: var(--gsr-bg-surface, #171726) !important;
        border: 1px solid var(--gsr-border-strong, rgba(167,139,250,0.34)) !important;
      }
      .topbar #gsrGlobeTopGroup,
      .gsr-dock-rail #gsrGlobeTopGroup,
      #gsrTsFolderPopover #gsrGlobeTopGroup {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        flex-shrink: 0;
      }
      .topbar #basemapGroup,
      .gsr-dock-rail #basemapGroup,
      #gsrTsFolderPopover #basemapGroup {
        background-color: var(--gsr-bg-input, #0f172a) !important;
        border: 1px solid var(--gsr-border-strong, rgba(167,139,250,0.34)) !important;
        flex-shrink: 0;
      }
      .topbar #basemapGroup .seg-btn,
      .gsr-dock-rail #basemapGroup .seg-btn,
      #gsrTsFolderPopover #basemapGroup .seg-btn {
        color: var(--gsr-text-secondary, #cbd5e1) !important;
        background-color: transparent !important;
        border-color: transparent !important;
      }
      .topbar #basemapGroup .seg-btn.active,
      .gsr-dock-rail #basemapGroup .seg-btn.active,
      #gsrTsFolderPopover #basemapGroup .seg-btn.active,
      .topbar #gsrGlobeToggleBtn.active,
      .gsr-dock-rail #gsrGlobeToggleBtn.active,
      .topbar #gsrPppBtn.active,
      .gsr-dock-rail #gsrPppBtn.active,
      .topbar #gsrCompareTopBtn.has-items,
      .gsr-dock-rail #gsrCompareTopBtn.has-items {
        background-color: var(--gsr-accent, #7c3aed) !important;
        color: var(--gsr-accent-on-fill, #ffffff) !important;
        border-color: var(--gsr-accent-border, #a78bfa) !important;
      }
      html[data-gsr-polarity="light"] .topbar button.btn,
      html[data-gsr-polarity="light"] .topbar #gsrCompareTopBtn,
      html[data-gsr-polarity="light"] .topbar #gsrPppBtn,
      html[data-gsr-polarity="light"] .topbar #gsrGlobeToggleBtn,
      html[data-gsr-polarity="light"] .topbar #gsrGlobeSpinBtn,
      html[data-gsr-polarity="light"] .topbar #gsrCommuteBtn,
      html[data-gsr-polarity="light"] .topbar #gsrStackFilterBtn,
      html[data-gsr-polarity="light"] .topbar #gsrCalTopBtn,
      html[data-gsr-polarity="light"] .topbar #gsrPriorityToggleBtn,
      html[data-gsr-polarity="light"] .topbar #gsrGatesBtn,
      html[data-gsr-polarity="light"] .gsr-dock-rail button,
      html[data-gsr-polarity="light"] #gsrTsFolderPopover button {
        color: #0f172a !important;
        background-color: #ffffff !important;
        border-color: rgba(15, 23, 42, 0.22) !important;
      }
      html[data-gsr-polarity="light"] .topbar #basemapGroup .seg-btn,
      html[data-gsr-polarity="light"] .gsr-dock-rail #basemapGroup .seg-btn,
      html[data-gsr-polarity="light"] #gsrTsFolderPopover #basemapGroup .seg-btn {
        color: #1e293b !important;
        background-color: transparent !important;
      }
      html[data-gsr-polarity="light"] .topbar #basemapGroup .seg-btn.active,
      html[data-gsr-polarity="light"] .gsr-dock-rail #basemapGroup .seg-btn.active,
      html[data-gsr-polarity="light"] #gsrTsFolderPopover #basemapGroup .seg-btn.active,
      html[data-gsr-polarity="light"] .topbar #gsrGlobeToggleBtn.active,
      html[data-gsr-polarity="light"] .gsr-dock-rail #gsrGlobeToggleBtn.active,
      html[data-gsr-polarity="light"] .topbar #gsrPppBtn.active,
      html[data-gsr-polarity="light"] .gsr-dock-rail #gsrPppBtn.active,
      html[data-gsr-polarity="light"] .topbar #gsrCompareTopBtn.has-items,
      html[data-gsr-polarity="light"] .gsr-dock-rail #gsrCompareTopBtn.has-items {
        background-color: var(--gsr-accent, #6d28d9) !important;
        color: #ffffff !important;
        border-color: var(--gsr-accent, #6d28d9) !important;
      }
      .topbar #gsrWinControls button,
      .topbar #gsrDisplaySettingsBtn {
        background-color: transparent !important;
        border-color: transparent !important;
      }
      .topbar #gsrDisplaySettingsBtn {
        width: 28px !important;
        height: 24px !important;
        padding: 0 !important;
        border-radius: 6px !important;
        font-size: 14px !important;
        line-height: 1 !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        color: var(--gsr-text-primary, #f8fafc) !important;
      }
      html[data-gsr-polarity="light"] .topbar #gsrDisplaySettingsBtn {
        color: #0f172a !important;
      }
      .topbar #gsrDisplaySettingsBtn:hover {
        background-color: var(--gsr-bg-surface) !important;
        border-color: var(--gsr-border-strong) !important;
      }

      /* 5 Dock Rails: Top 1 (.top-actions), Top 2, Left, Right, Bottom */
      .gsr-dock-rail {
        display: none;
        background-color: var(--gsr-bg-elevated, #12121e);
        background-image: var(--gsr-surface-overlay, none);
        border-color: var(--gsr-border-subtle, rgba(255,255,255,0.12));
        z-index: 640;
        flex-shrink: 0;
        gap: 6px;
        padding: 5px 12px;
      }
      .gsr-dock-rail.has-items,
      body.gsr-toolbar-editing .gsr-dock-rail {
        display: flex !important;
      }
      #gsrDockTop2 {
        flex-direction: row;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-start;
        min-height: 36px;
        border-bottom: 1px solid var(--gsr-border-subtle);
      }
      #gsrDockLeft, #gsrDockRight {
        flex-direction: column;
        align-items: stretch;
        width: 82px;
        padding: 6px 5px;
        overflow-y: auto;
        overflow-x: hidden;
        z-index: 900;
      }
      #gsrDockLeft  { border-right: 1px solid var(--gsr-border-subtle); order: -5; }
      #gsrDockRight { border-left: 1px solid var(--gsr-border-subtle);  order: 50; }
      #gsrDockBottom {
        flex-direction: row;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-start;
        border-top: 1px solid var(--gsr-border-subtle);
      }

      .gsr-dock-vertical > button,
      .gsr-dock-vertical > .gsr-ts-folder-btn,
      .gsr-dock-vertical > .seg-group,
      .gsr-dock-vertical > #gsrGlobeTopGroup {
        width: 100% !important;
        max-width: 100% !important;
        white-space: normal !important;
        text-align: center !important;
        font-size: 10px !important;
        line-height: 1.2 !important;
        padding: 6px 4px !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 3px !important;
        margin: 0 !important;
      }
      .gsr-dock-vertical > .seg-group,
      .gsr-dock-vertical > #gsrGlobeTopGroup {
        padding: 3px !important;
        gap: 2px !important;
      }
      .gsr-dock-vertical > .seg-group .seg-btn,
      .gsr-dock-vertical > #gsrGlobeTopGroup button {
        width: 100% !important;
        font-size: 9.5px !important;
        padding: 3px 2px !important;
      }

      .gsr-ts-folder-btn {
        display: inline-flex; align-items: center; gap: 5px;
        padding: 5px 9px; border-radius: 7px; cursor: pointer;
        font-size: 11px; font-weight: 800;
        background-color: var(--gsr-bg-surface, #171726);
        border: 1px solid var(--gsr-accent-border, rgba(167,139,250,0.42));
        color: var(--gsr-text-primary, #f8fafc);
        white-space: nowrap; flex-shrink: 0;
      }
      .gsr-ts-folder-btn:hover, .gsr-ts-folder-btn.open {
        background-color: var(--gsr-accent-soft, rgba(124,58,237,0.22)) !important;
      }
      .gsr-ts-folder-cnt {
        font-size: 9.5px; opacity: 0.85; padding: 0 5px; border-radius: 999px;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border);
      }
      #gsrTsFolderPopover {
        position: fixed; z-index: 10550; display: none;
        min-width: 210px; max-width: 300px; padding: 9px;
        border-radius: 10px;
        background-color: var(--gsr-bg-modal, #12121e);
        background-image: var(--gsr-surface-overlay, none);
        border: 1.5px solid var(--gsr-border-strong, rgba(167,139,250,0.45));
        box-shadow: var(--gsr-shadow-modal, 0 14px 32px rgba(0,0,0,0.5));
        color: var(--gsr-text-primary, #f8fafc);
        flex-direction: column; gap: 6px;
      }
      #gsrTsFolderPopover.open { display: flex; }
      .gsr-ts-folder-pop-hdr {
        display: flex; align-items: center; justify-content: space-between; gap: 6px;
        font-size: 10.5px; font-weight: 800; color: var(--gsr-text-muted);
        text-transform: uppercase; letter-spacing: 0.05em;
        padding-bottom: 5px; border-bottom: 1px solid var(--gsr-border-subtle);
      }
      .gsr-ts-folder-pop-list { display: flex; flex-direction: column; gap: 5px; }
      .gsr-ts-folder-pop-list > button,
      .gsr-ts-folder-pop-list > .seg-group,
      .gsr-ts-folder-pop-list > #gsrGlobeTopGroup {
        width: 100% !important; justify-content: flex-start !important;
      }
      #gsrTsHiddenPool { display: none !important; }

      body.gsr-toolbar-editing .gsr-dock-rail,
      body.gsr-toolbar-editing .topbar .top-actions {
        outline: 1.5px dashed var(--gsr-accent-border, rgba(167,139,250,0.65));
        outline-offset: -2px;
        min-height: 36px;
        min-width: 68px;
      }
      body.gsr-toolbar-editing .gsr-ts-drop-over {
        background-color: var(--gsr-accent-soft, rgba(124,58,237,0.22)) !important;
        outline: 2px solid var(--gsr-accent, #7c3aed) !important;
      }
      body.gsr-toolbar-editing [data-ts-draggable="1"] {
        cursor: grab !important;
        outline: 1px dashed rgba(34, 211, 238, 0.78) !important;
        outline-offset: 1px;
      }
      body.gsr-toolbar-editing [data-ts-draggable="1"]:active { cursor: grabbing !important; }
      .gsr-dock-empty-hint {
        display: none; font-size: 10px; font-weight: 700; text-align: center;
        color: var(--gsr-text-muted); padding: 4px 6px; pointer-events: none;
      }
      body.gsr-toolbar-editing .gsr-dock-rail:not(.has-items) .gsr-dock-empty-hint { display: block; }

      #gsrToolbarStudioPanel {
        position: fixed;
        bottom: 52px; left: 50%; transform: translateX(-50%);
        z-index: 10620; width: min(760px, 92vw);
        background-color: var(--gsr-bg-modal, #12121e);
        background-image: var(--gsr-surface-overlay, none);
        border: 1.5px solid var(--gsr-accent-border, #a78bfa);
        border-radius: 13px; box-shadow: var(--gsr-shadow-modal, 0 18px 42px rgba(0,0,0,0.55));
        color: var(--gsr-text-primary, #f8fafc);
        display: none; flex-direction: column; overflow: hidden;
      }
      #gsrToolbarStudioPanel.open { display: flex; }
      #gsrToolbarStudioPanel.positioned { bottom: auto !important; transform: none !important; }
      .gsr-ts-hdr {
        padding: 9px 13px; background: var(--gsr-bg-elevated);
        border-bottom: 1px solid var(--gsr-border-subtle);
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
        cursor: move; user-select: none;
      }
      .gsr-ts-grip {
        display: inline-flex; align-items: center; gap: 6px;
        font-size: 12.5px; font-weight: 800; color: var(--gsr-text-primary);
      }
      .gsr-ts-grip-dots { opacity: 0.65; letter-spacing: -1px; font-size: 13px; }
      .gsr-ts-body {
        padding: 10px 13px; display: flex; flex-direction: column; gap: 9px;
        max-height: 44vh; overflow-y: auto;
      }
      .gsr-ts-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
      .gsr-ts-chip {
        display: inline-flex; align-items: center; gap: 4px;
        padding: 4px 7px; border-radius: 7px; font-size: 11px; font-weight: 700;
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-border-strong);
        color: var(--gsr-text-primary); cursor: grab;
      }
      .gsr-ts-btn {
        padding: 4px 9px; border-radius: 7px; font-size: 11px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-border-strong); background: var(--gsr-bg-surface); color: var(--gsr-text-primary);
      }
      .gsr-ts-btn.primary {
        background-color: var(--gsr-accent, #7c3aed);
        background-image: linear-gradient(135deg, var(--gsr-accent, #7c3aed), var(--gsr-accent-2, #22d3ee));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill, #ffffff);
      }
      .gsr-ts-btn:hover { border-color: var(--gsr-accent-border); }
      .gsr-ts-input, .gsr-ts-select {
        padding: 4px 7px; border-radius: 6px; font-size: 11px; font-weight: 700;
        background: var(--gsr-bg-input, rgba(255,255,255,0.06));
        color: var(--gsr-text-primary);
        border: 1px solid var(--gsr-border-strong);
        outline: none;
      }
      .gsr-ts-input:focus, .gsr-ts-select:focus { border-color: var(--gsr-accent-border); }
      .gsr-ts-folder-edit-card {
        display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
        padding: 6px 8px; border-radius: 8px; width: 100%;
        background: var(--gsr-bg-surface); border: 1px dashed var(--gsr-accent-border);
        font-size: 11px;
      }
      .gsr-ts-fitem-pill {
        display: inline-flex; align-items: center; gap: 4px;
        padding: 2px 6px; border-radius: 999px; font-size: 10px; font-weight: 700;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border);
        color: var(--gsr-text-primary);
      }
      .gsr-ts-fitem-x {
        border: 0; background: transparent; color: inherit; cursor: pointer;
        font-size: 11px; font-weight: 800; padding: 0 2px; opacity: 0.75;
      }
      .gsr-ts-fitem-x:hover { opacity: 1; }
      #gsrToolbarEditTopBtn { padding: 4px 8px; font-size: 11px; font-weight: 800; flex-shrink: 0; }
      #gsrToolbarEditTopBtn.editing-active {
        background-color: var(--gsr-accent, #7c3aed) !important;
        color: var(--gsr-accent-on-fill, #ffffff) !important;
        border-color: var(--gsr-accent-border) !important;
      }
    `;
    document.head.appendChild(st);
  }

  function ensureDockContainers() {
    injectStyles();
    const workspace = document.querySelector(".workspace");
    const appShell = document.querySelector(".app-shell") || document.body;

    if (appShell && !document.getElementById("gsrDockTop2")) {
      const top2 = document.createElement("div");
      top2.id = "gsrDockTop2";
      top2.className = "gsr-dock-rail gsr-dock-horizontal hide-widget";
      top2.setAttribute("data-ts-dock", "top2");
      top2.innerHTML = '<div class="gsr-dock-empty-hint">Drop tools here for Top Row 2 (Secondary Header)</div>';
      if (workspace && workspace.parentNode === appShell) {
        appShell.insertBefore(top2, workspace);
      } else {
        appShell.appendChild(top2);
      }
      bindDropZone(top2, "top2");
    }

    if (workspace && !document.getElementById("gsrDockLeft")) {
      const left = document.createElement("aside");
      left.id = "gsrDockLeft";
      left.className = "gsr-dock-rail gsr-dock-vertical hide-widget";
      left.setAttribute("data-ts-dock", "left");
      left.innerHTML = '<div class="gsr-dock-empty-hint">Drop here<br>Left Rail</div>';
      workspace.insertBefore(left, workspace.firstChild);
      bindDropZone(left, "left");
    }
    if (workspace && !document.getElementById("gsrDockRight")) {
      const right = document.createElement("aside");
      right.id = "gsrDockRight";
      right.className = "gsr-dock-rail gsr-dock-vertical hide-widget";
      right.setAttribute("data-ts-dock", "right");
      right.innerHTML = '<div class="gsr-dock-empty-hint">Drop here<br>Right Rail</div>';
      workspace.appendChild(right);
      bindDropZone(right, "right");
    }
    if (appShell && !document.getElementById("gsrDockBottom")) {
      const bottom = document.createElement("div");
      bottom.id = "gsrDockBottom";
      bottom.className = "gsr-dock-rail gsr-dock-horizontal hide-widget";
      bottom.setAttribute("data-ts-dock", "bottom");
      bottom.innerHTML = '<div class="gsr-dock-empty-hint">Drop tools here for Bottom Bar</div>';
      appShell.appendChild(bottom);
      bindDropZone(bottom, "bottom");
    }
    const topHost = document.querySelector(".topbar .top-actions");
    if (topHost && !topHost.dataset.tsDropBound) {
      topHost.dataset.tsDropBound = "1";
      topHost.setAttribute("data-ts-dock", "top");
      bindDropZone(topHost, "top");
    }
    if (!document.getElementById("gsrTsHiddenPool")) {
      const pool = document.createElement("div");
      pool.id = "gsrTsHiddenPool";
      document.body.appendChild(pool);
    }
    if (!document.getElementById("gsrTsFolderPopover")) {
      const pop = document.createElement("div");
      pop.id = "gsrTsFolderPopover";
      document.body.appendChild(pop);
    }
  }

  function bindDropZone(el, dockId) {
    el.addEventListener("dragover", (ev) => {
      if (!editMode || !dragPayload) return;
      ev.preventDefault();
      el.classList.add("gsr-ts-drop-over");
    });
    el.addEventListener("dragleave", () => { el.classList.remove("gsr-ts-drop-over"); });
    el.addEventListener("drop", (ev) => {
      el.classList.remove("gsr-ts-drop-over");
      if (!editMode || !dragPayload) return;
      ev.preventDefault();
      ev.stopPropagation();
      const entryId = dragPayload.id;
      dragPayload = null;
      moveEntryToDock(entryId, dockId);
    });
  }

  function makeDraggable(el, entryId, kind) {
    if (!el) return;
    el.setAttribute("data-ts-draggable", "1");
    el.setAttribute("data-ts-entry", entryId);
    el.draggable = editMode;
    if (!el.dataset.tsDragBound) {
      el.dataset.tsDragBound = "1";
      el.addEventListener("dragstart", (ev) => {
        if (!editMode) { ev.preventDefault(); return; }
        dragPayload = { id: entryId, kind: kind };
        try { ev.dataTransfer.setData("text/plain", entryId); } catch (_) {}
      });
      el.addEventListener("dragend", () => {
        dragPayload = null;
        document.querySelectorAll(".gsr-ts-drop-over").forEach((x) => x.classList.remove("gsr-ts-drop-over"));
      });
      el.addEventListener("dragover", (ev) => {
        if (!editMode || !dragPayload || dragPayload.id === entryId) return;
        ev.preventDefault();
        el.classList.add("gsr-ts-drop-over");
      });
      el.addEventListener("dragleave", () => { el.classList.remove("gsr-ts-drop-over"); });
      el.addEventListener("drop", (ev) => {
        el.classList.remove("gsr-ts-drop-over");
        if (!editMode || !dragPayload || dragPayload.id === entryId) return;
        ev.preventDefault();
        ev.stopPropagation();
        const draggedId = dragPayload.id;
        dragPayload = null;
        if (kind === "folder" && ITEM_BY_ID[draggedId]) {
          moveItemToFolder(draggedId, entryId);
          return;
        }
        const dockEl = el.closest("[data-ts-dock]");
        const dockId = dockEl ? dockEl.getAttribute("data-ts-dock") : "top";
        const layout = getLayout();
        const idx = layout.docks[dockId] ? layout.docks[dockId].indexOf(entryId) : -1;
        moveEntryToDock(draggedId, dockId, idx >= 0 ? idx : undefined);
      });
    }
  }

  function closeFolderPopover() {
    const pop = document.getElementById("gsrTsFolderPopover");
    if (pop) {
      const pool = document.getElementById("gsrTsHiddenPool");
      if (pool) {
        pop.querySelectorAll("[data-ts-entry]").forEach((node) => pool.appendChild(node));
      }
      pop.classList.remove("open");
    }
    document.querySelectorAll(".gsr-ts-folder-btn.open").forEach((b) => b.classList.remove("open"));
    openFolderId = null;
  }

  function toggleFolderPopover(folderId, anchorBtn) {
    if (openFolderId === folderId) { closeFolderPopover(); return; }
    closeFolderPopover();
    const layout = getLayout();
    const folder = layout.folders[folderId];
    if (!folder) return;

    const pop = document.getElementById("gsrTsFolderPopover");
    if (!pop) return;
    pop.innerHTML =
      '<div class="gsr-ts-folder-pop-hdr">' +
        "<span>" + esc(folder.name) + "</span>" +
        '<span style="font-size:9.5px;opacity:0.75">' + folder.items.length + " item(s)</span>" +
      "</div>" +
      '<div class="gsr-ts-folder-pop-list" id="gsrTsFolderPopList"></div>';
    const listEl = pop.querySelector("#gsrTsFolderPopList");
    if (!folder.items.length) {
      listEl.innerHTML = '<div style="font-size:11px;color:var(--gsr-text-muted);padding:4px 2px">Empty folder -- click \u270e Edit to add tools.</div>';
    } else {
      folder.items.forEach((iid) => {
        const node = resolveItemEl(iid);
        if (node) {
          clearHiddenFlags(node);
          makeDraggable(node, iid, "item");
          listEl.appendChild(node);
        }
      });
    }

    pop.classList.add("open");
    if (anchorBtn) {
      anchorBtn.classList.add("open");
      const r = anchorBtn.getBoundingClientRect();
      const pw = Math.min(300, pop.offsetWidth || 220);
      const left = Math.max(8, Math.min(window.innerWidth - pw - 8, r.left));
      const top = (r.bottom + 190 > window.innerHeight) ? Math.max(8, r.top - 170) : (r.bottom + 6);
      pop.style.left = left + "px";
      pop.style.top = top + "px";
    }
    openFolderId = folderId;
  }

  function syncEditBtnVisual() {
    const btn = document.getElementById("gsrToolbarEditTopBtn");
    if (!btn) return;
    btn.classList.toggle("editing-active", editMode);
    btn.textContent = editMode ? "\u2713 Done" : "\u270e Edit";
  }

  function applyLayout(providedLayout, opts) {
    if (isApplying) return;
    const options = (opts && typeof opts === "object") ? opts : {};
    ensureDockContainers();
    const layout = providedLayout ? normalizeLayout(providedLayout) : getLayout();
    const active = Boolean(layout.customized || editMode);

    document.body.classList.toggle("gsr-toolbar-customized", active);
    syncEditBtnVisual();

    if (!active) {
      lastAppliedSig = "";
      ["gsrDockTop2", "gsrDockLeft", "gsrDockRight", "gsrDockBottom"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.classList.remove("has-items");
      });
      document.querySelectorAll(".gsr-ts-folder-btn").forEach((b) => b.remove());
      return;
    }

    const sig = computeSig(layout);
    if (!options.force && sig === lastAppliedSig) {
      if (editMode && !options.skipPanelRerender) renderStudioPanel(layout);
      return;
    }

    isApplying = true;
    try {
      lastAppliedSig = sig;
      closeFolderPopover();

      const dockEls = {
        top: document.querySelector(".topbar .top-actions") || document.querySelector(".topbar"),
        top2: document.getElementById("gsrDockTop2"),
        left: document.getElementById("gsrDockLeft"),
        right: document.getElementById("gsrDockRight"),
        bottom: document.getElementById("gsrDockBottom")
      };
      const pool = document.getElementById("gsrTsHiddenPool");

      document.querySelectorAll(".gsr-ts-folder-btn").forEach((b) => b.remove());

      const placedItems = getPlacedItemsSet(layout);
      ITEM_CATALOG.forEach((spec) => {
        const node = resolveItemEl(spec.id);
        if (!node) return;
        makeDraggable(node, spec.id, "item");
        if (!placedItems.has(spec.id) && pool) {
          node.classList.add("gsr-ws-hidden");
          pool.appendChild(node);
        }
      });

      Object.keys(layout.folders).forEach((fid) => {
        layout.folders[fid].items.forEach((iid) => {
          const node = resolveItemEl(iid);
          if (node && pool) {
            clearHiddenFlags(node);
            pool.appendChild(node);
          }
        });
      });

      DOCK_IDS.forEach((did) => {
        const container = dockEls[did];
        if (!container) return;
        let count = 0;
        layout.docks[did].forEach((eid) => {
          if (ITEM_BY_ID[eid]) {
            const node = resolveItemEl(eid);
            if (node) {
              clearHiddenFlags(node);
              makeDraggable(node, eid, "item");
              container.appendChild(node);
              count++;
            }
          } else if (layout.folders[eid]) {
            const f = layout.folders[eid];
            const fb = document.createElement("button");
            fb.type = "button";
            fb.className = "gsr-ts-folder-btn hide-widget";
            fb.setAttribute("data-ts-folder-id", f.id);
            fb.title = f.name + " (" + f.items.length + " tools)";
            fb.innerHTML =
              '<span class="gsr-ts-folder-lbl">\uD83D\uDCC1 ' + esc(f.name) + "</span>" +
              '<span class="gsr-ts-folder-cnt">' + f.items.length + "</span>";
            fb.onclick = (ev) => {
              ev.stopPropagation();
              if (editMode) return;
              toggleFolderPopover(f.id, fb);
            };
            makeDraggable(fb, f.id, "folder");
            container.appendChild(fb);
            count++;
          }
        });
        if (did !== "top") {
          container.classList.toggle("has-items", count > 0);
        }
      });

      const editBtn = document.getElementById("gsrToolbarEditTopBtn");
      if (editBtn && dockEls.top) {
        dockEls.top.appendChild(editBtn);
      }

      if (editMode && !options.skipPanelRerender) renderStudioPanel(layout);

      if (window.GSRStability && typeof window.GSRStability.invalidateMap === "function") {
        setTimeout(() => window.GSRStability.invalidateMap(false), 60);
      }
    } finally {
      isApplying = false;
    }
  }

  function applyPanelPosition(panel) {
    if (!panel || !panelPos) return;
    const pw = panel.offsetWidth || 680;
    const ph = panel.offsetHeight || 260;
    const maxL = Math.max(8, window.innerWidth - pw - 8);
    const maxT = Math.max(8, window.innerHeight - ph - 8);
    const clampedL = Math.max(8, Math.min(maxL, panelPos.left));
    const clampedT = Math.max(8, Math.min(maxT, panelPos.top));
    panel.classList.add("positioned");
    panel.style.left = clampedL + "px";
    panel.style.top = clampedT + "px";
  }

  function bindPanelDrag(panel) {
    const hdr = panel.querySelector(".gsr-ts-hdr");
    if (!hdr || hdr.dataset.tsPanelDragBound) return;
    hdr.dataset.tsPanelDragBound = "1";
    hdr.addEventListener("mousedown", (ev) => {
      if (ev.button !== 0) return;
      if (ev.target && ev.target.closest && ev.target.closest("button, input, select, a")) return;
      ev.preventDefault();
      const rect = panel.getBoundingClientRect();
      panelPos = { left: rect.left, top: rect.top };
      applyPanelPosition(panel);
      const startX = ev.clientX;
      const startY = ev.clientY;
      const origL = rect.left;
      const origT = rect.top;

      const onMove = (mev) => {
        panelPos = {
          left: origL + (mev.clientX - startX),
          top: origT + (mev.clientY - startY)
        };
        applyPanelPosition(panel);
      };
      const onUp = () => {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
      };
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    });
  }

  function renderStudioPanel(providedLayout) {
    let panel = document.getElementById("gsrToolbarStudioPanel");
    if (!panel) {
      panel = document.createElement("div");
      panel.id = "gsrToolbarStudioPanel";
      document.body.appendChild(panel);
    }
    if (!editMode) { panel.classList.remove("open"); return; }

    const layout = providedLayout || getLayout();
    const placed = getPlacedItemsSet(layout);
    const unplaced = ITEM_CATALOG.filter((it) => !placed.has(it.id));

    const presetsHtml = Object.keys(STUDIO_PRESETS).map((pk) =>
      '<button type="button" class="gsr-ts-btn" data-ts-preset="' + esc(pk) + '">' + esc(STUDIO_PRESETS[pk].name) + "</button>"
    ).join("");

    const foldersHtml = Object.keys(layout.folders).length
      ? Object.keys(layout.folders).map((fid) => {
          const f = layout.folders[fid];
          const curDock = findFolderDock(layout, fid);
          const itemPills = f.items.map((iid) => {
            const meta = ITEM_BY_ID[iid];
            return (
              '<span class="gsr-ts-fitem-pill">' +
                esc(meta ? meta.label : iid) +
                '<button type="button" class="gsr-ts-fitem-x" data-ts-frem-item="' + esc(iid) + '" data-ts-frem-fid="' + esc(fid) + '" title="Remove from folder">\u00d7</button>' +
              "</span>"
            );
          }).join("");
          const addOpts = ITEM_CATALOG.filter((it) => !f.items.includes(it.id))
            .map((it) => '<option value="' + esc(it.id) + '">' + esc(it.label) + "</option>")
            .join("");
          return (
            '<div class="gsr-ts-folder-edit-card" data-ts-folder-drop="' + esc(fid) + '">' +
              '<span>\uD83D\uDCC1</span>' +
              '<input type="text" class="gsr-ts-input gsr-ts-folder-rename" data-ts-rename-fid="' + esc(fid) + '" value="' + esc(f.name) + '" maxlength="24" style="width:128px" aria-label="Rename folder" />' +
              '<select class="gsr-ts-select" data-ts-fdock-fid="' + esc(fid) + '" aria-label="Folder dock">' +
                DOCK_IDS.map((d) => '<option value="' + d + '"' + (curDock === d ? " selected" : "") + ">" + DOCK_LABELS[d] + "</option>").join("") +
              "</select>" +
              '<select class="gsr-ts-select" data-ts-fadd-fid="' + esc(fid) + '" aria-label="Add tool to folder">' +
                '<option value="">+ Add tool\u2026</option>' + addOpts +
              "</select>" +
              itemPills +
              '<button type="button" class="gsr-ts-btn" style="margin-left:auto;padding:2px 7px;font-size:10px" data-ts-del-folder="' + esc(fid) + '" title="Delete folder">Delete</button>' +
            "</div>"
          );
        }).join("")
      : '<span style="font-size:10.5px;color:var(--gsr-text-muted)">No custom folders yet. Type a name and click <b>+ New Folder</b> to group tools.</span>';

    const trayHtml = unplaced.length
      ? unplaced.map((it) =>
          '<div class="gsr-ts-chip" draggable="true" data-ts-tray-id="' + esc(it.id) + '">' +
            '<span>\u2630 ' + esc(it.label) + "</span>" +
            '<button type="button" class="gsr-ts-btn" style="padding:1px 5px;font-size:9.5px" data-ts-quick-dock="' + esc(it.id) + '" data-dock="top">+Top1</button>' +
            '<button type="button" class="gsr-ts-btn" style="padding:1px 5px;font-size:9.5px" data-ts-quick-dock="' + esc(it.id) + '" data-dock="top2">+Top2</button>' +
            '<button type="button" class="gsr-ts-btn" style="padding:1px 5px;font-size:9.5px" data-ts-quick-dock="' + esc(it.id) + '" data-dock="left">+Left</button>' +
          "</div>"
        ).join("")
      : '<span style="font-size:10.5px;color:var(--gsr-text-muted)">All tools placed on docks! Drag any button here to hide it.</span>';

    panel.innerHTML =
      '<div class="gsr-ts-hdr" title="Drag to move Customize Toolbar panel">' +
        '<div class="gsr-ts-grip">' +
          '<span class="gsr-ts-grip-dots">\u22ee\u22ee</span>' +
          '<span>Customize Toolbar &amp; Docks (5 Rails)</span>' +
        "</div>" +
        '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">' +
          '<input type="text" id="gsrTsNewFolderName" class="gsr-ts-input" placeholder="Folder name\u2026" maxlength="24" style="width:118px" />' +
          '<button type="button" class="gsr-ts-btn" id="gsrTsNewFolderBtn">+ New Folder</button>' +
          '<button type="button" class="gsr-ts-btn" id="gsrTsResetBtn">Reset Default</button>' +
          '<button type="button" class="gsr-ts-btn primary" id="gsrTsDoneBtn">Done</button>' +
        "</div>" +
      "</div>" +
      '<div class="gsr-ts-body">' +
        '<div class="gsr-ts-row"><span style="font-size:10.5px;font-weight:800;color:var(--gsr-text-muted);text-transform:uppercase">Presets:</span>' + presetsHtml + "</div>" +
        '<div class="gsr-ts-row" style="flex-direction:column;align-items:stretch">' +
          '<span style="font-size:10.5px;font-weight:800;color:var(--gsr-text-muted);text-transform:uppercase">Custom Folders (Rename Inline, Assign Dock, or Drop Tools):</span>' +
          foldersHtml +
        "</div>" +
        '<div class="gsr-ts-row" id="gsrTsTrayDrop" style="padding:6px 8px;border-radius:8px;border:1px dashed var(--gsr-border-strong);min-height:36px">' +
          '<span style="font-size:10.5px;font-weight:800;color:var(--gsr-text-muted);text-transform:uppercase;margin-right:4px">Available Tray:</span>' + trayHtml +
        "</div>" +
      "</div>";

    panel.classList.add("open");
    applyPanelPosition(panel);
    bindPanelDrag(panel);

    panel.querySelector("#gsrTsDoneBtn").onclick = () => setEditMode(false);
    panel.querySelector("#gsrTsResetBtn").onclick = () => resetLayout();

    const nfInput = panel.querySelector("#gsrTsNewFolderName");
    const doCreateFolder = () => {
      const typed = nfInput ? nfInput.value.trim() : "";
      const fallback = "Folder " + (Object.keys(getLayout().folders).length + 1);
      createFolder(typed || fallback, "top");
    };
    panel.querySelector("#gsrTsNewFolderBtn").onclick = doCreateFolder;
    if (nfInput) {
      nfInput.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") { ev.preventDefault(); doCreateFolder(); }
      });
    }

    panel.querySelectorAll("[data-ts-rename-fid]").forEach((inp) => {
      const fid = inp.getAttribute("data-ts-rename-fid");
      inp.addEventListener("input", () => {
        const val = inp.value.trim();
        if (val) renameFolder(fid, val, { inlineLive: true });
      });
      inp.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") { ev.preventDefault(); inp.blur(); }
      });
    });

    panel.querySelectorAll("[data-ts-fdock-fid]").forEach((sel) => {
      sel.onchange = () => moveEntryToDock(sel.getAttribute("data-ts-fdock-fid"), sel.value);
    });
    panel.querySelectorAll("[data-ts-fadd-fid]").forEach((sel) => {
      sel.onchange = () => {
        if (!sel.value) return;
        moveItemToFolder(sel.value, sel.getAttribute("data-ts-fadd-fid"));
      };
    });
    panel.querySelectorAll("[data-ts-frem-item]").forEach((btn) => {
      btn.onclick = () => removeItemFromFolder(btn.getAttribute("data-ts-frem-item"), btn.getAttribute("data-ts-frem-fid"));
    });

    panel.querySelectorAll("[data-ts-preset]").forEach((b) => {
      b.onclick = () => applyPreset(b.getAttribute("data-ts-preset"));
    });
    panel.querySelectorAll("[data-ts-del-folder]").forEach((b) => {
      b.onclick = () => deleteFolder(b.getAttribute("data-ts-del-folder"));
    });
    panel.querySelectorAll("[data-ts-quick-dock]").forEach((b) => {
      b.onclick = () => moveEntryToDock(b.getAttribute("data-ts-quick-dock"), b.getAttribute("data-dock") || "top");
    });
    panel.querySelectorAll("[data-ts-tray-id]").forEach((chip) => {
      const iid = chip.getAttribute("data-ts-tray-id");
      chip.addEventListener("dragstart", (ev) => {
        dragPayload = { id: iid, kind: "item" };
        try { ev.dataTransfer.setData("text/plain", iid); } catch (_) {}
      });
    });
    panel.querySelectorAll("[data-ts-folder-drop]").forEach((card) => {
      const fid = card.getAttribute("data-ts-folder-drop");
      card.addEventListener("dragover", (ev) => {
        if (!dragPayload || !ITEM_BY_ID[dragPayload.id]) return;
        ev.preventDefault();
        card.classList.add("gsr-ts-drop-over");
      });
      card.addEventListener("dragleave", () => card.classList.remove("gsr-ts-drop-over"));
      card.addEventListener("drop", (ev) => {
        card.classList.remove("gsr-ts-drop-over");
        if (!dragPayload || !ITEM_BY_ID[dragPayload.id]) return;
        ev.preventDefault();
        const iid = dragPayload.id;
        dragPayload = null;
        moveItemToFolder(iid, fid);
      });
    });
    const trayDrop = panel.querySelector("#gsrTsTrayDrop");
    if (trayDrop) {
      trayDrop.addEventListener("dragover", (ev) => {
        if (!dragPayload) return;
        ev.preventDefault();
        trayDrop.classList.add("gsr-ts-drop-over");
      });
      trayDrop.addEventListener("dragleave", () => trayDrop.classList.remove("gsr-ts-drop-over"));
      trayDrop.addEventListener("drop", (ev) => {
        trayDrop.classList.remove("gsr-ts-drop-over");
        if (!dragPayload) return;
        ev.preventDefault();
        const eid = dragPayload.id;
        dragPayload = null;
        removeItemToTray(eid);
      });
    }
  }

  function setEditMode(enabled) {
    editMode = Boolean(enabled);
    document.body.classList.toggle("gsr-toolbar-editing", editMode);
    syncEditBtnVisual();
    if (editMode) {
      const cur = getLayout();
      if (!cur.customized) { cur.customized = true; saveLayout(cur); }
      else applyLayout(cur, { force: true });
      renderStudioPanel();
    } else {
      const panel = document.getElementById("gsrToolbarStudioPanel");
      if (panel) panel.classList.remove("open");
      document.querySelectorAll("[data-ts-draggable]").forEach((el) => { el.draggable = false; });
      lastAppliedSig = computeSig(getLayout());
      if (window.GSRStability && typeof window.GSRStability.invalidateMap === "function") {
        setTimeout(() => window.GSRStability.invalidateMap(false), 60);
      }
    }
    return editMode;
  }

  function toggleEditMode() { return setEditMode(!editMode); }

  function scheduleApply() {
    if (applyTimer) clearTimeout(applyTimer);
    applyTimer = setTimeout(() => applyLayout(), 160);
  }

  document.addEventListener("click", (ev) => {
    if (!editMode) return;
    const t = ev.target;
    if (!t || !t.closest) return;
    if (
      t.closest("#gsrToolbarStudioPanel") ||
      t.closest("#gsrToolbarEditTopBtn") ||
      t.closest("#gsrDisplaySettingsBtn") ||
      t.closest("#gsrWinControls")
    ) return;
    if (t.closest('[data-ts-draggable="1"]')) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }, true);

  document.addEventListener("click", (ev) => {
    if (!openFolderId) return;
    const pop = document.getElementById("gsrTsFolderPopover");
    if (pop && pop.contains(ev.target)) {
      const btn = ev.target && ev.target.closest && ev.target.closest("button");
      if (btn && !btn.closest("#basemapGroup") && !btn.closest("#gsrGlobeTopGroup")) {
        setTimeout(() => closeFolderPopover(), 40);
      }
      return;
    }
    if (ev.target && ev.target.closest && ev.target.closest(".gsr-ts-folder-btn")) return;
    closeFolderPopover();
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (openFolderId) closeFolderPopover();
      else if (editMode) setEditMode(false);
    }
  });

  window.addEventListener("gsr-store-hydrated", scheduleApply);
  document.addEventListener("DOMContentLoaded", () => {
    ensureDockContainers();
    setTimeout(() => applyLayout(), 380);
  });

  window.GSRToolbarStudio = {
    STORE_KEY: STORE_KEY,
    DOCK_IDS: DOCK_IDS,
    ITEM_CATALOG: ITEM_CATALOG,
    STUDIO_PRESETS: STUDIO_PRESETS,
    getLayout: getLayout,
    saveLayout: saveLayout,
    resetLayout: resetLayout,
    applyPreset: applyPreset,
    applyLayout: applyLayout,
    moveEntryToDock: moveEntryToDock,
    moveItemToFolder: moveItemToFolder,
    removeItemFromFolder: removeItemFromFolder,
    removeItemToTray: removeItemToTray,
    createFolder: createFolder,
    renameFolder: renameFolder,
    deleteFolder: deleteFolder,
    setEditMode: setEditMode,
    toggleEditMode: toggleEditMode,
    isEditMode: () => editMode,
    isCustomized: isCustomized
  };
})();
