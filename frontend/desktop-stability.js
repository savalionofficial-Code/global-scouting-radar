/* ============================================================================
 * Global Scouting Radar -- Phase A Desktop Stability & Responsive Topbar
 * ============================================================================
 * 1. Leaflet ResizeObserver + maximize recovery (`map.invalidateSize()`) so
 *    Esri basemap tiles never blank out when resizing or maximizing the window.
 * 2. Universal Modal Z-Index Layering (`10050`) so Coverage & Health or Map Key
 *    never bleed over Pipeline CRM, Comparator, Prep Dossier, or Market Intel.
 * 3. Responsive `.topbar` Overflow Manager (`Tools (N)`) that moves live
 *    buttons (preserving all event listeners & dynamic counts like Pipeline (1))
 *    into a clean dropdown whenever the desktop window narrows.
 * ============================================================================ */
(function () {
  "use strict";

  const state = {
    resizeBound: false,
    resizeTimer: null,
    topbarBound: false,
    topbarTimer: null,
    managedButtons: [],
    overflowOpen: false,
    tileWatchBound: false
  };

  function injectStabilityStyles() {
    if (document.getElementById("gsrDesktopStabilityStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrDesktopStabilityStyles";
    style.textContent = `
      /* Unify ALL modal backdrops above Coverage & Health / Map Key / Leaflet panes */
      .gsr-modal-bd,
      #gsrDossierBackdrop,
      #gsrTelemetryBackdrop,
      #gsrCrmBackdrop,
      #gsrCompareBackdrop,
      #gsrDecisionBackdrop,
      #gsrCvBackdrop,
      #gsrHealthBackdrop,
      #gsrPppBackdrop,
      .gsr-crm-backdrop,
      .gsr-compare-backdrop,
      .gsr-health-backdrop,
      .modal-backdrop,
      [id$="Backdrop"].open,
      [id$="ModalBackdrop"].open {
        z-index: 10050 !important;
      }

      /* Keep Coverage & Health pill cleanly below modals */
      #gsrHealthPill,
      .gsr-health-pill,
      #coverageHealthBtn,
      .coverage-health-pill {
        z-index: 820 !important;
      }

      /* Prevent clipped overflow on desktop topbar & tighten excess flex spacing */
      @media (min-width: 901px) {
        .topbar {
          display: flex !important;
          align-items: center !important;
          flex-wrap: nowrap !important;
          gap: 6px !important;
          overflow: visible !important;
        }
        .topbar > button,
        .topbar > a,
        .topbar > .btn,
        .topbar > .gsr-tb-overflow-wrap {
          flex-shrink: 0 !important;
          white-space: nowrap !important;
        }
        .topbar .brand,
        .topbar .title-wrap,
        .topbar > div:first-child {
          margin-right: auto !important;
          min-width: 0;
          flex-shrink: 1;
        }
      }

      /* Responsive Topbar Overflow Dropdown ("Tools") */
      .gsr-tb-overflow-wrap {
        position: relative;
        display: none;
        align-items: center;
        margin-left: 4px;
        z-index: 1200;
      }
      .gsr-tb-overflow-wrap.visible {
        display: inline-flex;
      }
      #gsrTopbarOverflowBtn {
        background: rgba(124, 58, 237, 0.22);
        border: 1px solid rgba(167, 139, 250, 0.55);
        color: #ede9fe;
        border-radius: 7px;
        padding: 5px 10px;
        font-size: 11.5px;
        font-weight: 800;
        cursor: pointer;
        white-space: nowrap;
      }
      #gsrTopbarOverflowBtn:hover {
        background: rgba(124, 58, 237, 0.36);
        color: #ffffff;
      }
      #gsrTopbarOverflowMenu {
        position: absolute;
        top: calc(100% + 6px);
        right: 0;
        min-width: 196px;
        padding: 6px;
        border-radius: 10px;
        background: #0d0d16;
        border: 1px solid rgba(124, 58, 237, 0.55);
        box-shadow: 0 18px 42px rgba(0, 0, 0, 0.82);
        display: none;
        flex-direction: column;
        gap: 5px;
        z-index: 1250;
      }
      #gsrTopbarOverflowMenu.open {
        display: flex;
      }
      #gsrTopbarOverflowMenu > button,
      #gsrTopbarOverflowMenu > a {
        width: 100% !important;
        text-align: left !important;
        justify-content: flex-start !important;
        margin: 0 !important;
        padding: 7px 10px !important;
        border-radius: 7px !important;
        font-size: 11.5px !important;
      }

      /* Keep Leaflet popups compact & scrollable without JS panBy fights */
      .leaflet-popup-content {
        max-height: min(56vh, 380px) !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
      }
    `;
    document.head.appendChild(style);
  }

  function safeInvalidateMap(redrawTiles) {
    const map = window.GSR_MAP;
    if (!map || typeof map.invalidateSize !== "function") return;
    if (map._animatingZoom) {
      setTimeout(() => safeInvalidateMap(redrawTiles), 220);
      return;
    }
    try {
      map.invalidateSize({ animate: false, pan: false, debounceMoveend: true });
      if (redrawTiles && typeof map.eachLayer === "function") {
        map.eachLayer((layer) => {
          if (layer && typeof layer.redraw === "function" && typeof layer.getTileUrl === "function") {
            try { layer.redraw(); } catch (_) {}
          }
        });
      }
    } catch (_) {}
  }

  function scheduleMapResize(redrawTiles) {
    if (state.resizeTimer) clearTimeout(state.resizeTimer);
    state.resizeTimer = setTimeout(() => {
      safeInvalidateMap(Boolean(redrawTiles));
    }, 140);
  }

  function bindMapResizeRecovery() {
    if (state.resizeBound || !window.GSR_MAP) return;
    state.resizeBound = true;

    const mapEl = document.getElementById("map") || document.querySelector(".leaflet-container");
    if (mapEl && typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(() => {
        scheduleMapResize(false);
      });
      ro.observe(mapEl);
    }

    window.addEventListener("resize", () => {
      scheduleMapResize(false);
      scheduleTopbarLayout();
    });

    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) scheduleMapResize(false);
    });

    // Safe Leaflet native autoPan padding below .topbar (never calls popup.update() or panBy())
    if (typeof window.GSR_MAP.on === "function") {
      window.GSR_MAP.on("popupopen", (ev) => {
        try {
          if (ev && ev.popup && window.L && typeof window.L.point === "function") {
            ev.popup.options.autoPan = true;
            ev.popup.options.autoPanPaddingTopLeft = window.L.point(20, 74);
            ev.popup.options.autoPanPaddingBottomRight = window.L.point(20, 24);
          }
        } catch (_) {}
      });
    }

    const topbar = document.querySelector(".topbar");
    if (topbar && !state.tileWatchBound) {
      state.tileWatchBound = true;
      topbar.addEventListener("click", (ev) => {
        const btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
        if (!btn) return;
        const txt = String(btn.textContent || "").trim().toLowerCase();
        if (txt === "reset" || txt === "dark" || txt === "light" || txt === "street") {
          setTimeout(() => safeInvalidateMap(false), 180);
        }
      });
    }
  }

  function ensureOverflowControl(topbar) {
    let wrap = document.getElementById("gsrTopbarOverflowWrap");
    if (wrap) return wrap;

    wrap = document.createElement("div");
    wrap.id = "gsrTopbarOverflowWrap";
    wrap.className = "gsr-tb-overflow-wrap";
    wrap.innerHTML =
      '<button type="button" id="gsrTopbarOverflowBtn" aria-haspopup="true" aria-expanded="false">Tools \u25be</button>' +
      '<div id="gsrTopbarOverflowMenu" role="menu"></div>';
    topbar.appendChild(wrap);

    const btn = document.getElementById("gsrTopbarOverflowBtn");
    const menu = document.getElementById("gsrTopbarOverflowMenu");

    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      state.overflowOpen = !state.overflowOpen;
      menu.classList.toggle("open", state.overflowOpen);
      btn.setAttribute("aria-expanded", state.overflowOpen ? "true" : "false");
    });

    menu.addEventListener("click", () => {
      setTimeout(() => {
        state.overflowOpen = false;
        menu.classList.remove("open");
        btn.setAttribute("aria-expanded", "false");
      }, 40);
    });

    document.addEventListener("click", (ev) => {
      if (state.overflowOpen && !wrap.contains(ev.target)) {
        state.overflowOpen = false;
        menu.classList.remove("open");
        btn.setAttribute("aria-expanded", "false");
      }
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && state.overflowOpen) {
        state.overflowOpen = false;
        menu.classList.remove("open");
        btn.setAttribute("aria-expanded", "false");
      }
    });

    return wrap;
  }

  function collectTopbarButtons(topbar, wrap) {
    const direct = Array.from(topbar.children).filter((el) => {
      if (el === wrap) return false;
      return el.tagName === "BUTTON" || el.tagName === "A";
    });
    for (const el of direct) {
      if (el.id === "gsrWinControls") continue;
      if (!state.managedButtons.includes(el)) state.managedButtons.push(el);
    }
    const menu = document.getElementById("gsrTopbarOverflowMenu");
    if (menu) {
      for (const el of Array.from(menu.children)) {
        if (!state.managedButtons.includes(el)) state.managedButtons.push(el);
      }
    }
    state.managedButtons = state.managedButtons.filter((el) => el && el.isConnected);
  }

  function restoreAllTopbarButtons(topbar, wrap) {
    for (const el of state.managedButtons) {
      if (el.parentNode !== topbar) {
        topbar.insertBefore(el, wrap);
      }
    }
    wrap.classList.remove("visible");
    const menu = document.getElementById("gsrTopbarOverflowMenu");
    if (menu) menu.classList.remove("open");
    state.overflowOpen = false;
  }

  function layoutTopbarOverflow() {
    if (window.GSRToolbarStudio && typeof window.GSRToolbarStudio.isCustomized === "function" && window.GSRToolbarStudio.isCustomized()) return;
    const topbar = document.querySelector(".topbar");
    if (!topbar) return;
    const wrap = ensureOverflowControl(topbar);
    const menu = document.getElementById("gsrTopbarOverflowMenu");
    const ovBtn = document.getElementById("gsrTopbarOverflowBtn");

    collectTopbarButtons(topbar, wrap);

    if (window.innerWidth <= 900) {
      restoreAllTopbarButtons(topbar, wrap);
      return;
    }

    restoreAllTopbarButtons(topbar, wrap);

    const maxW = topbar.clientWidth;
    if (!maxW) return;

    const isOverflowing = () => topbar.scrollWidth > topbar.clientWidth + 2;
    if (!isOverflowing()) return;

    wrap.classList.add("visible");
    const moved = [];

    for (let i = state.managedButtons.length - 1; i >= 4; i--) {
      if (!isOverflowing()) break;
      const el = state.managedButtons[i];
      if (!el || el.offsetParent === null) continue;
      menu.insertBefore(el, menu.firstChild);
      moved.push(el);
    }

    if (moved.length === 0) {
      wrap.classList.remove("visible");
    } else {
      ovBtn.textContent = "Tools (" + moved.length + ") \u25be";
    }
  }

  function scheduleTopbarLayout() {
    if (state.topbarTimer) clearTimeout(state.topbarTimer);
    state.topbarTimer = setTimeout(layoutTopbarOverflow, 60);
  }

  function bindTopbarObserver() {
    if (state.topbarBound) return;
    if (window.GSRToolbarStudio && typeof window.GSRToolbarStudio.isCustomized === "function" && window.GSRToolbarStudio.isCustomized()) return;
    const topbar = document.querySelector(".topbar");
    if (!topbar) return;
    state.topbarBound = true;

    if (typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(scheduleTopbarLayout);
      ro.observe(topbar);
    }
    if (typeof MutationObserver !== "undefined") {
      const mo = new MutationObserver((muts) => {
        for (const m of muts) {
          if (m.target === topbar && m.type === "childList") {
            scheduleTopbarLayout();
            break;
          }
        }
      });
      mo.observe(topbar, { childList: true });
    }
    scheduleTopbarLayout();
  }

  function demoteFloatingPills() {
    const candidates = document.querySelectorAll("button, div");
    for (const el of candidates) {
      if (el.children.length > 3) continue;
      const txt = (el.textContent || "").trim();
      if (txt.startsWith("Coverage & Health")) {
        const curZ = parseInt(getComputedStyle(el).zIndex || "0", 10);
        if (!Number.isNaN(curZ) && curZ > 900) el.style.zIndex = "820";
        if (el.parentElement) {
          const pZ = parseInt(getComputedStyle(el.parentElement).zIndex || "0", 10);
          if (!Number.isNaN(pZ) && pZ > 900 && !el.parentElement.classList.contains("gsr-modal-bd")) {
            el.parentElement.style.zIndex = "820";
          }
        }
      }
    }
  }

  function init() {
    injectStabilityStyles();
    bindTopbarObserver();
    bindMapResizeRecovery();
    demoteFloatingPills();

    let ticks = 0;
    const boot = setInterval(() => {
      ticks++;
      bindTopbarObserver();
      bindMapResizeRecovery();
      demoteFloatingPills();
      scheduleTopbarLayout();
      if ((state.resizeBound && state.topbarBound && ticks >= 6) || ticks >= 25) {
        clearInterval(boot);
      }
    }, 350);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.GSRStability = {
    invalidateMap: (redrawTiles) => safeInvalidateMap(Boolean(redrawTiles)),
    layoutTopbar: layoutTopbarOverflow
  };
})();
