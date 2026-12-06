/* ============================================================================
 * Global Scouting Radar -- Configurable Home-Base Commute Radius & Distance
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_commute_home_v1";
  const METERS_PER_MILE = 1609.344;
  const EARTH_RADIUS_MI = 3958.7613;

  const PRESETS = [
    { id: "ne_eng",     label: "Newcastle / South Tyneside", lat: 54.9850, lon: -1.5250 },
    { id: "london",     label: "London (Central)",           lat: 51.5074, lon: -0.1278 },
    { id: "manchester", label: "Manchester",                 lat: 53.4808, lon: -2.2426 },
    { id: "birmingham", label: "Birmingham",                 lat: 52.4862, lon: -1.8904 },
    { id: "leeds",      label: "Leeds",                      lat: 53.8008, lon: -1.5491 },
    { id: "liverpool",  label: "Liverpool",                  lat: 53.4084, lon: -2.9916 },
    { id: "bristol",    label: "Bristol",                    lat: 51.4545, lon: -2.5879 },
    { id: "edinburgh",  label: "Edinburgh",                  lat: 55.9533, lon: -3.1883 },
    { id: "glasgow",    label: "Glasgow",                    lat: 55.8642, lon: -4.2518 },
    { id: "amsterdam",  label: "Amsterdam",                  lat: 52.3676, lon:  4.9041 },
    { id: "brussels",   label: "Brussels",                   lat: 50.8503, lon:  4.3517 },
    { id: "frankfurt",  label: "Frankfurt",                  lat: 50.1109, lon:  8.6821 },
    { id: "madrid",     label: "Madrid",                     lat: 40.4168, lon: -3.7038 },
    { id: "milan",      label: "Milan",                      lat: 45.4642, lon:  9.1900 },
    { id: "lisbon",     label: "Lisbon",                     lat: 38.7223, lon: -9.1393 },
    { id: "new_york",   label: "New York",                   lat: 40.7128, lon: -74.0060 }
  ];

  const RING_DEFS = [
    { miles: 30,  color: "#34d399", dash: null,  label: "30 mi" },
    { miles: 60,  color: "#22d3ee", dash: "6,5", label: "60 mi" },
    { miles: 100, color: "#a78bfa", dash: "4,6", label: "100 mi" }
  ];

  const state = {
    map: null,
    layerGroup: null,
    active: false,
    pickingOnMap: false,
    lat: PRESETS[0].lat,
    lon: PRESETS[0].lon,
    label: PRESETS[0].label,
    unit: "mi",
    showRings: { 30: true, 60: true, 100: true },
    maxRadiusMiles: 0
  };

  function loadPrefs() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && typeof saved === "object") {
        if (typeof saved.lat === "number" && isFinite(saved.lat)) state.lat = saved.lat;
        if (typeof saved.lon === "number" && isFinite(saved.lon)) state.lon = saved.lon;
        if (typeof saved.label === "string" && saved.label.trim()) state.label = saved.label.trim();
        if (saved.unit === "mi" || saved.unit === "km") state.unit = saved.unit;
        if (typeof saved.active === "boolean") state.active = saved.active;
        if (saved.showRings && typeof saved.showRings === "object") {
          [30, 60, 100].forEach((r) => {
            if (typeof saved.showRings[r] === "boolean") state.showRings[r] = saved.showRings[r];
          });
        }
        if ([0, 30, 60, 100].includes(saved.maxRadiusMiles)) state.maxRadiusMiles = saved.maxRadiusMiles;
      }
    } catch (_) {}
  }

  function savePrefs() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        lat: state.lat, lon: state.lon, label: state.label, unit: state.unit,
        active: state.active, showRings: state.showRings, maxRadiusMiles: state.maxRadiusMiles
      }));
    } catch (_) {}
  }

  loadPrefs();

  function toRad(deg) { return (deg * Math.PI) / 180; }

  function distanceMiles(lat1, lon1, lat2, lon2) {
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * EARTH_RADIUS_MI * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)));
  }

  function getRoleDistanceMiles(o) {
    if (!o) return null;
    let lat = typeof o.lat === "number" ? o.lat : null;
    let lon = typeof o.lon === "number" ? o.lon : null;
    if (lat === null || lon === null) {
      const c = Array.isArray(o.coords) && o.coords.length ? o.coords[0] : null;
      if (c && typeof c.lat === "number" && typeof c.lon === "number") { lat = c.lat; lon = c.lon; }
    }
    if (lat === null || lon === null) return null;
    return distanceMiles(state.lat, state.lon, lat, lon);
  }

  function formatDist(miles) {
    const km = miles * 1.609344;
    const miStr = miles < 10 ? miles.toFixed(1) : Math.round(miles).toLocaleString("en-GB");
    const kmStr = km < 10 ? km.toFixed(1) : Math.round(km).toLocaleString("en-GB");
    return state.unit === "km" ? `${kmStr} km (${miStr} mi)` : `${miStr} mi (${kmStr} km)`;
  }

  function classifyZone(miles, workMode) {
    const wm = String(workMode || "").toLowerCase();
    if (miles <= 30)  return { label: "Commutable (\u226430 mi)", color: "#34d399", bg: "rgba(16,185,129,0.16)" };
    if (miles <= 60)  return { label: "Extended (\u226460 mi)",   color: "#22d3ee", bg: "rgba(34,211,238,0.15)" };
    if (miles <= 100) return { label: "Regional (\u2264100 mi)",  color: "#c4b5fd", bg: "rgba(124,58,237,0.18)" };
    if (wm.includes("remote")) return { label: "Remote OK", color: "#38bdf8", bg: "rgba(56,189,248,0.15)" };
    return { label: "Relocation", color: "#fbbf24", bg: "rgba(245,158,11,0.14)" };
  }

  function matchesFilter(o) {
    if (!state.maxRadiusMiles || state.maxRadiusMiles <= 0) return true;
    const d = getRoleDistanceMiles(o);
    return d !== null && d <= state.maxRadiusMiles;
  }

  function escHtml(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function renderPopupDistance(o) {
    const miles = getRoleDistanceMiles(o);
    if (miles === null) return "";
    const z = classifyZone(miles, o.workMode);
    return `
      <div class="gsr-commute-popup">
        <span style="color:#cbd5e1">From <b>${escHtml(state.label)}</b>: <b style="color:#fff">${formatDist(miles)}</b></span>
        <span class="gsr-commute-zone" style="color:${z.color};background:${z.bg};border-color:${z.color}55">${z.label}</span>
      </div>`;
  }

  function ensurePane() {
    if (!state.map) return;
    if (!state.map.getPane("commutePane")) {
      const pane = state.map.createPane("commutePane");
      pane.style.zIndex = 365;
      pane.style.pointerEvents = "none";
    }
  }

  function northEdgeLat(centerLat, miles) { return centerLat + (miles / 69.047); }

  function renderRings() {
    if (!state.map || typeof L === "undefined") return;
    if (state.layerGroup) { state.map.removeLayer(state.layerGroup); state.layerGroup = null; }
    if (!state.active) return;

    ensurePane();
    const grp = L.layerGroup();

    for (let i = RING_DEFS.length - 1; i >= 0; i--) {
      const rd = RING_DEFS[i];
      if (!state.showRings[rd.miles]) continue;
      const isActiveFilter = state.maxRadiusMiles === rd.miles;
      L.circle([state.lat, state.lon], {
        pane: "commutePane",
        radius: rd.miles * METERS_PER_MILE,
        color: rd.color,
        weight: isActiveFilter ? 2.4 : 1.5,
        opacity: isActiveFilter ? 0.95 : 0.72,
        fillColor: rd.color,
        fillOpacity: isActiveFilter ? 0.11 : 0.045,
        dashArray: rd.dash || undefined,
        interactive: false
      }).addTo(grp);

      const lblText = state.unit === "km" ? `${Math.round(rd.miles * 1.609344)} km` : rd.label;
      const labelIcon = L.divIcon({
        className: "gsr-commute-ring-lbl-wrap",
        iconSize: [56, 18],
        iconAnchor: [28, 9],
        html: `<div class="gsr-commute-ring-lbl" style="border-color:${rd.color}99;color:${rd.color}">${lblText}</div>`
      });
      L.marker([northEdgeLat(state.lat, rd.miles), state.lon], {
        icon: labelIcon, interactive: false, zIndexOffset: 20
      }).addTo(grp);
    }

    const homeIcon = L.divIcon({
      className: "",
      iconSize: [24, 24],
      iconAnchor: [12, 12],
      html: `<div class="gsr-home-pin" title="Home Base (drag to move)">H</div>`
    });
    const homeMk = L.marker([state.lat, state.lon], {
      icon: homeIcon, draggable: true, zIndexOffset: 520
    }).bindTooltip(`Home Base: ${escHtml(state.label)} (drag to move)`, { direction: "top", offset: [0, -10] });

    homeMk.on("dragend", function (ev) {
      const pos = ev.target.getLatLng();
      setHome(pos.lat, pos.lng, `Custom (${pos.lat.toFixed(2)}, ${pos.lng.toFixed(2)})`, false);
    });
    homeMk.addTo(grp);

    grp.addTo(state.map);
    state.layerGroup = grp;
  }

  function triggerRerender() {
    if (typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
  }

  function setHome(lat, lon, label, panToHome) {
    const la = Number(lat), lo = Number(lon);
    if (!isFinite(la) || !isFinite(lo) || la < -85 || la > 85 || lo < -180 || lo > 180) return;
    state.lat = Number(la.toFixed(4));
    state.lon = Number(lo.toFixed(4));
    if (label) state.label = String(label).trim();
    savePrefs();
    syncPanelInputs();
    renderRings();
    updateRadiusCounts();
    if (state.maxRadiusMiles > 0) triggerRerender();
    if (panToHome && state.map) state.map.setView([state.lat, state.lon], Math.max(state.map.getZoom(), 6), { animate: true });
  }

  function setActive(on) {
    state.active = !!on;
    if (!state.active) cancelMapPick();
    savePrefs();
    const btn = document.getElementById("gsrCommuteBtn");
    const panel = document.getElementById("gsrCommutePanel");
    if (btn) btn.classList.toggle("active", state.active || state.maxRadiusMiles > 0);
    if (panel) panel.classList.toggle("open", state.active);
    renderRings();
    updateRadiusCounts();
  }

  function toggle() { setActive(!state.active); }

  function setMaxRadius(miles) {
    const m = Number(miles) || 0;
    state.maxRadiusMiles = state.maxRadiusMiles === m && m !== 0 ? 0 : m;
    savePrefs();
    syncPanelInputs();
    renderRings();
    triggerRerender();
  }

  function startMapPick() {
    if (!state.map) return;
    state.pickingOnMap = !state.pickingOnMap;
    const pickBtn = document.getElementById("gsrCommutePickBtn");
    const mapEl = state.map.getContainer();
    if (pickBtn) {
      pickBtn.classList.toggle("active", state.pickingOnMap);
      pickBtn.textContent = state.pickingOnMap ? "Click anywhere on map..." : "Pick on Map";
    }
    if (mapEl) mapEl.style.cursor = state.pickingOnMap ? "crosshair" : "";
  }

  function cancelMapPick() {
    state.pickingOnMap = false;
    const pickBtn = document.getElementById("gsrCommutePickBtn");
    if (pickBtn) { pickBtn.classList.remove("active"); pickBtn.textContent = "Pick on Map"; }
    if (state.map && state.map.getContainer()) state.map.getContainer().style.cursor = "";
  }

  function updateRadiusCounts() {
    const all = window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) ? window.GSR_STATE.opportunities : [];
    const c = { 30: 0, 60: 0, 100: 0 };
    for (let i = 0; i < all.length; i++) {
      const o = all[i];
      if (window.GSRCRM && typeof window.GSRCRM.isHidden === "function" && window.GSRCRM.isHidden(o)) continue;
      const d = getRoleDistanceMiles(o);
      if (d === null) continue;
      if (d <= 30) c[30]++;
      if (d <= 60) c[60]++;
      if (d <= 100) c[100]++;
    }
    [30, 60, 100].forEach((r) => {
      const el = document.getElementById(`gsrCommuteCnt${r}`);
      if (el) el.textContent = String(c[r]);
    });
  }

  function syncPanelInputs() {
    const latEl = document.getElementById("gsrCommuteLat");
    const lonEl = document.getElementById("gsrCommuteLon");
    const lblEl = document.getElementById("gsrCommuteLabel");
    const unitEl = document.getElementById("gsrCommuteUnit");
    if (latEl) latEl.value = state.lat;
    if (lonEl) lonEl.value = state.lon;
    if (lblEl) lblEl.value = state.label;
    if (unitEl) unitEl.value = state.unit;

    [30, 60, 100].forEach((r) => {
      const chk = document.getElementById(`gsrRingChk${r}`);
      if (chk) chk.checked = !!state.showRings[r];
    });
    document.querySelectorAll("[data-commute-max]").forEach((b) => {
      b.classList.toggle("active", Number(b.getAttribute("data-commute-max")) === state.maxRadiusMiles);
    });
    const btn = document.getElementById("gsrCommuteBtn");
    if (btn) {
      btn.textContent = state.maxRadiusMiles > 0 ? `Commute (\u2264${state.maxRadiusMiles}mi)` : "Commute Rings";
      btn.classList.toggle("active", state.active || state.maxRadiusMiles > 0);
    }
  }

  function injectStyles() {
    if (document.getElementById("gsrCommuteStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrCommuteStyles";
    style.textContent = `
      #gsrCommuteBtn.active { background: rgba(34,211,238,0.2); border-color: #22d3ee; color: #ecfeff; box-shadow: 0 0 12px rgba(34,211,238,0.35); }
      .gsr-home-pin {
        width: 24px; height: 24px; border-radius: 50%; background: #0f172a; border: 2.5px solid #fbbf24;
        color: #fde68a; display: flex; align-items: center; justify-content: center;
        font-weight: 900; font-size: 11px; cursor: grab; box-shadow: 0 0 14px rgba(251,191,36,0.75);
      }
      .gsr-commute-ring-lbl-wrap { background: transparent; border: none; pointer-events: none; }
      .gsr-commute-ring-lbl {
        background: rgba(13,13,18,0.88); border: 1px solid; border-radius: 999px;
        font-size: 9.5px; font-weight: 800; text-align: center; padding: 1px 6px;
        white-space: nowrap; box-shadow: 0 2px 6px rgba(0,0,0,0.5);
      }
      .gsr-commute-popup {
        display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap;
        background: rgba(34,211,238,0.08); border: 1px solid rgba(34,211,238,0.28);
        border-radius: 7px; padding: 5px 8px; margin: 6px 0; font-size: 10.5px;
      }
      .gsr-commute-zone { font-size: 9.8px; font-weight: 800; padding: 1px 6px; border-radius: 999px; border: 1px solid; }
      #gsrCommutePanel {
        position: absolute; top: 12px; left: 54px; z-index: 815; width: 276px;
        background: rgba(13,13,18,0.94); backdrop-filter: blur(10px);
        border: 1px solid rgba(34,211,238,0.45); border-radius: 10px; padding: 10px 12px;
        color: #e2e8f0; font-size: 11.5px; box-shadow: 0 10px 28px rgba(0,0,0,0.58); display: none;
      }
      #gsrCommutePanel.open { display: block; }
      .gsr-cm-head { display: flex; align-items: center; justify-content: space-between; font-weight: 800; font-size: 12px; color: #fff; margin-bottom: 8px; }
      .gsr-cm-field { margin-bottom: 7px; }
      .gsr-cm-field label { display: block; font-size: 9.8px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 3px; }
      .gsr-cm-row { display: flex; gap: 5px; align-items: center; }
      .gsr-cm-field input, .gsr-cm-field select {
        width: 100%; background: #14141f; border: 1px solid rgba(255,255,255,0.16);
        color: #f8fafc; border-radius: 6px; padding: 4px 7px; font-size: 11px; outline: none;
      }
      .gsr-cm-field input:focus, .gsr-cm-field select:focus { border-color: #22d3ee; }
      .gsr-cm-rings { display: flex; gap: 8px; flex-wrap: wrap; margin: 6px 0 8px; }
      .gsr-cm-rings label { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 700; cursor: pointer; }
      .gsr-cm-filter-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
      .gsr-cm-fbtn {
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.13);
        color: #cbd5e1; border-radius: 6px; padding: 4px 3px; font-size: 10px; font-weight: 700; cursor: pointer; text-align: center;
      }
      .gsr-cm-fbtn.active { background: rgba(34,211,238,0.24); border-color: #22d3ee; color: #fff; }
      #gsrCommutePickBtn.active { background: rgba(251,191,36,0.24); border-color: #fbbf24; color: #fef3c7; }
      body.widget-mode #gsrCommuteBtn, body.widget-mode #gsrCommutePanel { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function mountUI() {
    injectStyles();

    if (!document.getElementById("gsrCommuteBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrCommuteBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.title = "Toggle Home-Base Commute Radius Rings (30 / 60 / 100 mi)";
      btn.textContent = "Commute Rings";
      btn.addEventListener("click", () => toggle());
      const anchor = document.getElementById("gsrPppBtn") || document.getElementById("gsrHealthBtn");
      if (anchor && anchor.parentElement) anchor.parentElement.insertBefore(btn, anchor);
      else {
        const topbar = document.querySelector(".topbar");
        if (topbar) topbar.appendChild(btn);
      }
    }

    if (!document.getElementById("gsrCommutePanel")) {
      const mapWrap = document.querySelector(".map-wrap") || document.body;
      const panel = document.createElement("div");
      panel.id = "gsrCommutePanel";
      const presetOpts = `<option value="">-- Quick city preset --</option>` +
        PRESETS.map((pr) => `<option value="${pr.id}">${pr.label}</option>`).join("");

      panel.innerHTML = `
        <div class="gsr-cm-head">
          <span>Home-Base Commute Radius</span>
          <button type="button" class="btn" id="gsrCommuteCloseBtn" style="padding:1px 6px;font-size:11px">\u00d7</button>
        </div>
        <div class="gsr-cm-field">
          <label>Quick Home Preset</label>
          <select id="gsrCommutePreset">${presetOpts}</select>
        </div>
        <div class="gsr-cm-field">
          <label>Home Base Label &amp; Units</label>
          <div class="gsr-cm-row">
            <input id="gsrCommuteLabel" type="text" value="${escHtml(state.label)}" style="flex:1" />
            <select id="gsrCommuteUnit" style="width:62px">
              <option value="mi">mi</option>
              <option value="km">km</option>
            </select>
          </div>
        </div>
        <div class="gsr-cm-field">
          <label>Coordinates (Lat / Lon)</label>
          <div class="gsr-cm-row">
            <input id="gsrCommuteLat" type="number" step="0.01" value="${state.lat}" />
            <input id="gsrCommuteLon" type="number" step="0.01" value="${state.lon}" />
            <button type="button" class="btn" id="gsrCommuteApplyBtn" style="padding:4px 7px;font-size:10.5px">Set</button>
          </div>
        </div>
        <div class="gsr-cm-row" style="margin-bottom:7px">
          <button type="button" class="btn" id="gsrCommutePickBtn" style="flex:1;font-size:10.5px">Pick on Map</button>
          <button type="button" class="btn" id="gsrCommuteCenterBtn" style="font-size:10.5px">Center</button>
        </div>
        <div class="gsr-cm-rings">
          <label style="color:#34d399"><input type="checkbox" id="gsrRingChk30" /> 30 mi</label>
          <label style="color:#22d3ee"><input type="checkbox" id="gsrRingChk60" /> 60 mi</label>
          <label style="color:#c4b5fd"><input type="checkbox" id="gsrRingChk100" /> 100 mi</label>
        </div>
        <div class="gsr-cm-field" style="margin-bottom:4px">
          <label>Filter Roles Within Radius</label>
          <div class="gsr-cm-filter-grid">
            <button type="button" class="gsr-cm-fbtn" data-commute-max="0">All</button>
            <button type="button" class="gsr-cm-fbtn" data-commute-max="30">\u226430 (<span id="gsrCommuteCnt30">0</span>)</button>
            <button type="button" class="gsr-cm-fbtn" data-commute-max="60">\u226460 (<span id="gsrCommuteCnt60">0</span>)</button>
            <button type="button" class="gsr-cm-fbtn" data-commute-max="100">\u2264100 (<span id="gsrCommuteCnt100">0</span>)</button>
          </div>
        </div>
        <div style="font-size:9.8px;color:#94a3b8;line-height:1.35">
          Drag the gold <b>H</b> pin on the map or use <b>Pick on Map</b> to move your home base. Straight-line distance displays in every job popup.
        </div>
      `;
      mapWrap.appendChild(panel);

      document.getElementById("gsrCommuteCloseBtn").addEventListener("click", () => setActive(false));
      document.getElementById("gsrCommutePreset").addEventListener("change", (e) => {
        const pr = PRESETS.find((x) => x.id === e.target.value);
        if (pr) { setHome(pr.lat, pr.lon, pr.label, true); e.target.value = ""; }
      });
      document.getElementById("gsrCommuteApplyBtn").addEventListener("click", () => {
        const la = parseFloat(document.getElementById("gsrCommuteLat").value);
        const lo = parseFloat(document.getElementById("gsrCommuteLon").value);
        const lb = document.getElementById("gsrCommuteLabel").value.trim() || "Home Base";
        setHome(la, lo, lb, true);
      });
      document.getElementById("gsrCommuteLabel").addEventListener("change", (e) => {
        state.label = e.target.value.trim() || "Home Base";
        savePrefs();
        renderRings();
      });
      document.getElementById("gsrCommuteUnit").addEventListener("change", (e) => {
        state.unit = e.target.value === "km" ? "km" : "mi";
        savePrefs();
        renderRings();
      });
      document.getElementById("gsrCommutePickBtn").addEventListener("click", startMapPick);
      document.getElementById("gsrCommuteCenterBtn").addEventListener("click", () => {
        if (state.map) state.map.setView([state.lat, state.lon], 7, { animate: true });
      });
      [30, 60, 100].forEach((r) => {
        document.getElementById(`gsrRingChk${r}`).addEventListener("change", (e) => {
          state.showRings[r] = !!e.target.checked;
          savePrefs();
          renderRings();
        });
      });
      panel.querySelectorAll("[data-commute-max]").forEach((b) => {
        b.addEventListener("click", () => setMaxRadius(b.getAttribute("data-commute-max")));
      });

      syncPanelInputs();
      if (state.active) panel.classList.add("open");
    }
  }

  function onMapReady(leafletMap) {
    state.map = leafletMap;
    mountUI();
    state.map.on("click", function (ev) {
      if (!state.pickingOnMap) return;
      cancelMapPick();
      setHome(ev.latlng.lat, ev.latlng.lng, `Custom (${ev.latlng.lat.toFixed(2)}, ${ev.latlng.lng.toFixed(2)})`, false);
    });
    if (state.active) renderRings();
    updateRadiusCounts();
    if (state.maxRadiusMiles > 0) triggerRerender();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      mountUI();
      if (window.GSR_MAP && !state.map) onMapReady(window.GSR_MAP);
    });
  } else {
    mountUI();
    if (window.GSR_MAP && !state.map) onMapReady(window.GSR_MAP);
  }

  function getDistanceInfo(o) {
    const miles = getRoleDistanceMiles(o);
    if (miles === null) return null;
    return {
      miles: miles,
      km: miles * 1.609344,
      formatted: formatDist(miles),
      homeLabel: state.label,
      unit: state.unit,
      zone: classifyZone(miles, o && o.workMode)
    };
  }

  window.GSRCommute = {
    onMapReady, toggle, setActive, setHome, setMaxRadius,
    distanceMiles, getRoleDistanceMiles, getDistanceInfo, matchesFilter,
    renderPopupDistance, refreshCounts: updateRadiusCounts
  };
})();