/* ============================================================================
 * Global Scouting Radar -- Option A v2: 3D Interactive Globe (MapLibre GL v5)
 * ============================================================================
 *   - Zero-API-key OpenFreeMap vector styles for Dark, Light & Street.
 *   - Top-bar native integration beside Dark | Light | Street + synced
 *     After-Tax PPP & Reset buttons (zero duplicate bottom-left dock).
 *   - Live 3D PPP Choropleth loaded directly from regional_purchasing_power.geojson.
 *   - Subtle deep-space galaxy & twinkling starfield canvas behind the Earth
 *     with parallax drift on rotation and smooth zoom fade-out.
 * ============================================================================ */
(function () {
  "use strict";

  const BASEMAPS = {
    dark: {
      label: "Dark",
      styleUrl: "https://tiles.openfreemap.org/styles/dark",
      sky: {
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.9, 5, 0.65, 7, 0]
      }
    },
    light: {
      label: "Light",
      styleUrl: "https://tiles.openfreemap.org/styles/positron",
      sky: {
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.85, 5, 0.6, 7, 0]
      }
    },
    street: {
      label: "Street",
      styleUrl: "https://tiles.openfreemap.org/styles/liberty",
      sky: {
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.85, 5, 0.6, 7, 0]
      }
    }
  };

  const PPP_URLS = [
    "../data/regional_purchasing_power.geojson",
    "/data/regional_purchasing_power.geojson",
    "./data/regional_purchasing_power.geojson",
    "data/regional_purchasing_power.geojson"
  ];

  const RING_MILES = [10, 20, 35];

  const state = {
    active: false,
    basemap: "dark",
    map: null,
    styleReady: false,
    autoSpin: false,
    spinRaf: null,
    starRaf: null,
    stars: [],
    pppVisible: false,
    pppData: null,
    pppLoadPromise: null,
    oppsById: new Map(),
    hoverPopup: null,
    syncTimer: null,
    layersBound: false
  };

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function supportsWebGL() {
    try {
      const c = document.createElement("canvas");
      return Boolean(window.WebGL2RenderingContext && c.getContext("webgl2")) || Boolean(c.getContext("webgl"));
    } catch (_) {
      return false;
    }
  }

  function detectActiveBasemap() {
    const raw = String((window.GSR_STATE && window.GSR_STATE.basemap) || "").toLowerCase();
    if (raw.includes("light") || raw.includes("positron")) return "light";
    if (raw.includes("street") || raw.includes("osm") || raw.includes("voyager") || raw.includes("standard")) return "street";
    if (raw.includes("dark") || raw.includes("matter")) return "dark";
    return state.basemap || "dark";
  }

  function findTopbarButton(predicate) {
    const candidates = Array.from(document.querySelectorAll("header button, .topbar button, #topbar button, nav button, button"));
    for (const btn of candidates) {
      if (btn.closest("#sidebar, #gsrRoleInspector, #gsrGlobeOverlay, #gsrGlobeTopGroup")) continue;
      const r = btn.getBoundingClientRect();
      if (r.width === 0 || r.height === 0 || r.top > 90) continue;
      if (predicate(btn, String(btn.textContent || "").trim().toLowerCase())) return btn;
    }
    return null;
  }

  function isButtonActive(btn) {
    if (!btn) return null;
    const cls = String(btn.className || "").toLowerCase();
    const aria = String(btn.getAttribute("aria-pressed") || "").toLowerCase();
    if (aria === "true") return true;
    if (aria === "false") return false;
    if (cls.includes("active") || cls.includes("selected") || cls.includes("enabled") || cls.includes("is-on")) return true;
    const dataActive = btn.getAttribute("data-active");
    if (dataActive === "true" || dataActive === "1") return true;
    if (dataActive === "false" || dataActive === "0") return false;
    return null;
  }

  function detectCorePppActive() {
    const pppBtn = findTopbarButton((b, t) => t.includes("ppp"));
    const byBtn = isButtonActive(pppBtn);
    if (byBtn !== null) return byBtn;
    const legend = document.querySelector("#pppLegend, #gsrPppLegend, .ppp-legend");
    if (legend) {
      const cs = getComputedStyle(legend);
      return cs.display !== "none" && cs.visibility !== "hidden" && Number(cs.opacity || 1) > 0;
    }
    return state.pppVisible;
  }

  function getHomeCoords() {
    const keys = ["gsr_commute_home_v1", "gsr_home_coords", "gsrCommuteHome"];
    for (const k of keys) {
      try {
        const raw = localStorage.getItem(k);
        if (!raw) continue;
        const parsed = JSON.parse(raw);
        const lat = Number(parsed && (parsed.lat != null ? parsed.lat : parsed.latitude));
        const lon = Number(parsed && (parsed.lon != null ? parsed.lon : (parsed.lng != null ? parsed.lng : parsed.longitude)));
        if (Number.isFinite(lat) && Number.isFinite(lon)) return [lon, lat];
      } catch (_) {}
    }
    return null;
  }

  // ---------------------------------------------------------------------------
  // PPP GeoJSON Loader & Self-Adapting Property Normalizer
  // ---------------------------------------------------------------------------
  function extractPppValue(props) {
    if (!props || typeof props !== "object") return 100;
    const preferredKeys = [
      "net_ppp_index",
      "after_tax_ppp_index",
      "after_tax_ppp",
      "ppp_after_tax",
      "net_ppp",
      "ppp_index",
      "purchasing_power_index",
      "effective_ppp",
      "ppp",
      "index"
    ];
    for (const k of preferredKeys) {
      if (props[k] != null && props[k] !== "") {
        const n = Number(props[k]);
        if (Number.isFinite(n) && n > 0) return n;
      }
    }
    for (const [k, v] of Object.entries(props)) {
      const kl = String(k).toLowerCase();
      if (kl.includes("ppp") || kl.includes("purchasing") || kl.includes("power")) {
        const n = Number(v);
        if (Number.isFinite(n) && n > 0) return n;
      }
    }
    return 100;
  }

  function normalizePppCollection(raw) {
    if (!raw || raw.type !== "FeatureCollection" || !Array.isArray(raw.features)) return null;
    const feats = raw.features
      .filter((f) => f && f.geometry)
      .map((f) => {
        const p = Object.assign({}, (f && f.properties) || {});
        const val = extractPppValue(p);
        p._gsr_ppp_idx = val > 0 && val <= 3.5 ? Math.round(val * 100) : Math.round(val * 10) / 10;
        p._gsr_ppp_name = String(p.name || p.region || p.region_name || p.NAME || p.nuts_name || p.country || "");
        return { type: "Feature", geometry: f.geometry, properties: p };
      });
    return { type: "FeatureCollection", features: feats };
  }

  function loadPppGeoJson() {
    if (state.pppData && state.pppData.features && state.pppData.features.length) {
      return Promise.resolve(state.pppData);
    }
    if (state.pppLoadPromise) return state.pppLoadPromise;

    state.pppLoadPromise = (async () => {
      const globals = [
        window.REGIONAL_PURCHASING_POWER_GEOJSON,
        window.GSR_REGIONAL_PPP_GEOJSON,
        window.GSR_PPP_GEOJSON,
        window.PURCHASING_POWER_GEOJSON,
        window.regionalPurchasingPower
      ];
      for (const g of globals) {
        const norm = normalizePppCollection(g);
        if (norm && norm.features.length) {
          state.pppData = norm;
          return norm;
        }
      }
      for (const u of PPP_URLS) {
        try {
          const resp = await fetch(u, { cache: "no-cache" });
          if (!resp.ok) continue;
          const json = await resp.json();
          const norm = normalizePppCollection(json);
          if (norm && norm.features.length) {
            state.pppData = norm;
            return norm;
          }
        } catch (_) {}
      }
      return { type: "FeatureCollection", features: [] };
    })();

    return state.pppLoadPromise;
  }

  // ---------------------------------------------------------------------------
  // Geodesic Geometry Helpers (Rings & Great-Circle Arcs)
  // ---------------------------------------------------------------------------
  function geodesicCircleCoords(lonDeg, latDeg, radiusMiles, steps) {
    const n = steps || 64;
    const R = 3958.7613;
    const ang = radiusMiles / R;
    const lat1 = (latDeg * Math.PI) / 180;
    const lon1 = (lonDeg * Math.PI) / 180;
    const sinLat1 = Math.sin(lat1);
    const cosLat1 = Math.cos(lat1);
    const sinAng = Math.sin(ang);
    const cosAng = Math.cos(ang);
    const ring = [];
    for (let i = 0; i <= n; i++) {
      const brng = (i / n) * 2 * Math.PI;
      const lat2 = Math.asin(sinLat1 * cosAng + cosLat1 * sinAng * Math.cos(brng));
      const lon2 = lon1 + Math.atan2(Math.sin(brng) * sinAng * cosLat1, cosAng - sinLat1 * Math.sin(lat2));
      ring.push([(lon2 * 180) / Math.PI, (lat2 * 180) / Math.PI]);
    }
    return ring;
  }

  function greatCircleArc(startLonLat, endLonLat, steps) {
    const n = steps || 48;
    const rad = Math.PI / 180;
    const lon1 = startLonLat[0] * rad, lat1 = startLonLat[1] * rad;
    const lon2 = endLonLat[0] * rad, lat2 = endLonLat[1] * rad;
    const x1 = Math.cos(lat1) * Math.cos(lon1), y1 = Math.cos(lat1) * Math.sin(lon1), z1 = Math.sin(lat1);
    const x2 = Math.cos(lat2) * Math.cos(lon2), y2 = Math.cos(lat2) * Math.sin(lon2), z2 = Math.sin(lat2);
    const dot = Math.max(-1, Math.min(1, x1 * x2 + y1 * y2 + z1 * z2));
    const omega = Math.acos(dot);
    if (omega < 1e-4) return [startLonLat, endLonLat];
    const sinOmega = Math.sin(omega);
    const pts = [];
    for (let i = 0; i <= n; i++) {
      const t = i / n;
      const a = Math.sin((1 - t) * omega) / sinOmega;
      const b = Math.sin(t * omega) / sinOmega;
      const x = a * x1 + b * x2;
      const y = a * y1 + b * y2;
      const z = a * z1 + b * z2;
      const lat = Math.atan2(z, Math.sqrt(x * x + y * y)) / rad;
      const lon = Math.atan2(y, x) / rad;
      pts.push([lon, lat]);
    }
    return pts;
  }

  // ---------------------------------------------------------------------------
  // Subtle Deep-Space Galaxy & Twinkling Starfield Canvas
  // ---------------------------------------------------------------------------
  function seedStarfield() {
    if (state.stars.length) return;
    let s = 42197;
    const rand = () => {
      s = (s * 1664525 + 1013904223) % 4294967296;
      return s / 4294967296;
    };

    const palette = [
      [255, 255, 255],
      [226, 232, 240],
      [196, 181, 253],
      [186, 230, 253],
      [254, 243, 199]
    ];

    for (let i = 0; i < 270; i++) {
      let x = rand();
      let y = rand();
      if (i < 98) {
        const t = rand();
        const spread = (rand() - 0.5) * 0.28 + (rand() - 0.5) * 0.14;
        x = (t + spread + 1) % 1;
        y = (0.78 - t * 0.56 + spread + 1) % 1;
      }
      const col = palette[Math.floor(rand() * palette.length)];
      const isSparkle = i % 5 === 0;
      state.stars.push({
        x: x,
        y: y,
        r: isSparkle ? (0.9 + rand() * 1.1) : (0.4 + rand() * 0.85),
        baseAlpha: isSparkle ? (0.38 + rand() * 0.44) : (0.15 + rand() * 0.36),
        phase: rand() * Math.PI * 2,
        speed: isSparkle ? (0.0012 + rand() * 0.0017) : (0.0004 + rand() * 0.0007),
        depth: 0.35 + rand() * 0.9,
        rgb: col,
        sparkle: isSparkle
      });
    }
  }

  function renderStarfieldFrame(nowMs) {
    if (!state.active) {
      state.starRaf = null;
      return;
    }
    const canvas = document.getElementById("gsrStarfieldCanvas");
    if (!canvas) {
      state.starRaf = null;
      return;
    }

    const w = canvas.clientWidth || 1;
    const h = canvas.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let zoom = 2.4;
    let lng = 0;
    let lat = 20;
    if (state.map) {
      try {
        zoom = state.map.getZoom();
        const c = state.map.getCenter();
        lng = c.lng;
        lat = c.lat;
      } catch (_) {}
    }

    const spaceFade = Math.max(0, Math.min(1, (6.5 - zoom) / 2.6));

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const bgGrad = ctx.createRadialGradient(w * 0.5, h * 0.5, Math.min(w, h) * 0.12, w * 0.5, h * 0.5, Math.max(w, h) * 0.78);
    if (state.basemap === "light") {
      bgGrad.addColorStop(0, "#111c36");
      bgGrad.addColorStop(0.55, "#0b1124");
      bgGrad.addColorStop(1, "#050814");
    } else {
      bgGrad.addColorStop(0, "#120c24");
      bgGrad.addColorStop(0.52, "#080814");
      bgGrad.addColorStop(1, "#04040a");
    }
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, w, h);

    if (spaceFade > 0.01) {
      ctx.save();
      ctx.globalAlpha = 0.26 * spaceFade;
      const neb1 = ctx.createRadialGradient(w * 0.27, h * 0.68, 10, w * 0.27, h * 0.68, Math.max(w, h) * 0.44);
      neb1.addColorStop(0, "rgba(124, 58, 237, 0.36)");
      neb1.addColorStop(0.5, "rgba(56, 189, 248, 0.12)");
      neb1.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = neb1;
      ctx.fillRect(0, 0, w, h);

      const neb2 = ctx.createRadialGradient(w * 0.76, h * 0.25, 10, w * 0.76, h * 0.25, Math.max(w, h) * 0.4);
      neb2.addColorStop(0, "rgba(99, 102, 241, 0.32)");
      neb2.addColorStop(0.55, "rgba(45, 212, 191, 0.1)");
      neb2.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = neb2;
      ctx.fillRect(0, 0, w, h);
      ctx.restore();

      const pxShift = -(lng / 360) * 0.42;
      const pyShift = (lat / 180) * 0.22;

      for (let i = 0; i < state.stars.length; i++) {
        const st = state.stars[i];
        const sx = ((((st.x + pxShift * st.depth) % 1) + 1) % 1) * w;
        const sy = ((((st.y + pyShift * st.depth) % 1) + 1) % 1) * h;
        const twinkle = 0.62 + 0.38 * Math.sin(nowMs * st.speed + st.phase);
        const alpha = st.baseAlpha * twinkle * spaceFade;
        if (alpha <= 0.015) continue;

        const [r, g, b] = st.rgb;
        ctx.fillStyle = "rgba(" + r + "," + g + "," + b + "," + alpha.toFixed(3) + ")";
        ctx.beginPath();
        ctx.arc(sx, sy, st.r, 0, Math.PI * 2);
        ctx.fill();

        if (st.sparkle && twinkle > 0.85) {
          const arm = st.r * 3.2;
          ctx.strokeStyle = "rgba(" + r + "," + g + "," + b + "," + (alpha * 0.48).toFixed(3) + ")";
          ctx.lineWidth = 0.65;
          ctx.beginPath();
          ctx.moveTo(sx - arm, sy);
          ctx.lineTo(sx + arm, sy);
          ctx.moveTo(sx, sy - arm);
          ctx.lineTo(sx, sy + arm);
          ctx.stroke();
        }
      }
    }

    state.starRaf = requestAnimationFrame(renderStarfieldFrame);
  }

  function startStarfieldLoop() {
    seedStarfield();
    if (!state.starRaf) {
      state.starRaf = requestAnimationFrame(renderStarfieldFrame);
    }
  }

  function stopStarfieldLoop() {
    if (state.starRaf) {
      cancelAnimationFrame(state.starRaf);
      state.starRaf = null;
    }
  }

  // ---------------------------------------------------------------------------
  // CSS & Top-Bar Native Toggle Controls
  // ---------------------------------------------------------------------------
  function injectStyles() {
    if (document.getElementById("gsrGlobeViewStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrGlobeViewStyles";
    st.textContent = `
      #gsrGlobeOverlay {
        position: fixed; z-index: 620;
        display: none; background: #05050c;
        overflow: hidden;
      }
      #gsrGlobeOverlay.active { display: block; }
      #gsrStarfieldCanvas {
        position: absolute; inset: 0; width: 100%; height: 100%;
        z-index: 1; pointer-events: none; display: block;
      }
      #gsrGlobeCanvas {
        position: absolute; inset: 0; width: 100%; height: 100%;
        z-index: 2; background: transparent !important;
      }
      #gsrGlobeCanvas .maplibregl-canvas { background: transparent !important; }

      .gsr-top-globe-group {
        display: inline-flex; align-items: center; gap: 4px;
        margin-left: 4px; vertical-align: middle;
      }
      .gsr-top-globe-btn {
        background: rgba(124, 58, 237, 0.16);
        border: 1px solid rgba(167, 139, 250, 0.5);
        color: #e9d5ff; border-radius: 6px;
        padding: 4px 9px; font-size: 11px; font-weight: 800;
        cursor: pointer; white-space: nowrap; line-height: 1.25;
        transition: all 0.15s ease;
      }
      .gsr-top-globe-btn:hover { background: rgba(124, 58, 237, 0.32); color: #ffffff; }
      .gsr-top-globe-btn.active {
        background: linear-gradient(135deg, #7c3aed 0%, #5b21b6 100%);
        border-color: #c4b5fd; color: #ffffff;
        box-shadow: 0 0 12px rgba(124, 58, 237, 0.55);
      }
      .gsr-top-spin-btn {
        display: none;
        background: rgba(20, 184, 166, 0.14);
        border: 1px solid rgba(45, 212, 191, 0.45);
        color: #99f6e4; border-radius: 6px;
        padding: 4px 8px; font-size: 10.5px; font-weight: 800;
        cursor: pointer; white-space: nowrap; line-height: 1.25;
      }
      body.gsr-globe-active .gsr-top-spin-btn { display: inline-flex; align-items: center; }
      .gsr-top-spin-btn.active {
        background: rgba(20, 184, 166, 0.34); border-color: #5eead4; color: #ffffff;
      }
      .gsr-top-globe-group.fallback-float {
        position: fixed; top: 10px; right: 14px; z-index: 990;
      }

      .gsr-gl-hint {
        position: fixed; bottom: 14px; left: 378px; z-index: 975;
        display: none; pointer-events: none;
        background: rgba(13, 13, 20, 0.8); border: 1px solid rgba(255,255,255,0.12);
        color: #94a3b8; font-size: 10px; font-weight: 600;
        padding: 3px 9px; border-radius: 999px;
      }
      body.gsr-globe-active .gsr-gl-hint { display: inline-block; }
      @media (max-width: 900px) { .gsr-gl-hint { display: none !important; } }

      .gsr-gl-popup .maplibregl-popup-content {
        background: rgba(13, 13, 20, 0.96); color: #f8fafc;
        border: 1px solid rgba(124, 58, 237, 0.6); border-radius: 9px;
        padding: 7px 10px; font-size: 11px; line-height: 1.35;
        box-shadow: 0 10px 26px rgba(0, 0, 0, 0.65);
      }
      .gsr-gl-popup .maplibregl-popup-tip { border-top-color: rgba(13, 13, 20, 0.96); }
      body.gsr-inspector-open #gsrGlobeOverlay .maplibregl-ctrl-top-right {
        right: 406px; transition: right 0.2s ease;
      }
    `;
    document.head.appendChild(st);
  }

  function syncOverlayBounds() {
    const ov = document.getElementById("gsrGlobeOverlay");
    const mapEl = document.getElementById("map") || document.querySelector(".leaflet-container");
    if (!ov || !mapEl) return;
    const r = mapEl.getBoundingClientRect();
    ov.style.left = Math.round(r.left) + "px";
    ov.style.top = Math.round(r.top) + "px";
    ov.style.width = Math.round(r.width) + "px";
    ov.style.height = Math.round(r.height) + "px";

    const hint = document.getElementById("gsrGlobeHint");
    if (hint && window.innerWidth > 900) {
      hint.style.left = Math.max(14, Math.round(r.left) + 14) + "px";
    }
    if (state.map && state.active) {
      try { state.map.resize(); } catch (_) {}
    }
  }

  function mountTopbarControls() {
    if (document.getElementById("gsrGlobeToggleBtn")) return;
    if (!supportsWebGL()) return;

    if (!document.getElementById("gsrGlobeOverlay")) {
      const ov = document.createElement("div");
      ov.id = "gsrGlobeOverlay";
      ov.innerHTML = '<canvas id="gsrStarfieldCanvas"></canvas><div id="gsrGlobeCanvas"></div>';
      document.body.appendChild(ov);
    }

    if (!document.getElementById("gsrGlobeHint")) {
      const hint = document.createElement("div");
      hint.id = "gsrGlobeHint";
      hint.className = "gsr-gl-hint";
      hint.textContent = "3D Globe: Drag to rotate \u00b7 Right-drag to tilt \u00b7 Dark / Light / Street & After-Tax PPP synced in top bar";
      document.body.appendChild(hint);
    }

    const grp = document.createElement("span");
    grp.id = "gsrGlobeTopGroup";
    grp.className = "gsr-top-globe-group";
    grp.innerHTML =
      '<button type="button" class="gsr-top-globe-btn" id="gsrGlobeToggleBtn" title="Switch between 2D Flat Map and 3D Interactive Globe">3D Globe</button>' +
      '<button type="button" class="gsr-top-spin-btn" id="gsrGlobeSpinBtn" title="Gentle orbital spin">Spin</button>';

    const streetBtn = findTopbarButton((b, t) => t === "street" || t === "osm")
      || findTopbarButton((b, t) => t === "light")
      || findTopbarButton((b, t) => t === "dark");

    if (streetBtn && streetBtn.parentNode) {
      const parent = streetBtn.parentNode;
      if (parent.children.length <= 4 && parent.parentNode && parent.tagName !== "HEADER") {
        parent.insertAdjacentElement("afterend", grp);
      } else {
        streetBtn.insertAdjacentElement("afterend", grp);
      }
    } else {
      grp.classList.add("fallback-float");
      document.body.appendChild(grp);
    }

    document.getElementById("gsrGlobeToggleBtn").addEventListener("click", () => {
      if (state.active) disable3D();
      else enable3D();
    });

    document.getElementById("gsrGlobeSpinBtn").addEventListener("click", () => {
      state.autoSpin = !state.autoSpin;
      refreshTopbarUI();
      if (state.autoSpin) startSpinLoop();
      else stopSpinLoop();
    });

    syncOverlayBounds();
    window.addEventListener("resize", syncOverlayBounds);
    refreshTopbarUI();
  }

  function refreshTopbarUI() {
    const btn = document.getElementById("gsrGlobeToggleBtn");
    if (btn) {
      btn.classList.toggle("active", state.active);
      btn.textContent = state.active ? "2D Map" : "3D Globe";
    }
    const spinBtn = document.getElementById("gsrGlobeSpinBtn");
    if (spinBtn) spinBtn.classList.toggle("active", state.autoSpin);
  }

  // ---------------------------------------------------------------------------
  // MapLibre GL JS v5 Globe Initialization & Zero-Key OpenFreeMap Vector Styles
  // ---------------------------------------------------------------------------
  function ensureGlobeMap() {
    if (state.map) return true;
    if (typeof window.maplibregl === "undefined" || typeof window.maplibregl.Map !== "function") {
      return false;
    }

    state.basemap = detectActiveBasemap();
    state.pppVisible = detectCorePppActive();

    let initCenter = [-1.5, 52.5];
    let initZoom = 2.4;
    if (window.GSR_MAP && typeof window.GSR_MAP.getCenter === "function") {
      try {
        const c = window.GSR_MAP.getCenter();
        initCenter = [c.lng, c.lat];
        initZoom = Math.max(1.5, Math.min(14, window.GSR_MAP.getZoom() - 1));
      } catch (_) {}
    }

    const map = new window.maplibregl.Map({
      container: "gsrGlobeCanvas",
      style: BASEMAPS[state.basemap].styleUrl,
      center: initCenter,
      zoom: initZoom,
      pitch: 14,
      maxPitch: 75,
      antialias: true,
      renderWorldCopies: false
    });

    map.addControl(new window.maplibregl.NavigationControl({ visualizePitch: true }), "top-right");

    map.on("style.load", () => {
      try { map.setProjection({ type: "globe" }); } catch (_) {}
      try { map.setSky(BASEMAPS[state.basemap].sky); } catch (_) {}
      setupOverlayLayers(map);
      state.styleReady = true;
      syncAllDataLayers();
    });

    bindMapInteractions(map);

    ["mousedown", "touchstart", "wheel"].forEach((evName) => {
      map.on(evName, () => {
        if (state.autoSpin) {
          state.autoSpin = false;
          stopSpinLoop();
          refreshTopbarUI();
        }
      });
    });

    state.map = map;
    return true;
  }

  function setupOverlayLayers(map) {
    let firstSymbolId;
    try {
      const layers = (map.getStyle() && map.getStyle().layers) || [];
      const sym = layers.find((l) => l.type === "symbol");
      if (sym) firstSymbolId = sym.id;
    } catch (_) {}

    const pppInitial = state.pppData || { type: "FeatureCollection", features: [] };
    if (!map.getSource("gsr-ppp")) {
      map.addSource("gsr-ppp", { type: "geojson", data: pppInitial });
    }
    if (!map.getLayer("gsr-ppp-fill")) {
      map.addLayer({
        id: "gsr-ppp-fill",
        type: "fill",
        source: "gsr-ppp",
        layout: { visibility: state.pppVisible ? "visible" : "none" },
        paint: {
          "fill-color": [
            "interpolate", ["linear"],
            ["coalesce", ["to-number", ["get", "_gsr_ppp_idx"]], 100],
            65, "#ef4444",
            88, "#f59e0b",
            102, "#8b5cf6",
            122, "#10b981"
          ],
          "fill-opacity": 0.42
        }
      }, firstSymbolId);
    }
    if (!map.getLayer("gsr-ppp-line")) {
      map.addLayer({
        id: "gsr-ppp-line",
        type: "line",
        source: "gsr-ppp",
        layout: { visibility: state.pppVisible ? "visible" : "none" },
        paint: { "line-color": "rgba(216, 180, 254, 0.6)", "line-width": 1.1 }
      }, firstSymbolId);
    }

    if (!map.getSource("gsr-rings")) {
      map.addSource("gsr-rings", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    }
    if (!map.getLayer("gsr-rings-fill")) {
      map.addLayer({
        id: "gsr-rings-fill",
        type: "fill",
        source: "gsr-rings",
        paint: {
          "fill-color": "#14b8a6",
          "fill-opacity": ["case", ["==", ["get", "miles"], 10], 0.09, 0.035]
        }
      });
    }
    if (!map.getLayer("gsr-rings-line")) {
      map.addLayer({
        id: "gsr-rings-line",
        type: "line",
        source: "gsr-rings",
        paint: {
          "line-color": ["case", ["==", ["get", "miles"], 10], "#2dd4bf", "#0d9488"],
          "line-width": ["case", ["==", ["get", "miles"], 10], 2.0, 1.3],
          "line-dasharray": [4, 3]
        }
      });
    }

    if (!map.getSource("gsr-arc")) {
      map.addSource("gsr-arc", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    }
    if (!map.getLayer("gsr-arc-line")) {
      map.addLayer({
        id: "gsr-arc-line",
        type: "line",
        source: "gsr-arc",
        paint: {
          "line-color": "#c084fc",
          "line-width": 2.4,
          "line-opacity": 0.9,
          "line-dasharray": [2, 2]
        }
      });
    }

    if (!map.getSource("gsr-towns")) {
      map.addSource("gsr-towns", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    }
    if (!map.getLayer("gsr-towns-dot")) {
      map.addLayer({
        id: "gsr-towns-dot",
        type: "circle",
        source: "gsr-towns",
        paint: {
          "circle-radius": ["case", ["boolean", ["get", "active"], false], 7.5, 5.5],
          "circle-color": ["case", ["boolean", ["get", "active"], false], "#2dd4bf", "#0d9488"],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff"
        }
      });
    }

    if (!map.getSource("gsr-jobs")) {
      map.addSource("gsr-jobs", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
        cluster: true,
        clusterMaxZoom: 6,
        clusterRadius: 34
      });
    }
    if (!map.getLayer("gsr-jobs-cluster")) {
      map.addLayer({
        id: "gsr-jobs-cluster",
        type: "circle",
        source: "gsr-jobs",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": ["step", ["get", "point_count"], "#7c3aed", 5, "#9333ea", 12, "#14b8a6"],
          "circle-radius": ["step", ["get", "point_count"], 14, 6, 18, 15, 22],
          "circle-stroke-width": 2,
          "circle-stroke-color": "rgba(255,255,255,0.88)"
        }
      });
    }
    if (!map.getLayer("gsr-jobs-point")) {
      map.addLayer({
        id: "gsr-jobs-point",
        type: "circle",
        source: "gsr-jobs",
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-radius": ["case", ["boolean", ["get", "selected"], false], 9.5, 6.8],
          "circle-color": [
            "case",
            ["boolean", ["get", "selected"], false], "#2dd4bf",
            ["==", ["get", "workMode"], "remote"], "#fbbf24",
            ["==", ["get", "matched"], true], "#34d399",
            "#a855f7"
          ],
          "circle-stroke-width": ["case", ["boolean", ["get", "selected"], false], 3, 1.8],
          "circle-stroke-color": "#ffffff"
        }
      });
    }
  }

  function bindMapInteractions(map) {
    if (state.layersBound) return;
    state.layersBound = true;

    map.on("click", "gsr-jobs-cluster", async (ev) => {
      const feat = ev.features && ev.features[0];
      if (!feat) return;
      try {
        const src = map.getSource("gsr-jobs");
        const z = await src.getClusterExpansionZoom(feat.properties.cluster_id);
        map.easeTo({ center: feat.geometry.coordinates, zoom: z + 0.6, duration: 500 });
      } catch (_) {}
    });

    map.on("click", "gsr-jobs-point", (ev) => {
      const feat = ev.features && ev.features[0];
      if (!feat || !feat.properties) return;
      const opp = state.oppsById.get(String(feat.properties.id));
      if (opp && window.GSRInspector && typeof window.GSRInspector.open === "function") {
        window.GSRInspector.open(opp);
        map.flyTo({
          center: feat.geometry.coordinates,
          zoom: Math.max(map.getZoom(), 5.5),
          duration: 650,
          essential: true
        });
        setTimeout(syncAllDataLayers, 120);
      }
    });

    map.on("click", "gsr-towns-dot", (ev) => {
      const feat = ev.features && ev.features[0];
      if (!feat || !feat.properties) return;
      const tKey = String(feat.properties.key || "");
      const pill = document.querySelector('#gsrRiBody .gsr-lh-town-pill[data-lh-town="' + tKey.replace(/"/g, "") + '"]');
      if (pill) {
        pill.click();
        map.flyTo({ center: feat.geometry.coordinates, zoom: Math.max(map.getZoom(), 8.5), duration: 500 });
        setTimeout(syncAllDataLayers, 150);
      }
    });

    const hoverPopup = new window.maplibregl.Popup({
      closeButton: false,
      closeOnClick: false,
      className: "gsr-gl-popup",
      offset: 12
    });
    state.hoverPopup = hoverPopup;

    map.on("mouseenter", "gsr-jobs-point", (ev) => {
      map.getCanvas().style.cursor = "pointer";
      const feat = ev.features && ev.features[0];
      if (!feat) return;
      const p = feat.properties || {};
      hoverPopup
        .setLngLat(feat.geometry.coordinates)
        .setHTML(
          '<div style="font-weight:800;color:#fff">' + escHtml(p.title) + "</div>" +
          '<div style="color:#c4b5fd;font-size:10px">' + escHtml(p.org) + (p.location ? (" \u00b7 " + escHtml(p.location)) : "") + "</div>"
        )
        .addTo(map);
    });
    map.on("mouseleave", "gsr-jobs-point", () => {
      map.getCanvas().style.cursor = "";
      hoverPopup.remove();
    });

    map.on("mouseenter", "gsr-towns-dot", (ev) => {
      map.getCanvas().style.cursor = "pointer";
      const feat = ev.features && ev.features[0];
      if (!feat) return;
      const p = feat.properties || {};
      hoverPopup
        .setLngLat(feat.geometry.coordinates)
        .setHTML('<div style="font-weight:800;color:#99f6e4">' + escHtml(p.name) + '</div><div style="font-size:10px;color:#cbd5e1">' + escHtml(p.dist) + " mi from club \u00b7 Click to inspect</div>")
        .addTo(map);
    });
    map.on("mouseleave", "gsr-towns-dot", () => {
      map.getCanvas().style.cursor = "";
      hoverPopup.remove();
    });

    map.on("mouseenter", "gsr-jobs-cluster", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "gsr-jobs-cluster", () => { map.getCanvas().style.cursor = ""; });
  }

  function setGlobeBasemap(bmKey) {
    if (!BASEMAPS[bmKey]) return;
    if (state.basemap === bmKey && state.styleReady) return;
    state.basemap = bmKey;
    if (state.map) {
      state.styleReady = false;
      try { state.map.setStyle(BASEMAPS[bmKey].styleUrl); } catch (_) {}
    }
  }

  function applyPppVisibility() {
    if (!state.map || !state.styleReady) return;
    const vis = state.pppVisible ? "visible" : "none";

    if (state.pppVisible && (!state.pppData || !state.pppData.features.length)) {
      loadPppGeoJson().then((fc) => {
        if (!state.map || !state.styleReady) return;
        const src = state.map.getSource("gsr-ppp");
        if (src && fc) src.setData(fc);
        try {
          state.map.setLayoutProperty("gsr-ppp-fill", "visibility", state.pppVisible ? "visible" : "none");
          state.map.setLayoutProperty("gsr-ppp-line", "visibility", state.pppVisible ? "visible" : "none");
        } catch (_) {}
      });
      return;
    }

    try {
      const src = state.map.getSource("gsr-ppp");
      if (src && state.pppData) src.setData(state.pppData);
      state.map.setLayoutProperty("gsr-ppp-fill", "visibility", vis);
      state.map.setLayoutProperty("gsr-ppp-line", "visibility", vis);
    } catch (_) {}
  }

  function getFilteredOpportunities() {
    const all = (window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities)) ? window.GSR_STATE.opportunities : [];
    state.oppsById.clear();
    all.forEach((o) => { if (o && o.id != null) state.oppsById.set(String(o.id), o); });

    const sb = document.getElementById("sidebar");
    if (!sb) return all;
    const visibleCards = Array.from(sb.querySelectorAll(".card[data-id]")).filter((el) => el.style.display !== "none" && el.offsetParent !== null);
    if (!visibleCards.length) return all;

    const visibleIds = new Set(visibleCards.map((c) => String(c.getAttribute("data-id") || "")));
    const filtered = all.filter((o) => o && visibleIds.has(String(o.id)));
    return filtered.length ? filtered : all;
  }

  function syncAllDataLayers() {
    if (!state.map || !state.styleReady || !state.active) return;

    const opps = getFilteredOpportunities();
    const curOpp = (window.GSRInspector && typeof window.GSRInspector.getCurrent === "function") ? window.GSRInspector.getCurrent() : null;
    const selectedId = curOpp ? String(curOpp.id) : String((window.GSR_STATE && window.GSR_STATE.selectedId) || "");
    const matchesById = (window.GSR_STATE && window.GSR_STATE.matchesById) || {};

    const jobFeats = [];
    opps.forEach((o) => {
      const lat = Number(o.lat);
      const lon = Number(o.lon != null ? o.lon : o.lng);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
      const idStr = String(o.id || "");
      jobFeats.push({
        type: "Feature",
        geometry: { type: "Point", coordinates: [lon, lat] },
        properties: {
          id: idStr,
          title: String(o.title || "Role"),
          org: String(o.org || o.club || ""),
          location: String(o.location || ""),
          workMode: String(o.work_mode || "").toLowerCase(),
          matched: Boolean(matchesById[idStr]),
          selected: Boolean(selectedId && idStr === selectedId)
        }
      });
    });
    const jSrc = state.map.getSource("gsr-jobs");
    if (jSrc) jSrc.setData({ type: "FeatureCollection", features: jobFeats });

    const ringFeats = [];
    const townFeats = [];
    if (curOpp && window.GSRRegionExplorer && typeof window.GSRRegionExplorer.getState === "function") {
      const reSt = window.GSRRegionExplorer.getState();
      const reg = window.GSRRegionExplorer.resolveRegion ? window.GSRRegionExplorer.resolveRegion(curOpp) : null;
      if (reSt && reSt.ringsVisible && reg && Number.isFinite(Number(reg.lat)) && Number.isFinite(Number(reg.lon))) {
        const rLon = Number(reg.lon), rLat = Number(reg.lat);
        RING_MILES.forEach((mi) => {
          ringFeats.push({
            type: "Feature",
            geometry: { type: "Polygon", coordinates: [geodesicCircleCoords(rLon, rLat, mi, 64)] },
            properties: { miles: mi }
          });
        });
        (reg.commuter_towns || []).forEach((t) => {
          const tLat = Number(t.lat), tLon = Number(t.lon);
          if (!Number.isFinite(tLat) || !Number.isFinite(tLon)) return;
          townFeats.push({
            type: "Feature",
            geometry: { type: "Point", coordinates: [tLon, tLat] },
            properties: {
              key: String(t.key || ""),
              name: String(t.name || ""),
              dist: t.distance_miles,
              active: Boolean(reSt.activeTownKey && reSt.activeTownKey === t.key)
            }
          });
        });
      }
    }
    const rSrc = state.map.getSource("gsr-rings");
    if (rSrc) rSrc.setData({ type: "FeatureCollection", features: ringFeats });
    const tSrc = state.map.getSource("gsr-towns");
    if (tSrc) tSrc.setData({ type: "FeatureCollection", features: townFeats });

    const arcFeats = [];
    const home = getHomeCoords();
    if (home && curOpp && Number.isFinite(Number(curOpp.lat)) && Number.isFinite(Number(curOpp.lon != null ? curOpp.lon : curOpp.lng))) {
      const cLon = Number(curOpp.lon != null ? curOpp.lon : curOpp.lng);
      const cLat = Number(curOpp.lat);
      arcFeats.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: greatCircleArc(home, [cLon, cLat], 48) },
        properties: {}
      });
    }
    const aSrc = state.map.getSource("gsr-arc");
    if (aSrc) aSrc.setData({ type: "FeatureCollection", features: arcFeats });

    applyPppVisibility();
  }

  function scheduleSync() {
    if (!state.active) return;
    clearTimeout(state.syncTimer);
    state.syncTimer = setTimeout(syncAllDataLayers, 140);
  }

  function startSpinLoop() {
    stopSpinLoop();
    const tick = () => {
      if (!state.active || !state.autoSpin || !state.map) return;
      try {
        const z = state.map.getZoom();
        if (z < 4.5) {
          const c = state.map.getCenter();
          state.map.jumpTo({ center: [c.lng + 0.08, c.lat] });
        }
      } catch (_) {}
      state.spinRaf = requestAnimationFrame(tick);
    };
    state.spinRaf = requestAnimationFrame(tick);
  }

  function stopSpinLoop() {
    if (state.spinRaf) {
      cancelAnimationFrame(state.spinRaf);
      state.spinRaf = null;
    }
  }

  function enable3D() {
    if (!supportsWebGL()) return false;
    syncOverlayBounds();
    const ov = document.getElementById("gsrGlobeOverlay");
    if (!ov) return false;

    ov.classList.add("active");
    state.active = true;
    document.body.classList.add("gsr-globe-active");
    startStarfieldLoop();
    loadPppGeoJson();

    if (!ensureGlobeMap()) {
      ov.classList.remove("active");
      state.active = false;
      document.body.classList.remove("gsr-globe-active");
      stopStarfieldLoop();
      return false;
    }

    const desiredBm = detectActiveBasemap();
    if (desiredBm !== state.basemap) setGlobeBasemap(desiredBm);
    state.pppVisible = detectCorePppActive();

    if (window.GSR_MAP && typeof window.GSR_MAP.getCenter === "function") {
      try {
        const c = window.GSR_MAP.getCenter();
        const z = Math.max(1.5, Math.min(14, window.GSR_MAP.getZoom() - 1));
        state.map.jumpTo({ center: [c.lng, c.lat], zoom: z, pitch: z < 5 ? 16 : 24, bearing: 0 });
      } catch (_) {}
    }

    try { state.map.resize(); } catch (_) {}
    syncAllDataLayers();
    refreshTopbarUI();
    return true;
  }

  function disable3D() {
    stopSpinLoop();
    stopStarfieldLoop();
    state.autoSpin = false;
    if (state.hoverPopup) {
      try { state.hoverPopup.remove(); } catch (_) {}
    }

    if (state.map && window.GSR_MAP && typeof window.GSR_MAP.setView === "function") {
      try {
        const c = state.map.getCenter();
        const z = Math.max(2, Math.min(16, Math.round(state.map.getZoom() + 1)));
        window.GSR_MAP.setView([c.lat, c.lng], z, { animate: false });
      } catch (_) {}
    }

    const ov = document.getElementById("gsrGlobeOverlay");
    if (ov) ov.classList.remove("active");
    state.active = false;
    document.body.classList.remove("gsr-globe-active");
    refreshTopbarUI();
  }

  function bindExternalObservers() {
    const sb = document.getElementById("sidebar");
    if (sb && typeof MutationObserver !== "undefined" && !sb.__gsrGlobeObs) {
      sb.__gsrGlobeObs = true;
      new MutationObserver(scheduleSync).observe(sb, { childList: true, subtree: true, attributes: true, attributeFilter: ["style", "class"] });
    }

    document.addEventListener("click", (ev) => {
      if (!ev.target || !ev.target.closest) return;
      if (ev.target.closest("#gsrGlobeTopGroup")) return;

      const btn = ev.target.closest("button, a");
      if (btn && !btn.closest("#sidebar, #gsrRoleInspector")) {
        const t = String(btn.textContent || "").trim().toLowerCase();
        if (t === "dark" || t === "light" || t === "street" || t === "osm") {
          const bm = t === "osm" ? "street" : t;
          if (state.active) {
            setTimeout(() => setGlobeBasemap(bm), 40);
          } else {
            state.basemap = bm;
          }
        } else if (t.includes("ppp")) {
          const prevActive = isButtonActive(btn);
          setTimeout(() => {
            const afterActive = isButtonActive(btn);
            if (afterActive !== null && afterActive !== prevActive) {
              state.pppVisible = afterActive;
            } else {
              state.pppVisible = !state.pppVisible;
            }
            if (state.active) applyPppVisibility();
          }, 90);
        } else if (t === "reset" && state.active && state.map) {
          setTimeout(() => {
            state.map.flyTo({ center: [-1.5, 48.0], zoom: 2.3, pitch: 14, bearing: 0, duration: 750 });
          }, 60);
        }
      }

      if (state.active && ev.target.closest("#sidebar .card[data-id], #gsrRoleInspector")) {
        setTimeout(() => {
          syncAllDataLayers();
          if (ev.target.closest("#sidebar .card[data-id]") && window.GSRInspector && window.GSRInspector.getCurrent) {
            const o = window.GSRInspector.getCurrent();
            if (o && state.map && Number.isFinite(Number(o.lat))) {
              const lon = Number(o.lon != null ? o.lon : o.lng);
              if (Number.isFinite(lon)) {
                state.map.flyTo({ center: [lon, Number(o.lat)], zoom: Math.max(state.map.getZoom(), 5.5), duration: 650 });
              }
            }
          }
        }, 120);
      }
    }, true);
  }

  function init() {
    injectStyles();
    mountTopbarControls();
    bindExternalObservers();
    setTimeout(() => {
      mountTopbarControls();
      syncOverlayBounds();
    }, 650);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRGlobeView = {
    enable: enable3D,
    disable: disable3D,
    toggle: () => (state.active ? disable3D() : enable3D()),
    setBasemap: (bm) => setGlobeBasemap(bm),
    setPppVisible: (v) => { state.pppVisible = Boolean(v); applyPppVisibility(); },
    refresh: syncAllDataLayers,
    getState: () => ({
      active: state.active,
      basemap: state.basemap,
      pppVisible: state.pppVisible,
      pppFeaturesLoaded: state.pppData ? state.pppData.features.length : 0,
      autoSpin: state.autoSpin,
      styleReady: state.styleReady,
      hasMapLibre: typeof window.maplibregl !== "undefined"
    })
  };
})();
