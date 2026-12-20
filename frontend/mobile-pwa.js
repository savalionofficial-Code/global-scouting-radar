/* ============================================================================
 * Global Scouting Radar -- Mobile PWA Shell, Responsive Drawers & Offline UX
 * ============================================================================ */
(function () {
  "use strict";

  const state = {
    deferredPrompt: null,
    toolsOpen: false,
    swReady: false,
    updateReady: false,
    swReg: null
  };

  function isStandalone() {
    return (
      (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone === true
    );
  }

  function isIOS() {
    return /iphone|ipad|ipod/i.test(navigator.userAgent || "");
  }

  function isDesktopApp() {
    return Boolean(window.GSR_IS_ANDROID_APP) || Boolean(window.Capacitor) || Boolean(window.pywebview) || (window.location.hostname === "127.0.0.1" && window.location.port === "18472");
  }

  function registerServiceWorker() {
    if (!("serviceWorker" in navigator) || isDesktopApp()) return;
    const proto = window.location.protocol;
    const host = window.location.hostname;
    if (!(proto === "https:" || host === "localhost" || host === "127.0.0.1")) return;

    navigator.serviceWorker.register("./sw.js", { scope: "./" }).then((reg) => {
      state.swReady = true;
      state.swReg = reg;
      reg.addEventListener("updatefound", () => {
        const nw = reg.installing;
        if (!nw) return;
        nw.addEventListener("statechange", () => {
          if (nw.state === "installed" && navigator.serviceWorker.controller) {
            state.updateReady = true;
            showToast("Update ready -- tap to reload", () => {
              nw.postMessage({ type: "SKIP_WAITING" });
              window.location.reload();
            });
          }
        });
      });
    }).catch(() => {});
  }

  function updateOfflineBanner() {
    const el = document.getElementById("gsrOfflinePill");
    if (!el) return;
    el.classList.toggle("visible", typeof navigator.onLine === "boolean" && !navigator.onLine);
  }

  function showToast(msg, onClick) {
    let t = document.getElementById("gsrPwaToast");
    if (!t) {
      t = document.createElement("button");
      t.id = "gsrPwaToast";
      t.type = "button";
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.onclick = () => {
      t.classList.remove("open");
      if (typeof onClick === "function") onClick();
    };
    t.classList.add("open");
  }

  function injectStyles() {
    if (document.getElementById("gsrMobilePwaStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrMobilePwaStyles";
    style.textContent = `
      #gsrOfflinePill {
        position: fixed; top: 56px; left: 50%; transform: translateX(-50%);
        z-index: 1350; padding: 4px 12px; border-radius: 999px;
        background: rgba(245,158,11,0.92); color: #0f172a;
        font-size: 11px; font-weight: 800; letter-spacing: 0.02em;
        box-shadow: 0 6px 20px rgba(0,0,0,0.45); display: none;
      }
      #gsrOfflinePill.visible { display: inline-flex; align-items: center; gap: 6px; }
      #gsrPwaToast {
        position: fixed; bottom: 72px; left: 50%; transform: translateX(-50%);
        z-index: 1360; padding: 8px 14px; border-radius: 999px;
        background: #7c3aed; color: #fff; border: 1px solid rgba(255,255,255,0.28);
        font-size: 12px; font-weight: 800; cursor: pointer;
        box-shadow: 0 10px 28px rgba(0,0,0,0.6); display: none;
      }
      #gsrPwaToast.open { display: inline-flex; align-items: center; }
      #gsrInstallTopBtn { background: rgba(16,185,129,0.2); border-color: #34d399; color: #ecfdf5; display: none; }
      #gsrInstallTopBtn.available { display: inline-flex; }
      #gsrMobileNav, #gsrMobileToolsBackdrop { display: none; }

      @media (max-width: 900px) {
        html, body { overscroll-behavior-y: contain; }
        #gsrPppBtn, #gsrCommuteBtn, #gsrCompareTopBtn, #gsrCrmTopBtn,
        #gsrHealthBtn, #coverageHealthBtn, #mobileToggleBtn, #gsrInstallTopBtn { display: none !important; }
        .main, .map-wrap, #map { padding-bottom: calc(58px + env(safe-area-inset-bottom, 0px)) !important; }
        #legendBox { bottom: calc(70px + env(safe-area-inset-bottom, 0px)) !important; max-width: 170px; font-size: 10.5px; }

        #sidebar {
          position: fixed !important; top: 48px !important; left: 0 !important; right: 0 !important;
          bottom: calc(58px + env(safe-area-inset-bottom, 0px)) !important;
          width: 100% !important; max-width: 100% !important; z-index: 1050 !important;
          transform: translateX(-104%); transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
          display: flex !important; flex-direction: column; -webkit-overflow-scrolling: touch;
        }
        #sidebar.mobile-open { transform: translateX(0) !important; }

        #gsrPppPanel.open, #gsrCommutePanel.open {
          position: fixed !important; top: auto !important; left: 0 !important; right: 0 !important;
          bottom: calc(58px + env(safe-area-inset-bottom, 0px)) !important;
          width: 100% !important; max-width: 100% !important; max-height: 62vh !important;
          overflow-y: auto !important; -webkit-overflow-scrolling: touch;
          border-radius: 16px 16px 0 0 !important; padding: 14px 14px 16px !important;
          z-index: 1120 !important; box-shadow: 0 -14px 36px rgba(0,0,0,0.72) !important;
        }
        #gsrPppPanel.open::before, #gsrCommutePanel.open::before {
          content: ""; display: block; width: 38px; height: 4px; border-radius: 999px;
          background: rgba(255,255,255,0.22); margin: -4px auto 10px;
        }

        #gsrCompareBackdrop, #gsrCrmBackdrop { padding: 0 !important; align-items: flex-end !important; }
        #gsrCompareModal, #gsrCrmModal {
          width: 100vw !important; max-height: 90vh !important;
          border-radius: 16px 16px 0 0 !important; border-left: none !important;
          border-right: none !important; border-bottom: none !important;
          padding-bottom: env(safe-area-inset-bottom, 0px);
        }
        .gsr-cmp-body, .gsr-crm-body { -webkit-overflow-scrolling: touch; padding: 10px !important; }
        .gsr-cmp-table { min-width: 640px; }
        .gsr-crm-table { min-width: 680px; }

        .leaflet-popup-content-wrapper { max-width: calc(100vw - 32px) !important; }
        .leaflet-popup-content { margin: 10px 11px !important; max-height: 58vh; overflow-y: auto; -webkit-overflow-scrolling: touch; }
        .gsr-crm-pill, .gsr-urg-fbtn, .gsr-stk-chip, .gsr-pri-pbtn, .gsr-cm-fbtn { min-height: 30px; padding: 5px 9px !important; font-size: 11px !important; }

        #gsrMobileNav {
          position: fixed; left: 0; right: 0; bottom: 0; z-index: 1180;
          display: grid; grid-template-columns: repeat(5, 1fr);
          height: calc(58px + env(safe-area-inset-bottom, 0px));
          padding-bottom: env(safe-area-inset-bottom, 0px);
          background: rgba(13,13,20,0.96); backdrop-filter: blur(12px);
          border-top: 1px solid rgba(124,58,237,0.35); box-shadow: 0 -8px 24px rgba(0,0,0,0.55);
        }
        .gsr-mnav-btn {
          background: transparent; border: none; color: #94a3b8;
          display: flex; flex-direction: column; align-items: center; justify-content: center;
          gap: 3px; font-size: 10px; font-weight: 700; cursor: pointer; position: relative; padding: 4px 2px;
        }
        .gsr-mnav-btn .ico { font-size: 16px; line-height: 1; }
        .gsr-mnav-btn.active { color: #c4b5fd; }
        .gsr-mnav-btn.active::after {
          content: ""; position: absolute; top: 0; left: 22%; right: 22%;
          height: 2.5px; border-radius: 0 0 4px 4px; background: #7c3aed;
        }
        .gsr-mnav-badge {
          position: absolute; top: 4px; right: 16%; min-width: 16px; height: 16px; padding: 0 4px;
          border-radius: 999px; background: #7c3aed; color: #fff; font-size: 9px; font-weight: 800;
          display: inline-flex; align-items: center; justify-content: center;
        }
        .gsr-mnav-badge.empty { display: none; }

        #gsrMobileToolsBackdrop {
          position: fixed; inset: 0; z-index: 1210; background: rgba(5,6,10,0.65);
          backdrop-filter: blur(4px); display: none; align-items: flex-end;
        }
        #gsrMobileToolsBackdrop.open { display: flex; }
        #gsrMobileToolsSheet {
          width: 100%; background: #0d0d14; border-top: 1px solid rgba(124,58,237,0.5);
          border-radius: 18px 18px 0 0; padding: 10px 14px calc(18px + env(safe-area-inset-bottom, 0px));
          color: #e2e8f0; box-shadow: 0 -16px 40px rgba(0,0,0,0.72);
        }
        .gsr-msheet-handle { width: 40px; height: 4px; border-radius: 999px; background: rgba(255,255,255,0.22); margin: 0 auto 10px; }
        .gsr-msheet-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; font-size: 13px; font-weight: 800; color: #fff; }
        .gsr-msheet-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
        .gsr-msheet-card {
          background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.12);
          border-radius: 12px; padding: 11px 10px; text-align: left; color: #f8fafc;
          cursor: pointer; display: flex; flex-direction: column; gap: 3px;
        }
        .gsr-msheet-card:active { transform: scale(0.98); }
        .gsr-msheet-card.active { border-color: #7c3aed; background: rgba(124,58,237,0.2); }
        .gsr-msheet-card .t { font-size: 12px; font-weight: 800; }
        .gsr-msheet-card .s { font-size: 10px; color: #94a3b8; }
        .gsr-ios-hint {
          margin-top: 10px; padding: 8px 10px; border-radius: 10px;
          background: rgba(56,189,248,0.12); border: 1px solid rgba(56,189,248,0.35);
          font-size: 10.5px; color: #bae6fd; line-height: 1.35;
        }
      }
      body.widget-mode #gsrMobileNav, body.widget-mode #gsrMobileToolsBackdrop, body.widget-mode #gsrInstallTopBtn { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function setSidebarOpen(open) {
    const sb = document.getElementById("sidebar");
    if (sb) sb.classList.toggle("mobile-open", !!open);
    if (window.GSR_STATE) window.GSR_STATE.mobileListOpen = !!open;
    if (!open && window.GSR_MAP && typeof window.GSR_MAP.invalidateSize === "function") {
      setTimeout(() => window.GSR_MAP.invalidateSize(), 240);
    }
  }

  function closeAllOverlays() {
    setToolsOpen(false);
    setSidebarOpen(false);
    if (window.GSRDecision && typeof window.GSRDecision.closeComparator === "function") window.GSRDecision.closeComparator();
    if (window.GSRCRM && typeof window.GSRCRM.closeModal === "function") window.GSRCRM.closeModal();
    const p = document.getElementById("gsrPppPanel");
    if (p && p.classList.contains("open")) p.classList.remove("open");
    const c = document.getElementById("gsrCommutePanel");
    if (c && c.classList.contains("open")) c.classList.remove("open");
  }

  function setToolsOpen(open) {
    state.toolsOpen = !!open;
    const bd = document.getElementById("gsrMobileToolsBackdrop");
    if (bd) bd.classList.toggle("open", state.toolsOpen);
    syncMobileState();
  }

  async function triggerInstall() {
    if (!state.deferredPrompt) return;
    try {
      state.deferredPrompt.prompt();
      await state.deferredPrompt.userChoice;
    } catch (_) {}
    state.deferredPrompt = null;
    syncMobileState();
  }

  function syncMobileState() {
    const sb = document.getElementById("sidebar");
    const sbOpen = !!(sb && sb.classList.contains("mobile-open"));
    const setAct = (id, on) => { const el = document.getElementById(id); if (el) el.classList.toggle("active", !!on); };
    setAct("gsrMNavMap", !sbOpen && !state.toolsOpen);
    setAct("gsrMNavRoles", sbOpen);
    setAct("gsrMNavTools", state.toolsOpen);

    const rolesBadge = document.getElementById("gsrMNavRolesCnt");
    const rcEl = document.getElementById("resultCount");
    if (rolesBadge && rcEl) {
      const m = String(rcEl.textContent || "").match(/Showing\s+(\d+)/i);
      const cnt = m ? m[1] : "";
      rolesBadge.textContent = cnt;
      rolesBadge.classList.toggle("empty", !cnt || cnt === "0");
    }

    const crmBtn = document.getElementById("gsrCrmTopBtn");
    const crmBadge = document.getElementById("gsrMNavCrmCnt");
    if (crmBadge && crmBtn) {
      const m = String(crmBtn.textContent || "").match(/\d+/);
      const n = m ? Number(m[0]) : 0;
      crmBadge.textContent = String(n);
      crmBadge.classList.toggle("empty", n <= 0);
    }

    const cmpBtn = document.getElementById("gsrCompareTopBtn");
    const cmpBadge = document.getElementById("gsrMNavCmpCnt");
    if (cmpBadge && cmpBtn) {
      const m = String(cmpBtn.textContent || "").match(/(\d+)\s*\//);
      const n = m ? Number(m[1]) : 0;
      cmpBadge.textContent = String(n);
      cmpBadge.classList.toggle("empty", n <= 0);
    }

    const pppOn = !!(document.getElementById("gsrPppBtn") && document.getElementById("gsrPppBtn").classList.contains("active"));
    const cmOn = !!(document.getElementById("gsrCommuteBtn") && document.getElementById("gsrCommuteBtn").classList.contains("active"));
    setAct("gsrMToolPpp", pppOn);
    setAct("gsrMToolCommute", cmOn);

    const instTop = document.getElementById("gsrInstallTopBtn");
    const instCard = document.getElementById("gsrMToolInstall");
    const canInstall = !!state.deferredPrompt && !isStandalone();
    if (instTop) instTop.classList.toggle("available", canInstall);
    if (instCard) instCard.style.display = canInstall ? "flex" : "none";

    const iosHint = document.getElementById("gsrIosInstallHint");
    if (iosHint) iosHint.style.display = (isIOS() && !isStandalone()) ? "block" : "none";
  }

  function mountUI() {
    injectStyles();

    if (!document.getElementById("gsrOfflinePill")) {
      const pill = document.createElement("div");
      pill.id = "gsrOfflinePill";
      pill.textContent = "Offline Mode \u00b7 Cached Radar Data";
      document.body.appendChild(pill);
    }

    if (!document.getElementById("gsrInstallTopBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrInstallTopBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.textContent = "Install App";
      btn.title = "Install Global Scouting Radar as a standalone offline PWA";
      btn.addEventListener("click", triggerInstall);
      const topbar = document.querySelector(".topbar");
      if (topbar) topbar.appendChild(btn);
    }

    if (!document.getElementById("gsrMobileNav")) {
      const nav = document.createElement("nav");
      nav.id = "gsrMobileNav";
      nav.setAttribute("aria-label", "Mobile Navigation");
      nav.innerHTML = `
        <button type="button" class="gsr-mnav-btn active" id="gsrMNavMap"><span class="ico">\u25ce</span><span>Map</span></button>
        <button type="button" class="gsr-mnav-btn" id="gsrMNavRoles"><span class="ico">\u2630</span><span>Roles</span><span class="gsr-mnav-badge empty" id="gsrMNavRolesCnt">0</span></button>
        <button type="button" class="gsr-mnav-btn" id="gsrMNavTools"><span class="ico">\u2699</span><span>Layers</span></button>
        <button type="button" class="gsr-mnav-btn" id="gsrMNavCrm"><span class="ico">\u2713</span><span>Pipeline</span><span class="gsr-mnav-badge empty" id="gsrMNavCrmCnt">0</span></button>
        <button type="button" class="gsr-mnav-btn" id="gsrMNavCmp"><span class="ico">\u21c4</span><span>Compare</span><span class="gsr-mnav-badge empty" id="gsrMNavCmpCnt">0</span></button>
      `;
      document.body.appendChild(nav);

      document.getElementById("gsrMNavMap").addEventListener("click", () => { closeAllOverlays(); syncMobileState(); });
      document.getElementById("gsrMNavRoles").addEventListener("click", () => {
        const sb = document.getElementById("sidebar");
        const next = !(sb && sb.classList.contains("mobile-open"));
        closeAllOverlays();
        setSidebarOpen(next);
        syncMobileState();
      });
      document.getElementById("gsrMNavTools").addEventListener("click", () => {
        const next = !state.toolsOpen;
        if (next) setSidebarOpen(false);
        setToolsOpen(next);
      });
      document.getElementById("gsrMNavCrm").addEventListener("click", () => {
        setToolsOpen(false); setSidebarOpen(false);
        if (window.GSRCRM && typeof window.GSRCRM.openModal === "function") window.GSRCRM.openModal();
      });
      document.getElementById("gsrMNavCmp").addEventListener("click", () => {
        setToolsOpen(false); setSidebarOpen(false);
        if (window.GSRDecision && typeof window.GSRDecision.openComparator === "function") window.GSRDecision.openComparator();
      });
    }

    if (!document.getElementById("gsrMobileToolsBackdrop")) {
      const bd = document.createElement("div");
      bd.id = "gsrMobileToolsBackdrop";
      bd.innerHTML = `
        <div id="gsrMobileToolsSheet">
          <div class="gsr-msheet-handle"></div>
          <div class="gsr-msheet-head">
            <span>Map Layers &amp; Tools</span>
            <button type="button" class="btn" id="gsrMobileToolsClose" style="padding:2px 8px;font-size:12px">\u00d7</button>
          </div>
          <div class="gsr-msheet-grid">
            <button type="button" class="gsr-msheet-card" id="gsrMToolPpp"><span class="t" style="color:#34d399">After-Tax PPP</span><span class="s">Regional net pay &amp; COL overlay</span></button>
            <button type="button" class="gsr-msheet-card" id="gsrMToolCommute"><span class="t" style="color:#22d3ee">Commute Rings</span><span class="s">30 / 60 / 100 mi home radius</span></button>
            <button type="button" class="gsr-msheet-card" id="gsrMToolHealth"><span class="t" style="color:#c4b5fd">Coverage Health</span><span class="s">391-club feed audit status</span></button>
            <button type="button" class="gsr-msheet-card" id="gsrMToolRefresh"><span class="t" style="color:#fbbf24">Sync Latest Feed</span><span class="s">Reload live opportunities.json</span></button>
            <button type="button" class="gsr-msheet-card" id="gsrMToolInstall" style="display:none;grid-column:span 2;border-color:#34d399;background:rgba(16,185,129,0.16)">
              <span class="t" style="color:#ecfdf5">Install Scouting Radar App</span>
              <span class="s">Add to home screen for full-screen offline access</span>
            </button>
          </div>
          <div id="gsrIosInstallHint" class="gsr-ios-hint" style="display:none">
            <b>Install on iPhone / iPad:</b> Tap Safari's <b>Share</b> button, then choose <b>Add to Home Screen</b> for full-screen offline radar mode.
          </div>
        </div>`;
      document.body.appendChild(bd);

      bd.addEventListener("click", (e) => { if (e.target === bd) setToolsOpen(false); });
      document.getElementById("gsrMobileToolsClose").addEventListener("click", () => setToolsOpen(false));
      document.getElementById("gsrMToolPpp").addEventListener("click", () => {
        setToolsOpen(false);
        const cmP = document.getElementById("gsrCommutePanel");
        if (cmP) cmP.classList.remove("open");
        if (window.GSRPPP && typeof window.GSRPPP.toggle === "function") window.GSRPPP.toggle();
        syncMobileState();
      });
      document.getElementById("gsrMToolCommute").addEventListener("click", () => {
        setToolsOpen(false);
        const pppP = document.getElementById("gsrPppPanel");
        if (pppP) pppP.classList.remove("open");
        if (window.GSRCommute && typeof window.GSRCommute.toggle === "function") window.GSRCommute.toggle();
        syncMobileState();
      });
      document.getElementById("gsrMToolHealth").addEventListener("click", () => {
        setToolsOpen(false);
        const hb = document.getElementById("gsrHealthBtn") || document.getElementById("coverageHealthBtn");
        if (hb) hb.click();
      });
      document.getElementById("gsrMToolRefresh").addEventListener("click", () => {
        setToolsOpen(false);
        window.location.reload();
      });
      document.getElementById("gsrMToolInstall").addEventListener("click", triggerInstall);
    }

    window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); state.deferredPrompt = e; syncMobileState(); });
    window.addEventListener("appinstalled", () => { state.deferredPrompt = null; syncMobileState(); });
    window.addEventListener("online", updateOfflineBanner);
    window.addEventListener("offline", updateOfflineBanner);

    updateOfflineBanner();
    syncMobileState();
    registerServiceWorker();
    setInterval(syncMobileState, 1500);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountUI);
  else mountUI();

  window.GSRPWA = {
    isStandalone,
    openTools: () => setToolsOpen(true),
    closeTools: () => setToolsOpen(false),
    syncMobileState,
    triggerInstall
  };
})();
