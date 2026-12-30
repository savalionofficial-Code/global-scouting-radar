/* ============================================================================
 * Global Scouting Radar -- Pluggable Motion & Transition Engine
 * Theme-adaptive entrance choreography & splash pack registry.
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
      { id: key, name: key, desc: "", durationMs: 740, badge: "Theme-Synced", render: null },
      spec,
      { id: key }
    );
    return true;
  }

  function registerSplashPack(id, spec) {
    const key = String(id || "").trim().toLowerCase();
    if (!key || !spec || typeof spec !== "object") return false;
    SPLASH_PACKS[key] = Object.assign(
      { id: key, name: key, desc: "", badge: "Canvas" },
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
        transition: opacity var(--gsr-m-reveal-ms, 260ms) cubic-bezier(0.22, 1, 0.36, 1) !important;
        opacity: 1 !important;
      }

      #gsrMotionStage {
        position: fixed;
        inset: var(--gsr-m-inset, 0px);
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
        gap: var(--gsr-mc-gap, 4px);
        padding: 0 2px;
        perspective: 720px;
      }
      .gsr-mc-bar {
        position: relative;
        height: 100%;
        flex-grow: var(--gsr-mc-grow, 1);
        flex-basis: 0;
        transform-origin: bottom center;
        border-radius: 5px 5px 3px 3px;
        opacity: 0;
        will-change: transform, opacity;
        background-color: var(--gsr-bg-elevated, #151525);
        background-image:
          linear-gradient(180deg, var(--gsr-accent, #7c3aed) 0%, var(--gsr-bg-elevated, #151525) 38%, var(--gsr-bg-canvas, #0d0d14) 100%);
        border: 1px solid var(--gsr-accent-border, rgba(167, 139, 250, 0.55));
        box-shadow:
          0 8px 18px rgba(0, 0, 0, 0.34),
          inset 0 2px 0 rgba(255, 255, 255, 0.32),
          inset -3px 0 8px rgba(0, 0, 0, 0.24);
        animation: gsrCuboidRise var(--gsr-mc-dur, 720ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mc-delay, 0ms) forwards;
      }
      .gsr-mc-bar::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 5px;
        border-radius: 4px 4px 0 0;
        background: linear-gradient(90deg, var(--gsr-accent, #7c3aed), var(--gsr-accent-2, #22d3ee));
        opacity: 0.92;
      }
      html[data-gsr-theme="gloss"] .gsr-mc-bar {
        background-image: linear-gradient(180deg, rgba(255,255,255,0.42) 0%, var(--gsr-accent-soft, rgba(124,58,237,0.34)) 32%, var(--gsr-bg-modal, #141422) 100%);
        backdrop-filter: blur(10px);
        box-shadow: 0 10px 22px rgba(0,0,0,0.28), inset 0 2px 0 rgba(255,255,255,0.68);
      }
      html[data-gsr-theme="carbon"] .gsr-mc-bar {
        background-color: #0e1017;
        background-image:
          repeating-linear-gradient(45deg, rgba(255,255,255,0.03) 0 4px, transparent 4px 8px),
          linear-gradient(180deg, var(--gsr-accent-soft, rgba(124,58,237,0.28)) 0%, #0e1017 48%);
        border-color: var(--gsr-accent-border, #a78bfa);
      }
      html[data-gsr-theme="tactical"] .gsr-mc-bar {
        background-image:
          repeating-linear-gradient(0deg, var(--gsr-border-subtle, rgba(255,255,255,0.12)) 0 1px, transparent 1px 14px),
          linear-gradient(180deg, var(--gsr-accent-soft, rgba(16,185,129,0.32)) 0%, var(--gsr-bg-elevated, #10201a) 55%);
        border-radius: 3px 3px 2px 2px;
      }
      html[data-gsr-theme="swirl"] .gsr-mc-bar {
        background-image: linear-gradient(165deg, var(--gsr-accent, #7c3aed) 0%, var(--gsr-accent-2, #22d3ee) 48%, var(--gsr-bg-elevated, #141424) 100%);
      }
      html[data-gsr-polarity="light"] .gsr-mc-bar {
        background-color: var(--gsr-bg-elevated, #ffffff);
        background-image: linear-gradient(180deg, var(--gsr-accent-soft, rgba(124,58,237,0.22)) 0%, var(--gsr-bg-elevated, #ffffff) 48%, var(--gsr-bg-surface, #f1f5f9) 100%);
        box-shadow: 0 8px 18px rgba(15, 23, 42, 0.16), inset 0 2px 0 rgba(255, 255, 255, 0.9);
      }
      @keyframes gsrCuboidRise {
        0% {
          opacity: 0;
          transform: translateY(14px) scaleY(0.05) scaleX(0.84);
        }
        28% {
          opacity: 0.98;
          transform: translateY(0px) scaleY(var(--gsr-mc-pop, 0.56)) scaleX(1.03);
        }
        58% {
          opacity: 1;
          transform: translateY(0px) scaleY(1.02) scaleX(1);
        }
        76% {
          opacity: 0.92;
          transform: translateY(0px) scaleY(1) scaleX(1);
        }
        100% {
          opacity: 0;
          transform: translateY(-10px) scaleY(1.04) scaleX(0.98);
        }
      }

      .gsr-mi-ring {
        position: absolute;
        left: 50%; top: 50%;
        width: 140vmax; height: 140vmax;
        margin-left: -70vmax; margin-top: -70vmax;
        border-radius: 50%;
        border: 3px solid var(--gsr-accent, #7c3aed);
        background: radial-gradient(circle, var(--gsr-accent-soft, rgba(124,58,237,0.25)) 0%, var(--gsr-bg-modal, #0d0d14) 55%, transparent 72%);
        box-shadow: 0 0 38px var(--gsr-accent, #7c3aed), inset 0 0 28px var(--gsr-accent-2, #22d3ee);
        transform: scale(0.04);
        opacity: 0;
        animation: gsrIrisPulse var(--gsr-mi-dur, 640ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }
      @keyframes gsrIrisPulse {
        0%   { opacity: 0.95; transform: scale(0.04); }
        55%  { opacity: 0.85; transform: scale(0.68); }
        100% { opacity: 0;    transform: scale(1.18); }
      }

      .gsr-mg-grid {
        position: absolute;
        inset: 0;
        display: grid;
        gap: 4px;
        padding: 3px;
      }
      .gsr-mg-tile {
        border-radius: 6px;
        background-color: var(--gsr-bg-elevated, #151525);
        background-image: linear-gradient(135deg, var(--gsr-accent-soft, rgba(124,58,237,0.24)), transparent);
        border: 1px solid var(--gsr-accent-border, rgba(167,139,250,0.42));
        opacity: 0;
        transform: scale(0.65);
        animation: gsrGridSnap var(--gsr-mg-dur, 660ms) cubic-bezier(0.22, 1, 0.36, 1) var(--gsr-mg-delay, 0ms) forwards;
      }
      @keyframes gsrGridSnap {
        0%   { opacity: 0; transform: scale(0.65); }
        38%  { opacity: 0.96; transform: scale(1.02); }
        72%  { opacity: 0.82; transform: scale(1); }
        100% { opacity: 0; transform: scale(0.92); }
      }

      .gsr-md-veil {
        position: absolute;
        inset: 0;
        background: linear-gradient(135deg, var(--gsr-accent-soft, rgba(124,58,237,0.18)), var(--gsr-bg-modal, #0d0d14));
        border: 1px solid var(--gsr-accent-border, rgba(167,139,250,0.35));
        opacity: 0.95;
        animation: gsrGlassFade var(--gsr-md-dur, 520ms) ease-out forwards;
      }
      @keyframes gsrGlassFade {
        0%   { opacity: 0.92; transform: scale(0.985); }
        100% { opacity: 0;    transform: scale(1.015); }
      }

      .gsr-mo-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
        gap: 8px;
        margin-bottom: 12px;
      }
      .gsr-mo-card {
        padding: 10px 11px;
        border-radius: 9px;
        cursor: pointer;
        text-align: left;
        border: 1.5px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-surface);
        color: var(--gsr-text-primary);
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
      .gsr-mo-card.active {
        border-color: var(--gsr-accent-border);
        background: var(--gsr-accent-soft);
      }
      .gsr-mo-card-hdr {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
        font-size: 12px;
        font-weight: 800;
      }
      .gsr-mo-badge {
        font-size: 9px;
        font-weight: 800;
        padding: 1px 6px;
        border-radius: 999px;
        background: var(--gsr-pill-bg);
        border: 1px solid var(--gsr-pill-border);
        color: var(--gsr-text-secondary);
      }
      .gsr-mo-bar-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        padding: 10px 12px;
        border-radius: 9px;
        border: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-surface);
      }
    `;
    document.head.appendChild(st);
  }

  registerEntrancePack("cuboid_monolith", {
    name: "Cuboid Monolith",
    badge: "Default",
    desc: "Slim 2.5D theme-styled cuboids pop in at varied sizes and build smoothly upward from 100% transparency.",
    durationMs: 760,
    render: function (stage, ctx) {
      const isWidget = ctx.target === "widget";
      const barCount = isWidget ? 9 : 16;
      const widths = [0.75, 1.25, 0.9, 1.4, 0.8, 1.3, 1.0, 0.85, 1.2, 0.95, 1.35, 0.8, 1.15, 0.9, 1.25, 0.85];
      const pops   = [0.34, 0.68, 0.45, 0.84, 0.52, 0.78, 0.40, 0.72, 0.60, 0.82, 0.48, 0.74, 0.56, 0.86, 0.44, 0.66];
      const wrap = document.createElement("div");
      wrap.className = "gsr-mc-wrap";
      wrap.style.setProperty("--gsr-mc-gap", isWidget ? "3px" : "5px");

      const baseDur = Math.round(620 * ctx.mult);
      const stagger = Math.round((isWidget ? 26 : 18) * ctx.mult);

      for (let i = 0; i < barCount; i++) {
        const bar = document.createElement("div");
        bar.className = "gsr-mc-bar";
        bar.style.setProperty("--gsr-mc-grow", String(widths[i % widths.length]));
        bar.style.setProperty("--gsr-mc-pop", String(pops[i % pops.length]));
        bar.style.setProperty("--gsr-mc-dur", baseDur + "ms");
        const centerDist = Math.abs(i - (barCount - 1) / 2);
        const delayMs = Math.round(centerDist * stagger + ((i % 3) * 14 * ctx.mult));
        bar.style.setProperty("--gsr-mc-delay", delayMs + "ms");
        wrap.appendChild(bar);
      }
      stage.appendChild(wrap);
      return {
        revealDelayMs: Math.round(baseDur * 0.56),
        totalMs: baseDur + Math.round((barCount / 2) * stagger) + 120
      };
    }
  });

  registerEntrancePack("radar_iris", {
    name: "Radar Iris",
    badge: "Tactical",
    desc: "Circular glowing radar aperture expands outward from center to unveil the workspace.",
    durationMs: 640,
    render: function (stage, ctx) {
      const dur = Math.round(620 * ctx.mult);
      const ring = document.createElement("div");
      ring.className = "gsr-mi-ring";
      ring.style.setProperty("--gsr-mi-dur", dur + "ms");
      stage.appendChild(ring);
      return { revealDelayMs: Math.round(dur * 0.42), totalMs: dur + 60 };
    }
  });

  registerEntrancePack("tactical_grid", {
    name: "Tactical Grid",
    badge: "Modular",
    desc: "Staggered pitch-zone tiles snap diagonally across the viewport before locking into view.",
    durationMs: 680,
    render: function (stage, ctx) {
      const isWidget = ctx.target === "widget";
      const cols = isWidget ? 4 : 6;
      const rows = isWidget ? 2 : 4;
      const grid = document.createElement("div");
      grid.className = "gsr-mg-grid";
      grid.style.gridTemplateColumns = "repeat(" + cols + ", 1fr)";
      grid.style.gridTemplateRows = "repeat(" + rows + ", 1fr)";
      const dur = Math.round(520 * ctx.mult);
      const step = Math.round(28 * ctx.mult);
      let maxDelay = 0;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const tile = document.createElement("div");
          tile.className = "gsr-mg-tile";
          const d = (r + c) * step;
          if (d > maxDelay) maxDelay = d;
          tile.style.setProperty("--gsr-mg-dur", dur + "ms");
          tile.style.setProperty("--gsr-mg-delay", d + "ms");
          grid.appendChild(tile);
        }
      }
      stage.appendChild(grid);
      return { revealDelayMs: Math.round((dur + maxDelay) * 0.48), totalMs: dur + maxDelay + 60 };
    }
  });

  registerEntrancePack("glass_dissolve", {
    name: "Glass Dissolve",
    badge: "Minimal",
    desc: "Subtle luxury opacity reveal with a soft micro-scale settle.",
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
    name: "Radar Discovery",
    badge: "Premium",
    desc: "Floating map node-key pings illuminated by an expanding sonar pulse and tactical sweep."
  });
  registerSplashPack("classic_sweep", {
    name: "Classic Sweep",
    badge: "Clean",
    desc: "Vector radar emblem with minimal boot stage bar."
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
    document.querySelectorAll(".gsr-motion-preparing, .gsr-motion-revealing").forEach((el) => {
      el.classList.remove("gsr-motion-preparing", "gsr-motion-revealing");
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
      root.classList.remove("gsr-motion-revealing");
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
      root.classList.remove("gsr-motion-revealing");
      root.classList.add("gsr-motion-preparing");
    }

    const stage = document.createElement("div");
    stage.id = "gsrMotionStage";
    stage.setAttribute("data-motion-pack", pack.id);
    stage.setAttribute("data-motion-target", isWidget ? "widget" : "map");
    if (isWidget) {
      const pad = document.body.classList.contains("transparent-cutout") ? "8px" : "0px";
      stage.style.setProperty("--gsr-m-inset", pad);
      stage.style.setProperty("--gsr-m-radius", "12px");
    } else {
      stage.style.setProperty("--gsr-m-inset", "0px");
      stage.style.setProperty("--gsr-m-radius", "0px");
    }
    document.body.appendChild(stage);

    const timing = pack.render(stage, { target: isWidget ? "widget" : "map", mult: mult }) || {
      revealDelayMs: 320,
      totalMs: 740
    };

    const revealMs = Math.max(80, Number(timing.revealDelayMs || 280));
    const totalMs = Math.max(revealMs + 120, Number(timing.totalMs || 740));

    setTimeout(() => {
      if (root && root !== document.body) {
        root.style.setProperty("--gsr-m-reveal-ms", Math.round(240 * mult) + "ms");
        root.classList.remove("gsr-motion-preparing");
        root.classList.add("gsr-motion-revealing");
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

  function renderSettingsTabHtml() {
    const prefs = getPrefs();
    const entranceCards = getEntrancePacks().map((p) =>
      '<button type="button" class="gsr-mo-card' + (prefs.entrance_style === p.id ? " active" : "") + '" data-mo-entrance="' + esc(p.id) + '">' +
        '<div class="gsr-mo-card-hdr">' +
          "<span>" + esc(p.name) + (prefs.entrance_style === p.id ? " \u2713" : "") + "</span>" +
          '<span class="gsr-mo-badge">' + esc(p.badge) + "</span>" +
        "</div>" +
        '<span style="font-size:10.5px;color:var(--gsr-text-secondary);line-height:1.35">' + esc(p.desc) + "</span>" +
      "</button>"
    ).join("");

    const splashCards = getSplashPacks().map((p) =>
      '<button type="button" class="gsr-mo-card' + (prefs.splash_style === p.id ? " active" : "") + '" data-mo-splash="' + esc(p.id) + '">' +
        '<div class="gsr-mo-card-hdr">' +
          "<span>" + esc(p.name) + (prefs.splash_style === p.id ? " \u2713" : "") + "</span>" +
          '<span class="gsr-mo-badge">' + esc(p.badge) + "</span>" +
        "</div>" +
        '<span style="font-size:10.5px;color:var(--gsr-text-secondary);line-height:1.35">' + esc(p.desc) + "</span>" +
      "</button>"
    ).join("");

    const spdBtn = (val, lbl) =>
      '<button type="button" class="' + (prefs.speed === val ? "active" : "") + '" data-mo-speed="' + val + '">' + lbl + "</button>";

    return (
      '<div style="display:flex;flex-direction:column;gap:8px">' +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Window Entrance Animation (Theme &amp; Style Synced)</div>' +
        '<div class="gsr-mo-grid">' + entranceCards + "</div>" +
        '<div style="font-size:11px;font-weight:800;text-transform:uppercase;letter-spacing:0.05em;color:var(--gsr-text-muted)">Startup Boot Splash Style</div>' +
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
          '<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">' +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrMoApplyWidgetCb"' + (prefs.apply_widget ? " checked" : "") + " /> Companion Widget</label>" +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrMoApplyMapCb"' + (prefs.apply_map ? " checked" : "") + " /> Full Map</label>" +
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
    clearStage: clearStage,
    renderSettingsTabHtml: renderSettingsTabHtml,
    bindSettingsTabEvents: bindSettingsTabEvents
  };
})();
