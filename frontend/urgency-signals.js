/* ============================================================================
 * Global Scouting Radar -- Hiring Urgency & Club Cadence Signals
 * ============================================================================ */
(function () {
  "use strict";

  function getUrgencyInfo(o) {
    if (!o) return null;
    const rc = Number(o.repost_count || 0);
    const isRep = Boolean(o.is_reposted || rc > 0);
    const days = typeof o.days_open === "number" && !isNaN(o.days_open) ? o.days_open : null;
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

  function renderCardBadges(o) {
    const u = getUrgencyInfo(o);
    if (!u) return "";
    const out = [];
    if (u.isReposted) {
      out.push(`<span class="badge gsr-urg-repost" title="Role was closed and reopened (${u.repostCount}x) -- often signals high urgency">Reposted${u.repostCount > 1 ? ` \u00d7${u.repostCount}` : ""} \u00b7 Urgent</span>`);
    } else if (u.tier === "evergreen") {
      out.push(`<span class="badge gsr-urg-stale" title="Open ${u.daysOpen}d -- likely an ongoing talent pool">Evergreen (${u.daysOpen}d)</span>`);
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
      parts.push(`<span class="gsr-urg-chip gsr-urg-fresh">Fresh (${u.daysOpen}d open)</span>`);
    } else if (u.tier === "evergreen") {
      parts.push(`<span class="gsr-urg-chip gsr-urg-stale">Evergreen / Stale (${u.daysOpen}d)</span>`);
    } else if (u.daysOpen !== null) {
      parts.push(`<span class="gsr-urg-chip gsr-urg-active">Open ${u.daysOpen}d</span>`);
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
    `;
    document.head.appendChild(style);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", injectStyles);
  else injectStyles();

  window.GSRUrgency = { getUrgencyInfo, renderCardBadges, renderPopupStrip, getPinClass };
})();