/* ============================================================================
 * Global Scouting Radar -- Native Android Capacitor Runtime Bridge
 * ============================================================================
 * 1. Live feed network-first fetch (opportunities.json & coverage_health.json)
 *    with localStorage persistence and bundled APK offline fallback.
 * 2. Local zero-latency After-Tax PPP GeoJSON pointer.
 * 3. Native Android gesture/hardware Back button handler.
 * 4. GitHub Releases (android-latest) launch version check + subtle thumb-zone
 *    update banner linking straight to the newest GlobalScoutingRadar-Android.apk.
 * ============================================================================ */
(function () {
  "use strict";

  const REPO_SLUG = "savalionofficial-code/global-scouting-radar";
  const PAGES_BASE = "https://savalionofficial-code.github.io/global-scouting-radar/data";
  const RELEASE_API_URL = `https://api.github.com/repos/${REPO_SLUG}/releases/tags/android-latest`;
  const RELEASE_PAGE_URL = `https://github.com/${REPO_SLUG}/releases/tag/android-latest`;
  const CACHE_PREFIX = "gsr_apk_live_cache_v1_";
  const UPDATE_STATE_KEY = "gsr_apk_update_check_v1";
  const UPDATE_DISMISSED_KEY = "gsr_apk_update_dismissed_v1";
  const LIVE_TIMEOUT_MS = 4500;
  const UPDATE_TIMEOUT_MS = 5000;
  const UPDATE_CHECK_COOLDOWN_MS = 10 * 60 * 1000;

  window.GSR_IS_ANDROID_APP = true;
  window.GSR_PPP_URL = "./data/regional_purchasing_power.geojson";

  const origFetch = window.fetch ? window.fetch.bind(window) : null;

  function fetchWithTimeout(url, ms, extraHeaders) {
    const ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => ctrl.abort(), ms) : null;
    const opts = {
      cache: "no-store",
      signal: ctrl ? ctrl.signal : undefined
    };
    if (extraHeaders) opts.headers = extraHeaders;
    return origFetch(url, opts).finally(() => {
      if (timer) clearTimeout(timer);
    });
  }

  function makeJsonResponse(text) {
    return new Response(text, {
      status: 200,
      headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  }

  // ---------------------------------------------------------------------------
  // 1. Live Feed Fetch Interceptor (Network-First -> localStorage -> Bundled)
  // ---------------------------------------------------------------------------
  if (origFetch) {
    window.fetch = function (input, init) {
      const urlStr = typeof input === "string" ? input : (input && input.url ? input.url : "");
      const lower = urlStr.toLowerCase();

      const liveTarget = lower.includes("opportunities.json")
        ? "opportunities.json"
        : lower.includes("coverage_health.json")
          ? "coverage_health.json"
          : lower.includes("market_telemetry.json")
            ? "market_telemetry.json"
            : lower.includes("seasonal_hiring.json")
              ? "seasonal_hiring.json"
              : lower.includes("region_profiles.json")
                ? "region_profiles.json"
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

  // ---------------------------------------------------------------------------
  // 2. Native Android Back Button & External Links
  // ---------------------------------------------------------------------------
  function bindAndroidBackButton() {
    const capApp = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.App;
    if (!capApp || typeof capApp.addListener !== "function") return;

    capApp.addListener("backButton", () => {
      const dos = document.getElementById("gsrDossierBackdrop");
      if (dos && dos.classList.contains("open") && window.GSRPrepDossier && window.GSRPrepDossier.closeDossier) {
        window.GSRPrepDossier.closeDossier();
        return;
      }
      const insp = document.getElementById("gsrRoleInspector");
      if (insp && insp.classList.contains("open") && window.GSRInspector && window.GSRInspector.close) {
        window.GSRInspector.close();
        return;
      }
      const tel = document.getElementById("gsrTelemetryBackdrop");
      if (tel && tel.classList.contains("open") && window.GSRPrepDossier && window.GSRPrepDossier.closeTelemetry) {
        window.GSRPrepDossier.closeTelemetry();
        return;
      }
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

  // ---------------------------------------------------------------------------
  // 3. GitHub Releases (android-latest) Update Checker & Subtle Banner
  // ---------------------------------------------------------------------------
  function compareSemver(a, b) {
    const pa = String(a || "").replace(/^v/i, "").split("-")[0].split(".").map((n) => parseInt(n, 10) || 0);
    const pb = String(b || "").replace(/^v/i, "").split("-")[0].split(".").map((n) => parseInt(n, 10) || 0);
    const len = Math.max(pa.length, pb.length, 3);
    for (let i = 0; i < len; i++) {
      const va = pa[i] || 0;
      const vb = pb[i] || 0;
      if (va !== vb) return va > vb ? 1 : -1;
    }
    return 0;
  }

  function parseReleasePayload(rel) {
    if (!rel || typeof rel !== "object") return null;
    const name = String(rel.name || "");
    const body = String(rel.body || "");
    const combined = `${name}\n${body}`;

    const vcMatch = combined.match(/versionCode\s*[:=]\s*(\d+)/i);
    const verMatch = combined.match(/v?(\d+\.\d+\.\d+)/i);

    let remoteCode = vcMatch ? parseInt(vcMatch[1], 10) : 0;
    const remoteVersion = verMatch ? verMatch[1] : "";
    if (!remoteCode && remoteVersion) {
      const parts = remoteVersion.split(".");
      const tail = parseInt(parts[parts.length - 1], 10);
      if (tail > 0) remoteCode = tail;
    }

    const assets = Array.isArray(rel.assets) ? rel.assets : [];
    const apkAsset =
      assets.find((a) => a && typeof a.name === "string" && a.name.toLowerCase() === "globalscoutingradar-android.apk") ||
      assets.find((a) => a && typeof a.name === "string" && a.name.toLowerCase().endsWith(".apk"));

    const apkUrl = (apkAsset && apkAsset.browser_download_url) || rel.html_url || RELEASE_PAGE_URL;
    const sizeMb = apkAsset && typeof apkAsset.size === "number" && apkAsset.size > 0
      ? `${(apkAsset.size / (1024 * 1024)).toFixed(1)} MB`
      : "";

    return {
      version: remoteVersion || (remoteCode ? `1.0.${remoteCode}` : "latest"),
      code: remoteCode,
      apkUrl,
      releaseUrl: rel.html_url || RELEASE_PAGE_URL,
      sizeMb,
      publishedAt: rel.published_at || ""
    };
  }

  function isNewerRelease(remote, local) {
    if (!remote || !local) return false;
    if (remote.code > 0 && local.code > 0) {
      return remote.code > local.code;
    }
    if (remote.version && local.version) {
      return compareSemver(remote.version, local.version) > 0;
    }
    return false;
  }

  function getInstalledInfo() {
    const capApp = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.App;
    if (!capApp || typeof capApp.getInfo !== "function") {
      return Promise.resolve(null);
    }
    return capApp.getInfo().then((info) => ({
      version: String((info && info.version) || "").trim(),
      code: parseInt((info && info.build) || "0", 10) || 0,
      id: (info && info.id) || ""
    })).catch(() => null);
  }

  function injectUpdateBannerStyles() {
    if (document.getElementById("gsrApkUpdateStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrApkUpdateStyles";
    style.textContent = `
      #gsrApkUpdateBanner {
        position: fixed;
        left: 50%;
        bottom: calc(68px + env(safe-area-inset-bottom, 0px));
        transform: translateX(-50%) translateY(16px);
        opacity: 0;
        z-index: 1340;
        max-width: calc(100vw - 24px);
        display: flex;
        align-items: center;
        gap: 9px;
        padding: 8px 10px 8px 12px;
        border-radius: 999px;
        background: rgba(13, 13, 22, 0.94);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(124, 58, 237, 0.55);
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.62);
        color: #f8fafc;
        font-family: system-ui, -apple-system, sans-serif;
        font-size: 11.5px;
        pointer-events: none;
        transition: opacity 0.22s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
      }
      #gsrApkUpdateBanner.visible {
        opacity: 1;
        transform: translateX(-50%) translateY(0);
        pointer-events: auto;
      }
      .gsr-upd-dot {
        width: 7px; height: 7px; border-radius: 50%;
        background: #34d399;
        box-shadow: 0 0 8px rgba(52, 211, 153, 0.85);
        flex-shrink: 0;
      }
      .gsr-upd-txt {
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        color: #e2e8f0;
        font-weight: 600;
      }
      .gsr-upd-txt b { color: #ffffff; font-weight: 800; }
      .gsr-upd-cta {
        display: inline-flex;
        align-items: center;
        padding: 4px 10px;
        border-radius: 999px;
        background: #7c3aed;
        color: #ffffff !important;
        text-decoration: none;
        font-size: 11px;
        font-weight: 800;
        white-space: nowrap;
        flex-shrink: 0;
        border: 1px solid rgba(196, 181, 253, 0.35);
      }
      .gsr-upd-cta:active { transform: scale(0.97); }
      .gsr-upd-close {
        background: transparent;
        border: none;
        color: #94a3b8;
        font-size: 15px;
        line-height: 1;
        padding: 2px 4px;
        cursor: pointer;
        flex-shrink: 0;
      }
      .gsr-upd-close:hover { color: #ffffff; }
      @media (min-width: 901px) {
        #gsrApkUpdateBanner { bottom: 18px; }
      }
    `;
    document.head.appendChild(style);
  }

  function showUpdateBanner(remote, local) {
    if (!remote || !remote.apkUrl) return;
    injectUpdateBannerStyles();

    const existing = document.getElementById("gsrApkUpdateBanner");
    if (existing) existing.remove();

    const banner = document.createElement("div");
    banner.id = "gsrApkUpdateBanner";
    banner.setAttribute("role", "status");
    banner.setAttribute("aria-live", "polite");

    const verKey = `${remote.version || ""}#${remote.code || 0}`;
    const sizeNote = remote.sizeMb ? ` (${remote.sizeMb})` : "";
    const tip = local && local.version
      ? `Installed v${local.version} -> Latest v${remote.version}${sizeNote}`
      : `Download latest Android APK v${remote.version}${sizeNote}`;

    const dot = document.createElement("span");
    dot.className = "gsr-upd-dot";

    const txt = document.createElement("span");
    txt.className = "gsr-upd-txt";
    txt.title = tip;
    txt.innerHTML = `Update <b>v${String(remote.version).replace(/[<>&"]/g, "")}</b> ready`;

    const link = document.createElement("a");
    link.className = "gsr-upd-cta";
    link.href = remote.apkUrl;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.title = tip;
    link.textContent = "Get APK";

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "gsr-upd-close";
    closeBtn.setAttribute("aria-label", "Dismiss update banner");
    closeBtn.textContent = "\u00d7";
    closeBtn.addEventListener("click", () => {
      banner.classList.remove("visible");
      try { localStorage.setItem(UPDATE_DISMISSED_KEY, verKey); } catch (_) {}
      setTimeout(() => { if (banner.parentNode) banner.remove(); }, 240);
    });

    banner.appendChild(dot);
    banner.appendChild(txt);
    banner.appendChild(link);
    banner.appendChild(closeBtn);
    document.body.appendChild(banner);

    requestAnimationFrame(() => banner.classList.add("visible"));
  }

  function readCachedUpdateCheck() {
    try {
      const parsed = JSON.parse(localStorage.getItem(UPDATE_STATE_KEY) || "null");
      if (parsed && typeof parsed === "object" && parsed.remote && typeof parsed.checkedAt === "number") {
        return parsed;
      }
    } catch (_) {}
    return null;
  }

  function isDismissed(remote) {
    try {
      const verKey = `${remote.version || ""}#${remote.code || 0}`;
      return localStorage.getItem(UPDATE_DISMISSED_KEY) === verKey;
    } catch (_) {
      return false;
    }
  }

  async function checkForAppUpdate(force) {
    if (!origFetch) return { status: "no-fetch" };
    const local = await getInstalledInfo();
    if (!local || (!local.code && !local.version)) {
      return { status: "not-native" };
    }

    const cached = readCachedUpdateCheck();
    const freshCache = cached && (Date.now() - cached.checkedAt) < UPDATE_CHECK_COOLDOWN_MS;

    let remote = null;
    if (!force && freshCache) {
      remote = cached.remote;
    } else {
      if (typeof navigator.onLine === "boolean" && !navigator.onLine) {
        return { status: "offline", local };
      }
      try {
        const resp = await fetchWithTimeout(RELEASE_API_URL, UPDATE_TIMEOUT_MS, {
          Accept: "application/vnd.github+json"
        });
        if (!resp || !resp.ok) {
          return { status: "http-error", code: resp ? resp.status : 0, local };
        }
        const rel = await resp.json();
        remote = parseReleasePayload(rel);
        if (remote) {
          try {
            localStorage.setItem(UPDATE_STATE_KEY, JSON.stringify({ checkedAt: Date.now(), remote }));
          } catch (_) {}
        }
      } catch (_) {
        if (cached && cached.remote) remote = cached.remote;
        else return { status: "network-error", local };
      }
    }

    if (remote && isNewerRelease(remote, local)) {
      if (force || !isDismissed(remote)) {
        showUpdateBanner(remote, local);
      }
      return { status: "update-available", local, remote };
    }
    return { status: "up-to-date", local, remote };
  }

  function initBridge() {
    bindAndroidBackButton();
    bindExternalLinks();
    setTimeout(() => { checkForAppUpdate(false); }, 1800);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initBridge);
  } else {
    initBridge();
  }

  window.GSRAndroidUpdate = {
    checkNow: () => checkForAppUpdate(true),
    getInstalledInfo,
    showUpdateBanner
  };
})();
