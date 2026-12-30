/* ============================================================================
 * Global Scouting Radar -- Pluggable Motion & Transition Engine (v2)
 * 8 Theme-Adaptive & Experimental Transition Packs + Native 3-Pulse Splash Hook.
 * Persists preferences to gsr_motion_prefs_v1 via GSRStore (user_store.json).
 *
 * Extensibility:
 *   window.GSRMotion.registerEntrancePack(id, { name, desc, durationMs, badge, render })
 *   window.GSRMotion.registerSplashPack(id, { name, desc, badge })
 * ============================================================================ */
(function initGsrMotionEngine() {
  "use strict";

  if (window.GSRMotion) return;

  const STORE_KEY = "gsr_motion_prefs_v1";

  const NODE_KEY_PALETTE = [
    { id: "paid",      label: "Paid",      color: "#22d3ee" },
    { id: "volunteer", label: "Volunteer", color: "#34d399" },
    { id: "intern",    label: "Intern",    color: "#e879f9" },
    { id: "pathway",   label: "Pathway",   color: "#fbbf24" },
    { id: "target",    label: "Target",    color: "#818cf8" },
    { id: "match",     label: "CV Match",  color: "#a78bfa" }
  ];

  const SPEED_MULTIPLIERS = {
    brisk: 0.72,
    balanced: 1.0,
    cinematic: 1.38
  };

  const DEFAULT_PREFS = {
    splash_style: "radar_discovery",
    entrance_style: "cuboid_monolith",
    speed: "balanced",
    apply_widget: true,
    apply_map: true
  };

  const ENTRANCE_PACKS = {};
  const SPLASH_PACKS = {};
  let activeCleanupTimer = null;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function registerEntrancePack(id, spec) {
    const key = String(id || "").trim().toLowerCase();
    if (!key || !spec || typeof spec !== "object") return false;
    ENTRANCE_PACKS[key] = Object.assign(
      { id: key, name: key, desc: "", durationMs: 820, badge: "Theme-Synced", render: null },
      spec,
      { id: key }
    );
    return true;
  }

  function registerSplashPack(id, spec) {
    const key = String(id || "").trim().toLowerCase();
    if (!key || !spec || typeof spec !== "object") return false;
    SPLASH_PACKS[key] = Object.assign(
      { id: key, name: key, desc: "", badge: "Floating" },
      spec,
      { id: key }
    );
    return true;
  }

  function getEntrancePacks() {
    return Object.keys(ENTRANCE_PACKS).map((k) => ENTRANCE_PACKS[k]);
  }

  function getSplashPacks() {
    return Object.keys(SPLASH_PACKS).map((k) => SPLASH_PACKS[k]);
  }

  function normalizePrefs(raw) {
    const src = (raw && typeof raw === "object") ? raw : {};
    const splash = String(src.splash_style || DEFAULT_PREFS.splash_style).trim().toLowerCase();
    const entrance = String(src.entrance_style || DEFAULT_PREFS.entrance_style).trim().toLowerCase();
    const speed = String(src.speed || DEFAULT_PREFS.speed).trim().toLowerCase();
    return {
      splash_style: SPLASH_PACKS[splash] ? splash : DEFAULT_PREFS.splash_style,
      entrance_style: ENTRANCE_PACKS[entrance] ? entrance : DEFAULT_PREFS.entrance_style,
      speed: SPEED_MULTIPLIERS[speed] ? speed : DEFAULT_PREFS.speed,
      apply_widget: typeof src.apply_widget === "boolean" ? src.apply_widget : DEFAULT_PREFS.apply_widget,
      apply_map: typeof src.apply_map === "boolean" ? src.apply_map : DEFAULT_PREFS.apply_map
    };
  }

  function getPrefs() {
    try {
      if (window.GSRStore && typeof window.GSRStore.get === "function") {
        const stored = window.GSRStore.get(STORE_KEY, null);
        if (stored && typeof stored === "object") return normalizePrefs(stored);
      }
      const raw = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
      return normalizePrefs(raw);
    } catch (_) {
      return Object.assign({}, DEFAULT_PREFS);
    }
  }

  function setPrefs(patch) {
    const next = normalizePrefs(Object.assign({}, getPrefs(), patch || {}));
    try {
      if (window.GSRStore && typeof window.GSRStore.set === "function") {
        window.GSRStore.set(STORE_KEY, next);
      } else {
        localStorage.setItem(STORE_KEY, JSON.stringify(next));
      }
    } catch (_) {}
    try {
      window.dispatchEvent(new CustomEvent("gsr-motion-prefs-updated", { detail: next }));
    } catch (_) {}
    return next;
  }

  function resetPrefs() {
    return setPrefs(DEFAULT_PREFS);
  }

  function isReducedMotion() {
    if (document.documentElement.getAttribute("data-gsr-reduced") === "1") return true;
    try {
      if (window.GSRThemeEngine && typeof window.GSRThemeEngine.getSavedPrefs === "function") {
        const tp = window.GSRThemeEngine.getSavedPrefs();
        if (tp && tp.reduced_effects) return true;
      }
    } catch (_) {}
    try {
      if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return true;
    } catch (_) {}
    return false;
  }

  function injectStyles() {
    if (document.getElementById("gsrMotionEngineStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrMotionEngineStyles";
    st.textContent = `
      .gsr-motion-preparing {
        opacity: 0 !important;
      }
      .gsr-motion-revealing {
        transition: opacity var(--gsr-m-reveal-ms, 280ms) cubic-bezier(0.22, 1, 0.36, 1),
                    clip-path var(--gsr-m-reveal-ms, 340ms) cubic-bezier(0.22, 1, 0.36, 1),
                    transform var(--gsr-m-reveal-ms, 280ms) cubic-bezier(0.22, 1, 0.36, 1) !important;
        opacity: 1 !important;
      }
      .gsr-motion-clip-bottom {
        clip-path: inset(100% 0 0 0) !important;
      }
      .gsr-motion-clip-open {
        clip-path: inset(0 0 0 0) !important;
      }

      #gsrMotionStage {
        position: fixed;
        inset: 0px;
        z-index: 10900;
        pointer-events: none !important;
        overflow: hidden;
        border-radius: var(--gsr-m-radius, 0px);
      }

      .gsr-mc-wrap {
        position: absolute;
        inset: 0;
        display: flex;
        align-items: flex-end;
        gap: var(--gsr-mc-gap, 6px);
        padding: 0 3px;
        perspective: 900px;
      }
      .gsr-mc-bar {
        position: relative;
        height: 100%;
        flex-grow: var(--gsr-mc-grow, 1);
        flex-basis: 0;
        transform-origin: bottom center;
        border-radius: 6px 6px 2px 2px;
        opacity: 0;
        will-change: transform, opacity;
        background-color: var(--gsr-bg-elevated, #151525);
        background-image:
          linear-gradient(180deg, var(--gsr-accent, #7c3aed) 0%, var(--gsr-bg-elevated, #151525) 34%, var(--gsr-bg-canvas, #0d0d14) 100%);
        border: 1px solid var(--gsr-accent-border, rgba(167, 139, 250, 0.58));
        box-shadow:
          0 10px 22px rgba(0, 0, 0, 0.38),
          inset 0 2px 0 rgba(255, 255, 255, 0.38),
          inset -4px 0 10px rgba(0, 0, 0, 0.28);
        animation: gsrCuboidRise var(--gsr-mc-dur, 780ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mc-delay, 0ms) forwards;
      }
      .gsr-mc-bar::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 6px;
        border-radius: 5px 5px 0 0;
        background: linear-gradient(90deg, var(--gsr-accent, #7c3aed), var(--gsr-accent-2, #22d3ee));
        box-shadow: 0 0 12px var(--gsr-accent, #7c3aed);
      }
      html[data-gsr-theme="gloss"] .gsr-mc-bar {
        background-image: linear-gradient(180deg, rgba(255,255,255,0.48) 0%, var(--gsr-accent-soft, rgba(124,58,237,0.38)) 30%, var(--gsr-bg-modal, #141422) 100%);
        backdrop-filter: blur(12px);
        box-shadow: 0 12px 24px rgba(0,0,0,0.3), inset 0 2px 0 rgba(255,255,255,0.75);
      }
      html[data-gsr-theme="carbon"] .gsr-mc-bar {
        background-color: #0e1017;
        background-image:
          repeating-linear-gradient(45deg, rgba(255,255,255,0.04) 0 4px, transparent 4px 8px),
          linear-gradient(180deg, var(--gsr-accent-soft, rgba(124,58,237,0.32)) 0%, #0e1017 45%);
      }
      html[data-gsr-theme="tactical"] .gsr-mc-bar {
        background-image:
          repeating-linear-gradient(0deg, var(--gsr-border-subtle, rgba(255,255,255,0.14)) 0 1px, transparent 1px 16px),
          linear-gradient(180deg, var(--gsr-accent-soft, rgba(16,185,129,0.36)) 0%, var(--gsr-bg-elevated, #10201a) 54%);
        border-radius: 3px 3px 1px 1px;
      }
      html[data-gsr-theme="swirl"] .gsr-mc-bar {
        background-image: linear-gradient(165deg, var(--gsr-accent, #7c3aed) 0%, var(--gsr-accent-2, #22d3ee) 45%, var(--gsr-bg-elevated, #141424) 100%);
      }
      html[data-gsr-polarity="light"] .gsr-mc-bar {
        background-color: var(--gsr-bg-elevated, #ffffff);
        background-image: linear-gradient(180deg, var(--gsr-accent-soft, rgba(124,58,237,0.28)) 0%, var(--gsr-bg-elevated, #ffffff) 46%, var(--gsr-bg-surface, #e2e8f0) 100%);
        border-color: var(--gsr-accent, #7c3aed);
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.18), inset 0 2px 0 rgba(255, 255, 255, 0.95);
      }
      @keyframes gsrCuboidRise {
        0% {
          opacity: 0;
          transform: translateY(22px) rotateX(18deg) scaleY(0.04) scaleX(0.76);
        }
        26% {
          opacity: 0.98;
          transform: translateY(0px) rotateX(5deg) scaleY(var(--gsr-mc-pop, 0.55)) scaleX(1.04);
        }
        58% {
          opacity: 1;
          transform: translateY(0px) rotateX(0deg) scaleY(var(--gsr-mc-peak, 1.0)) scaleX(1);
        }
        78% {
          opacity: 0.88;
          transform: translateY(-2px) scaleY(1.01) scaleX(1);
        }
        100% {
          opacity: 0;
          transform: translateY(-16px) scaleY(1.05) scaleX(0.96);
        }
      }

      .gsr-mv-svg { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
      .gsr-mv-shard {
        fill: var(--gsr-bg-elevated, #151525);
        stroke: var(--gsr-accent, #7c3aed);
        stroke-width: 1.4;
        transform-box: fill-box;
        transform-origin: center;
        opacity: 0;
        animation: gsrVoronoiLock var(--gsr-mv-dur, 760ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mv-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mv-shard { fill: var(--gsr-bg-elevated, #ffffff); stroke: var(--gsr-accent, #6d28d9); }
      @keyframes gsrVoronoiLock {
        0%   { opacity: 0; transform: translate(var(--gsr-mv-dx, 0px), var(--gsr-mv-dy, 18px)) rotate(var(--gsr-mv-rot, 8deg)) scale(0.74); }
        36%  { opacity: 0.96; transform: translate(0px, 0px) rotate(0deg) scale(1.015); }
        68%  { opacity: 0.88; transform: translate(0px, 0px) rotate(0deg) scale(1); }
        100% { opacity: 0; transform: scale(1.04); }
      }

      .gsr-mb-bg {
        position: absolute; inset: 0; background: var(--gsr-bg-modal, #0d0d16);
        opacity: 0.94; animation: gsrBlueprintFade var(--gsr-mb-dur, 760ms) ease-out forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mb-bg { background: var(--gsr-bg-modal, #f8fafc); }
      .gsr-mb-svg { position: absolute; inset: 0; width: 100%; height: 100%; }
      .gsr-mb-line {
        fill: none; stroke: var(--gsr-accent, #7c3aed); stroke-width: 1.8;
        stroke-dasharray: 420; stroke-dashoffset: 420;
        filter: drop-shadow(0 0 6px var(--gsr-accent-2, #22d3ee));
        animation: gsrBlueprintDraw var(--gsr-mb-dur, 760ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }
      .gsr-mb-line.cyan { stroke: #22d3ee; stroke-width: 1.4; }
      html[data-gsr-polarity="light"] .gsr-mb-line.cyan { stroke: #0284c7; }
      @keyframes gsrBlueprintDraw {
        0%   { stroke-dashoffset: 420; opacity: 0.95; }
        58%  { stroke-dashoffset: 0; opacity: 1; }
        100% { stroke-dashoffset: 0; opacity: 0; }
      }
      @keyframes gsrBlueprintFade {
        0%   { opacity: 0.94; }
        52%  { opacity: 0.86; }
        100% { opacity: 0; }
      }

      .gsr-mp-ribbon {
        position: absolute; top: -35%; bottom: -35%; left: -45%; width: 52%;
        transform: skewX(-24deg) translateX(-120%);
        background: linear-gradient(90deg, transparent 0%, var(--gsr-accent-soft, rgba(124,58,237,0.34)) 35%, var(--gsr-bg-elevated, #151525) 60%, var(--gsr-accent-2, #22d3ee) 92%, transparent 100%);
        border-right: 2px solid var(--gsr-accent-border, rgba(167,139,250,0.72));
        opacity: 0;
        animation: gsrPrismSweep var(--gsr-mp-dur, 700ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mp-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mp-ribbon {
        background: linear-gradient(90deg, transparent 0%, rgba(124,58,237,0.22) 35%, rgba(255,255,255,0.92) 60%, rgba(2,132,199,0.42) 92%, transparent 100%);
      }
      @keyframes gsrPrismSweep {
        0%   { opacity: 0; transform: skewX(-24deg) translateX(-95%); }
        28%  { opacity: 0.96; }
        76%  { opacity: 0.88; }
        100% { opacity: 0; transform: skewX(-24deg) translateX(310%); }
      }

      .gsr-ml-wrap { position: absolute; inset: 0; display: flex; perspective: 1100px; }
      .gsr-ml-slat {
        flex: 1; height: 100%; transform-origin: left center;
        background-color: var(--gsr-bg-elevated, #151525);
        background-image: linear-gradient(180deg, var(--gsr-accent-soft, rgba(124,58,237,0.28)), var(--gsr-bg-canvas, #0d0d14));
        border-right: 1px solid var(--gsr-accent-border, rgba(167,139,250,0.42));
        opacity: 0;
        animation: gsrLouverFlip var(--gsr-ml-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-ml-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-ml-slat {
        background-color: var(--gsr-bg-elevated, #ffffff);
        background-image: linear-gradient(180deg, rgba(124,58,237,0.20), #f1f5f9);
      }
      @keyframes gsrLouverFlip {
        0%   { opacity: 0; transform: rotateY(88deg); }
        34%  { opacity: 0.96; transform: rotateY(0deg); }
        68%  { opacity: 0.85; transform: rotateY(-12deg); }
        100% { opacity: 0; transform: rotateY(-88deg); }
      }

      .gsr-mi-ring {
        position: absolute; left: 50%; top: 50%;
        width: 130vmax; height: 130vmax; margin-left: -65vmax; margin-top: -65vmax;
        border-radius: 50%; border: 3px solid var(--gsr-accent, #7c3aed);
        background: radial-gradient(circle, rgba(124,58,237,0.34) 0%, var(--gsr-bg-modal, #0d0d14) 48%, transparent 72%);
        box-shadow: 0 0 42px var(--gsr-accent, #7c3aed), inset 0 0 32px #22d3ee;
        transform: scale(0.05); opacity: 0;
        animation: gsrIrisPulse var(--gsr-mi-dur, 680ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mi-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mi-ring {
        border-color: #6d28d9;
        background: radial-gradient(circle, rgba(109,40,217,0.32) 0%, rgba(248,250,252,0.88) 48%, transparent 72%);
        box-shadow: 0 0 36px rgba(109,40,217,0.52), inset 0 0 26px rgba(2,132,199,0.45);
      }
      .gsr-mi-blip {
        position: absolute; width: 9px; height: 9px; border-radius: 50%;
        box-shadow: 0 0 14px currentColor; opacity: 0;
        animation: gsrBlipFlash var(--gsr-mi-dur, 660ms) ease-out var(--gsr-mi-delay, 60ms) forwards;
      }
      @keyframes gsrIrisPulse {
        0%   { opacity: 0.96; transform: scale(0.05); }
        52%  { opacity: 0.88; transform: scale(0.68); }
        100% { opacity: 0;    transform: scale(1.18); }
      }
      @keyframes gsrBlipFlash {
        0%   { opacity: 0; transform: scale(0.4); }
        38%  { opacity: 1; transform: scale(1.45); }
        100% { opacity: 0; transform: scale(0.7); }
      }

      .gsr-mg-grid { position: absolute; inset: 0; display: grid; gap: 4px; padding: 3px; }
      .gsr-mg-tile {
        border-radius: 6px;
        background-color: var(--gsr-bg-elevated, #151525);
        background-image: linear-gradient(135deg, var(--gsr-accent-soft, rgba(124,58,237,0.32)), transparent);
        border: 1px solid var(--gsr-accent-border, rgba(167,139,250,0.48));
        opacity: 0; transform: scale(0.58);
        animation: gsrGridSnap var(--gsr-mg-dur, 660ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mg-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mg-tile { background-color: #ffffff; border-color: rgba(109, 40, 217, 0.42); }
      @keyframes gsrGridSnap {
        0%   { opacity: 0; transform: scale(0.58); }
        36%  { opacity: 0.96; transform: scale(1.03); }
        70%  { opacity: 0.84; transform: scale(1); }
        100% { opacity: 0; transform: scale(0.90); }
      }

      .gsr-md-veil {
        position: absolute; inset: 0;
        background: radial-gradient(circle at 50% 45%, var(--gsr-accent-soft, rgba(124,58,237,0.22)), var(--gsr-bg-modal, #0d0d14) 72%);
        opacity: 0.95; animation: gsrGlassFade var(--gsr-md-dur, 520ms) ease-out forwards;
      }
      @keyframes gsrGlassFade {
        0%   { opacity: 0.94; transform: scale(0.965); }
        100% { opacity: 0;    transform: scale(1.02); }
      }

      .gsr-mo-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(185px, 1fr)); gap: 8px; margin-bottom: 12px; }
      .gsr-mo-card {
        padding: 9px 10px; border-radius: 9px; cursor: pointer; text-align: left;
        border: 1.5px solid var(--gsr-border-subtle); background: var(--gsr-bg-surface);
        color: var(--gsr-text-primary); display: flex; flex-direction: column; gap: 4px;
      }
      .gsr-mo-card.active { border-color: var(--gsr-accent-border); background: var(--gsr-accent-soft); }
      .gsr-mo-card-hdr { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 11.5px; font-weight: 800; }
      .gsr-mo-badge {
        font-size: 9px; font-weight: 800; padding: 1px 6px; border-radius: 999px;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border); color: var(--gsr-text-secondary); white-space: nowrap;
      }
      .gsr-mo-bar-row {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
        padding: 10px 12px; border-radius: 9px; border: 1px solid var(--gsr-border-subtle); background: var(--gsr-bg-surface);
      }
    `;
    document.head.appendChild(st);
  }

  registerEntrancePack("cuboid_monolith", {
    name: "Cuboid Skyline",
    badge: "Default",
    desc: "22 varied-width 2.5D theme-styled columns pop at staggered heights and build upward across the entire app + topbar.",
    durationMs: 860,
    useBottomClip: true,
    render: function (stage, ctx) {
      const isWidget = ctx.target === "widget";
      const barCount = isWidget ? 11 : 22;
      const widths = [0.55, 1.55, 0.72, 1.80, 0.62, 1.35, 0.90, 1.65, 0.58, 1.25, 0.85, 1.75, 0.64, 1.40, 0.78, 1.60, 0.52, 1.30, 0.95, 1.50, 0.68, 1.20];
      const pops   = [0.24, 0.78, 0.36, 0.92, 0.44, 0.68, 0.28, 0.86, 0.52, 0.74, 0.32, 0.94, 0.48, 0.70, 0.38, 0.84, 0.26, 0.64, 0.42, 0.88, 0.34, 0.62];
      const peaks  = [0.96, 1.03, 0.98, 1.04, 0.97, 1.02, 1.0, 1.04, 0.98, 1.02, 0.99];
      const wrap = document.createElement("div");
      wrap.className = "gsr-mc-wrap";
      wrap.style.setProperty("--gsr-mc-gap", isWidget ? "3px" : "6px");

      const baseDur = Math.round(680 * ctx.mult);
      const stagger = Math.round((isWidget ? 24 : 18) * ctx.mult);
      let maxDelay = 0;

      for (let i = 0; i < barCount; i++) {
        const bar = document.createElement("div");
        bar.className = "gsr-mc-bar";
        bar.style.setProperty("--gsr-mc-grow", String(widths[i % widths.length]));
        bar.style.setProperty("--gsr-mc-pop", String(pops[i % pops.length]));
        bar.style.setProperty("--gsr-mc-peak", String(peaks[i % peaks.length]));
        bar.style.setProperty("--gsr-mc-dur", baseDur + "ms");
        const wave = Math.abs(i - (barCount - 1) * 0.42);
        const jitter = ((i * 37) % 5) * 16 * ctx.mult;
        const delayMs = Math.round(wave * stagger + jitter);
        if (delayMs > maxDelay) maxDelay = delayMs;
        bar.style.setProperty("--gsr-mc-delay", delayMs + "ms");
        wrap.appendChild(bar);
      }
      stage.appendChild(wrap);
      return { revealDelayMs: Math.round(baseDur * 0.46), totalMs: baseDur + maxDelay + 110 };
    }
  });

  registerEntrancePack("voronoi_assemble", {
    name: "Voronoi Pitch Assemble",
    badge: "Experimental",
    desc: "Geometric Delaunay/Voronoi spatial shards float in from 0% opacity and snap magnetically together.",
    durationMs: 820,
    render: function (stage, ctx) {
      const svgNS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("class", "gsr-mv-svg");
      svg.setAttribute("viewBox", "0 0 100 100");
      svg.setAttribute("preserveAspectRatio", "none");

      const shards = [
        { pts: "0,0 28,0 20,34 0,26",        dx: -14, dy: -16, rot: -10 },
        { pts: "28,0 56,0 48,30 20,34",      dx: -4,  dy: -18, rot: 7 },
        { pts: "56,0 82,0 74,36 48,30",      dx: 6,   dy: -16, rot: -8 },
        { pts: "82,0 100,0 100,32 74,36",    dx: 16,  dy: -12, rot: 11 },
        { pts: "0,26 20,34 26,68 0,62",      dx: -18, dy: 4,   rot: 9 },
        { pts: "20,34 48,30 54,66 26,68",    dx: -8,  dy: 10,  rot: -6 },
        { pts: "48,30 74,36 78,70 54,66",    dx: 8,   dy: -8,  rot: 8 },
        { pts: "74,36 100,32 100,68 78,70",  dx: 18,  dy: 6,   rot: -10 },
        { pts: "0,62 26,68 18,100 0,100",    dx: -16, dy: 16,  rot: -9 },
        { pts: "26,68 54,66 46,100 18,100",  dx: -6,  dy: 20,  rot: 6 },
        { pts: "54,66 78,70 76,100 46,100",  dx: 6,   dy: 18,  rot: -7 },
        { pts: "78,70 100,68 100,100 76,100",dx: 16,  dy: 16,  rot: 10 }
      ];
      const dur = Math.round(680 * ctx.mult);
      let maxD = 0;
      shards.forEach((sh, i) => {
        const poly = document.createElementNS(svgNS, "polygon");
        poly.setAttribute("points", sh.pts);
        poly.setAttribute("class", "gsr-mv-shard");
        const delay = Math.round(i * 18 * ctx.mult);
        if (delay > maxD) maxD = delay;
        poly.style.setProperty("--gsr-mv-dx", sh.dx + "px");
        poly.style.setProperty("--gsr-mv-dy", sh.dy + "px");
        poly.style.setProperty("--gsr-mv-rot", sh.rot + "deg");
        poly.style.setProperty("--gsr-mv-dur", dur + "ms");
        poly.style.setProperty("--gsr-mv-delay", delay + "ms");
        svg.appendChild(poly);
      });
      stage.appendChild(svg);
      return { revealDelayMs: Math.round(dur * 0.48), totalMs: dur + maxD + 90 };
    }
  });

  registerEntrancePack("blueprint_trace", {
    name: "Tactical Blueprint Trace",
    badge: "Experimental",
    desc: "Glowing vector lines sketch the frame, topbar line, and pitch geometry before flooding in the workspace.",
    durationMs: 780,
    render: function (stage, ctx) {
      const dur = Math.round(740 * ctx.mult);
      const bg = document.createElement("div");
      bg.className = "gsr-mb-bg";
      bg.style.setProperty("--gsr-mb-dur", dur + "ms");
      stage.appendChild(bg);

      const svgNS = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(svgNS, "svg");
      svg.setAttribute("class", "gsr-mb-svg");
      svg.setAttribute("viewBox", "0 0 100 100");
      svg.setAttribute("preserveAspectRatio", "none");

      const paths = [
        { d: "M 2 2 L 98 2 L 98 98 L 2 98 Z", cls: "gsr-mb-line" },
        { d: "M 2 10 L 98 10",                cls: "gsr-mb-line cyan" },
        { d: "M 50 10 L 50 98",               cls: "gsr-mb-line" },
        { d: "M 36 54 A 14 14 0 1 0 64 54 A 14 14 0 1 0 36 54", cls: "gsr-mb-line cyan" },
        { d: "M 2 32 L 16 32 L 16 76 L 2 76", cls: "gsr-mb-line" },
        { d: "M 98 32 L 84 32 L 84 76 L 98 76", cls: "gsr-mb-line" }
      ];
      paths.forEach((p) => {
        const el = document.createElementNS(svgNS, "path");
        el.setAttribute("d", p.d);
        el.setAttribute("class", p.cls);
        el.style.setProperty("--gsr-mb-dur", dur + "ms");
        svg.appendChild(el);
      });
      stage.appendChild(svg);
      return { revealDelayMs: Math.round(dur * 0.45), totalMs: dur + 60 };
    }
  });

  registerEntrancePack("prism_wave", {
    name: "Prism Wave Unfold",
    badge: "Experimental",
    desc: "Layered diagonal translucent glass ribbons sweep across the full window with specular highlights.",
    durationMs: 760,
    render: function (stage, ctx) {
      const count = ctx.target === "widget" ? 4 : 7;
      const dur = Math.round(620 * ctx.mult);
      const step = Math.round(42 * ctx.mult);
      for (let i = 0; i < count; i++) {
        const rib = document.createElement("div");
        rib.className = "gsr-mp-ribbon";
        rib.style.setProperty("--gsr-mp-dur", dur + "ms");
        rib.style.setProperty("--gsr-mp-delay", Math.round(i * step) + "ms");
        stage.appendChild(rib);
      }
      return { revealDelayMs: Math.round(dur * 0.36), totalMs: dur + count * step + 80 };
    }
  });

  registerEntrancePack("kinetic_louvers", {
    name: "Kinetic 3D Louvers",
    badge: "Experimental",
    desc: "Perspective architectural slats flip 90deg in a smooth horizontal wave carrying your active theme material.",
    durationMs: 800,
    render: function (stage, ctx) {
      const count = ctx.target === "widget" ? 7 : 12;
      const wrap = document.createElement("div");
      wrap.className = "gsr-ml-wrap";
      const dur = Math.round(620 * ctx.mult);
      const step = Math.round(24 * ctx.mult);
      for (let i = 0; i < count; i++) {
        const slat = document.createElement("div");
        slat.className = "gsr-ml-slat";
        slat.style.setProperty("--gsr-ml-dur", dur + "ms");
        slat.style.setProperty("--gsr-ml-delay", Math.round(i * step) + "ms");
        wrap.appendChild(slat);
      }
      stage.appendChild(wrap);
      return { revealDelayMs: Math.round(dur * 0.44), totalMs: dur + count * step + 80 };
    }
  });

  registerEntrancePack("radar_iris", {
    name: "Sonar Target Lock",
    badge: "Tactical",
    desc: "High-contrast dual sonar rings and floating map-key target blips lock onto the viewport.",
    durationMs: 740,
    render: function (stage, ctx) {
      const dur = Math.round(640 * ctx.mult);
      [0, 110].forEach((d) => {
        const ring = document.createElement("div");
        ring.className = "gsr-mi-ring";
        ring.style.setProperty("--gsr-mi-dur", dur + "ms");
        ring.style.setProperty("--gsr-mi-delay", Math.round(d * ctx.mult) + "ms");
        stage.appendChild(ring);
      });
      const coords = [[22, 28], [76, 32], [34, 72], [68, 66], [52, 22], [82, 58]];
      coords.forEach((pt, idx) => {
        const blip = document.createElement("div");
        blip.className = "gsr-mi-blip";
        const col = NODE_KEY_PALETTE[idx % NODE_KEY_PALETTE.length].color;
        blip.style.left = pt[0] + "%";
        blip.style.top = pt[1] + "%";
        blip.style.backgroundColor = col;
        blip.style.color = col;
        blip.style.setProperty("--gsr-mi-dur", dur + "ms");
        blip.style.setProperty("--gsr-mi-delay", Math.round((60 + idx * 32) * ctx.mult) + "ms");
        stage.appendChild(blip);
      });
      return { revealDelayMs: Math.round(dur * 0.42), totalMs: dur + Math.round(240 * ctx.mult) };
    }
  });

  registerEntrancePack("tactical_grid", {
    name: "Quantum Matrix",
    badge: "Modular",
    desc: "Interference-wave mosaic tiles materialize diagonally across the entire viewport and topbar.",
    durationMs: 720,
    render: function (stage, ctx) {
      const isWidget = ctx.target === "widget";
      const cols = isWidget ? 5 : 8;
      const rows = isWidget ? 2 : 5;
      const grid = document.createElement("div");
      grid.className = "gsr-mg-grid";
      grid.style.gridTemplateColumns = "repeat(" + cols + ", 1fr)";
      grid.style.gridTemplateRows = "repeat(" + rows + ", 1fr)";
      const dur = Math.round(520 * ctx.mult);
      const step = Math.round(24 * ctx.mult);
      let maxDelay = 0;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const tile = document.createElement("div");
          tile.className = "gsr-mg-tile";
          const d = Math.round((r + c + ((r * c) % 2)) * step);
          if (d > maxDelay) maxDelay = d;
          tile.style.setProperty("--gsr-mg-dur", dur + "ms");
          tile.style.setProperty("--gsr-mg-delay", d + "ms");
          grid.appendChild(tile);
        }
      }
      stage.appendChild(grid);
      return { revealDelayMs: Math.round((dur + maxDelay) * 0.46), totalMs: dur + maxDelay + 70 };
    }
  });

  registerEntrancePack("glass_dissolve", {
    name: "Executive Bloom",
    badge: "Minimal",
    desc: "Understated focus-bloom veil for crisp, zero-distraction daily launches.",
    durationMs: 520,
    render: function (stage, ctx) {
      const dur = Math.round(500 * ctx.mult);
      const veil = document.createElement("div");
      veil.className = "gsr-md-veil";
      veil.style.setProperty("--gsr-md-dur", dur + "ms");
      stage.appendChild(veil);
      return { revealDelayMs: Math.round(dur * 0.25), totalMs: dur + 50 };
    }
  });

  registerEntrancePack("instant", {
    name: "Instant (Off)",
    badge: "Zero Delay",
    desc: "Disable window entrance transitions for immediate frame-1 display.",
    durationMs: 0,
    render: null
  });

  registerSplashPack("radar_discovery", {
    name: "3-Pulse Discovery",
    badge: "Floating Alpha",
    desc: "Borderless floating map-key pings illuminated by 3 expanding sonar pulses directly over your desktop."
  });
  registerSplashPack("classic_sweep", {
    name: "Pure Sonar Sweep",
    badge: "Minimal",
    desc: "Borderless floating 3-pulse sonar wave without floating ping nodes."
  });
  registerSplashPack("off", {
    name: "Skip Splash",
    badge: "Fast Boot",
    desc: "Launch directly into the Companion Widget without showing the boot splash."
  });

  function resolveContentRoot(target) {
    if (target === "widget") {
      return document.getElementById("gsrWidgetFrame") || document.body;
    }
    return document.querySelector(".app-shell") || document.body;
  }

  function clearStage() {
    if (activeCleanupTimer) {
      clearTimeout(activeCleanupTimer);
      activeCleanupTimer = null;
    }
    const existing = document.getElementById("gsrMotionStage");
    if (existing) existing.remove();
    document.querySelectorAll(".gsr-motion-preparing, .gsr-motion-revealing, .gsr-motion-clip-bottom, .gsr-motion-clip-open").forEach((el) => {
      el.classList.remove("gsr-motion-preparing", "gsr-motion-revealing", "gsr-motion-clip-bottom", "gsr-motion-clip-open");
    });
  }

  function prepareEntrance(target) {
    const prefs = getPrefs();
    const isWidget = target === "widget";
    if (isReducedMotion() || prefs.entrance_style === "instant") return false;
    if (isWidget && !prefs.apply_widget) return false;
    if (!isWidget && !prefs.apply_map) return false;
    injectStyles();
    const root = resolveContentRoot(target);
    if (root && root !== document.body) {
      root.classList.remove("gsr-motion-revealing", "gsr-motion-clip-open");
      root.classList.add("gsr-motion-preparing");
    }
    return true;
  }

  function playEntrance(target, opts) {
    const options = (opts && typeof opts === "object") ? opts : {};
    const prefs = getPrefs();
    const isWidget = target === "widget";
    const styleId = options.styleId || prefs.entrance_style;
    const pack = ENTRANCE_PACKS[styleId];

    clearStage();

    if (!options.force) {
      if (isReducedMotion()) return false;
      if (isWidget && !prefs.apply_widget) return false;
      if (!isWidget && !prefs.apply_map) return false;
    }
    if (!pack || typeof pack.render !== "function") {
      return false;
    }

    injectStyles();
    const mult = SPEED_MULTIPLIERS[options.speed || prefs.speed] || 1.0;
    const root = resolveContentRoot(target);

    if (root && root !== document.body) {
      root.classList.remove("gsr-motion-revealing", "gsr-motion-clip-open");
      root.classList.add("gsr-motion-preparing");
      if (pack.useBottomClip) root.classList.add("gsr-motion-clip-bottom");
    }

    const stage = document.createElement("div");
    stage.id = "gsrMotionStage";
    stage.setAttribute("data-motion-pack", pack.id);
    stage.setAttribute("data-motion-target", isWidget ? "widget" : "map");
    stage.style.setProperty("--gsr-m-radius", isWidget ? "12px" : "0px");
    document.body.appendChild(stage);

    const timing = pack.render(stage, { target: isWidget ? "widget" : "map", mult: mult }) || {
      revealDelayMs: 320,
      totalMs: 780
    };

    const revealMs = Math.max(80, Number(timing.revealDelayMs || 280));
    const totalMs = Math.max(revealMs + 140, Number(timing.totalMs || 780));

    setTimeout(() => {
      if (root && root !== document.body) {
        root.style.setProperty("--gsr-m-reveal-ms", Math.round(280 * mult) + "ms");
        root.classList.remove("gsr-motion-preparing", "gsr-motion-clip-bottom");
        root.classList.add("gsr-motion-revealing");
        if (pack.useBottomClip) root.classList.add("gsr-motion-clip-open");
      }
    }, revealMs);

    activeCleanupTimer = setTimeout(() => {
      clearStage();
    }, totalMs);

    return true;
  }

  function previewBoth(styleId) {
    const prefs = getPrefs();
    const chosen = styleId || prefs.entrance_style;
    playEntrance("map", { force: true, styleId: chosen });
    try {
      const api = window.pywebview && window.pywebview.api;
      if (api && typeof api.preview_motion_entrance === "function") {
        api.preview_motion_entrance(chosen);
      }
    } catch (_) {}
  }

  function previewSplash() {
    const prefs = getPrefs();
    try {
      const api = window.pywebview && window.pywebview.api;
      if (api && typeof api.preview_boot_splash === "function") {
        api.preview_boot_splash(prefs.splash_style === "off" ? "radar_discovery" : prefs.splash_style);
        return true;
      }
    } catch (_) {}
    return false;
  }

  function renderSettingsTabHtml() {
    const prefs = getPrefs();
    const entranceCards = getEntrancePacks().map((p) =>
      '<button type="button" class="gsr-mo-card' + (prefs.entrance_style === p.id ? " active" : "") + '" data-mo-entrance="' + esc(p.id) + '">' +
        '<div class="gsr-mo-card-hdr">' +
          "<span>" + esc(p.name) + (prefs.entrance_style === p.id ? " \u2713" : "") + "</span>" +
          '<span class="gsr-mo-badge">' + esc(p.badge) + "</span>" +
        "</div>" +
        '<span style="font-size:10px;color:var(--gsr-text-secondary);line-height:1.35">' + esc(p.desc) + "</span>" +
      "</button>"
    ).join("");

    const splashCards = getSplashPacks().map((p) =>
      '<button type="button" class="gsr-mo-card' + (prefs.splash_style === p.id ? " active" : "") + '" data-mo-splash="' + esc(p.id) + '">' +
        '<div class="gsr-mo-card-hdr">' +
          "<span>" + esc(p.name) + (prefs.splash_style === p.id ? " \u2713" : "") + "</span>" +
          '<span class="gsr-mo-badge">' + esc(p.badge) + "</span>" +
        "</div>" +
        '<span style="font-size:10px;color:var(--gsr-text-secondary);line-height:1.35">' + esc(p.desc) + "</span>" +
      "</button>"
    ).join("");

    const spdBtn = (val, lbl) =>
      '<button type="button" class="' + (prefs.speed === val ? "active" : "") + '" data-mo-speed="' + val + '">' + lbl + "</button>";

    return (
      '<div style="display:flex;flex-direction:column;gap:8px">' +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Window Entrance Animation (Covers Full App + Topbar)</div>' +
        '<div class="gsr-mo-grid">' + entranceCards + "</div>" +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Floating Per-Pixel-Alpha Boot Splash (3-Pulse Discovery)</div>' +
        '<div class="gsr-mo-grid">' + splashCards + "</div>" +
        '<div class="gsr-mo-bar-row">' +
          '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">' +
            '<span style="font-size:11px;font-weight:800;color:var(--gsr-text-secondary)">Tempo:</span>' +
            '<div class="gsr-ds-seg">' +
              spdBtn("brisk", "Brisk") +
              spdBtn("balanced", "Balanced") +
              spdBtn("cinematic", "Cinematic") +
            "</div>" +
          "</div>" +
          '<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">' +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrMoApplyWidgetCb"' + (prefs.apply_widget ? " checked" : "") + " /> Companion Widget</label>" +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrMoApplyMapCb"' + (prefs.apply_map ? " checked" : "") + " /> Full Map</label>" +
            '<button type="button" class="gsr-ds-btn" id="gsrMoPreviewSplashBtn">Preview Splash</button>' +
            '<button type="button" class="gsr-ds-btn primary" id="gsrMoPreviewBtn">Preview Entrance</button>' +
          "</div>" +
        "</div>" +
      "</div>"
    );
  }

  function bindSettingsTabEvents(containerEl, onRerender) {
    if (!containerEl) return;
    containerEl.querySelectorAll("[data-mo-entrance]").forEach((btn) => {
      btn.onclick = () => {
        const sid = btn.getAttribute("data-mo-entrance");
        setPrefs({ entrance_style: sid });
        if (typeof onRerender === "function") onRerender();
        if (sid !== "instant") previewBoth(sid);
      };
    });
    containerEl.querySelectorAll("[data-mo-splash]").forEach((btn) => {
      btn.onclick = () => {
        setPrefs({ splash_style: btn.getAttribute("data-mo-splash") });
        if (typeof onRerender === "function") onRerender();
      };
    });
    containerEl.querySelectorAll("[data-mo-speed]").forEach((btn) => {
      btn.onclick = () => {
        setPrefs({ speed: btn.getAttribute("data-mo-speed") });
        if (typeof onRerender === "function") onRerender();
      };
    });
    const cbW = containerEl.querySelector("#gsrMoApplyWidgetCb");
    if (cbW) cbW.onchange = () => { setPrefs({ apply_widget: Boolean(cbW.checked) }); };
    const cbM = containerEl.querySelector("#gsrMoApplyMapCb");
    if (cbM) cbM.onchange = () => { setPrefs({ apply_map: Boolean(cbM.checked) }); };
    const pvBtn = containerEl.querySelector("#gsrMoPreviewBtn");
    if (pvBtn) pvBtn.onclick = () => previewBoth();
    const pvSpBtn = containerEl.querySelector("#gsrMoPreviewSplashBtn");
    if (pvSpBtn) pvSpBtn.onclick = () => previewSplash();
  }

  window.addEventListener("gsr-play-entrance", (ev) => {
    const detail = (ev && ev.detail) || {};
    const target = detail.target || (document.documentElement.getAttribute("data-gsr-density") === "widget" ? "widget" : "map");
    playEntrance(target, detail);
  });

  window.GSRMotion = {
    STORE_KEY: STORE_KEY,
    NODE_KEY_PALETTE: NODE_KEY_PALETTE,
    DEFAULT_PREFS: DEFAULT_PREFS,
    registerEntrancePack: registerEntrancePack,
    registerSplashPack: registerSplashPack,
    getEntrancePacks: getEntrancePacks,
    getSplashPacks: getSplashPacks,
    getPrefs: getPrefs,
    setPrefs: setPrefs,
    resetPrefs: resetPrefs,
    prepareEntrance: prepareEntrance,
    playEntrance: playEntrance,
    previewBoth: previewBoth,
    previewSplash: previewSplash,
    clearStage: clearStage,
    renderSettingsTabHtml: renderSettingsTabHtml,
    bindSettingsTabEvents: bindSettingsTabEvents
  };
})();
