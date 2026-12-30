/* ============================================================================
 * Global Scouting Radar -- Pluggable Motion & Transition Engine (v3)
 * Cinema Prism Suite: Prism Wave Unfold (Default) + 5 High-Velocity Luminous
 * Theme-Adaptive Packs + Native 3-Act Eye/Pulse Splash Hook.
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
    brisk: 0.74,
    balanced: 1.0,
    cinematic: 1.38
  };

  const DEFAULT_PREFS = {
    splash_style: "radar_discovery",
    entrance_style: "prism_wave",
    speed: "balanced",
    apply_widget: true,
    apply_widget_toggle: true,
    apply_map: true
  };

  const LEGACY_ENTRANCE_ALIASES = {
    voronoi_assemble: "velocity_curtain",
    blueprint_trace: "horizon_scan",
    tactical_grid: "cuboid_monolith",
    glass_dissolve: "prism_wave"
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
      { id: key, name: key, desc: "", durationMs: 780, badge: "Prism", render: null },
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
    let entrance = String(src.entrance_style || DEFAULT_PREFS.entrance_style).trim().toLowerCase();
    if (LEGACY_ENTRANCE_ALIASES[entrance]) entrance = LEGACY_ENTRANCE_ALIASES[entrance];
    const speed = String(src.speed || DEFAULT_PREFS.speed).trim().toLowerCase();
    return {
      splash_style: SPLASH_PACKS[splash] ? splash : DEFAULT_PREFS.splash_style,
      entrance_style: ENTRANCE_PACKS[entrance] ? entrance : DEFAULT_PREFS.entrance_style,
      speed: SPEED_MULTIPLIERS[speed] ? speed : DEFAULT_PREFS.speed,
      apply_widget: typeof src.apply_widget === "boolean" ? src.apply_widget : DEFAULT_PREFS.apply_widget,
      apply_widget_toggle: typeof src.apply_widget_toggle === "boolean" ? src.apply_widget_toggle : DEFAULT_PREFS.apply_widget_toggle,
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
      .gsr-motion-preparing { opacity: 0 !important; }
      .gsr-motion-revealing {
        transition: opacity var(--gsr-m-reveal-ms, 290ms) cubic-bezier(0.22, 1, 0.36, 1),
                    clip-path var(--gsr-m-reveal-ms, 340ms) cubic-bezier(0.22, 1, 0.36, 1),
                    transform var(--gsr-m-reveal-ms, 290ms) cubic-bezier(0.22, 1, 0.36, 1) !important;
        opacity: 1 !important;
      }
      .gsr-motion-clip-bottom { clip-path: inset(100% 0 0 0) !important; }
      .gsr-motion-clip-open   { clip-path: inset(0 0 0 0) !important; }

      #gsrMotionStage {
        position: fixed;
        inset: 0px;
        z-index: 10900;
        pointer-events: none !important;
        overflow: hidden;
        border-radius: var(--gsr-m-radius, 0px);
      }

      .gsr-mp-ribbon {
        position: absolute;
        top: -40%; bottom: -40%;
        left: -48%; width: var(--gsr-mp-w, 54%);
        transform: skewX(-24deg) translateX(-125%);
        background: linear-gradient(
          90deg,
          transparent 0%,
          var(--gsr-accent-soft, rgba(124,58,237,0.34)) 26%,
          var(--gsr-bg-elevated, #151525) 56%,
          var(--gsr-accent, #7c3aed) 82%,
          #22d3ee 94%,
          transparent 100%
        );
        border-right: 2px solid rgba(34, 211, 238, 0.85);
        box-shadow: 0 0 28px rgba(34, 211, 238, 0.35), inset -6px 0 18px rgba(255, 255, 255, 0.25);
        opacity: 0;
        animation: gsrPrismSweep var(--gsr-mp-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mp-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mp-ribbon {
        background: linear-gradient(
          90deg,
          transparent 0%,
          rgba(124,58,237,0.22) 26%,
          rgba(255,255,255,0.92) 56%,
          rgba(109,40,217,0.44) 82%,
          rgba(2,132,199,0.58) 94%,
          transparent 100%
        );
        border-right-color: rgba(2, 132, 199, 0.82);
      }
      @keyframes gsrPrismSweep {
        0%   { opacity: 0; transform: skewX(-24deg) translateX(-105%); }
        24%  { opacity: 0.98; }
        76%  { opacity: 0.90; }
        100% { opacity: 0; transform: skewX(-24deg) translateX(325%); }
      }

      .gsr-vc-wing { position: absolute; top: -30%; bottom: -30%; width: 68%; opacity: 0; will-change: transform, opacity; }
      .gsr-vc-wing.left {
        left: -14%; transform: skewX(-18deg) translateX(0%);
        background: linear-gradient(90deg, var(--gsr-bg-canvas, #0d0d16) 0%, var(--gsr-bg-elevated, #171628) 64%, var(--gsr-accent, #7c3aed) 92%, #22d3ee 100%);
        border-right: 2.5px solid #22d3ee; box-shadow: 12px 0 36px rgba(34, 211, 238, 0.45);
        animation: gsrCurtainLeft var(--gsr-vc-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-vc-delay, 0ms) forwards;
      }
      .gsr-vc-wing.right {
        right: -14%; transform: skewX(-18deg) translateX(0%);
        background: linear-gradient(270deg, var(--gsr-bg-canvas, #0d0d16) 0%, var(--gsr-bg-elevated, #171628) 64%, var(--gsr-accent, #7c3aed) 92%, #e879f9 100%);
        border-left: 2.5px solid #e879f9; box-shadow: -12px 0 36px rgba(232, 121, 249, 0.42);
        animation: gsrCurtainRight var(--gsr-vc-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-vc-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-vc-wing.left {
        background: linear-gradient(90deg, #f8fafc 0%, #eef2ff 64%, rgba(109,40,217,0.45) 92%, rgba(2,132,199,0.75) 100%);
      }
      html[data-gsr-polarity="light"] .gsr-vc-wing.right {
        background: linear-gradient(270deg, #f8fafc 0%, #eef2ff 64%, rgba(109,40,217,0.45) 92%, rgba(192,38,211,0.68) 100%);
      }
      .gsr-vc-seam {
        position: absolute; top: -20%; bottom: -20%; left: 50%; width: 6px; margin-left: -3px;
        transform: skewX(-18deg);
        background: linear-gradient(180deg, transparent, #22d3ee, #ffffff, #e879f9, transparent);
        box-shadow: 0 0 32px #22d3ee, 0 0 56px #7c3aed; opacity: 0;
        animation: gsrSeamFlare var(--gsr-vc-dur, 620ms) ease-out forwards;
      }
      @keyframes gsrCurtainLeft {
        0%   { opacity: 0.98; transform: skewX(-18deg) translateX(4%); }
        22%  { opacity: 1;    transform: skewX(-18deg) translateX(-4%); }
        100% { opacity: 0;    transform: skewX(-18deg) translateX(-115%); }
      }
      @keyframes gsrCurtainRight {
        0%   { opacity: 0.98; transform: skewX(-18deg) translateX(-4%); }
        22%  { opacity: 1;    transform: skewX(-18deg) translateX(4%); }
        100% { opacity: 0;    transform: skewX(-18deg) translateX(115%); }
      }
      @keyframes gsrSeamFlare {
        0%   { opacity: 0; transform: skewX(-18deg) scaleX(0.4); }
        20%  { opacity: 1; transform: skewX(-18deg) scaleX(2.4); }
        100% { opacity: 0; transform: skewX(-18deg) scaleX(0.2); }
      }

      .gsr-hs-veil {
        position: absolute; inset: 0; transform-origin: top center;
        background: linear-gradient(180deg, var(--gsr-bg-modal, #0d0d16) 0%, var(--gsr-bg-elevated, #151426) 80%, rgba(124,58,237,0.52) 96%, transparent 100%);
        animation: gsrHorizonVeil var(--gsr-hs-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-hs-veil {
        background: linear-gradient(180deg, #f8fafc 0%, #ede9fe 80%, rgba(109,40,217,0.38) 96%, transparent 100%);
      }
      .gsr-hs-beam {
        position: absolute; left: -6%; right: -6%; height: 46px; bottom: -23px;
        background: linear-gradient(180deg, transparent 0%, rgba(124,58,237,0.55) 36%, #22d3ee 50%, #ffffff 54%, rgba(232,121,249,0.55) 68%, transparent 100%);
        filter: drop-shadow(0 0 22px #22d3ee); opacity: 0;
        animation: gsrHorizonBeam var(--gsr-hs-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-hs-delay, 0ms) forwards;
      }
      @keyframes gsrHorizonVeil {
        0%   { opacity: 0.96; transform: translateY(0%); }
        100% { opacity: 0;    transform: translateY(-108%); }
      }
      @keyframes gsrHorizonBeam {
        0%   { opacity: 0; transform: translateY(20px) scaleY(0.6); }
        16%  { opacity: 1; transform: translateY(-10vh) scaleY(1.2); }
        82%  { opacity: 0.95; transform: translateY(-96vh) scaleY(1.0); }
        100% { opacity: 0; transform: translateY(-112vh) scaleY(0.4); }
      }

      .gsr-mc-wrap { position: absolute; inset: 0; display: flex; align-items: flex-end; gap: var(--gsr-mc-gap, 5px); padding: 0 2px; perspective: 900px; }
      .gsr-mc-bar {
        position: relative; height: 100%; flex-grow: var(--gsr-mc-grow, 1); flex-basis: 0;
        transform-origin: bottom center; border-radius: 7px 7px 2px 2px; opacity: 0; will-change: transform, opacity;
        background: linear-gradient(180deg, rgba(34, 211, 238, 0.78) 0%, var(--gsr-accent, #7c3aed) 18%, var(--gsr-accent-soft, rgba(124, 58, 237, 0.34)) 55%, var(--gsr-bg-elevated, rgba(20, 20, 34, 0.86)) 100%);
        border: 1px solid rgba(34, 211, 238, 0.55);
        box-shadow: 0 0 22px rgba(124, 58, 237, 0.36), inset 0 3px 0 rgba(255, 255, 255, 0.65);
        animation: gsrPrismCuboidRise var(--gsr-mc-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mc-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-mc-bar {
        background: linear-gradient(180deg, rgba(2,132,199,0.75) 0%, rgba(109,40,217,0.48) 22%, rgba(255,255,255,0.88) 70%, rgba(241,245,249,0.92) 100%);
        border-color: rgba(2, 132, 199, 0.62);
      }
      @keyframes gsrPrismCuboidRise {
        0%   { opacity: 0; transform: translateY(32px) skewY(-6deg) scaleY(0.08); }
        34%  { opacity: 0.96; transform: translateY(0px) skewY(-2deg) scaleY(var(--gsr-mc-pop, 0.72)); }
        68%  { opacity: 0.92; transform: translateY(-6px) skewY(0deg) scaleY(1.04); }
        100% { opacity: 0; transform: translateY(-28px) scaleY(1.08); }
      }

      .gsr-ov-arc {
        position: absolute; left: 50%; top: 50%;
        width: 145vmax; height: 145vmax; margin-left: -72.5vmax; margin-top: -72.5vmax; border-radius: 50%;
        background: conic-gradient(from 0deg, transparent 0deg, rgba(124, 58, 237, 0.58) 48deg, rgba(34, 211, 238, 0.82) 92deg, transparent 138deg, rgba(232, 121, 249, 0.52) 210deg, rgba(34, 211, 238, 0.76) 258deg, transparent 310deg);
        -webkit-mask-image: radial-gradient(circle, transparent 36%, #000 54%, transparent 72%);
        mask-image: radial-gradient(circle, transparent 36%, #000 54%, transparent 72%);
        opacity: 0;
        animation: gsrOrbitalSpin var(--gsr-ov-dur, 760ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-ov-delay, 0ms) forwards;
      }
      .gsr-ov-blip {
        position: absolute; width: 10px; height: 10px; border-radius: 50%;
        box-shadow: 0 0 18px currentColor, 0 0 32px currentColor; opacity: 0;
        animation: gsrOrbitalFlare var(--gsr-ov-dur, 720ms) ease-out var(--gsr-ov-delay, 50ms) forwards;
      }
      @keyframes gsrOrbitalSpin {
        0%   { opacity: 0; transform: scale(0.08) rotate(-75deg); }
        38%  { opacity: 0.95; transform: scale(0.62) rotate(18deg); }
        100% { opacity: 0; transform: scale(1.22) rotate(115deg); }
      }
      @keyframes gsrOrbitalFlare {
        0%   { opacity: 0; transform: scale(0.3); }
        35%  { opacity: 1; transform: scale(1.6); }
        100% { opacity: 0; transform: scale(0.6); }
      }

      .gsr-sg-plate {
        position: absolute; top: -25%; bottom: -25%; left: var(--gsr-sg-left, 0%); width: 34%;
        transform-origin: center;
        background: linear-gradient(155deg, rgba(255,255,255,0.22) 0%, var(--gsr-accent-soft, rgba(124,58,237,0.34)) 35%, var(--gsr-bg-elevated, rgba(16,16,28,0.92)) 78%, rgba(34,211,238,0.48) 100%);
        border: 1px solid rgba(167, 139, 250, 0.55);
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.45);
        opacity: 0;
        animation: gsrSilkUnfurl var(--gsr-sg-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-sg-delay, 0ms) forwards;
      }
      html[data-gsr-polarity="light"] .gsr-sg-plate {
        background: linear-gradient(155deg, rgba(255,255,255,0.92) 0%, rgba(124,58,237,0.20) 42%, rgba(241,245,249,0.92) 82%, rgba(2,132,199,0.38) 100%);
      }
      @keyframes gsrSilkUnfurl {
        0%   { opacity: 0; transform: skewX(-16deg) translateY(38%) scale(0.92); }
        34%  { opacity: 0.96; transform: skewX(-16deg) translateY(0%) scale(1.0); }
        100% { opacity: 0; transform: skewX(-16deg) translateY(-42%) scale(1.04); }
      }

      .gsr-wm-collapse {
        position: absolute; top: -40%; bottom: -40%; left: -45%; width: 58%;
        transform: skewX(24deg) translateX(260%);
        background: linear-gradient(270deg, transparent 0%, var(--gsr-accent-soft, rgba(124,58,237,0.34)) 28%, var(--gsr-bg-elevated, #151525) 56%, var(--gsr-accent, #7c3aed) 82%, #22d3ee 94%, transparent 100%);
        border-left: 2px solid rgba(34, 211, 238, 0.85);
        box-shadow: 0 0 24px rgba(34, 211, 238, 0.35);
        animation: gsrCollapseSweep var(--gsr-wm-dur, 240ms) cubic-bezier(0.4, 0, 0.2, 1) var(--gsr-wm-delay, 0ms) forwards;
      }
      @keyframes gsrCollapseSweep {
        0%   { opacity: 0; transform: skewX(24deg) translateX(250%); }
        25%  { opacity: 0.96; }
        100% { opacity: 0; transform: skewX(24deg) translateX(-120%); }
      }
      .gsr-wm-shimmer {
        position: absolute; inset: 0;
        background: linear-gradient(90deg, transparent 0%, rgba(124,58,237,0.35) 38%, rgba(34,211,238,0.72) 52%, transparent 100%);
        transform: translateX(-110%);
        animation: gsrPillShimmer 320ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }
      @keyframes gsrPillShimmer {
        0%   { opacity: 0.9; transform: translateX(-110%); }
        100% { opacity: 0;   transform: translateX(120%); }
      }

      .gsr-mo-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 8px; margin-bottom: 12px; }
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

  registerEntrancePack("prism_wave", {
    name: "Prism Wave Unfold",
    badge: "Default",
    desc: "Layered diagonal translucent glass ribbons with chromatic violet-to-cyan refraction edges sweep across the entire app.",
    durationMs: 780,
    render: function (stage, ctx) {
      const count = ctx.target === "widget" ? 5 : 8;
      const widths = [44, 56, 48, 62, 50, 58, 46, 54];
      const dur = Math.round(640 * ctx.mult);
      const step = Math.round((ctx.target === "widget" ? 36 : 38) * ctx.mult);
      for (let i = 0; i < count; i++) {
        const rib = document.createElement("div");
        rib.className = "gsr-mp-ribbon";
        rib.style.setProperty("--gsr-mp-w", widths[i % widths.length] + "%");
        rib.style.setProperty("--gsr-mp-dur", dur + "ms");
        rib.style.setProperty("--gsr-mp-delay", Math.round(i * step) + "ms");
        stage.appendChild(rib);
      }
      return { revealDelayMs: Math.round(dur * 0.34), totalMs: dur + count * step + 90 };
    }
  });

  registerEntrancePack("velocity_curtain", {
    name: "Velocity Light Curtain",
    badge: "Cinema",
    desc: "Twin opposing prismatic glass curtains split open from a glowing center seam flash, revealing the workspace with speed.",
    durationMs: 760,
    render: function (stage, ctx) {
      const dur = Math.round(680 * ctx.mult);
      const seam = document.createElement("div");
      seam.className = "gsr-vc-seam";
      seam.style.setProperty("--gsr-vc-dur", Math.round(dur * 0.85) + "ms");
      stage.appendChild(seam);

      [0, 55].forEach((d) => {
        ["left", "right"].forEach((side) => {
          const w = document.createElement("div");
          w.className = "gsr-vc-wing " + side;
          w.style.setProperty("--gsr-vc-dur", dur + "ms");
          w.style.setProperty("--gsr-vc-delay", Math.round(d * ctx.mult) + "ms");
          stage.appendChild(w);
        });
      });
      return { revealDelayMs: Math.round(dur * 0.28), totalMs: dur + Math.round(130 * ctx.mult) };
    }
  });

  registerEntrancePack("horizon_scan", {
    name: "Chromatic Horizon Sweep",
    badge: "Cinema",
    desc: "An anamorphic cyan-and-violet light beam glides smoothly upward across the entire app + topbar, unveiling UI behind it.",
    durationMs: 760,
    useBottomClip: true,
    render: function (stage, ctx) {
      const dur = Math.round(700 * ctx.mult);
      const veil = document.createElement("div");
      veil.className = "gsr-hs-veil";
      veil.style.setProperty("--gsr-hs-dur", dur + "ms");
      stage.appendChild(veil);

      [0, 75].forEach((d) => {
        const beam = document.createElement("div");
        beam.className = "gsr-hs-beam";
        beam.style.setProperty("--gsr-hs-dur", dur + "ms");
        beam.style.setProperty("--gsr-hs-delay", Math.round(d * ctx.mult) + "ms");
        stage.appendChild(beam);
      });
      return { revealDelayMs: Math.round(dur * 0.22), totalMs: dur + Math.round(120 * ctx.mult) };
    }
  });

  registerEntrancePack("cuboid_monolith", {
    name: "Prism Cuboid Cascade",
    badge: "Glass 3D",
    desc: "Translucent glowing glass prism columns sweep upward in a diagonal wave with cyan specular caps.",
    durationMs: 800,
    useBottomClip: true,
    render: function (stage, ctx) {
      const isWidget = ctx.target === "widget";
      const barCount = isWidget ? 10 : 18;
      const widths = [0.65, 1.45, 0.85, 1.65, 0.72, 1.30, 0.95, 1.55, 0.68, 1.35];
      const pops   = [0.42, 0.84, 0.56, 0.92, 0.48, 0.78, 0.62, 0.88, 0.50, 0.80];
      const wrap = document.createElement("div");
      wrap.className = "gsr-mc-wrap";
      wrap.style.setProperty("--gsr-mc-gap", isWidget ? "3px" : "6px");

      const baseDur = Math.round(640 * ctx.mult);
      const step = Math.round((isWidget ? 24 : 18) * ctx.mult);
      let maxD = 0;

      for (let i = 0; i < barCount; i++) {
        const bar = document.createElement("div");
        bar.className = "gsr-mc-bar";
        bar.style.setProperty("--gsr-mc-grow", String(widths[i % widths.length]));
        bar.style.setProperty("--gsr-mc-pop", String(pops[i % pops.length]));
        bar.style.setProperty("--gsr-mc-dur", baseDur + "ms");
        const delayMs = Math.round(i * step);
        if (delayMs > maxD) maxD = delayMs;
        bar.style.setProperty("--gsr-mc-delay", delayMs + "ms");
        wrap.appendChild(bar);
      }
      stage.appendChild(wrap);
      return { revealDelayMs: Math.round(baseDur * 0.42), totalMs: baseDur + maxD + 90 };
    }
  });

  registerEntrancePack("radar_iris", {
    name: "Orbital Prism Vortex",
    badge: "Tactical",
    desc: "Swirling luminous conic prism arcs and orbiting map-key light flares expand rapidly from center.",
    durationMs: 780,
    render: function (stage, ctx) {
      const dur = Math.round(700 * ctx.mult);
      [0, 95].forEach((d) => {
        const arc = document.createElement("div");
        arc.className = "gsr-ov-arc";
        arc.style.setProperty("--gsr-ov-dur", dur + "ms");
        arc.style.setProperty("--gsr-ov-delay", Math.round(d * ctx.mult) + "ms");
        stage.appendChild(arc);
      });
      const coords = [[20, 26], [78, 30], [32, 74], [70, 68], [50, 20], [84, 56]];
      coords.forEach((pt, idx) => {
        const blip = document.createElement("div");
        blip.className = "gsr-ov-blip";
        const col = NODE_KEY_PALETTE[idx % NODE_KEY_PALETTE.length].color;
        blip.style.left = pt[0] + "%";
        blip.style.top = pt[1] + "%";
        blip.style.backgroundColor = col;
        blip.style.color = col;
        blip.style.setProperty("--gsr-ov-dur", dur + "ms");
        blip.style.setProperty("--gsr-ov-delay", Math.round((45 + idx * 28) * ctx.mult) + "ms");
        stage.appendChild(blip);
      });
      return { revealDelayMs: Math.round(dur * 0.36), totalMs: dur + Math.round(200 * ctx.mult) };
    }
  });

  registerEntrancePack("kinetic_louvers", {
    name: "Silk Glass Unfurl",
    badge: "Broadcast",
    desc: "Wide overlapping angled frosted-glass plates glide upward in a crisp sports-broadcast unfurl.",
    durationMs: 760,
    render: function (stage, ctx) {
      const count = ctx.target === "widget" ? 4 : 6;
      const dur = Math.round(640 * ctx.mult);
      const step = Math.round(40 * ctx.mult);
      for (let i = 0; i < count; i++) {
        const pl = document.createElement("div");
        pl.className = "gsr-sg-plate";
        pl.style.setProperty("--gsr-sg-left", Math.round((i * (100 / count)) - 8) + "%");
        pl.style.setProperty("--gsr-sg-dur", dur + "ms");
        pl.style.setProperty("--gsr-sg-delay", Math.round(i * step) + "ms");
        stage.appendChild(pl);
      }
      return { revealDelayMs: Math.round(dur * 0.38), totalMs: dur + count * step + 80 };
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
    name: "3-Act Eye & Pulse",
    badge: "Floating Alpha",
    desc: "Map-key pings appear sequentially, central eye opens, then 3 sonar pulses illuminate every job."
  });
  registerSplashPack("classic_sweep", {
    name: "Pure Eye & Sonar",
    badge: "Minimal",
    desc: "Borderless floating eye opening + 3-pulse sonar wave without floating ping nodes."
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
    let styleId = String(options.styleId || prefs.entrance_style || DEFAULT_PREFS.entrance_style).toLowerCase();
    if (LEGACY_ENTRANCE_ALIASES[styleId]) styleId = LEGACY_ENTRANCE_ALIASES[styleId];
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
      revealDelayMs: 280,
      totalMs: 760
    };

    const revealMs = Math.max(80, Number(timing.revealDelayMs || 260));
    const totalMs = Math.max(revealMs + 140, Number(timing.totalMs || 760));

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
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Window Entrance Animation (Cinema Prism Suite)</div>' +
        '<div class="gsr-mo-grid">' + entranceCards + "</div>" +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Floating Per-Pixel-Alpha Boot Splash</div>' +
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
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrMoApplyToggleCb"' + (prefs.apply_widget_toggle ? " checked" : "") + " /> Widget Expand/Collapse</label>" +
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
    const cbT = containerEl.querySelector("#gsrMoApplyToggleCb");
    if (cbT) cbT.onchange = () => { setPrefs({ apply_widget_toggle: Boolean(cbT.checked) }); };
    const cbM = containerEl.querySelector("#gsrMoApplyMapCb");
    if (cbM) cbM.onchange = () => { setPrefs({ apply_map: Boolean(cbM.checked) }); };
    const pvBtn = containerEl.querySelector("#gsrMoPreviewBtn");
    if (pvBtn) pvBtn.onclick = () => previewBoth();
    const pvSpBtn = containerEl.querySelector("#gsrMoPreviewSplashBtn");
    if (pvSpBtn) {
      pvSpBtn.onclick = () => {
        if (pvSpBtn.disabled) return;
        const ok = previewSplash();
        pvSpBtn.textContent = ok ? "Playing Splash..." : "Desktop Only";
        pvSpBtn.disabled = true;
        setTimeout(() => {
          pvSpBtn.textContent = "Preview Splash";
          pvSpBtn.disabled = false;
        }, ok ? 3450 : 1200);
      };
    }
  }

  function playWidgetMorph(direction, opts) {
    const dir = String(direction || "expand").toLowerCase();
    const prefs = getPrefs();
    const options = (opts && typeof opts === "object") ? opts : {};
    if (!options.force) {
      if (isReducedMotion() || !prefs.apply_widget_toggle || prefs.entrance_style === "instant") return false;
    }
    if (dir === "expand") {
      return playEntrance("widget", { force: !!options.force, speed: "brisk", styleId: options.styleId || prefs.entrance_style });
    }
    clearStage();
    injectStyles();
    const stage = document.createElement("div");
    stage.id = "gsrMotionStage";
    stage.setAttribute("data-motion-pack", dir === "collapse" ? "widget_collapse" : "widget_collapse_settle");
    stage.setAttribute("data-motion-target", "widget");
    stage.style.setProperty("--gsr-m-radius", "12px");
    if (dir === "collapse") {
      const root = resolveContentRoot("widget");
      if (root && root !== document.body) {
        root.style.setProperty("--gsr-m-reveal-ms", "140ms");
        root.classList.add("gsr-motion-preparing");
      }
      [0, 35, 70].forEach((d) => {
        const w = document.createElement("div");
        w.className = "gsr-wm-collapse";
        w.style.setProperty("--gsr-wm-dur", "240ms");
        w.style.setProperty("--gsr-wm-delay", d + "ms");
        stage.appendChild(w);
      });
      document.body.appendChild(stage);
      activeCleanupTimer = setTimeout(() => { clearStage(); }, 340);
      return true;
    }
    const sh = document.createElement("div");
    sh.className = "gsr-wm-shimmer";
    stage.appendChild(sh);
    document.body.appendChild(stage);
    activeCleanupTimer = setTimeout(() => { clearStage(); }, 360);
    return true;
  }

  window.addEventListener("gsr-widget-morph", (ev) => {
    const detail = (ev && ev.detail) || {};
    playWidgetMorph(detail.direction || "expand", detail);
  });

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
    playWidgetMorph: playWidgetMorph,
    previewBoth: previewBoth,
    previewSplash: previewSplash,
    clearStage: clearStage,
    renderSettingsTabHtml: renderSettingsTabHtml,
    bindSettingsTabEvents: bindSettingsTabEvents
  };
})();
