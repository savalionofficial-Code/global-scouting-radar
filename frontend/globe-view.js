/* ============================================================================
 * Global Scouting Radar -- Option A: 3D Interactive Globe Overlay (MapLibre v5)
 * ============================================================================
 * Self-contained companion WebGL 3D Globe toggle that sits cleanly over #map
 * without modifying any existing Leaflet 2D plugin.
 * ============================================================================ */
(function () {
  "use strict";

  const BASEMAPS = {
    dark: {
      label: "Dark",
      bg: "#06070d",
      tiles: [
        "https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png",
        "https://b.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png",
        "https://c.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png",
        "https://d.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png"
      ],
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      sky: {
        "sky-color": "#090814",
        "sky-horizon-blend": 0.45,
        "horizon-color": "#4c1d95",
        "horizon-fog-blend": 0.4,
        "fog-color": "#0b0a18",
        "fog-ground-blend": 0.25,
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.85, 5, 0.65, 7, 0]
      }
    },
    light: {
      label: "Light",
      bg: "#0f172a",
      tiles: [
        "https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}@2x.png",
        "https://b.basemaps.cartocdn.com/light_all/{z}/{x}/{y}@2x.png",
        "https://c.basemaps.cartocdn.com/light_all/{z}/{x}/{y}@2x.png",
        "https://d.basemaps.cartocdn.com/light_all/{z}/{x}/{y}@2x.png"
      ],
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      sky: {
        "sky-color": "#1e3a8a",
        "sky-horizon-blend": 0.5,
        "horizon-color": "#93c5fd",
        "horizon-fog-blend": 0.4,
        "fog-color": "#cbd5e1",
        "fog-ground-blend": 0.2,
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.8, 5, 0.55, 7, 0]
      }
    },
    street: {
      label: "Street",
      bg: "#0b1322",
      tiles: [
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      ],
      attribution: "&copy; OpenStreetMap contributors",
      sky: {
        "sky-color": "#0f2942",
        "sky-horizon-blend": 0.5,
        "horizon-color": "#38bdf8",
        "horizon-fog-blend": 0.35,
        "fog-color": "#0e1726",
        "fog-ground-blend": 0.2,
        "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 0.78, 5, 0.55, 7, 0]
      }
    }
  };

  const RING_MILES = [10, 20, 35];

  const state = {
    active: false,
    basemap: "dark",
    map: null,
    styleReady: false,
    autoSpin: false,
    spinRaf: null,
    pppVisible: false,
    oppsById: new Map(),
    hoverPopup: null,
    syncTimer: null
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

  function injectStyles() {
    if (document.getElementById("gsrGlobeViewStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrGlobeViewStyles";
    st.textContent = `
      #gsrGlobeOverlay {
        position: fixed; z-index: 620;
        display: none; background: #06070d;
        overflow: hidden;
      }
      #gsrGlobeOverlay.active { display: block; }
      #gsrGlobeCanvas { width: 100%; height: 100%; }

      #gsrGlobeToggleDock {
        position: fixed; bottom: 18px; left: 378px; z-index: 980;
        display: inline-flex; align-items: center; gap: 5px;
        background: rgba(13, 13, 20, 0.92); backdrop-filter: blur(8px);
        border: 1px solid rgba(124, 58, 237, 0.55);
        border-radius: 999px; padding: 4px 6px;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.55);
        font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
        transition: left 0.2s ease, opacity 0.2s ease;
      }
      @media (max-width: 900px) {
        #gsrGlobeToggleDock { left: 12px; bottom: 72px; }
      }
      .gsr-gl-btn {
        background: transparent; border: 1px solid transparent; color: #cbd5e1;
        border-radius: 999px; padding: 5px 10px; font-size: 11px; font-weight: 800;
        cursor: pointer; display: inline-flex; align-items: center; gap: 5px;
        white-space: nowrap; transition: all 0.15s ease;
      }
      .gsr-gl-btn:hover { color: #ffffff; background: rgba(124, 58, 237, 0.18); }
      .gsr-gl-btn.active {
        background: linear-gradient(135deg, #7c3aed 0%, #5b21b6 100%);
        border-color: rgba(196, 181, 253, 0.65); color: #ffffff;
      }
      .gsr-gl-btn.mini { padding: 4px 8px; font-size: 10px; font-weight: 700; }
      .gsr-gl-btn.mini.active {
        background: rgba(20, 184, 166, 0.25); border-color: #2dd4bf; color: #ccfbf1;
      }
      .gsr-gl-sep { width: 1px; height: 16px; background: rgba(255,255,255,0.14); margin: 0 1px; }
      #gsrGlobeSubControls { display: none; align-items: center; gap: 4px; }
      #gsrGlobeToggleDock.in-3d #gsrGlobeSubControls { display: inline-flex; }

      .gsr-gl-hint {
        position: fixed; bottom: 58px; left: 378px; z-index: 975;
        display: none; pointer-events: none;
        background: rgba(13, 13, 20, 0.82); border: 1px solid rgba(255,255,255,0.12);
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

    const dock = document.getElementById("gsrGlobeToggleDock");
    const hint = document.getElementById("gsrGlobeHint");
    if (dock && window.innerWidth > 900) {
      const leftPx = Math.max(14, Math.round(r.left) + 14);
      dock.style.left = leftPx + "px";
      if (hint) hint.style.left = leftPx + "px";
    }
    if (state.map && state.active) {
      try { state.map.resize(); } catch (_) {}
    }
  }

  function mountDock() {
    if (document.getElementById("gsrGlobeToggleDock")) return;
    if (!supportsWebGL()) return;

    const ov = document.createElement("div");
    ov.id = "gsrGlobeOverlay";
    ov.innerHTML = '<div id="gsrGlobeCanvas"></div>';
    document.body.appendChild(ov);

    const hint = document.createElement("div");
    hint.id = "gsrGlobeHint";
    hint.className = "gsr-gl-hint";
    hint.textContent = "3D Globe: Drag to rotate \u00b7 Right-drag to tilt \u00b7 Scroll to zoom into flat street level";
    document.body.appendChild(hint);

    const dock = document.createElement("div");
    dock.id = "gsrGlobeToggleDock";
    dock.innerHTML =
      '<button type="button" class="gsr-gl-btn" id="gsrGlobeToggleBtn" title="Toggle interactive 3D Globe view">3D Globe</button>' +
      '<div id="gsrGlobeSubControls">' +
        '<span class="gsr-gl-sep"></span>' +
        '<button type="button" class="gsr-gl-btn mini" data-gl-bm="dark">Dark</button>' +
        '<button type="button" class="gsr-gl-btn mini" data-gl-bm="light">Light</button>' +
        '<button type="button" class="gsr-gl-btn mini" data-gl-bm="street">Street</button>' +
        '<span class="gsr-gl-sep"></span>' +
        '<button type="button" class="gsr-gl-btn mini" id="gsrGlobePppBtn" title="Toggle Regional Purchasing Power layer on 3D Globe">PPP</button>' +
        '<button type="button" class="gsr-gl-btn mini" id="gsrGlobeSpinBtn" title="Gentle auto-rotation">Spin</button>' +
      "</div>";
    document.body.appendChild(dock);

    document.getElementById("gsrGlobeToggleBtn").addEventListener("click", () => {
      if (state.active) disable3D();
      else enable3D();
    });

    dock.querySelectorAll("[data-gl-bm]").forEach((btn) => {
      btn.addEventListener("click", () => {
        setGlobeBasemap(btn.getAttribute("data-gl-bm"), true);
      });
    });

    document.getElementById("gsrGlobePppBtn").addEventListener("click", () => {
      state.pppVisible = !state.pppVisible;
      applyPppVisibility();
      refreshDockUI();
    });

    document.getElementById("gsrGlobeSpinBtn").addEventListener("click", () => {
      state.autoSpin = !state.autoSpin;
      refreshDockUI();
      if (state.autoSpin) startSpinLoop();
      else stopSpinLoop();
    });

    syncOverlayBounds();
    window.addEventListener("resize", syncOverlayBounds);
    refreshDockUI();
  }

  function refreshDockUI() {
    const dock = document.getElementById("gsrGlobeToggleDock");
    const btn = document.getElementById("gsrGlobeToggleBtn");
    if (!dock || !btn) return;
    dock.classList.toggle("in-3d", state.active);
    btn.classList.toggle("active", state.active);
    btn.textContent = state.active ? "2D Flat" : "3D Globe";

    dock.querySelectorAll("[data-gl-bm]").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-gl-bm") === state.basemap);
    });
    const pppBtn = document.getElementById("gsrGlobePppBtn");
    if (pppBtn) pppBtn.classList.toggle("active", state.pppVisible);
    const spinBtn = document.getElementById("gsrGlobeSpinBtn");
    if (spinBtn) spinBtn.classList.toggle("active", state.autoSpin);
  }

  function buildGlobeStyle(initialBasemap) {
    const bm = BASEMAPS[initialBasemap] ? initialBasemap : "dark";
    const sources = {};
    const layers = [];

    Object.keys(BASEMAPS).forEach((k) => {
      sources["src-" + k] = {
        type: "raster",
        tiles: BASEMAPS[k].tiles,
        tileSize: 256,
        attribution: BASEMAPS[k].attribution
      };
      layers.push({
        id: "gsr-bm-" + k,
        type: "raster",
        source: "src-" + k,
        layout: { visibility: k === bm ? "visible" : "none" }
      });
    });

    return {
      version: 8,
      projection: { type: "globe" },
      sky: BASEMAPS[bm].sky,
      sources: sources,
      layers: layers
    };
  }

  function ensureGlobeMap() {
    if (state.map) return true;
    if (typeof window.maplibregl === "undefined" || typeof window.maplibregl.Map !== "function") {
      return false;
    }

    state.basemap = detectActiveBasemap();
    const ov = document.getElementById("gsrGlobeOverlay");
    if (ov) ov.style.background = BASEMAPS[state.basemap].bg;

    let initCenter = [-1.5, 52.5];
    let initZoom = 2.6;
    if (window.GSR_MAP && typeof window.GSR_MAP.getCenter === "function") {
      try {
        const c = window.GSR_MAP.getCenter();
        initCenter = [c.lng, c.lat];
        initZoom = Math.max(1.5, Math.min(14, window.GSR_MAP.getZoom() - 1));
      } catch (_) {}
    }

    const map = new window.maplibregl.Map({
      container: "gsrGlobeCanvas",
      style: buildGlobeStyle(state.basemap),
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

    ["mousedown", "touchstart", "wheel"].forEach((evName) => {
      map.on(evName, () => {
        if (state.autoSpin) {
          state.autoSpin = false;
          stopSpinLoop();
          refreshDockUI();
        }
      });
    });

    state.map = map;
    return true;
  }

  function setupOverlayLayers(map) {
    const pppData = window.REGIONAL_PURCHASING_POWER_GEOJSON || { type: "FeatureCollection", features: [] };
    map.addSource("gsr-ppp", { type: "geojson", data: pppData });
    map.addLayer({
      id: "gsr-ppp-fill",
      type: "fill",
      source: "gsr-ppp",
      layout: { visibility: state.pppVisible ? "visible" : "none" },
      paint: {
        "fill-color": [
          "interpolate", ["linear"],
          ["coalesce", ["to-number", ["get", "net_ppp_index"]], ["to-number", ["get", "ppp_index"]], 100],
          65, "#ef4444",
          90, "#f59e0b",
          105, "#8b5cf6",
          125, "#10b981"
        ],
        "fill-opacity": 0.28
      }
    });
    map.addLayer({
      id: "gsr-ppp-line",
      type: "line",
      source: "gsr-ppp",
      layout: { visibility: state.pppVisible ? "visible" : "none" },
      paint: { "line-color": "rgba(196, 181, 253, 0.35)", "line-width": 0.8 }
    });

    map.addSource("gsr-rings", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({
      id: "gsr-rings-fill",
      type: "fill",
      source: "gsr-rings",
      paint: {
        "fill-color": "#14b8a6",
        "fill-opacity": ["case", ["==", ["get", "miles"], 10], 0.08, 0.03]
      }
    });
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

    map.addSource("gsr-arc", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({
      id: "gsr-arc-line",
      type: "line",
      source: "gsr-arc",
      paint: {
        "line-color": "#c084fc",
        "line-width": 2.4,
        "line-opacity": 0.88,
        "line-dasharray": [2, 2]
      }
    });

    map.addSource("gsr-towns", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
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

    map.addSource("gsr-jobs", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
      cluster: true,
      clusterMaxZoom: 6,
      clusterRadius: 34
    });

    map.addLayer({
      id: "gsr-jobs-cluster",
      type: "circle",
      source: "gsr-jobs",
      filter: ["has", "point_count"],
      paint: {
        "circle-color": [
          "step", ["get", "point_count"],
          "#7c3aed", 5,
          "#9333ea", 12,
          "#14b8a6"
        ],
        "circle-radius": ["step", ["get", "point_count"], 14, 6, 18, 15, 22],
        "circle-stroke-width": 2,
        "circle-stroke-color": "rgba(255,255,255,0.85)"
      }
    });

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

    map.on("click", "gsr-jobs-cluster", async (ev) => {
      const feat = ev.features && ev.features[0];
      if (!feat) return;
      const cid = feat.properties.cluster_id;
      try {
        const src = map.getSource("gsr-jobs");
        const z = await src.getClusterExpansionZoom(cid);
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

  function setGlobeBasemap(bmKey, syncToLeaflet) {
    if (!BASEMAPS[bmKey]) return;
    state.basemap = bmKey;
    const ov = document.getElementById("gsrGlobeOverlay");
    if (ov) ov.style.background = BASEMAPS[bmKey].bg;

    if (state.map && state.styleReady) {
      Object.keys(BASEMAPS).forEach((k) => {
        try {
          state.map.setLayoutProperty("gsr-bm-" + k, "visibility", k === bmKey ? "visible" : "none");
        } catch (_) {}
      });
      try { state.map.setSky(BASEMAPS[bmKey].sky); } catch (_) {}
    }

    if (syncToLeaflet) {
      try {
        const btns = Array.from(document.querySelectorAll("button, a")).filter((el) => !el.closest("#gsrGlobeToggleDock"));
        for (const b of btns) {
          const t = String(b.textContent || "").trim().toLowerCase();
          if (t === bmKey || (bmKey === "street" && t === "osm")) {
            b.click();
            break;
          }
        }
      } catch (_) {}
    }
    refreshDockUI();
  }

  function applyPppVisibility() {
    if (!state.map || !state.styleReady) return;
    const vis = state.pppVisible ? "visible" : "none";
    try {
      if (window.REGIONAL_PURCHASING_POWER_GEOJSON) {
        const src = state.map.getSource("gsr-ppp");
        if (src) src.setData(window.REGIONAL_PURCHASING_POWER_GEOJSON);
      }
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

    if (!ensureGlobeMap()) {
      ov.classList.remove("active");
      state.active = false;
      document.body.classList.remove("gsr-globe-active");
      return false;
    }

    setGlobeBasemap(detectActiveBasemap(), false);

    if (window.GSR_MAP && typeof window.GSR_MAP.getCenter === "function") {
      try {
        const c = window.GSR_MAP.getCenter();
        const z = Math.max(1.5, Math.min(14, window.GSR_MAP.getZoom() - 1));
        state.map.jumpTo({ center: [c.lng, c.lat], zoom: z, pitch: z < 5 ? 16 : 24, bearing: 0 });
      } catch (_) {}
    }

    try { state.map.resize(); } catch (_) {}
    syncAllDataLayers();
    refreshDockUI();
    return true;
  }

  function disable3D() {
    stopSpinLoop();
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
    refreshDockUI();
  }

  function bindExternalObservers() {
    const sb = document.getElementById("sidebar");
    if (sb && typeof MutationObserver !== "undefined" && !sb.__gsrGlobeObs) {
      sb.__gsrGlobeObs = true;
      new MutationObserver(scheduleSync).observe(sb, { childList: true, subtree: true, attributes: true, attributeFilter: ["style", "class"] });
    }

    document.addEventListener("click", (ev) => {
      if (!state.active || !ev.target || !ev.target.closest) return;
      if (ev.target.closest("#gsrGlobeToggleDock")) return;

      const btn = ev.target.closest("button, a");
      if (btn) {
        const t = String(btn.textContent || "").trim().toLowerCase();
        if (t === "dark" || t === "light" || t === "street" || t === "osm") {
          setTimeout(() => setGlobeBasemap(t === "osm" ? "street" : t, false), 50);
        }
      }

      if (ev.target.closest("#sidebar .card[data-id], #gsrRoleInspector")) {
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
    mountDock();
    bindExternalObservers();
    setTimeout(syncOverlayBounds, 600);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRGlobeView = {
    enable: enable3D,
    disable: disable3D,
    toggle: () => (state.active ? disable3D() : enable3D()),
    setBasemap: (bm) => setGlobeBasemap(bm, false),
    refresh: syncAllDataLayers,
    getState: () => ({
      active: state.active,
      basemap: state.basemap,
      pppVisible: state.pppVisible,
      autoSpin: state.autoSpin,
      styleReady: state.styleReady,
      hasMapLibre: typeof window.maplibregl !== "undefined"
    })
  };
})();
