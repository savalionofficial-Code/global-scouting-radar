/* ============================================================================
 * Global Scouting Radar -- Step 2 & 3: Regional Lifestyle Explorer ("Live Here")
 * & Club-Anchored Relocation Commute Rings
 * ============================================================================
 * Zero-cost, offline-first lifestyle intelligence powered by
 * `data/region_profiles.json` (GeoNames + Wikidata + Wikimedia Commons +
 * Wikivoyage + Official YouTube RSS).
 * ============================================================================ */
(function () {
  "use strict";

  const DATA_URLS = [
    "../data/region_profiles.json",
    "/data/region_profiles.json",
    "./data/region_profiles.json",
    "data/region_profiles.json"
  ];

  const HOUSEHOLD_KEY = "gsr_household_mode_v1";
  const RING_RADII_MILES = [10, 20, 35];
  const METERS_PER_MILE = 1609.344;

  const state = {
    data: null,
    loadPromise: null,
    loadedUrl: "",
    ringsVisible: false,
    ringLayer: null,
    activeOpp: null,
    activeRegion: null,
    activeTownKey: null,
    activeContainer: null,
    householdMode: "solo"
  };

  function loadHouseholdMode() {
    try {
      const v = String(localStorage.getItem(HOUSEHOLD_KEY) || "solo").toLowerCase();
      if (v === "solo" || v === "partner" || v === "family") return v;
    } catch (_) {}
    return "solo";
  }

  function setHouseholdMode(mode) {
    if (mode !== "solo" && mode !== "partner" && mode !== "family") return;
    state.householdMode = mode;
    try { localStorage.setItem(HOUSEHOLD_KEY, mode); } catch (_) {}
    if (state.activeContainer && state.activeOpp) {
      renderLiveHere(state.activeContainer, state.activeOpp);
    }
  }
  state.householdMode = loadHouseholdMode();

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function hostOf(url) {
    if (!url) return "";
    try {
      return new URL(url).hostname.replace(/^www\./i, "").toLowerCase();
    } catch (_) {
      return String(url).toLowerCase();
    }
  }

  function haversineMiles(lat1, lon1, lat2, lon2) {
    const r = 3958.7613;
    const rad = Math.PI / 180;
    const p1 = lat1 * rad, p2 = lat2 * rad;
    const dp = (lat2 - lat1) * rad;
    const dl = (lon2 - lon1) * rad;
    const a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * r * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function formatPop(n) {
    const v = Number(n);
    if (!Number.isFinite(v) || v <= 0) return "";
    if (v >= 1000000) return (v / 1000000).toFixed(1) + "M";
    if (v >= 1000) return Math.round(v / 1000).toLocaleString() + "k";
    return String(v);
  }

  function loadProfiles() {
    if (state.data) return Promise.resolve(state.data);
    if (state.loadPromise) return state.loadPromise;

    state.loadPromise = (async () => {
      for (const u of DATA_URLS) {
        try {
          const sep = u.includes("?") ? "&" : "?";
          const resp = await fetch(u + sep + "v=" + Date.now(), { cache: "no-store" });
          if (!resp.ok) continue;
          const json = await resp.json();
          if (json && typeof json.regions === "object") {
            state.data = json;
            state.loadedUrl = u;
            return json;
          }
        } catch (_) {}
      }
      return null;
    })();
    return state.loadPromise;
  }

  function extractClubId(opp) {
    if (!opp) return "";
    if (opp.club_id) return String(opp.club_id).trim();
    const id = String(opp.id || "").trim();
    const m = id.match(/^dir-([a-z0-9_]+)-[0-9a-f]{6,}$/i);
    return m ? m[1] : "";
  }

  function resolveRegionForOpp(opp) {
    if (!state.data || !state.data.regions || !opp) return null;
    const regions = state.data.regions;
    const clubMap = state.data.club_to_region || {};

    const cid = extractClubId(opp);
    if (cid && clubMap[cid] && regions[clubMap[cid]]) {
      return regions[clubMap[cid]];
    }

    const locCity = String(opp.location || "").split(",")[0].trim();
    const lat = Number(opp.lat);
    const lon = Number(opp.lon != null ? opp.lon : opp.lng);
    if (locCity) {
      const lowCity = locCity.toLowerCase().replace(/\s+/g, " ").replace(/[^a-z0-9\s\-']/g, "").trim();
      for (const k of Object.keys(regions)) {
        if (k.startsWith(lowCity + "|")) {
          const r = regions[k];
          if (!Number.isFinite(lat) || !Number.isFinite(lon) || haversineMiles(lat, lon, r.lat, r.lon) <= 45) {
            return r;
          }
        }
      }
    }

    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      let best = null;
      let bestD = 25.0;
      for (const r of Object.values(regions)) {
        if (!r || !Number.isFinite(Number(r.lat)) || !Number.isFinite(Number(r.lon))) continue;
        const d = haversineMiles(lat, lon, Number(r.lat), Number(r.lon));
        if (d < bestD) {
          bestD = d;
          best = r;
        }
      }
      if (best) return best;
    }

    return null;
  }

  function injectStyles() {
    if (document.getElementById("gsrRegionExplorerStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrRegionExplorerStyles";
    style.textContent = `
      .gsr-ri-tabs {
        display: grid; grid-template-columns: 1fr 1fr; gap: 5px;
        padding: 8px 13px 0; flex-shrink: 0;
        background: rgba(124, 58, 237, 0.06);
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      }
      .gsr-ri-tab-btn {
        background: transparent; border: 0; border-bottom: 2px solid transparent;
        color: #94a3b8; font-size: 11.5px; font-weight: 800; padding: 6px 8px 8px;
        cursor: pointer; transition: color 0.15s ease, border-color 0.15s ease;
      }
      .gsr-ri-tab-btn:hover { color: #e2e8f0; }
      .gsr-ri-tab-btn.active { color: #ffffff; border-bottom-color: #a78bfa; }
      .gsr-ri-tab-btn.live-tab.active { color: #99f6e4; border-bottom-color: #2dd4bf; }

      .gsr-lh-wrap { display: flex; flex-direction: column; gap: 11px; }
      .gsr-lh-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
      .gsr-lh-place { font-size: 15px; font-weight: 800; color: #ffffff; line-height: 1.25; }
      .gsr-lh-meta { font-size: 11px; color: #94a3b8; margin-top: 2px; display: flex; flex-wrap: wrap; gap: 6px; }
      .gsr-lh-back-btn {
        background: rgba(20, 184, 166, 0.16); border: 1px solid rgba(45, 212, 191, 0.5);
        color: #99f6e4; border-radius: 999px; padding: 3px 9px; font-size: 10px;
        font-weight: 800; cursor: pointer; white-space: nowrap; flex-shrink: 0;
      }
      .gsr-lh-back-btn:hover { background: rgba(20, 184, 166, 0.32); color: #ffffff; }

      .gsr-lh-photos {
        display: flex; gap: 7px; overflow-x: auto; padding-bottom: 4px;
        scroll-snap-type: x mandatory; scrollbar-width: thin;
      }
      .gsr-lh-photo-card {
        position: relative; flex: 0 0 218px; height: 132px; border-radius: 9px;
        overflow: hidden; border: 1px solid rgba(255, 255, 255, 0.12);
        background: #161624; scroll-snap-align: start; cursor: pointer;
      }
      .gsr-lh-photo-card.single { flex: 1 1 100%; height: 156px; }
      .gsr-lh-photo-card img {
        width: 100%; height: 100%; object-fit: cover; display: block;
        transition: transform 0.2s ease;
      }
      .gsr-lh-photo-card:hover img { transform: scale(1.03); }
      .gsr-lh-photo-cap {
        position: absolute; left: 0; right: 0; bottom: 0;
        padding: 16px 8px 5px;
        background: linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(7,7,14,0.88) 100%);
        font-size: 9.5px; color: #e2e8f0; white-space: nowrap;
        overflow: hidden; text-overflow: ellipsis;
      }

      .gsr-lh-radius-btn {
        width: 100%; padding: 8px 10px; border-radius: 8px;
        font-size: 11.5px; font-weight: 800; cursor: pointer;
        display: flex; align-items: center; justify-content: center; gap: 6px;
        background: rgba(20, 184, 166, 0.14); border: 1px solid rgba(45, 212, 191, 0.45);
        color: #99f6e4; transition: background 0.15s ease;
      }
      .gsr-lh-radius-btn:hover { background: rgba(20, 184, 166, 0.26); color: #ffffff; }
      .gsr-lh-radius-btn.active {
        background: linear-gradient(135deg, #0d9488 0%, #0f766e 100%);
        border-color: #5eead4; color: #ffffff;
      }
      .gsr-lh-towns { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 2px; }
      .gsr-lh-town-pill {
        background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.14);
        color: #cbd5e1; border-radius: 999px; padding: 4px 9px; font-size: 10.5px;
        font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
      }
      .gsr-lh-town-pill:hover { border-color: #2dd4bf; color: #ffffff; }
      .gsr-lh-town-pill.active {
        background: rgba(20, 184, 166, 0.24); border-color: #2dd4bf; color: #ccfbf1;
      }
      .gsr-lh-town-dist { font-size: 9.5px; color: #5eead4; opacity: 0.9; }

      .gsr-lh-video-box {
        position: relative; width: 100%; border-radius: 9px; overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.12); background: #090910;
      }
      .gsr-lh-video-facade {
        position: relative; width: 100%; aspect-ratio: 16 / 9; cursor: pointer;
        background: #0b0b12; overflow: hidden;
      }
      .gsr-lh-video-facade img { width: 100%; height: 100%; object-fit: cover; display: block; opacity: 0.86; }
      .gsr-lh-play-badge {
        position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%);
        width: 46px; height: 32px; border-radius: 8px;
        background: rgba(124, 58, 237, 0.92); border: 1px solid rgba(255,255,255,0.45);
        color: #ffffff; display: flex; align-items: center; justify-content: center;
        font-size: 14px; font-weight: 900; box-shadow: 0 6px 20px rgba(0,0,0,0.6);
      }
      .gsr-lh-video-facade:hover .gsr-lh-play-badge { background: #7c3aed; transform: translate(-50%, -50%) scale(1.06); }
      .gsr-lh-video-meta {
        padding: 7px 9px; display: flex; align-items: center; justify-content: space-between;
        gap: 8px; background: rgba(255,255,255,0.03);
      }
      .gsr-lh-video-title { font-size: 11px; font-weight: 700; color: #f1f5f9; line-height: 1.3; }
      .gsr-lh-video-ch { font-size: 10px; color: #94a3b8; margin-top: 1px; }
      .gsr-lh-video-iframe { width: 100%; aspect-ratio: 16 / 9; border: 0; display: block; }

      .gsr-lh-portals { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
      .gsr-lh-portal {
        padding: 8px 9px; border-radius: 8px; text-decoration: none;
        background: rgba(255, 255, 255, 0.045); border: 1px solid rgba(255, 255, 255, 0.12);
        color: #e2e8f0; display: flex; flex-direction: column; gap: 2px;
        transition: border-color 0.15s ease, background 0.15s ease;
      }
      .gsr-lh-portal:hover { border-color: #a78bfa; background: rgba(124, 58, 237, 0.16); color: #ffffff; }
      .gsr-lh-portal .p-k { font-size: 9.5px; text-transform: uppercase; letter-spacing: 0.04em; color: #a78bfa; font-weight: 800; }
      .gsr-lh-portal .p-v { font-size: 11px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

      .gsr-reloc-ring-lbl {
        background: rgba(13, 13, 20, 0.88); border: 1px solid rgba(45, 212, 191, 0.65);
        color: #99f6e4; border-radius: 999px; padding: 1px 7px; font-size: 10px;
        font-weight: 800; white-space: nowrap; pointer-events: none;
      }
      .gsr-commuter-pin {
        background: #0d0d14; border: 1.5px solid #2dd4bf; color: #ccfbf1;
        border-radius: 999px; padding: 2px 7px; font-size: 10px; font-weight: 800;
        white-space: nowrap; box-shadow: 0 3px 10px rgba(0, 0, 0, 0.65);
        cursor: pointer; transition: transform 0.15s ease, background 0.15s ease;
      }
      .gsr-commuter-pin:hover,
      .gsr-commuter-pin.active {
        background: #0d9488; border-color: #ffffff; color: #ffffff; transform: scale(1.06);
      }

      #gsrPhotoLightbox {
        position: fixed; inset: 0; z-index: 10200;
        background: rgba(5, 5, 12, 0.9); backdrop-filter: blur(4px);
        display: none; align-items: center; justify-content: center; padding: 24px;
      }
      #gsrPhotoLightbox.open { display: flex; }
      .gsr-lb-inner {
        max-width: min(92vw, 860px); max-height: 88vh;
        background: #0d0d14; border: 1px solid rgba(124, 58, 237, 0.55);
        border-radius: 12px; overflow: hidden; display: flex; flex-direction: column;
      }
      .gsr-lb-inner img { max-width: 100%; max-height: 74vh; object-fit: contain; background: #07070c; }
      .gsr-lb-foot {
        padding: 9px 12px; display: flex; align-items: center; justify-content: space-between;
        gap: 10px; font-size: 11px; color: #cbd5e1;
      }
      .gsr-lb-foot a { color: #c4b5fd; font-weight: 700; text-decoration: none; }
      .gsr-lh-hh-bar {
        display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px;
        background: rgba(255, 255, 255, 0.04); padding: 3px; border-radius: 9px;
        border: 1px solid rgba(255, 255, 255, 0.09);
      }
      .gsr-lh-hh-btn {
        background: transparent; border: 1px solid transparent; color: #94a3b8;
        border-radius: 7px; padding: 5px 6px; font-size: 10.5px; font-weight: 800;
        cursor: pointer; text-align: center; transition: all 0.15s ease;
      }
      .gsr-lh-hh-btn:hover { color: #e2e8f0; }
      .gsr-lh-hh-btn.active {
        background: rgba(124, 58, 237, 0.28); border-color: rgba(167, 139, 250, 0.65);
        color: #ffffff;
      }

      .gsr-lh-kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
      .gsr-lh-kpi {
        background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 8px; padding: 8px 9px; display: flex; flex-direction: column; gap: 2px;
      }
      .gsr-lh-kpi .k-lbl { font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; }
      .gsr-lh-kpi .k-val { font-size: 13px; font-weight: 800; color: #ffffff; line-height: 1.25; }
      .gsr-lh-kpi .k-sub { font-size: 10px; color: #cbd5e1; line-height: 1.3; }
      .gsr-lh-tier-high { color: #34d399; }
      .gsr-lh-tier-mod  { color: #38bdf8; }
      .gsr-lh-tier-iso  { color: #fbbf24; }

      .gsr-lh-oecd-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px 10px; }
      .gsr-lh-oecd-item { display: flex; flex-direction: column; gap: 3px; }
      .gsr-lh-oecd-top { display: flex; justify-content: space-between; font-size: 10.5px; font-weight: 700; color: #e2e8f0; }
      .gsr-lh-oecd-track { height: 5px; border-radius: 999px; background: rgba(255, 255, 255, 0.1); overflow: hidden; }
      .gsr-lh-oecd-fill { height: 100%; border-radius: 999px; }

      .gsr-lh-policy-list { display: flex; flex-direction: column; gap: 6px; }
      .gsr-lh-policy-row { display: flex; flex-direction: column; gap: 1px; }
      .gsr-lh-policy-row .pk { font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: #a78bfa; }
      .gsr-lh-policy-row .pv { font-size: 11px; color: #e2e8f0; line-height: 1.35; }
      .gsr-lh-stress {
        margin-top: 2px; padding: 7px 9px; border-radius: 8px;
        background: rgba(245, 158, 11, 0.1); border: 1px solid rgba(251, 191, 36, 0.35);
        font-size: 10.5px; color: #fde68a; line-height: 1.4;
      }

      .gsr-lh-school-bars { display: grid; grid-template-columns: 1fr 1fr; gap: 7px 10px; }
      .gsr-lh-school-list { display: flex; flex-direction: column; gap: 4px; margin-top: 2px; }
      .gsr-lh-school-row {
        display: flex; align-items: center; justify-content: space-between; gap: 6px;
        padding: 5px 7px; border-radius: 7px; text-decoration: none;
        background: rgba(255, 255, 255, 0.035); border: 1px solid rgba(255, 255, 255, 0.08);
        color: #e2e8f0; font-size: 10.5px; transition: border-color 0.15s ease;
      }
      .gsr-lh-school-row:hover { border-color: #34d399; color: #ffffff; background: rgba(16, 185, 129, 0.1); }
      .gsr-lh-school-nm { font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
      .gsr-lh-school-meta { display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; font-size: 9.5px; color: #94a3b8; }
      .gsr-lh-school-badge {
        padding: 1px 5px; border-radius: 5px; font-weight: 800; font-size: 9.5px;
        background: rgba(16, 185, 129, 0.18); color: #a7f3d0; border: 1px solid rgba(52, 211, 153, 0.4);
      }
      .gsr-lh-school-foot { display: flex; gap: 6px; margin-top: 2px; }
      .gsr-lh-school-link {
        flex: 1; text-align: center; padding: 5px 7px; border-radius: 7px;
        background: rgba(124, 58, 237, 0.14); border: 1px solid rgba(167, 139, 250, 0.35);
        color: #ddd6fe; font-size: 10px; font-weight: 800; text-decoration: none;
      }
      .gsr-lh-school-link:hover { background: rgba(124, 58, 237, 0.3); color: #ffffff; }

      .gsr-lh-imd-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
      .gsr-lh-imd-pill {
        padding: 2px 7px; border-radius: 999px; font-size: 10px; font-weight: 800;
        border: 1px solid rgba(255,255,255,0.16);
      }
      .gsr-lh-imd-pill.high { background: rgba(16,185,129,0.18); color: #a7f3d0; border-color: rgba(52,211,153,0.45); }
      .gsr-lh-imd-pill.mid  { background: rgba(124,58,237,0.22); color: #ddd6fe; border-color: rgba(167,139,250,0.45); }
      .gsr-lh-imd-pill.low  { background: rgba(245,158,11,0.16); color: #fde68a; border-color: rgba(251,191,36,0.42); }
      .gsr-lh-imd-mix {
        display: flex; justify-content: space-between; gap: 8px;
        font-size: 10px; color: #cbd5e1; background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.08); border-radius: 7px; padding: 5px 8px;
      }

      .gsr-lb-close {
        background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.2);
        color: #fff; border-radius: 6px; padding: 3px 9px; cursor: pointer; font-weight: 800;
      }
    `;
    document.head.appendChild(style);
  }

  function openLightbox(photo) {
    if (!photo || !photo.thumb_url) return;
    let lb = document.getElementById("gsrPhotoLightbox");
    if (!lb) {
      lb = document.createElement("div");
      lb.id = "gsrPhotoLightbox";
      lb.addEventListener("click", (ev) => {
        if (ev.target === lb) lb.classList.remove("open");
      });
      document.body.appendChild(lb);
    }
    const creditParts = [photo.caption, photo.credit ? ("Photo: " + photo.credit) : "", photo.license].filter(Boolean);
    lb.innerHTML =
      '<div class="gsr-lb-inner">' +
        '<img src="' + escHtml(photo.thumb_url) + '" alt="' + escHtml(photo.caption || "Region photo") + '" />' +
        '<div class="gsr-lb-foot">' +
          '<span>' + escHtml(creditParts.join(" \u00b7 ")) + "</span>" +
          '<div style="display:flex;align-items:center;gap:8px;flex-shrink:0">' +
            (photo.commons_url ? '<a href="' + escHtml(photo.commons_url) + '" target="_blank" rel="noopener noreferrer">Wikimedia \u2197</a>' : "") +
            '<button type="button" class="gsr-lb-close" id="gsrLbCloseBtn">\u00d7</button>' +
          "</div>" +
        "</div>" +
      "</div>";
    document.getElementById("gsrLbCloseBtn").addEventListener("click", () => lb.classList.remove("open"));
    lb.classList.add("open");
  }

  function clearRelocationRings() {
    const map = window.GSR_MAP;
    if (state.ringLayer && map && typeof map.removeLayer === "function") {
      try { map.removeLayer(state.ringLayer); } catch (_) {}
    }
    state.ringLayer = null;
  }

  function renderRelocationRings(region, fitBoundsNow) {
    clearRelocationRings();
    if (!state.ringsVisible || !region) return;
    const map = window.GSR_MAP;
    const L = window.L;
    if (!map || !L || typeof L.layerGroup !== "function") return;

    const lat = Number(region.lat);
    const lon = Number(region.lon);
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;

    const group = L.layerGroup();

    RING_RADII_MILES.forEach((mi, idx) => {
      const circle = L.circle([lat, lon], {
        radius: mi * METERS_PER_MILE,
        color: idx === 0 ? "#2dd4bf" : (idx === 1 ? "#14b8a6" : "#0d9488"),
        weight: idx === 0 ? 1.8 : 1.3,
        dashArray: idx === 0 ? "5 4" : "6 6",
        fillColor: "#14b8a6",
        fillOpacity: idx === 0 ? 0.06 : 0.025,
        interactive: false
      });
      circle.addTo(group);

      const northLat = lat + (mi / 69.0);
      L.marker([northLat, lon], {
        interactive: false,
        icon: L.divIcon({
          className: "",
          html: '<div class="gsr-reloc-ring-lbl">' + mi + " mi</div>",
          iconSize: [44, 18],
          iconAnchor: [22, 9]
        })
      }).addTo(group);
    });

    const towns = Array.isArray(region.commuter_towns) ? region.commuter_towns : [];
    towns.forEach((t) => {
      const tLat = Number(t.lat), tLon = Number(t.lon);
      if (!Number.isFinite(tLat) || !Number.isFinite(tLon)) return;
      const isSelected = state.activeTownKey === t.key;
      const marker = L.marker([tLat, tLon], {
        icon: L.divIcon({
          className: "",
          html: '<div class="gsr-commuter-pin' + (isSelected ? " active" : "") + '">' + escHtml(t.name) + " \u00b7 " + escHtml(t.distance_miles) + "m</div>",
          iconSize: [120, 22],
          iconAnchor: [60, 11]
        }),
        zIndexOffset: isSelected ? 400 : 200
      });
      marker.on("click", (ev) => {
        if (L.DomEvent && L.DomEvent.stopPropagation) L.DomEvent.stopPropagation(ev);
        selectTown(t.key);
      });
      marker.addTo(group);
    });

    group.addTo(map);
    state.ringLayer = group;

    if (fitBoundsNow && !map._animatingZoom && typeof map.fitBounds === "function") {
      try {
        const dLat = 38 / 69.0;
        const dLon = 38 / (69.0 * Math.max(0.25, Math.cos((lat * Math.PI) / 180)));
        map.fitBounds([[lat - dLat, lon - dLon], [lat + dLat, lon + dLon]], {
          paddingTopLeft: [30, 70],
          paddingBottomRight: [420, 30],
          maxZoom: 10,
          animate: true
        });
      } catch (_) {}
    }
  }

  function selectTown(townKey) {
    state.activeTownKey = townKey || null;
    const map = window.GSR_MAP;
    if (state.activeRegion && map && !map._animatingZoom && typeof map.panTo === "function") {
      let targetLat = Number(state.activeRegion.lat);
      let targetLon = Number(state.activeRegion.lon);
      if (townKey) {
        const found = (state.activeRegion.commuter_towns || []).find((x) => x.key === townKey);
        if (found) {
          targetLat = Number(found.lat);
          targetLon = Number(found.lon);
        }
      }
      if (Number.isFinite(targetLat) && Number.isFinite(targetLon)) {
        try { map.panTo([targetLat, targetLon], { animate: true, duration: 0.35 }); } catch (_) {}
      }
    }
    if (state.ringsVisible && state.activeRegion) {
      renderRelocationRings(state.activeRegion, false);
    }
    if (state.activeContainer && state.activeOpp) {
      renderLiveHere(state.activeContainer, state.activeOpp);
    }
  }

  function toggleRelocationRings() {
    state.ringsVisible = !state.ringsVisible;
    if (state.ringsVisible && state.activeRegion) {
      renderRelocationRings(state.activeRegion, true);
    } else {
      clearRelocationRings();
    }
    if (state.activeContainer && state.activeOpp) {
      renderLiveHere(state.activeContainer, state.activeOpp);
    }
  }

  function buildDomesticSchoolsHtml(region, activeTown) {
    const ds = (activeTown && activeTown.domestic_schools) || (region && region.domestic_schools) || null;
    if (!ds || typeof ds !== "object") return "";

    const fw = ds.country_framework || "Local Schools";
    if (!ds.rated_schools || ds.rated_schools <= 0) {
      if (!ds.finder_url) return "";
      return (
        '<div class="gsr-ri-sec" id="gsrLhSchoolsCard">' +
          '<h4><span>Local Schools</span><span style="color:#94a3b8;text-transform:none">' + escHtml(fw) + "</span></h4>" +
          (ds.note ? '<div style="font-size:10.5px;color:#cbd5e1;line-height:1.4">' + escHtml(ds.note) + "</div>" : "") +
          '<div class="gsr-lh-school-foot">' +
            '<a class="gsr-lh-school-link" href="' + escHtml(ds.finder_url) + '" target="_blank" rel="noopener noreferrer">' + escHtml(ds.finder_label || "Official School Reports") + " \u2197</a>" +
            (ds.perf_url ? '<a class="gsr-lh-school-link" href="' + escHtml(ds.perf_url) + '" target="_blank" rel="noopener noreferrer">GOV.UK Performance \u2197</a>' : "") +
          "</div>" +
        "</div>"
      );
    }

    const renderPhase = (lbl, obj) => {
      if (!obj || !obj.rated) {
        return (
          '<div class="gsr-lh-oecd-item">' +
            '<div class="gsr-lh-oecd-top"><span>' + escHtml(lbl) + '</span><span style="color:#94a3b8">n/a</span></div>' +
            '<div class="gsr-lh-oecd-track"><div class="gsr-lh-oecd-fill" style="width:0%"></div></div>' +
          "</div>"
        );
      }
      const pct = Math.max(0, Math.min(100, Number(obj.good_or_better_pct || 0)));
      const col = pct >= 85 ? "#34d399" : (pct >= 70 ? "#a78bfa" : "#fbbf24");
      const topTxt = obj.top_tier_count ? (" \u00b7 " + obj.top_tier_count + " Strong/Outst.") : "";
      return (
        '<div class="gsr-lh-oecd-item" title="' + escHtml(obj.rated + " rated schools" + topTxt) + '">' +
          '<div class="gsr-lh-oecd-top"><span>' + escHtml(lbl) + ' (' + obj.rated + ')</span><span style="color:' + col + '">' + pct + "% Good+</span></div>" +
          '<div class="gsr-lh-oecd-track"><div class="gsr-lh-oecd-fill" style="width:' + Math.max(6, pct) + "%;background:" + col + '"></div></div>' +
          '<div style="font-size:9.5px;color:#94a3b8">' + (obj.top_tier_count ? (obj.top_tier_count + " Strong / Outstanding") : "Expected / Good baseline") + "</div>" +
        "</div>"
      );
    };

    const topSchools = Array.isArray(ds.top_schools) ? ds.top_schools : [];
    const listHtml = topSchools.length
      ? '<div class="gsr-lh-school-list">' +
          topSchools.slice(0, 3).map((sc) =>
            '<a class="gsr-lh-school-row" href="' + escHtml(sc.url || ds.finder_url) + '" target="_blank" rel="noopener noreferrer" title="Open official Ofsted report">' +
              '<span class="gsr-lh-school-nm">' + escHtml(sc.name) + "</span>" +
              '<span class="gsr-lh-school-meta">' +
                '<span>' + escHtml(sc.phase === "Secondary" ? "Sec" : (sc.phase === "Primary" ? "Pri" : "All")) + " \u00b7 " + escHtml(sc.dist_mi) + "m</span>" +
                '<span class="gsr-lh-school-badge">' + escHtml(sc.rating || "Rated") + "</span>" +
              "</span>" +
            "</a>"
          ).join("") +
        "</div>"
      : "";

    const radTxt = ds.radius_miles ? (ds.radius_miles + "m radius") : "Local";
    return (
      '<div class="gsr-ri-sec" id="gsrLhSchoolsCard">' +
        '<h4><span>Local State Schools (' + escHtml(ds.rated_schools) + ')</span><span style="color:#5eead4;text-transform:none">Ofsted \u00b7 ' + escHtml(radTxt) + "</span></h4>" +
        '<div class="gsr-lh-school-bars">' +
          renderPhase("Primary", ds.primary) +
          renderPhase("Secondary", ds.secondary) +
        "</div>" +
        listHtml +
        '<div class="gsr-lh-school-foot">' +
          (ds.finder_url ? '<a class="gsr-lh-school-link" href="' + escHtml(ds.finder_url) + '" target="_blank" rel="noopener noreferrer">' + escHtml(ds.finder_label || "Ofsted Search") + " \u2197</a>" : "") +
          (ds.perf_url ? '<a class="gsr-lh-school-link" href="' + escHtml(ds.perf_url) + '" target="_blank" rel="noopener noreferrer">GOV.UK Performance \u2197</a>' : "") +
        "</div>" +
      "</div>"
    );
  }

  function buildDomesticImdHtml(region, activeTown) {
    const imd = (activeTown && activeTown.domestic_imd) || (region && region.domestic_imd) || null;
    if (!imd || typeof imd !== "object") return "";

    const fw = imd.country_framework || "UK Deprivation Index";
    if (!imd.lsoas_analyzed || imd.lsoas_analyzed <= 0) {
      if (!imd.explorer_url) return "";
      return (
        '<div class="gsr-ri-sec" id="gsrLhImdCard">' +
          '<h4><span>Neighbourhood Context</span><span style="color:#94a3b8;text-transform:none">' + escHtml(fw) + "</span></h4>" +
          (imd.note ? '<div style="font-size:10.5px;color:#cbd5e1;line-height:1.4">' + escHtml(imd.note) + "</div>" : "") +
          '<div class="gsr-lh-school-foot">' +
            '<a class="gsr-lh-school-link" href="' + escHtml(imd.explorer_url) + '" target="_blank" rel="noopener noreferrer">' + escHtml(imd.explorer_label || "Official Deprivation Map") + " \u2197</a>" +
          "</div>" +
        "</div>"
      );
    }

    const med = Number(imd.median_decile || 5);
    const pillCls = med >= 7 ? "high" : (med >= 4 ? "mid" : "low");
    const dom = imd.domains || {};
    const domRows = [
      ["Crime", dom.crime],
      ["Living Env.", dom.living_env],
      ["Education", dom.education],
      ["Housing Access", dom.housing_services]
    ];

    const renderBar = (lbl, dec) => {
      const n = Number(dec);
      const valid = Number.isFinite(n) && n >= 1 && n <= 10;
      const pct = valid ? Math.max(10, n * 10) : 0;
      const col = !valid ? "#64748b" : (n >= 7 ? "#34d399" : (n >= 4 ? "#a78bfa" : "#fbbf24"));
      return (
        '<div class="gsr-lh-oecd-item">' +
          '<div class="gsr-lh-oecd-top"><span>' + escHtml(lbl) + '</span><span style="color:' + col + '">' + (valid ? ("D" + n + "/10") : "n/a") + "</span></div>" +
          '<div class="gsr-lh-oecd-track"><div class="gsr-lh-oecd-fill" style="width:' + pct + "%;background:" + col + '"></div></div>' +
        "</div>"
      );
    };

    const radTxt = imd.radius_miles ? (imd.radius_miles + "m \u00b7 " + imd.lsoas_analyzed + " LSOAs") : (imd.lsoas_analyzed + " LSOAs");
    return (
      '<div class="gsr-ri-sec" id="gsrLhImdCard">' +
        '<h4><span>Neighbourhood Context (IMD 2025)</span><span style="color:#5eead4;text-transform:none">' + escHtml(radTxt) + "</span></h4>" +
        '<div class="gsr-lh-imd-head">' +
          '<span style="font-size:11.5px;font-weight:800;color:#ffffff">Median Decile ' + escHtml(med) + '/10 <span style="font-size:10px;color:#94a3b8;font-weight:600">(10 = Least Deprived)</span></span>' +
          '<span class="gsr-lh-imd-pill ' + pillCls + '">' + escHtml(imd.profile_band || "Mixed") + "</span>" +
        "</div>" +
        '<div class="gsr-lh-imd-mix">' +
          '<span><strong style="color:#34d399">' + escHtml(imd.least_deprived_pct) + '%</strong> Least Deprived (D7-10)</span>' +
          '<span><strong style="color:#fbbf24">' + escHtml(imd.most_deprived_pct) + '%</strong> Most Deprived (D1-2)</span>' +
        "</div>" +
        '<div class="gsr-lh-oecd-grid">' +
          domRows.map(([l, v]) => renderBar(l, v)).join("") +
        "</div>" +
        '<div class="gsr-lh-school-foot">' +
          '<a class="gsr-lh-school-link" href="' + escHtml(imd.explorer_url || "https://deprivation.communities.gov.uk/") + '" target="_blank" rel="noopener noreferrer">' + escHtml(imd.explorer_label || "GOV.UK Deprivation Explorer") + " \u2197</a>" +
        "</div>" +
      "</div>"
    );
  }

  function buildMigrationBaselineHtml(region, activeTown, opp) {
    const mb = (region && region.migration_baseline) || {};
    const cluster = (activeTown && activeTown.club_cluster_35mi) || mb.club_cluster_35mi || null;
    const airport = (activeTown && activeTown.nearest_airport) || mb.nearest_airport || null;
    const oecd = mb.oecd_wellbeing || null;
    const policy = mb.family_policy || null;
    const hh = state.householdMode || "solo";

    const hasSchools = Boolean((activeTown && activeTown.domestic_schools) || (region && region.domestic_schools));
    const hasImd = Boolean((activeTown && activeTown.domestic_imd) || (region && region.domestic_imd));
    if (!cluster && !airport && !oecd && !policy && !hasSchools && !hasImd) return "";

    let kpiHtml = "";
    if (cluster || airport) {
      const tierCls = cluster
        ? (cluster.tier === "High Density" ? "gsr-lh-tier-high" : (cluster.tier === "Moderate" ? "gsr-lh-tier-mod" : "gsr-lh-tier-iso"))
        : "";
      const sampleTxt = cluster && Array.isArray(cluster.sample_clubs) && cluster.sample_clubs.length
        ? cluster.sample_clubs.slice(0, 3).join(", ")
        : "No other tracked clubs <=35m";

      const apVal = airport ? (airport.iata + " \u00b7 " + airport.distance_miles + " mi") : "N/A";
      const apSub = airport
        ? (airport.name + (airport.major_hub ? (" | Hub: " + airport.major_hub.iata + " (" + airport.major_hub.distance_miles + "m)") : " (Major Hub)"))
        : "Run builder to map airports";

      kpiHtml =
        '<div class="gsr-lh-kpi-grid" id="gsrLhMigrationKpis">' +
          '<div class="gsr-lh-kpi" title="' + escHtml(cluster && cluster.sample_clubs ? cluster.sample_clubs.join(", ") : "") + '">' +
            '<span class="k-lbl">Career Safety Net (35m)</span>' +
            '<span class="k-val">' + (cluster ? (cluster.count_35mi + ' clubs <span class="' + tierCls + '" style="font-size:10.5px">\u00b7 ' + escHtml(cluster.tier) + "</span>") : "N/A") + "</span>" +
            '<span class="k-sub">' + escHtml(sampleTxt) + "</span>" +
          "</div>" +
          '<div class="gsr-lh-kpi">' +
            '<span class="k-lbl">Nearest Airport</span>' +
            '<span class="k-val">' + escHtml(apVal) + "</span>" +
            '<span class="k-sub">' + escHtml(apSub) + "</span>" +
          "</div>" +
        "</div>";
    }

    let oecdHtml = "";
    if (oecd) {
      const dims = [
        ["Education", oecd.education],
        ["Safety", oecd.safety],
        ["Health", oecd.health],
        ["Environment", oecd.environment]
      ];
      oecdHtml =
        '<div class="gsr-ri-sec" id="gsrLhOecdCard">' +
          '<h4><span>Quality of Life Baseline</span><span style="color:#94a3b8;text-transform:none">' + escHtml(oecd.source || "OECD") + " (0-10)</span></h4>" +
          '<div class="gsr-lh-oecd-grid">' +
            dims.map(([lbl, val]) => {
              const num = Number(val);
              const pct = Number.isFinite(num) ? Math.max(8, Math.min(100, Math.round(num * 10))) : 0;
              const color = num >= 7.8 ? "#34d399" : (num >= 6.5 ? "#a78bfa" : "#fbbf24");
              return (
                '<div class="gsr-lh-oecd-item">' +
                  '<div class="gsr-lh-oecd-top"><span>' + escHtml(lbl) + '</span><span style="color:' + color + '">' + (Number.isFinite(num) ? num.toFixed(1) : "--") + "</span></div>" +
                  '<div class="gsr-lh-oecd-track"><div class="gsr-lh-oecd-fill" style="width:' + pct + "%;background:" + color + '"></div></div>' +
                "</div>"
              );
            }).join("") +
          "</div>" +
        "</div>";
    }

    let policyHtml = "";
    if (policy) {
      const rows = [];
      if (hh !== "solo") {
        rows.push(["Partner Visa & Work Rights", policy.partner_work_rights]);
      }
      rows.push(["Healthcare & Upfront Cost", policy.healthcare_model]);
      if (hh === "family") {
        rows.push(["Childcare & Early Years", policy.childcare_tier]);
      }
      rows.push(["Long-Term Residency (PR)", policy.pr_pathway]);

      let stressHtml = "";
      if (hh !== "solo" && opp && window.GSRSuitability && typeof window.GSRSuitability.computeNetSurplus === "function") {
        try {
          const s = window.GSRSuitability.computeNetSurplus(opp);
          if (s && Number.isFinite(s.monthlyCostGbp)) {
            const mult = hh === "family" ? Number(policy.family_housing_mult || 1.68) : Number(policy.partner_housing_mult || 1.26);
            const adjCost = Math.round(s.monthlyCostGbp * mult);
            const singleEarnerSurplus = s.monthlyNetGbp != null ? (s.monthlyNetGbp - adjCost) : null;
            const surpTxt = singleEarnerSurplus != null
              ? (" | Single-earner surplus: " + (singleEarnerSurplus >= 0 ? "+" : "-") + "\u00a3" + Math.abs(singleEarnerSurplus).toLocaleString() + "/mo")
              : "";
            stressHtml =
              '<div class="gsr-lh-stress">' +
                '<strong>' + (hh === "family" ? "Family (3-Bed) Stress-Test:" : "Partner (2-Bed) Stress-Test:") + "</strong> " +
                "Est. household base ~\u00a3" + adjCost.toLocaleString() + "/mo (vs \u00a3" + s.monthlyCostGbp.toLocaleString() + " solo)" + escHtml(surpTxt) +
              "</div>";
          }
        } catch (_) {}
      }

      policyHtml =
        '<div class="gsr-ri-sec" id="gsrLhFamilyPolicyCard">' +
          '<h4><span>' + (hh === "family" ? "Family Migration Policy" : (hh === "partner" ? "Partner Migration Policy" : "Healthcare & Residency")) + '</span><span style="color:#a78bfa;text-transform:none">' + escHtml(region.country_name || region.country_code || "") + "</span></h4>" +
          '<div class="gsr-lh-policy-list">' +
            rows.map(([k, v]) =>
              '<div class="gsr-lh-policy-row"><span class="pk">' + escHtml(k) + '</span><span class="pv">' + escHtml(v) + "</span></div>"
            ).join("") +
          "</div>" +
          stressHtml +
        "</div>";
    }

    const schoolsHtml = buildDomesticSchoolsHtml(region, activeTown);
    const imdHtml = buildDomesticImdHtml(region, activeTown);
    return kpiHtml + schoolsHtml + imdHtml + oecdHtml + policyHtml;
  }

  function buildLiveHereHtml(region, opp) {
    const towns = Array.isArray(region.commuter_towns) ? region.commuter_towns : [];
    const activeTown = state.activeTownKey ? towns.find((t) => t.key === state.activeTownKey) : null;

    const placeName = activeTown ? activeTown.name : region.city;
    const regName = (activeTown ? activeTown.region_name : region.region_name) || "";
    const countryName = region.country_name || region.country_code || "";

    const subParts = [];
    if (regName && regName.toLowerCase() !== String(placeName).toLowerCase()) subParts.push(regName);
    if (countryName && countryName.toLowerCase() !== regName.toLowerCase()) subParts.push(countryName);
    const popStr = formatPop(activeTown ? activeTown.population : region.population);
    if (popStr) subParts.push("Pop. " + popStr);
    if (activeTown) subParts.push(activeTown.distance_miles + " mi from " + region.city);
    else if (region.climate) subParts.push(region.climate);

    let photos = [];
    if (activeTown) {
      if (activeTown.thumb_url) {
        photos.push({
          thumb_url: activeTown.thumb_url,
          caption: activeTown.name + " (" + activeTown.distance_miles + " mi from club)",
          credit: "Wikimedia Commons",
          license: "CC",
          commons_url: ""
        });
      }
    } else {
      photos = Array.isArray(region.photos) ? region.photos : [];
    }

    const photosHtml = photos.length
      ? '<div class="gsr-lh-photos">' +
          photos.map((ph, idx) =>
            '<div class="gsr-lh-photo-card' + (photos.length === 1 ? " single" : "") + '" data-lh-photo-idx="' + idx + '" title="' + escHtml((ph.caption || placeName) + (ph.credit ? " (" + ph.credit + ")" : "")) + '">' +
              '<img src="' + escHtml(ph.thumb_url) + '" alt="' + escHtml(ph.caption || placeName) + '" loading="lazy" referrerpolicy="no-referrer" />' +
              '<div class="gsr-lh-photo-cap">' + escHtml(ph.caption || placeName) + "</div>" +
            "</div>"
          ).join("") +
        "</div>"
      : "";

    const townPillsHtml = towns.length
      ? '<div class="gsr-lh-towns">' +
          '<button type="button" class="gsr-lh-town-pill' + (!activeTown ? " active" : "") + '" data-lh-town="">' +
            escHtml(region.city) + ' <span class="gsr-lh-town-dist">Host</span>' +
          "</button>" +
          towns.map((t) =>
            '<button type="button" class="gsr-lh-town-pill' + (activeTown && activeTown.key === t.key ? " active" : "") + '" data-lh-town="' + escHtml(t.key) + '">' +
              escHtml(t.name) + ' <span class="gsr-lh-town-dist">' + escHtml(t.distance_miles) + " mi</span>" +
            "</button>"
          ).join("") +
        "</div>"
      : "";

    const vid = (!activeTown && region.video && region.video.video_id) ? region.video : null;
    const links = region.links || {};
    const vidSearchUrl = activeTown
      ? ("https://www.youtube.com/results?search_query=" + encodeURIComponent("Living in " + activeTown.name + " " + (regName || countryName)))
      : (links.video_search_url || ("https://www.youtube.com/results?search_query=" + encodeURIComponent("Living in " + region.city)));

    const videoHtml = vid
      ? '<div class="gsr-lh-video-box" id="gsrLhVideoBox">' +
          '<div class="gsr-lh-video-facade" id="gsrLhVideoPlay" data-yt-id="' + escHtml(vid.video_id) + '" title="Play official region video">' +
            '<img src="' + escHtml(vid.thumbnail_url) + '" alt="' + escHtml(vid.title) + '" loading="lazy" />' +
            '<div class="gsr-lh-play-badge">\u25b6</div>' +
          "</div>" +
          '<div class="gsr-lh-video-meta">' +
            '<div style="min-width:0">' +
              '<div class="gsr-lh-video-title">' + escHtml(vid.title) + "</div>" +
              '<div class="gsr-lh-video-ch">' + escHtml(vid.channel_name) + " \u00b7 " + (vid.source_level === "region" ? "Regional Channel" : "Official City Channel") + "</div>" +
            "</div>" +
            '<a href="' + escHtml(vid.watch_url) + '" target="_blank" rel="noopener noreferrer" style="color:#c4b5fd;font-size:10.5px;font-weight:800;text-decoration:none;white-space:nowrap">YouTube \u2197</a>' +
          "</div>" +
        "</div>"
      : '<a class="gsr-lh-portal" href="' + escHtml(vidSearchUrl) + '" target="_blank" rel="noopener noreferrer">' +
          '<span class="p-k">Video Tour &amp; Relocation</span>' +
          '<span class="p-v">Watch "Living in ' + escHtml(placeName) + '" on YouTube \u2197</span>' +
        "</a>";

    const summaryText = activeTown ? (activeTown.summary || "") : (region.summary || "");
    const wvUrl = activeTown ? (activeTown.wikivoyage_url || "") : (links.wikivoyage_url || "");
    const sumSrc = activeTown ? "Local Overview" : (region.summary_source === "wikivoyage" ? "Wikivoyage" : "Wikipedia");

    const councilUrl = activeTown ? (activeTown.council_url || "") : (links.council_url || "");
    const regionPortalUrl = links.region_portal_url || "";
    const showRegionPortal = Boolean(regionPortalUrl) && (!councilUrl || hostOf(regionPortalUrl) !== hostOf(councilUrl));

    const portals = [];
    if (councilUrl) {
      portals.push({
        k: "City / Council",
        v: activeTown ? (activeTown.name + " Council") : (links.council_label || (region.city + " Council")),
        url: councilUrl
      });
    }
    if (showRegionPortal) {
      portals.push({
        k: "Region / Province",
        v: links.region_portal_label || (regName || "Regional Portal"),
        url: regionPortalUrl
      });
    }
    const streetUrl = activeTown ? activeTown.street_level_url : links.street_level_url;
    if (streetUrl) {
      portals.push({ k: "Street-Level View", v: "Explore on Mapillary \u2197", url: streetUrl });
    }
    const rentalUrl = activeTown ? activeTown.rental_url : links.rental_url;
    const rentalLbl = activeTown ? (activeTown.rental_label || "Local Rentals") : (links.rental_label || "Local Rentals");
    if (rentalUrl) {
      portals.push({ k: "Housing Check", v: rentalLbl + " \u2197", url: rentalUrl });
    }
    if (links.intl_schools_url) {
      portals.push({ k: "Schooling (IB)", v: "Find IB / Intl Schools \u2197", url: links.intl_schools_url });
    }
    if (Array.isArray(region.extra_links)) {
      region.extra_links.forEach((ex) => {
        if (ex && ex.url && ex.label) {
          portals.push({ k: ex.category || "Local Guide", v: ex.label + " \u2197", url: ex.url });
        }
      });
    }

    const hhBarHtml =
      '<div class="gsr-lh-hh-bar" role="group" aria-label="Household Mode">' +
        '<button type="button" class="gsr-lh-hh-btn' + (state.householdMode === "solo" ? " active" : "") + '" data-lh-hh="solo">Solo</button>' +
        '<button type="button" class="gsr-lh-hh-btn' + (state.householdMode === "partner" ? " active" : "") + '" data-lh-hh="partner">Partner</button>' +
        '<button type="button" class="gsr-lh-hh-btn' + (state.householdMode === "family" ? " active" : "") + '" data-lh-hh="family">Family</button>' +
      "</div>";
    const migrationHtml = buildMigrationBaselineHtml(region, activeTown, opp);

    return (
      '<div class="gsr-lh-wrap">' +
        hhBarHtml +
        '<div class="gsr-lh-head">' +
          '<div style="min-width:0">' +
            '<div class="gsr-lh-place">' + escHtml(placeName) + "</div>" +
            '<div class="gsr-lh-meta">' + escHtml(subParts.join(" \u00b7 ")) + "</div>" +
          "</div>" +
          (activeTown ? '<button type="button" class="gsr-lh-back-btn" id="gsrLhBackHostBtn">\u2190 ' + escHtml(region.city) + "</button>" : "") +
        "</div>" +
        photosHtml +
        '<div class="gsr-ri-sec">' +
          '<h4><span>Club Living Radius</span><span style="color:#5eead4;text-transform:none">10 / 20 / 35 mi</span></h4>' +
          '<button type="button" class="gsr-lh-radius-btn' + (state.ringsVisible ? " active" : "") + '" id="gsrLhToggleRingsBtn">' +
            (state.ringsVisible ? "\u2713 Club Living Radius Active (Click to Hide)" : "Show Club Living Radius & Commuter Towns") +
          "</button>" +
          townPillsHtml +
        "</div>" +
        migrationHtml +
        '<div class="gsr-ri-sec">' +
          '<h4><span>Local Lifestyle &amp; Area Video</span></h4>' +
          videoHtml +
          (summaryText
            ? '<p class="gsr-ri-summary" style="margin-top:4px">' + escHtml(summaryText) + "</p>" +
              '<div style="display:flex;justify-content:space-between;align-items:center;font-size:10px;color:#94a3b8">' +
                '<span>Source: ' + escHtml(sumSrc) + "</span>" +
                (wvUrl ? '<a href="' + escHtml(wvUrl) + '" target="_blank" rel="noopener noreferrer" style="color:#c4b5fd;font-weight:700;text-decoration:none">Full Wikivoyage Guide \u2197</a>' : "") +
              "</div>"
            : "") +
        "</div>" +
        '<div class="gsr-ri-sec">' +
          '<h4>Official Portals &amp; Relocation Checks</h4>' +
          '<div class="gsr-lh-portals">' +
            portals.map((p) =>
              '<a class="gsr-lh-portal" href="' + escHtml(p.url) + '" target="_blank" rel="noopener noreferrer">' +
                '<span class="p-k">' + escHtml(p.k) + "</span>" +
                '<span class="p-v">' + escHtml(p.v) + "</span>" +
              "</a>"
            ).join("") +
          "</div>" +
        "</div>" +
      "</div>"
    );
  }

  function renderLiveHere(container, opp) {
    if (!container || !opp) return;
    injectStyles();
    state.activeContainer = container;

    if (state.activeOpp !== opp) {
      state.activeOpp = opp;
      state.activeTownKey = null;
    }

    if (!state.data) {
      container.innerHTML = '<div class="gsr-ri-sec"><div style="font-size:11.5px;color:#94a3b8">Loading regional lifestyle &amp; commuter-town intelligence...</div></div>';
      loadProfiles().then(() => {
        if (state.activeContainer === container && state.activeOpp === opp) {
          renderLiveHere(container, opp);
        }
      });
      return;
    }

    const region = resolveRegionForOpp(opp);
    state.activeRegion = region;

    if (!region) {
      const city = String(opp.location || opp.org || "this area").split(",")[0].trim();
      const lat = Number(opp.lat), lon = Number(opp.lon != null ? opp.lon : opp.lng);
      const mapillary = (Number.isFinite(lat) && Number.isFinite(lon))
        ? ("https://www.mapillary.com/app/?lat=" + lat.toFixed(5) + "&lng=" + lon.toFixed(5) + "&z=15")
        : "";
      const ytUrl = "https://www.youtube.com/results?search_query=" + encodeURIComponent("Living in " + city);
      container.innerHTML =
        '<div class="gsr-ri-sec">' +
          '<h4>Regional Lifestyle Preview</h4>' +
          '<div style="font-size:11.5px;color:#cbd5e1">No pre-compiled region profile matched <strong>' + escHtml(city) + "</strong> yet.</div>" +
          '<div class="gsr-lh-portals">' +
            '<a class="gsr-lh-portal" href="' + escHtml(ytUrl) + '" target="_blank" rel="noopener noreferrer"><span class="p-k">Video Tour</span><span class="p-v">Living in ' + escHtml(city) + " \u2197</span></a>" +
            (mapillary ? '<a class="gsr-lh-portal" href="' + escHtml(mapillary) + '" target="_blank" rel="noopener noreferrer"><span class="p-k">Street-Level</span><span class="p-v">Mapillary \u2197</span></a>' : "") +
          "</div>" +
        "</div>";
      clearRelocationRings();
      return;
    }

    container.innerHTML = buildLiveHereHtml(region, opp);

    if (state.ringsVisible) {
      renderRelocationRings(region, false);
    }

    const activeTown = state.activeTownKey ? (region.commuter_towns || []).find((t) => t.key === state.activeTownKey) : null;
    const photos = activeTown
      ? (activeTown.thumb_url ? [{ thumb_url: activeTown.thumb_url, caption: activeTown.name, credit: "Wikimedia Commons", license: "CC" }] : [])
      : (region.photos || []);

    container.querySelectorAll("[data-lh-photo-idx]").forEach((card) => {
      card.addEventListener("click", () => {
        const idx = Number(card.getAttribute("data-lh-photo-idx"));
        if (photos[idx]) openLightbox(photos[idx]);
      });
    });

    container.querySelectorAll("[data-lh-hh]").forEach((btn) => {
      btn.addEventListener("click", () => {
        setHouseholdMode(btn.getAttribute("data-lh-hh"));
      });
    });

    const backBtn = document.getElementById("gsrLhBackHostBtn");
    if (backBtn) backBtn.addEventListener("click", () => selectTown(null));

    const toggleBtn = document.getElementById("gsrLhToggleRingsBtn");
    if (toggleBtn) toggleBtn.addEventListener("click", toggleRelocationRings);

    container.querySelectorAll("[data-lh-town]").forEach((pill) => {
      pill.addEventListener("click", () => {
        const tKey = pill.getAttribute("data-lh-town") || null;
        if (!state.ringsVisible && tKey) state.ringsVisible = true;
        selectTown(tKey);
      });
    });

    const playFacade = document.getElementById("gsrLhVideoPlay");
    if (playFacade) {
      playFacade.addEventListener("click", () => {
        const ytId = playFacade.getAttribute("data-yt-id");
        if (!ytId) return;
        const iframe = document.createElement("iframe");
        iframe.className = "gsr-lh-video-iframe";
        iframe.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(ytId) + "?autoplay=1&rel=0";
        iframe.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture");
        iframe.setAttribute("allowfullscreen", "true");
        playFacade.replaceWith(iframe);
      });
    }
  }

  function onInspectorClose() {
    clearRelocationRings();
    state.ringsVisible = false;
    state.activeTownKey = null;
    const lb = document.getElementById("gsrPhotoLightbox");
    if (lb) lb.classList.remove("open");
  }

  function init() {
    injectStyles();
    setTimeout(() => { loadProfiles(); }, 900);
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        const lb = document.getElementById("gsrPhotoLightbox");
        if (lb && lb.classList.contains("open")) lb.classList.remove("open");
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRRegionExplorer = {
    load: loadProfiles,
    resolveRegion: resolveRegionForOpp,
    renderInto: renderLiveHere,
    toggleRings: toggleRelocationRings,
    clearRings: clearRelocationRings,
    onInspectorClose: onInspectorClose,
    getState: () => ({
      loaded: Boolean(state.data),
      ringsVisible: state.ringsVisible,
      activeRegionKey: state.activeRegion ? state.activeRegion.key : null,
      activeTownKey: state.activeTownKey,
      householdMode: state.householdMode
    }),
    setHouseholdMode: setHouseholdMode
  };
})();
