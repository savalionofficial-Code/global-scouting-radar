/* ============================================================================
 * Global Scouting Radar -- Native Android Capacitor Runtime Bridge
 * ============================================================================ */
(function () {
  "use strict";

  const PAGES_BASE = "https://savalionofficial-code.github.io/global-scouting-radar/data";
  const CACHE_PREFIX = "gsr_apk_live_cache_v1_";
  const LIVE_TIMEOUT_MS = 4500;

  window.GSR_IS_ANDROID_APP = true;
  window.GSR_PPP_URL = "./data/regional_purchasing_power.geojson";

  const origFetch = window.fetch ? window.fetch.bind(window) : null;

  function fetchWithTimeout(url, ms) {
    const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), ms) : null;
    return origFetch(url, {
      cache: "no-store",
      signal: ctrl ? ctrl.signal : undefined
    }).finally(() => {
      if (timer) clearTimeout(timer);
    });
  }

  function makeJsonResponse(text) {
    return new Response(text, {
      status: 200,
      headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  }

  if (origFetch) {
    window.fetch = function (input, init) {
      const urlStr = typeof input === "string" ? input : (input && input.url ? input.url : "");
      const lower = urlStr.toLowerCase();

      const liveTarget = lower.includes("opportunities.json")
        ? "opportunities.json"
        : lower.includes("coverage_health.json")
          ? "coverage_health.json"
          : null;

      if (liveTarget && (!init || !init.method || String(init.method).toUpperCase() === "GET")) {
        const remoteUrl = `${PAGES_BASE}/${liveTarget}?t=${Date.now()}`;
        const localUrl = `./data/${liveTarget}`;
        const cacheKey = CACHE_PREFIX + liveTarget;

        return fetchWithTimeout(remoteUrl, LIVE_TIMEOUT_MS)
          .then((resp) => {
            if (!resp || !resp.ok) throw new Error(`HTTP ${resp ? resp.status : 0}`);
            return resp.text().then((txt) => {
              JSON.parse(txt);
              try { localStorage.setItem(cacheKey, txt); } catch (_) {}
              return makeJsonResponse(txt);
            });
          })
          .catch(() => {
            try {
              const cached = localStorage.getItem(cacheKey);
              if (cached) return makeJsonResponse(cached);
            } catch (_) {}
            return origFetch(localUrl, init);
          });
      }

      return origFetch(input, init);
    };
  }

  function bindAndroidBackButton() {
    const capApp = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.App;
    if (!capApp || typeof capApp.addListener !== "function") return;

    capApp.addListener("backButton", () => {
      const crm = document.getElementById("gsrCrmBackdrop");
      if (crm && crm.classList.contains("open") && window.GSRCRM && window.GSRCRM.closeModal) {
        window.GSRCRM.closeModal();
        return;
      }
      const cmp = document.getElementById("gsrCompareBackdrop");
      if (cmp && cmp.classList.contains("open") && window.GSRDecision && window.GSRDecision.closeComparator) {
        window.GSRDecision.closeComparator();
        return;
      }
      const tools = document.getElementById("gsrMobileToolsBackdrop");
      if (tools && tools.classList.contains("open") && window.GSRPWA && window.GSRPWA.closeTools) {
        window.GSRPWA.closeTools();
        return;
      }
      const ppp = document.getElementById("gsrPppPanel");
      if (ppp && ppp.classList.contains("open")) {
        ppp.classList.remove("open");
        return;
      }
      const comm = document.getElementById("gsrCommutePanel");
      if (comm && comm.classList.contains("open")) {
        comm.classList.remove("open");
        return;
      }
      const sb = document.getElementById("sidebar");
      if (sb && sb.classList.contains("mobile-open")) {
        sb.classList.remove("mobile-open");
        if (window.GSRPWA && window.GSRPWA.syncMobileState) window.GSRPWA.syncMobileState();
        return;
      }
      if (window.GSR_MAP && typeof window.GSR_MAP.closePopup === "function" && document.querySelector(".leaflet-popup")) {
        window.GSR_MAP.closePopup();
        return;
      }
      if (typeof capApp.minimizeApp === "function") capApp.minimizeApp();
      else if (typeof capApp.exitApp === "function") capApp.exitApp();
    });
  }

  function bindExternalLinks() {
    document.addEventListener("click", (ev) => {
      const a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
      if (!a) return;
      const href = a.getAttribute("href") || "";
      if (/^https?:\/\//i.test(href) && !href.startsWith("https://localhost")) {
        a.setAttribute("target", "_blank");
        a.setAttribute("rel", "noopener noreferrer");
      }
    }, true);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      bindAndroidBackButton();
      bindExternalLinks();
    });
  } else {
    bindAndroidBackButton();
    bindExternalLinks();
  }
})();
