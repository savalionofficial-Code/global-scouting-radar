/*!
 * Global Football Scouting & Analysis Radar — Live Coverage & Health Tab + Startup Feed Auto-Sync (v2.2)
 * Self-contained drop-in UI module for frontend/global-scouting-map.html & desktop_app.py.
 * Dark-mode palette: #0d0d0d base, #7C3AED accent, #FFFFFF primary text.
 */
(function () {
  "use strict";

  const DEFAULT_GH_FEED_URL =
    "https://savalionofficial-code.github.io/global-scouting-radar/data/opportunities.json";
  const DEFAULT_GH_COVERAGE_URL =
    "https://savalionofficial-code.github.io/global-scouting-radar/data/coverage_summary.json";
  const STORAGE_KEY_COV_URL = "gsr_coverage_summary_url_v2";

  const state = {
    data: null,
    loading: false,
    error: "",
    activeSubtab: "overview", // overview | clubs | adapters
    leagueFilter: "ALL",
    statusFilter: "ALL", // ALL | TRIAGE | ROLES | PW | GAPS
    searchQuery: "",
    sourceUrl: "",
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function relTime(isoStr) {
    if (!isoStr) return "unknown";
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return isoStr;
    const diffSec = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 1000));
    if (diffSec < 60) return `${diffSec}s ago`;
    const mins = Math.floor(diffSec / 60);
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 48) return `${hrs}h ${mins % 60}m ago`;
    return `${Math.floor(hrs / 24)}d ago`;
  }

  function deriveCoverageCandidates() {
    const candidates = [];
    const pushUnique = (u) => {
      if (u && typeof u === "string" && !candidates.includes(u)) {
        candidates.push(u.trim());
      }
    };

    // 1. Desktop app injected URL (highest priority when running inside pywebview)
    if (window.GSR_COVERAGE_URL) pushUnique(window.GSR_COVERAGE_URL);

    // 2. Explicit user-saved Coverage URL
    try {
      const savedCov = localStorage.getItem(STORAGE_KEY_COV_URL);
      if (savedCov) pushUnique(savedCov);
    } catch (_) {}

    // 3. Derive automatically from any saved Feed Sync opportunities.json URL in localStorage
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (!k) continue;
        const v = localStorage.getItem(k) || "";
        if (v.includes("opportunities.json") && /^https?:\/\//i.test(v.trim())) {
          pushUnique(v.trim().replace(/opportunities\.json(\?.*)?$/i, "coverage_summary.json"));
        }
      }
    } catch (_) {}

    // 4. Relative paths when served via HTTP/HTTPS (GitHub Pages or local desktop server)
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      pushUnique("../data/coverage_summary.json");
      pushUnique("/data/coverage_summary.json");
      pushUnique("./data/coverage_summary.json");
    }

    // 5. Public GitHub Pages fallback (works even when opened via file://)
    pushUnique(DEFAULT_GH_COVERAGE_URL);
    return candidates;
  }

  async function fetchCoverageData(forceUrl) {
    state.loading = true;
    state.error = "";
    render();

    const urls = forceUrl ? [forceUrl] : deriveCoverageCandidates();
    let lastErr = "Unable to load coverage_summary.json";

    for (const baseUrl of urls) {
      try {
        const sep = baseUrl.includes("?") ? "&" : "?";
        const resp = await fetch(`${baseUrl}${sep}_t=${Date.now()}`, { cache: "no-store" });
        if (!resp.ok) {
          lastErr = `HTTP ${resp.status} from ${baseUrl}`;
          continue;
        }
        const json = await resp.json();
        if (json && (json.headline || json.leagues || json.clubs)) {
          state.data = normalizePayload(json);
          state.sourceUrl = baseUrl;
          state.loading = false;
          state.error = "";
          updateTriggerPill();
          render();
          return state.data;
        }
      } catch (err) {
        lastErr = String(err && err.message ? err.message : err);
      }
    }

    state.loading = false;
    state.error = lastErr;
    updateTriggerPill();
    render();
    return null;
  }

  function normalizePayload(raw) {
    // Handles both v2.0 schema and legacy v1 coverage_summary.json gracefully
    if (raw.headline && Array.isArray(raw.leagues)) return raw;
    const leagues = Array.isArray(raw.leagues) ? raw.leagues : [];
    const total = raw.total_clubs || leagues.reduce((a, l) => a + (l.clubs || 0), 0);
    const verified = raw.verified_working || 0;
    return {
      schema_version: raw.schema_version || "1.0",
      generated_utc: raw.generated_utc || new Date().toISOString(),
      audit_source: raw.audit_source || "legacy",
      headline: {
        total_clubs: total,
        mapped_clubs: raw.mapped_clubs || total,
        unverified_gaps: raw.unverified_gaps || 0,
        verified_working: verified,
        verified_working_pct_all: total ? Math.round((verified / total) * 1000) / 10 : 0,
        verified_working_pct_mapped: total ? Math.round((verified / total) * 1000) / 10 : 0,
        pass_roles_found: 0,
        pass_board_verified: verified,
        warn_silent_empty: 0,
        fail_blocked_http: 0,
        playwright_recovered: 0,
        shared_board_zero_today: 0,
        total_roles_found: 0,
      },
      leagues,
      adapters: raw.adapters || [],
      triage_queue: raw.triage_queue || [],
      clubs: raw.clubs || [],
    };
  }

  function healthTone(pct) {
    if (pct >= 90) return { color: "#10b981", bg: "rgba(16,185,129,0.14)", label: "HEALTHY" };
    if (pct >= 80) return { color: "#f59e0b", bg: "rgba(245,158,11,0.15)", label: "WATCH" };
    return { color: "#ef4444", bg: "rgba(239,68,68,0.16)", label: "DEGRADED" };
  }

  function tierMeta(tier) {
    switch (tier) {
      case "PASS_ROLES_FOUND":
        return { label: "ROLES LIVE", cls: "gsr-b-emerald" };
      case "PASS_BOARD_VERIFIED":
        return { label: "VERIFIED 0", cls: "gsr-b-purple" };
      case "WARN_SILENT_EMPTY_OR_JS":
        return { label: "WARN / JS", cls: "gsr-b-amber" };
      case "FAIL_BLOCKED_OR_HTTP":
        return { label: "FAIL / WAF", cls: "gsr-b-rose" };
      default:
        return { label: "GAP", cls: "gsr-b-slate" };
    }
  }

  function injectStyles() {
    if (document.getElementById("gsr-health-styles")) return;
    const style = document.createElement("style");
    style.id = "gsr-health-styles";
    style.textContent = `
      @import url('https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Scada:wght@400;700&display=swap');

      #gsr-health-trigger {
        position: fixed;
        top: 66px;
        right: 16px;
        z-index: 9998;
        display: none;
      }
      html[data-gsr-show-health-pill="1"] #gsr-health-trigger {
        display: inline-flex;
      }
      #gsr-health-trigger {
        align-items: center;
        gap: 8px;
        white-space: nowrap;
        padding: 7px 13px;
        background: rgba(13, 13, 13, 0.92);
        color: #ffffff;
        border: 1px solid rgba(124, 58, 237, 0.65);
        border-radius: 999px;
        font-family: 'Scada', 'Segoe UI', system-ui, sans-serif;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.02em;
        cursor: pointer;
        box-shadow: 0 6px 24px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(124, 58, 237, 0.25);
        backdrop-filter: blur(8px);
        transition: transform 0.14s ease, border-color 0.14s ease, background 0.14s ease;
      }
      body.widget-mode #gsr-health-trigger { display: none !important; }
      #gsr-health-trigger.gsr-inline-btn {
        position: static;
        box-shadow: none;
        padding: 5px 11px;
        font-size: 12px;
        height: 29px;
      }
      #gsr-health-trigger:hover {
        border-color: #a78bfa;
        background: #181226;
        transform: translateY(-1px);
      }
      .gsr-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #7C3AED;
        box-shadow: 0 0 8px currentColor;
        flex-shrink: 0;
      }
      .gsr-pill-pct {
        padding: 2px 7px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
      }

      #gsr-health-backdrop {
        position: fixed;
        inset: 0;
        z-index: 10020;
        background: rgba(0, 0, 0, 0.68);
        backdrop-filter: blur(4px);
        display: none;
        justify-content: flex-end;
      }
      #gsr-health-backdrop.open {
        display: flex;
      }

      #gsr-health-drawer {
        width: min(760px, 96vw);
        height: 100vh;
        background: #0d0d0d;
        color: #ffffff;
        border-left: 1px solid rgba(124, 58, 237, 0.45);
        box-shadow: -16px 0 48px rgba(0, 0, 0, 0.8);
        display: flex;
        flex-direction: column;
        font-family: 'Scada', 'Segoe UI', system-ui, sans-serif;
        overflow: hidden;
      }
      .gsr-hd {
        padding: 18px 22px 14px;
        border-bottom: 1px solid #222228;
        background: linear-gradient(135deg, #130f1e 0%, #0d0d0d 70%);
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 12px;
      }
      .gsr-hd h2 {
        margin: 0;
        font-family: 'Oswald', 'Segoe UI', sans-serif;
        font-size: 21px;
        font-weight: 600;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: #ffffff;
        display: flex;
        align-items: center;
        gap: 10px;
      }
      .gsr-hd-sub {
        margin-top: 4px;
        font-size: 12px;
        color: #a1a1aa;
      }
      .gsr-hd-actions {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-shrink: 0;
      }
      .gsr-btn {
        background: #1a1a22;
        color: #ffffff;
        border: 1px solid #2f2f3d;
        border-radius: 8px;
        padding: 6px 11px;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
        font-family: inherit;
      }
      .gsr-btn:hover {
        border-color: #7C3AED;
        background: #231a3a;
      }
      .gsr-btn-primary {
        background: #7C3AED;
        border-color: #7C3AED;
      }
      .gsr-btn-primary:hover {
        background: #6d28d9;
      }

      .gsr-tabs {
        display: flex;
        gap: 6px;
        padding: 10px 22px;
        border-bottom: 1px solid #1f1f26;
        background: #111116;
      }
      .gsr-tab {
        background: transparent;
        color: #a1a1aa;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 12.5px;
        font-weight: 700;
        cursor: pointer;
        font-family: inherit;
      }
      .gsr-tab:hover {
        color: #ffffff;
        background: #1b1b24;
      }
      .gsr-tab.active {
        color: #ffffff;
        background: rgba(124, 58, 237, 0.22);
        border-color: rgba(124, 58, 237, 0.65);
      }

      .gsr-body {
        flex: 1;
        overflow-y: auto;
        padding: 18px 22px 26px;
      }
      .gsr-body::-webkit-scrollbar { width: 8px; }
      .gsr-body::-webkit-scrollbar-track { background: #0d0d0d; }
      .gsr-body::-webkit-scrollbar-thumb { background: #2a2a36; border-radius: 4px; }

      .gsr-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 18px;
      }
      @media (max-width: 600px) {
        .gsr-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
      .gsr-kpi {
        background: #141419;
        border: 1px solid #242430;
        border-radius: 10px;
        padding: 12px 13px;
      }
      .gsr-kpi-label {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #9ca3af;
      }
      .gsr-kpi-val {
        font-family: 'Oswald', sans-serif;
        font-size: 24px;
        font-weight: 600;
        color: #ffffff;
        margin-top: 2px;
        line-height: 1.15;
      }
      .gsr-kpi-sub {
        font-size: 11px;
        color: #a1a1aa;
        margin-top: 3px;
      }

      .gsr-sec-title {
        font-family: 'Oswald', sans-serif;
        font-size: 14px;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #c4b5fd;
        margin: 18px 0 10px;
        display: flex;
        align-items: center;
        justify-content: space-between;
      }

      .gsr-league-list {
        display: grid;
        gap: 9px;
      }
      .gsr-league-card {
        background: #141419;
        border: 1px solid #242430;
        border-radius: 10px;
        padding: 11px 14px;
        cursor: pointer;
        transition: border-color 0.14s ease, background 0.14s ease;
      }
      .gsr-league-card:hover {
        border-color: #7C3AED;
        background: #191624;
      }
      .gsr-lg-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        margin-bottom: 6px;
      }
      .gsr-lg-name {
        font-weight: 700;
        font-size: 14px;
        color: #ffffff;
      }
      .gsr-lg-meta {
        font-size: 11.5px;
        color: #a1a1aa;
      }
      .gsr-bar-track {
        height: 7px;
        background: #23232e;
        border-radius: 999px;
        overflow: hidden;
        margin-bottom: 6px;
      }
      .gsr-bar-fill {
        height: 100%;
        border-radius: 999px;
        transition: width 0.35s ease;
      }
      .gsr-lg-pills {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        font-size: 11px;
        color: #d4d4d8;
      }

      .gsr-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 2px 7px;
        border-radius: 6px;
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.03em;
        white-space: nowrap;
      }
      .gsr-b-emerald { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
      .gsr-b-purple { background: rgba(124, 58, 237, 0.18); color: #c4b5fd; border: 1px solid rgba(124, 58, 237, 0.45); }
      .gsr-b-amber { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.38); }
      .gsr-b-rose { background: rgba(239, 68, 68, 0.16); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.38); }
      .gsr-b-slate { background: rgba(148, 163, 184, 0.14); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.3); }

      .gsr-filter-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;
      }
      .gsr-input, .gsr-select {
        background: #141419;
        color: #ffffff;
        border: 1px solid #2b2b38;
        border-radius: 8px;
        padding: 7px 10px;
        font-size: 12.5px;
        font-family: inherit;
      }
      .gsr-input { flex: 1; min-width: 170px; }
      .gsr-input:focus, .gsr-select:focus { outline: none; border-color: #7C3AED; }

      .gsr-table-wrap {
        border: 1px solid #22222c;
        border-radius: 10px;
        overflow-x: auto;
        background: #121217;
      }
      .gsr-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 12px;
      }
      .gsr-table th {
        text-align: left;
        padding: 9px 10px;
        background: #181822;
        color: #c4b5fd;
        font-weight: 700;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        border-bottom: 1px solid #262634;
        white-space: nowrap;
      }
      .gsr-table td {
        padding: 8px 10px;
        border-bottom: 1px solid #1d1d26;
        vertical-align: top;
        color: #e4e4e7;
      }
      .gsr-table tr:last-child td { border-bottom: none; }
      .gsr-table tr:hover td { background: rgba(124, 58, 237, 0.08); }
      .gsr-link {
        color: #a78bfa;
        text-decoration: none;
        font-weight: 700;
      }
      .gsr-link:hover { text-decoration: underline; color: #ddd6fe; }
      .gsr-muted { color: #9ca3af; font-size: 11px; }
      .gsr-error-box {
        padding: 14px;
        border-radius: 10px;
        background: rgba(239, 68, 68, 0.12);
        border: 1px solid rgba(239, 68, 68, 0.4);
        color: #fecaca;
        font-size: 13px;
      }
      .gsr-footer-src {
        padding: 10px 22px;
        border-top: 1px solid #1f1f26;
        background: #111116;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        font-size: 11px;
        color: #9ca3af;
      }
      .gsr-footer-src code {
        color: #c4b5fd;
        font-size: 10.5px;
        word-break: break-all;
      }
    `;
    document.head.appendChild(style);
  }

  function ensureDOM() {
    injectStyles();

    if (!document.getElementById("gsr-health-trigger")) {
      const btn = document.createElement("button");
      btn.id = "gsr-health-trigger";
      btn.type = "button";
      btn.title = "Open live global Coverage & Scraper Health telemetry";
      btn.innerHTML = `<span class="gsr-dot" id="gsr-trigger-dot"></span><span>Coverage &amp; Health</span><span class="gsr-pill-pct" id="gsr-trigger-pct">...</span>`;
      btn.addEventListener("click", () => openDrawer());

      // Mount on document.body (top-right below topbar) so .topbar overflow never clips it;
      // stays hidden automatically in compact ?mode=widget mini-map mode.
      btn.classList.add("hide-widget");
      document.body.appendChild(btn);
    }

    if (!document.getElementById("gsr-health-backdrop")) {
      const backdrop = document.createElement("div");
      backdrop.id = "gsr-health-backdrop";
      backdrop.innerHTML = `<aside id="gsr-health-drawer" role="dialog" aria-label="Coverage and Health"></aside>`;
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) closeDrawer();
      });
      document.body.appendChild(backdrop);

      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") closeDrawer();
      });
    }
  }

  function updateTriggerPill() {
    const dot = document.getElementById("gsr-trigger-dot");
    const pctEl = document.getElementById("gsr-trigger-pct");
    if (!dot || !pctEl) return;

    if (state.loading && !state.data) {
      pctEl.textContent = "Sync…";
      return;
    }
    if (!state.data) {
      dot.style.background = "#ef4444";
      dot.style.color = "#ef4444";
      pctEl.textContent = "Offline";
      pctEl.style.background = "rgba(239,68,68,0.18)";
      pctEl.style.color = "#f87171";
      return;
    }
    const hl = state.data.headline;
    const pct = hl.verified_working_pct_mapped ?? hl.verified_working_pct_all ?? 0;
    const tone = healthTone(pct);
    dot.style.background = tone.color;
    dot.style.color = tone.color;
    pctEl.textContent = `${pct}%`;
    pctEl.style.background = tone.bg;
    pctEl.style.color = tone.color;
  }

  function openDrawer(subtab) {
    ensureDOM();
    if (subtab) state.activeSubtab = subtab;
    const bd = document.getElementById("gsr-health-backdrop");
    if (bd) bd.classList.add("open");
    if (!state.data && !state.loading) {
      fetchCoverageData();
    } else {
      render();
    }
  }

  function closeDrawer() {
    const bd = document.getElementById("gsr-health-backdrop");
    if (bd) bd.classList.remove("open");
  }

  function renderOverview(d) {
    const hl = d.headline;
    const tone = healthTone(hl.verified_working_pct_mapped);

    const kpis = `
      <div class="gsr-kpi-grid">
        <div class="gsr-kpi" style="border-color:${tone.color}55">
          <div class="gsr-kpi-label">Mapped Reliability</div>
          <div class="gsr-kpi-val" style="color:${tone.color}">${esc(hl.verified_working_pct_mapped)}%</div>
          <div class="gsr-kpi-sub">${esc(hl.verified_working)} / ${esc(hl.mapped_clubs)} mapped (${esc(hl.verified_working_pct_all)}% all)</div>
        </div>
        <div class="gsr-kpi">
          <div class="gsr-kpi-label">Live Direct Roles</div>
          <div class="gsr-kpi-val">${esc(hl.total_roles_found)}</div>
          <div class="gsr-kpi-sub">Across ${esc(hl.pass_roles_found)} clubs hiring now</div>
        </div>
        <div class="gsr-kpi">
          <div class="gsr-kpi-label">Playwright Recovered</div>
          <div class="gsr-kpi-val" style="color:#c4b5fd">${esc(hl.playwright_recovered)}</div>
          <div class="gsr-kpi-sub">AWS WAF 202 &amp; JS SPAs</div>
        </div>
        <div class="gsr-kpi">
          <div class="gsr-kpi-label">Triage Queue</div>
          <div class="gsr-kpi-val" style="color:${(hl.fail_blocked_http + hl.warn_silent_empty) > 8 ? "#f87171" : "#fbbf24"}">${esc(hl.fail_blocked_http + hl.warn_silent_empty)}</div>
          <div class="gsr-kpi-sub">${esc(hl.fail_blocked_http)} fail • ${esc(hl.warn_silent_empty)} warn • ${esc(hl.unverified_gaps)} gaps</div>
        </div>
      </div>
    `;

    const leagueCards = (d.leagues || [])
      .map((lg) => {
        const lgTone = healthTone(lg.mapped_verified_pct ?? lg.verified_pct);
        return `
          <div class="gsr-league-card" data-jump-league="${esc(lg.league_id)}">
            <div class="gsr-lg-top">
              <div>
                <div class="gsr-lg-name">${esc(lg.name)}</div>
                <div class="gsr-lg-meta">${esc(lg.country || lg.continent)} • ${esc(lg.verified_working)}/${esc(lg.clubs)} clubs verified (${esc(lg.mapped_verified_pct)}% of mapped)</div>
              </div>
              <span class="gsr-badge" style="background:${lgTone.bg};color:${lgTone.color};border:1px solid ${lgTone.color}55">${esc(lg.verified_pct)}%</span>
            </div>
            <div class="gsr-bar-track">
              <div class="gsr-bar-fill" style="width:${Math.min(100, lg.verified_pct)}%;background:${lgTone.color}"></div>
            </div>
            <div class="gsr-lg-pills">
              <span class="gsr-badge gsr-b-emerald">${esc(lg.roles_found)} roles (${esc(lg.pass_roles)} clubs)</span>
              <span class="gsr-badge gsr-b-purple">${esc(lg.pass_verified_zero)} verified 0</span>
              ${lg.playwright_recovered ? `<span class="gsr-badge gsr-b-purple">${esc(lg.playwright_recovered)} PW</span>` : ""}
              ${lg.warn ? `<span class="gsr-badge gsr-b-amber">${esc(lg.warn)} warn</span>` : ""}
              ${lg.fail ? `<span class="gsr-badge gsr-b-rose">${esc(lg.fail)} fail</span>` : ""}
              ${lg.gap ? `<span class="gsr-badge gsr-b-slate">${esc(lg.gap)} gap</span>` : ""}
            </div>
          </div>
        `;
      })
      .join("");

    const triage = d.triage_queue || [];
    const triageSection = triage.length
      ? `
        <div class="gsr-table-wrap">
          <table class="gsr-table">
            <thead>
              <tr><th>Club</th><th>ATS</th><th>Tier</th><th>HTTP</th><th>Diagnosis</th></tr>
            </thead>
            <tbody>
              ${triage
                .map((t) => {
                  const tm = tierMeta(t.confidence_tier);
                  return `
                    <tr>
                      <td>
                        <a class="gsr-link" href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.name)}</a>
                        <div class="gsr-muted">${esc(t.league_name)}</div>
                      </td>
                      <td><code>${esc(t.ats_provider)}</code></td>
                      <td><span class="gsr-badge ${tm.cls}">${tm.label}</span></td>
                      <td>${esc(t.http_status ?? "ERR")}</td>
                      <td>
                        <div>${esc(t.recommended_action || t.error_message || "-")}</div>
                        ${t.flags && t.flags.length ? `<div class="gsr-muted">${esc(t.flags.join(", "))}</div>` : ""}
                      </td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `
      : `<div class="gsr-kpi" style="color:#34d399">Zero clubs currently failing or returning silent empty results.</div>`;

    return `
      ${kpis}
      <div class="gsr-sec-title">
        <span>League Reliability Scorecard</span>
        <span class="gsr-muted">Click a league to inspect its clubs</span>
      </div>
      <div class="gsr-league-list">${leagueCards}</div>
      <div class="gsr-sec-title">
        <span>Actionable Triage Queue (${triage.length})</span>
      </div>
      ${triageSection}
    `;
  }

  function renderClubsMatrix(d) {
    const clubs = d.clubs || [];
    const leagues = d.leagues || [];
    const q = state.searchQuery.trim().toLowerCase();

    const filtered = clubs.filter((c) => {
      if (state.leagueFilter !== "ALL" && c.league_id !== state.leagueFilter) return false;
      if (state.statusFilter === "TRIAGE" && !["FAIL_BLOCKED_OR_HTTP", "WARN_SILENT_EMPTY_OR_JS"].includes(c.confidence_tier)) return false;
      if (state.statusFilter === "ROLES" && c.confidence_tier !== "PASS_ROLES_FOUND") return false;
      if (state.statusFilter === "PW" && !c.playwright_recovered) return false;
      if (state.statusFilter === "GAPS" && c.confidence_tier !== "SKIP_UNVERIFIED_GAP") return false;
      if (q) {
        const hay = `${c.name} ${c.league_name} ${c.ats_provider} ${(c.sample_relevant || []).join(" ")} ${(c.flags || []).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const lgOpts = leagues
      .map((l) => `<option value="${esc(l.league_id)}" ${state.leagueFilter === l.league_id ? "selected" : ""}>${esc(l.name)} (${l.clubs})</option>`)
      .join("");

    const rows = filtered
      .map((c) => {
        const tm = tierMeta(c.confidence_tier);
        const rolesHtml =
          c.sample_relevant && c.sample_relevant.length
            ? `<div style="margin-top:3px;color:#34d399;font-size:11.5px">${esc(c.sample_relevant.join(" • "))}</div>`
            : c.error_message
              ? `<div class="gsr-muted" style="color:#fca5a5">${esc(c.error_message.slice(0, 95))}</div>`
              : `<div class="gsr-muted">${esc(c.recommended_action || "Healthy")}</div>`;
        return `
          <tr>
            <td>
              ${c.url ? `<a class="gsr-link" href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.name)}</a>` : `<strong>${esc(c.name)}</strong>`}
              <div class="gsr-muted">${esc(c.league_name)}</div>
            </td>
            <td>
              <code>${esc(c.ats_provider)}</code>
              ${c.playwright_recovered ? `<div><span class="gsr-badge gsr-b-purple" style="margin-top:3px">PW</span></div>` : ""}
            </td>
            <td>
              <span class="gsr-badge ${tm.cls}">${tm.label}</span>
              <div class="gsr-muted" style="margin-top:3px">HTTP ${esc(c.http_status ?? "—")} • ${esc(c.raw_count)} raw</div>
            </td>
            <td>
              <strong>${esc(c.relevant_count)}</strong>
              ${rolesHtml}
            </td>
          </tr>
        `;
      })
      .join("");

    return `
      <div class="gsr-filter-bar">
        <input id="gsr-club-search" class="gsr-input" type="search" placeholder="Search club, ATS, or role title..." value="${esc(state.searchQuery)}" />
        <select id="gsr-league-sel" class="gsr-select">
          <option value="ALL">All ${leagues.length} Leagues (${clubs.length})</option>
          ${lgOpts}
        </select>
        <select id="gsr-status-sel" class="gsr-select">
          <option value="ALL" ${state.statusFilter === "ALL" ? "selected" : ""}>All Statuses</option>
          <option value="ROLES" ${state.statusFilter === "ROLES" ? "selected" : ""}>Roles Live</option>
          <option value="PW" ${state.statusFilter === "PW" ? "selected" : ""}>Playwright Recovered</option>
          <option value="TRIAGE" ${state.statusFilter === "TRIAGE" ? "selected" : ""}>Triage (Fail / Warn)</option>
          <option value="GAPS" ${state.statusFilter === "GAPS" ? "selected" : ""}>Unverified Gaps</option>
        </select>
      </div>
      <div class="gsr-muted" style="margin-bottom:8px">Showing ${filtered.length} of ${clubs.length} clubs</div>
      <div class="gsr-table-wrap">
        <table class="gsr-table">
          <thead>
            <tr><th>Club</th><th>Adapter</th><th>Health</th><th>Roles / Telemetry</th></tr>
          </thead>
          <tbody>
            ${rows || `<tr><td colspan="4" class="gsr-muted">No clubs match the active filter.</td></tr>`}
          </tbody>
        </table>
      </div>
    `;
  }

  function renderAdapters(d) {
    const adapters = d.adapters || [];
    const rows = adapters
      .map((a) => {
        const tone = healthTone(a.verified_pct);
        return `
          <tr>
            <td><code>${esc(a.ats_provider)}</code></td>
            <td>${esc(a.clubs)}</td>
            <td><span style="color:${tone.color};font-weight:700">${esc(a.verified_working)}/${esc(a.clubs)} (${esc(a.verified_pct)}%)</span></td>
            <td>${esc(a.playwright_recovered)}</td>
            <td>${esc(a.warn)}</td>
            <td>${esc(a.fail)}</td>
            <td><strong>${esc(a.roles_found)}</strong></td>
          </tr>
        `;
      })
      .join("");

    return `
      <div class="gsr-sec-title"><span>ATS Adapter Performance (${adapters.length} providers)</span></div>
      <div class="gsr-table-wrap">
        <table class="gsr-table">
          <thead>
            <tr><th>ATS Provider</th><th>Clubs</th><th>Verified</th><th>PW</th><th>Warn</th><th>Fail</th><th>Roles</th></tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    `;
  }

  function render() {
    const drawer = document.getElementById("gsr-health-drawer");
    if (!drawer) return;

    const d = state.data;
    const hl = d ? d.headline : null;
    const tone = hl ? healthTone(hl.verified_working_pct_mapped) : { color: "#7C3AED", bg: "rgba(124,58,237,0.18)", label: "SYNCING" };

    let contentHtml = "";
    if (state.loading && !d) {
      contentHtml = `<div class="gsr-kpi">Loading live coverage &amp; scraper telemetry…</div>`;
    } else if (state.error && !d) {
      contentHtml = `
        <div class="gsr-error-box">
          <strong>Could not load coverage_summary.json</strong><br/>
          ${esc(state.error)}<br/><br/>
          <button class="gsr-btn gsr-btn-primary" id="gsr-retry-btn">Retry Live Fetch</button>
        </div>
      `;
    } else if (d) {
      if (state.activeSubtab === "clubs") contentHtml = renderClubsMatrix(d);
      else if (state.activeSubtab === "adapters") contentHtml = renderAdapters(d);
      else contentHtml = renderOverview(d);
    }

    drawer.innerHTML = `
      <div class="gsr-hd">
        <div>
          <h2>
            Coverage &amp; Health
            ${hl ? `<span class="gsr-badge" style="background:${tone.bg};color:${tone.color};border:1px solid ${tone.color}55">${tone.label} • ${esc(hl.verified_working_pct_mapped)}%</span>` : ""}
          </h2>
          <div class="gsr-hd-sub">
            ${d ? `Last audit: <strong>${esc(relTime(d.generated_utc))}</strong> (${esc(d.generated_utc)}) • Source: ${esc(d.audit_source)}` : "Connecting to telemetry feed…"}
          </div>
        </div>
        <div class="gsr-hd-actions">
          <button class="gsr-btn gsr-btn-primary" id="gsr-refresh-btn" ${state.loading ? "disabled" : ""}>${state.loading ? "Syncing…" : "Refresh"}</button>
          <button class="gsr-btn" id="gsr-close-btn">✕</button>
        </div>
      </div>

      <div class="gsr-tabs">
        <button class="gsr-tab ${state.activeSubtab === "overview" ? "active" : ""}" data-tab="overview">Overview &amp; Leagues</button>
        <button class="gsr-tab ${state.activeSubtab === "clubs" ? "active" : ""}" data-tab="clubs">${d && d.headline ? `${esc(d.headline.total_clubs)}-Club Matrix` : "Club Matrix"}</button>
        <button class="gsr-tab ${state.activeSubtab === "adapters" ? "active" : ""}" data-tab="adapters">ATS Adapters</button>
      </div>

      <div class="gsr-body">${contentHtml}</div>

      <div class="gsr-footer-src">
        <span>Feed: <code>${esc(state.sourceUrl || DEFAULT_GH_COVERAGE_URL)}</code></span>
        <button class="gsr-btn" id="gsr-set-url-btn">Set URL</button>
      </div>
    `;

    // Bind interactive controls
    drawer.querySelector("#gsr-close-btn")?.addEventListener("click", closeDrawer);
    drawer.querySelector("#gsr-refresh-btn")?.addEventListener("click", () => fetchCoverageData());
    drawer.querySelector("#gsr-retry-btn")?.addEventListener("click", () => fetchCoverageData());
    drawer.querySelector("#gsr-set-url-btn")?.addEventListener("click", () => {
      const next = window.prompt("Coverage Summary JSON URL:", state.sourceUrl || DEFAULT_GH_COVERAGE_URL);
      if (next && next.trim()) {
        try { localStorage.setItem(STORAGE_KEY_COV_URL, next.trim()); } catch (_) {}
        fetchCoverageData(next.trim());
      }
    });

    drawer.querySelectorAll(".gsr-tab").forEach((el) => {
      el.addEventListener("click", () => {
        state.activeSubtab = el.getAttribute("data-tab") || "overview";
        render();
      });
    });

    drawer.querySelectorAll("[data-jump-league]").forEach((el) => {
      el.addEventListener("click", () => {
        state.leagueFilter = el.getAttribute("data-jump-league") || "ALL";
        state.statusFilter = "ALL";
        state.activeSubtab = "clubs";
        render();
      });
    });

    const searchInput = drawer.querySelector("#gsr-club-search");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        state.searchQuery = e.target.value;
        render();
        const refocused = drawer.querySelector("#gsr-club-search");
        if (refocused) {
          refocused.focus();
          refocused.setSelectionRange(state.searchQuery.length, state.searchQuery.length);
        }
      });
    }
    drawer.querySelector("#gsr-league-sel")?.addEventListener("change", (e) => {
      state.leagueFilter = e.target.value;
      render();
    });
    drawer.querySelector("#gsr-status-sel")?.addEventListener("change", (e) => {
      state.statusFilter = e.target.value;
      render();
    });
  }

  // Expose public API so desktop_app.py (pywebview) can open/refresh the tab directly
  window.GSRHealth = {
    open: openDrawer,
    close: closeDrawer,
    refresh: fetchCoverageData,
    syncFeed: autoSyncLiveFeed,
    setCoverageUrl: (url) => {
      window.GSR_COVERAGE_URL = url;
      return fetchCoverageData(url);
    },
  };

  function deriveFeedCandidates() {
    const candidates = [];
    const pushUnique = (u) => {
      if (u && typeof u === "string" && !candidates.includes(u.trim())) {
        candidates.push(u.trim());
      }
    };
    // 1. Desktop app injected live feed URL
    if (window.GSR_FEED_URL) pushUnique(window.GSR_FEED_URL);
    // 2. Saved Feed Sync URL in localStorage
    try {
      const saved = localStorage.getItem("gsr_feed_url");
      if (saved) pushUnique(saved);
    } catch (_) {}
    // 3. Relative / same-origin data paths (GitHub Pages + local desktop DualRootHTTPHandler)
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      pushUnique("../data/opportunities.json");
      pushUnique("/data/opportunities.json");
      pushUnique("./data/opportunities.json");
    }
    // 4. Live GitHub Pages fallback (works even from file:// or fresh desktop install)
    pushUnique(DEFAULT_GH_FEED_URL);
    return candidates;
  }

  let feedSyncInFlight = false;
  async function autoSyncLiveFeed() {
    if (feedSyncInFlight || typeof window.refreshOpportunities !== "function") return;
    feedSyncInFlight = true;
    try {
      const candidates = deriveFeedCandidates();
      for (const url of candidates) {
        try {
          const sep = url.includes("?") ? "&" : "?";
          const resp = await fetch(`${url}${sep}_probe=${Date.now()}`, { cache: "no-store" });
          if (!resp.ok) continue;
          const payload = await resp.json();
          const list = Array.isArray(payload) ? payload : (payload.opportunities || payload.items || payload.data || []);
          if (!list.length) continue;

          // Persist live URL if none saved yet & pre-fill the Feed Sync modal input
          try {
            if (!localStorage.getItem("gsr_feed_url")) {
              localStorage.setItem("gsr_feed_url", url);
            }
          } catch (_) {}
          const inp = document.getElementById("feedUrlInput");
          if (inp && !inp.value.trim()) inp.value = url;

          await window.refreshOpportunities(url);
          return;
        } catch (_) {}
      }
    } finally {
      feedSyncInFlight = false;
    }
  }

  function boot() {
    ensureDOM();
    fetchCoverageData();
    autoSyncLiveFeed();
    // Auto-open if launched with #health hash
    if (window.location && window.location.hash === "#health") {
      openDrawer("overview");
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
