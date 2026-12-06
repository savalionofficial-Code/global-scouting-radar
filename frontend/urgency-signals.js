/* ============================================================================
 * Global Scouting Radar -- Hiring Urgency, Club Cadence & Quick Filter Bar
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_urgency_filter_v1";

  const fState = {
    mode: "all",        // "all" | "fresh" | "urgent" | "active_hirer"
    hideEvergreen: false
  };

  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (saved && typeof saved === "object") {
      if (["all", "fresh", "urgent", "active_hirer"].includes(saved.mode)) fState.mode = saved.mode;
      if (typeof saved.hideEvergreen === "boolean") fState.hideEvergreen = saved.hideEvergreen;
    }
  } catch (_) {}

  function savePrefs() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(fState));
    } catch (_) {}
  }

  function getUrgencyInfo(o) {
    if (!o) return null;
    const rc = Number(o.repost_count || 0);
    const isRep = Boolean(o.is_reposted || rc > 0);
    let days = typeof o.days_open === "number" && !isNaN(o.days_open) ? o.days_open : null;
    if (days === null) {
      const raw = o.first_seen_utc || o.firstSeenUtc || o.posted_utc || o.postedAt;
      if (raw) {
        const ts = Date.parse(raw);
        if (!isNaN(ts)) days = Math.max(0, (Date.now() - ts) / 86400000);
      }
    }
    const cad90 = Number(o.club_hiring_cadence_90d || 0);
    const totSeen = Number(o.club_total_roles_seen || 0);
    let tier = o.urgency_tier || "";
    if (!tier) {
      if (isRep) tier = "reposted";
      else if (days !== null && days < 1) tier = "new_today";
      else if (days !== null && days < 7) tier = "fresh";
      else if (days !== null && days >= 30) tier = "evergreen";
      else tier = "active";
    }
    return { tier, repostCount: rc, isReposted: isRep, daysOpen: days, cadence90d: cad90, totalSeen: totSeen };
  }

  function isFresh(u) {
    if (!u) return false;
    return u.tier === "new_today" || u.tier === "fresh" || (u.daysOpen !== null && u.daysOpen < 7);
  }

  function isEvergreen(u) {
    if (!u) return false;
    return u.tier === "evergreen" || (u.daysOpen !== null && u.daysOpen >= 30 && !u.isReposted);
  }

  function matchesFilter(o) {
    const u = getUrgencyInfo(o);
    if (!u) return true;
    if (fState.hideEvergreen && isEvergreen(u)) return false;
    if (fState.mode === "urgent") return u.isReposted;
    if (fState.mode === "fresh") return isFresh(u);
    if (fState.mode === "active_hirer") return u.cadence90d >= 3;
    return true;
  }

  function triggerRerender() {
    if (typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
  }

  function setMode(mode) {
    if (!["all", "fresh", "urgent", "active_hirer"].includes(mode)) return;
    fState.mode = fState.mode === mode && mode !== "all" ? "all" : mode;
    savePrefs();
    syncFilterUI();
    triggerRerender();
  }

  function toggleHideEvergreen() {
    fState.hideEvergreen = !fState.hideEvergreen;
    savePrefs();
    syncFilterUI();
    triggerRerender();
  }

  function computeCounts() {
    const all = window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) ? window.GSR_STATE.opportunities : [];
    const c = { total: 0, fresh: 0, urgent: 0, activeHirer: 0, evergreen: 0 };
    for (let i = 0; i < all.length; i++) {
      const o = all[i];
      if (window.GSRCRM && typeof window.GSRCRM.isHidden === "function" && window.GSRCRM.isHidden(o)) continue;
      const u = getUrgencyInfo(o);
      c.total++;
      if (isFresh(u)) c.fresh++;
      if (u.isReposted) c.urgent++;
      if (u.cadence90d >= 3) c.activeHirer++;
      if (isEvergreen(u)) c.evergreen++;
    }
    return c;
  }

  function syncFilterUI() {
    const bar = document.getElementById("gsrUrgencyFilterBar");
    if (!bar) return;
    const c = computeCounts();
    const setTxt = (id, txt) => { const el = document.getElementById(id); if (el) el.textContent = txt; };
    setTxt("gsrUrgCntAll", String(c.total));
    setTxt("gsrUrgCntFresh", String(c.fresh));
    setTxt("gsrUrgCntUrgent", String(c.urgent));
    setTxt("gsrUrgCntCadence", String(c.activeHirer));
    setTxt("gsrUrgCntStale", String(c.evergreen));

    bar.querySelectorAll("[data-urg-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-urg-mode") === fState.mode);
    });
    const hideBtn = document.getElementById("gsrUrgHideStaleBtn");
    if (hideBtn) {
      hideBtn.classList.toggle("active", fState.hideEvergreen);
      hideBtn.setAttribute("aria-pressed", fState.hideEvergreen ? "true" : "false");
    }
  }

  function renderCardBadges(o) {
    const u = getUrgencyInfo(o);
    if (!u) return "";
    const out = [];
    if (u.isReposted) {
      out.push(`<span class="badge gsr-urg-repost" title="Role was closed and reopened (${u.repostCount}x) -- often signals high urgency">Reposted${u.repostCount > 1 ? ` \u00d7${u.repostCount}` : ""} \u00b7 Urgent</span>`);
    } else if (isEvergreen(u)) {
      out.push(`<span class="badge gsr-urg-stale" title="Open ${Math.floor(u.daysOpen)}d -- likely an ongoing talent pool">Evergreen (${Math.floor(u.daysOpen)}d)</span>`);
    }
    if (u.cadence90d >= 3) {
      out.push(`<span class="badge gsr-urg-cadence" title="${u.cadence90d} distinct scouting/analysis roles posted in the last 90 days (${u.totalSeen} all-time)">Active Hirer (${u.cadence90d}/90d)</span>`);
    }
    return out.join("");
  }

  function renderPopupStrip(o) {
    const u = getUrgencyInfo(o);
    if (!u) return "";
    const parts = [];
    if (u.isReposted) {
      parts.push(`<span class="gsr-urg-chip gsr-urg-repost">Reposted${u.repostCount > 1 ? ` \u00d7${u.repostCount}` : ""} \u00b7 Urgent</span>`);
    } else if (u.tier === "new_today") {
      parts.push(`<span class="gsr-urg-chip gsr-urg-new">New Today (&lt;24h)</span>`);
    } else if (u.tier === "fresh") {
      parts.push(`<span class="gsr-urg-chip gsr-urg-fresh">Fresh (${Math.floor(u.daysOpen)}d open)</span>`);
    } else if (isEvergreen(u)) {
      parts.push(`<span class="gsr-urg-chip gsr-urg-stale">Evergreen / Stale (${Math.floor(u.daysOpen)}d)</span>`);
    } else if (u.daysOpen !== null) {
      parts.push(`<span class="gsr-urg-chip gsr-urg-active">Open ${Math.floor(u.daysOpen)}d</span>`);
    }
    if (u.cadence90d >= 2) {
      parts.push(`<span class="gsr-urg-chip gsr-urg-cadence">Club Cadence: ${u.cadence90d} roles / 90d</span>`);
    }
    if (!parts.length) return "";
    return `<div class="gsr-urg-popup-strip">${parts.join("")}</div>`;
  }

  function getPinClass(o) {
    const u = getUrgencyInfo(o);
    return u && u.isReposted ? "pin-urg-reposted" : "";
  }

  function injectStyles() {
    if (document.getElementById("gsrUrgencyStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrUrgencyStyles";
    style.textContent = `
      .gsr-urg-repost  { background: rgba(244,63,94,0.18) !important; color: #fda4af !important; border-color: rgba(244,63,94,0.55) !important; font-weight: 800; }
      .gsr-urg-new     { background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid rgba(16,185,129,0.45); }
      .gsr-urg-fresh   { background: rgba(34,211,238,0.15); color: #67e8f9; border: 1px solid rgba(34,211,238,0.4); }
      .gsr-urg-active  { background: rgba(148,163,184,0.12); color: #cbd5e1; border: 1px solid rgba(148,163,184,0.3); }
      .gsr-urg-stale   { background: rgba(245,158,11,0.14) !important; color: #fcd34d !important; border-color: rgba(245,158,11,0.4) !important; }
      .gsr-urg-cadence { background: rgba(124,58,237,0.18) !important; color: #ddd6fe !important; border-color: rgba(124,58,237,0.48) !important; }
      .gsr-urg-popup-strip { display: flex; flex-wrap: wrap; gap: 5px; margin: 6px 0 4px; }
      .gsr-urg-chip { display: inline-flex; align-items: center; padding: 2px 7px; border-radius: 999px; font-size: 10px; font-weight: 700; }
      .pin-urg-reposted { box-shadow: 0 0 0 2px rgba(244,63,94,0.85), 0 0 14px rgba(244,63,94,0.7) !important; }
      #gsrUrgencyFilterBar {
        padding: 7px 10px; border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(15,23,42,0.45); display: flex; flex-wrap: wrap; align-items: center; gap: 5px;
      }
      .gsr-urg-flbl { font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: #94a3b8; margin-right: 2px; }
      .gsr-urg-fbtn {
        display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 999px;
        border: 1px solid rgba(255,255,255,0.14); background: rgba(255,255,255,0.04); color: #cbd5e1;
        font-size: 10.5px; font-weight: 700; cursor: pointer; transition: all 0.15s ease;
      }
      .gsr-urg-fbtn:hover { border-color: rgba(255,255,255,0.34); color: #fff; }
      .gsr-urg-fbtn .cnt { font-size: 9.5px; padding: 0 4px; border-radius: 999px; background: rgba(255,255,255,0.08); color: #94a3b8; }
      .gsr-urg-fbtn.active { background: rgba(124,58,237,0.28); border-color: #7c3aed; color: #fff; }
      .gsr-urg-fbtn.active .cnt { background: rgba(255,255,255,0.18); color: #fff; }
      .gsr-urg-fbtn[data-urg-mode="fresh"].active { background: rgba(16,185,129,0.22); border-color: #34d399; color: #ecfdf5; }
      .gsr-urg-fbtn[data-urg-mode="urgent"].active { background: rgba(244,63,94,0.24); border-color: #fb7185; color: #fff1f2; }
      #gsrUrgHideStaleBtn.active { background: rgba(245,158,11,0.22); border-color: #fbbf24; color: #fef3c7; }
      body.widget-mode #gsrUrgencyFilterBar { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function mountFilterBar() {
    injectStyles();
    if (document.getElementById("gsrUrgencyFilterBar")) return;
    const cardsList = document.getElementById("cardsList");
    if (!cardsList || !cardsList.parentElement) return;

    const bar = document.createElement("div");
    bar.id = "gsrUrgencyFilterBar";
    bar.innerHTML = `
      <span class="gsr-urg-flbl">Signal</span>
      <button type="button" class="gsr-urg-fbtn" data-urg-mode="all" title="Show all urgency tiers">All <span class="cnt" id="gsrUrgCntAll">0</span></button>
      <button type="button" class="gsr-urg-fbtn" data-urg-mode="fresh" title="Only roles posted in the last 7 days (includes New Today)">Fresh &lt;7d <span class="cnt" id="gsrUrgCntFresh">0</span></button>
      <button type="button" class="gsr-urg-fbtn" data-urg-mode="urgent" title="Only closed-and-reopened roles (high urgency)">Urgent / Reposted <span class="cnt" id="gsrUrgCntUrgent">0</span></button>
      <button type="button" class="gsr-urg-fbtn" data-urg-mode="active_hirer" title="Clubs posting 3+ roles over the past 90 days">Active Hirers <span class="cnt" id="gsrUrgCntCadence">0</span></button>
      <button type="button" class="gsr-urg-fbtn" id="gsrUrgHideStaleBtn" title="One-click toggle to hide evergreen listings open 30+ days">Hide Stale 30d+ <span class="cnt" id="gsrUrgCntStale">0</span></button>
    `;
    cardsList.parentElement.insertBefore(bar, cardsList);

    bar.querySelectorAll("[data-urg-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setMode(btn.getAttribute("data-urg-mode")));
    });
    document.getElementById("gsrUrgHideStaleBtn").addEventListener("click", toggleHideEvergreen);

    syncFilterUI();
    if (fState.mode !== "all" || fState.hideEvergreen) triggerRerender();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountFilterBar);
  else mountFilterBar();

  window.GSRUrgency = {
    getUrgencyInfo, matchesFilter, setMode, toggleHideEvergreen,
    refreshCounts: syncFilterUI, renderCardBadges, renderPopupStrip, getPinClass
  };
})();