/* ============================================================================
 * Global Scouting Radar -- Seasonal Hiring Calendar & 52-Week League Waves UI
 * ============================================================================
 * Reads `data/seasonal_hiring.json` (exported from `jobs_history` in
 * `data/scouting_history.db`) and renders an interactive "Seasonal Hiring Waves (52w)"
 * tab directly inside the Market Intel modal (`#gsrTelemetryModal`).
 * ============================================================================ */
(function () {
  "use strict";

  const MONTH_TICKS = [
    { w: 1,  lbl: "Jan" }, { w: 5,  lbl: "Feb" }, { w: 10, lbl: "Mar" },
    { w: 14, lbl: "Apr" }, { w: 18, lbl: "May" }, { w: 23, lbl: "Jun" },
    { w: 27, lbl: "Jul" }, { w: 31, lbl: "Aug" }, { w: 36, lbl: "Sep" },
    { w: 40, lbl: "Oct" }, { w: 44, lbl: "Nov" }, { w: 49, lbl: "Dec" }
  ];

  const state = {
    data: null,
    promise: null,
    activeTab: "skills",
    calFilter: "all",
    trackFilter: "ALL",
    viewMode: "weekly",
    selectedLeague: null,
    showBenchmarks: true,
    observer: null
  };

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadSeasonalData(force) {
    if (!force && state.data) return Promise.resolve(state.data);
    if (!force && state.promise) return state.promise;

    const candidates = window.GSR_IS_ANDROID_APP
      ? ["./data/seasonal_hiring.json"]
      : [
          "../data/seasonal_hiring.json",
          "./data/seasonal_hiring.json",
          "/data/seasonal_hiring.json",
          "https://savalionofficial-code.github.io/global-scouting-radar/data/seasonal_hiring.json"
        ];

    const attempt = (idx) => {
      if (idx >= candidates.length) return Promise.resolve(null);
      return fetch(candidates[idx], { cache: "no-store" })
        .then((r) => (r && r.ok ? r.json() : Promise.reject(new Error("HTTP " + (r ? r.status : 0)))))
        .then((payload) => {
          if (payload && payload.overall && Array.isArray(payload.leagues)) {
            state.data = payload;
            return payload;
          }
          return attempt(idx + 1);
        })
        .catch(() => attempt(idx + 1));
    };

    state.promise = attempt(0);
    return state.promise;
  }

  function weekToApproxMonth(w) {
    const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const idx = Math.min(11, Math.max(0, Math.floor(((w - 1) * 12) / 52)));
    return names[idx];
  }

  function getLeagueWeekSeries(lg) {
    if (!lg) return new Array(52).fill(0);
    if (state.trackFilter !== "ALL" && lg.by_track_weeks && Array.isArray(lg.by_track_weeks[state.trackFilter])) {
      return lg.by_track_weeks[state.trackFilter];
    }
    return Array.isArray(lg.weeks) ? lg.weeks : new Array(52).fill(0);
  }

  function getFilteredLeagues(data) {
    if (!data || !Array.isArray(data.leagues)) return [];
    return data.leagues.filter((lg) => {
      if (state.calFilter !== "all" && lg.calendar_type !== state.calFilter) return false;
      return getLeagueWeekSeries(lg).some((v) => v > 0);
    });
  }

  function getActiveSeries(data) {
    const weeks = new Array(52).fill(0);
    const months = new Array(12).fill(0);
    const leagues = getFilteredLeagues(data);
    let label = "All Tracked Leagues";

    if (state.selectedLeague) {
      const hit = leagues.find((l) => l.league_id === state.selectedLeague);
      if (hit) {
        const src = getLeagueWeekSeries(hit);
        for (let i = 0; i < 52; i++) {
          weeks[i] = Number(src[i] || 0);
          months[Math.min(11, Math.floor((i * 12) / 52))] += weeks[i];
        }
        return { weeks, months, label: hit.label, leagues };
      }
      state.selectedLeague = null;
    }

    for (const lg of leagues) {
      const src = getLeagueWeekSeries(lg);
      for (let i = 0; i < 52; i++) {
        const v = Number(src[i] || 0);
        weeks[i] += v;
        months[Math.min(11, Math.floor((i * 12) / 52))] += v;
      }
    }
    if (state.calFilter === "autumn_spring") label = "Autumn-Spring Leagues (Europe)";
    else if (state.calFilter === "spring_autumn") label = "Spring-Autumn Leagues (MLS / Nordic / LatAm)";
    return { weeks, months, label, leagues };
  }

  function heatColor(val, maxVal) {
    if (!val || maxVal <= 0) return "rgba(255,255,255,0.045)";
    const ratio = val / maxVal;
    if (ratio >= 0.85) return "#34d399";
    if (ratio >= 0.55) return "#8b5cf6";
    if (ratio >= 0.30) return "#6d28d9";
    return "rgba(124, 58, 237, 0.42)";
  }

  function buildWeeklySvg(series, curWeek, benchmarks, calFilter) {
    const W = 740, H = 176, padL = 30, padR = 12, padT = 18, padB = 26;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const maxV = Math.max(1, Math.max.apply(null, series));
    const stepX = plotW / 52;
    const barW = Math.max(4, stepX - 2.4);

    const parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" class="gsr-wave-svg" role="img" aria-label="52-week hiring wave chart">');

    for (let g = 0; g <= 3; g++) {
      const y = (padT + (plotH * g) / 3).toFixed(1);
      const tickVal = Math.round(maxV * (1 - g / 3));
      parts.push('<line x1="' + padL + '" y1="' + y + '" x2="' + (W - padR) + '" y2="' + y + '" stroke="rgba(255,255,255,0.07)" stroke-width="1" />');
      if (g === 0 || g === 3 || (g === 1 && maxV >= 3)) {
        parts.push('<text x="' + (padL - 5) + '" y="' + (Number(y) + 3) + '" text-anchor="end" fill="#64748b" font-size="9">' + tickVal + "</text>");
      }
    }

    if (state.showBenchmarks && benchmarks) {
      const drawWindows = (winList, fill, stroke) => {
        for (const win of winList) {
          const x1 = padL + (win.start_week - 1) * stepX;
          const ww = Math.max(stepX, (win.end_week - win.start_week + 1) * stepX);
          parts.push(
            '<rect x="' + x1.toFixed(1) + '" y="' + padT + '" width="' + ww.toFixed(1) + '" height="' + plotH + '" fill="' + fill + '" stroke="' + stroke + '" stroke-dasharray="3,3" stroke-width="0.8">' +
            "<title>" + escHtml(win.name + " (" + win.months + ", W" + win.start_week + "-W" + win.end_week + ")") + "</title></rect>"
          );
        }
      };
      if ((calFilter === "all" || calFilter === "autumn_spring") && benchmarks.autumn_spring) {
        drawWindows(benchmarks.autumn_spring.windows || [], "rgba(124, 58, 237, 0.10)", "rgba(167, 139, 250, 0.35)");
      }
      if ((calFilter === "all" || calFilter === "spring_autumn") && benchmarks.spring_autumn) {
        drawWindows(benchmarks.spring_autumn.windows || [], "rgba(34, 211, 238, 0.08)", "rgba(34, 211, 238, 0.30)");
      }
    }

    for (let i = 0; i < 52; i++) {
      const val = series[i];
      const x = padL + i * stepX + 1.2;
      const h = val > 0 ? Math.max(4, (val / maxV) * plotH) : 0;
      const y = padT + plotH - h;
      const fill = (val > 0 && val === maxV) ? "#34d399" : "#7c3aed";
      const wkNum = i + 1;
      const tip = "W" + String(wkNum).padStart(2, "0") + " (" + weekToApproxMonth(wkNum) + "): " + val + " role" + (val === 1 ? "" : "s");
      if (val > 0) {
        parts.push('<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="2" fill="' + fill + '"><title>' + escHtml(tip) + "</title></rect>");
      } else {
        parts.push('<rect x="' + x.toFixed(1) + '" y="' + (padT + plotH - 2) + '" width="' + barW.toFixed(1) + '" height="2" rx="1" fill="rgba(255,255,255,0.06)"><title>' + escHtml(tip) + "</title></rect>");
      }
    }

    const curX = padL + (Math.min(52, Math.max(1, curWeek)) - 0.5) * stepX;
    parts.push('<line x1="' + curX.toFixed(1) + '" y1="' + (padT - 4) + '" x2="' + curX.toFixed(1) + '" y2="' + (padT + plotH) + '" stroke="#fbbf24" stroke-width="1.5" stroke-dasharray="3,2" />');
    parts.push('<text x="' + Math.min(W - 28, Math.max(padL + 16, curX)).toFixed(1) + '" y="11" text-anchor="middle" fill="#fbbf24" font-size="9" font-weight="800">Now W' + String(curWeek).padStart(2, "0") + "</text>");

    for (const mt of MONTH_TICKS) {
      const mx = padL + (mt.w - 1) * stepX + 4;
      parts.push('<text x="' + mx.toFixed(1) + '" y="' + (H - 8) + '" fill="#94a3b8" font-size="9.5" font-weight="700">' + mt.lbl + "</text>");
    }

    parts.push("</svg>");
    return parts.join("");
  }

  function buildMonthlySvg(months, curWeek) {
    const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const W = 740, H = 166, padL = 30, padR = 12, padT = 16, padB = 26;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const maxV = Math.max(1, Math.max.apply(null, months));
    const stepX = plotW / 12;
    const barW = stepX * 0.58;
    const curMonthIdx = Math.min(11, Math.max(0, Math.floor(((curWeek - 1) * 12) / 52)));

    const parts = [];
    parts.push('<svg viewBox="0 0 ' + W + ' ' + H + '" class="gsr-wave-svg" role="img" aria-label="12-month hiring wave chart">');
    for (let i = 0; i < 12; i++) {
      const val = months[i];
      const cx = padL + (i + 0.5) * stepX;
      const x = cx - barW / 2;
      const h = val > 0 ? Math.max(5, (val / maxV) * plotH) : 2;
      const y = padT + plotH - h;
      const fill = val === 0 ? "rgba(255,255,255,0.06)" : (val === maxV ? "#34d399" : "#7c3aed");
      const stroke = i === curMonthIdx ? ' stroke="#fbbf24" stroke-width="1.5"' : "";
      parts.push('<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="4" fill="' + fill + '"' + stroke + "><title>" + names[i] + ": " + val + " roles</title></rect>");
      if (val > 0) parts.push('<text x="' + cx.toFixed(1) + '" y="' + (y - 4).toFixed(1) + '" text-anchor="middle" fill="#e2e8f0" font-size="10" font-weight="800">' + val + "</text>");
      parts.push('<text x="' + cx.toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" fill="' + (i === curMonthIdx ? "#fbbf24" : "#94a3b8") + '" font-size="10" font-weight="700">' + names[i] + "</text>");
    }
    parts.push("</svg>");
    return parts.join("");
  }

  function renderHeatmapRows(leagues, curWeek) {
    if (!leagues.length) {
      return '<div style="color:#94a3b8;font-size:11px;padding:6px 0">No league history matches this filter yet.</div>';
    }

    const rows = [];
    rows.push(
      '<div class="gsr-hm-hdr">' +
        '<span>League (click to isolate wave)</span>' +
        '<div class="gsr-hm-months">' + MONTH_TICKS.map((m) => "<span>" + m.lbl + "</span>").join("") + "</div>" +
        '<span style="text-align:right">Peak / Prep</span>' +
      "</div>"
    );

    for (const lg of leagues.slice(0, 18)) {
      const series = getLeagueWeekSeries(lg);
      const total = series.reduce((a, b) => a + b, 0);
      const maxV = Math.max(1, Math.max.apply(null, series));
      const peakW = total > 0 ? (series.indexOf(maxV) + 1) : null;
      const isSel = state.selectedLeague === lg.league_id;
      const calDot = lg.calendar_type === "spring_autumn" ? "#22d3ee" : (lg.calendar_type === "year_round" ? "#fbbf24" : "#a78bfa");

      let badgeHtml = '<span class="gsr-hm-peak">' + (peakW ? ("W" + String(peakW).padStart(2, "0") + " \u00b7 " + weekToApproxMonth(peakW)) : "--") + "</span>";
      if (lg.prep_status === "peak_now") badgeHtml = '<span class="gsr-hm-peak now">PEAK NOW</span>';
      else if (lg.prep_status === "prep_now" && lg.weeks_until_peak != null) badgeHtml = '<span class="gsr-hm-peak prep">PREP ' + lg.weeks_until_peak + "w</span>";

      const cells = [];
      for (let w = 0; w < 52; w++) {
        const v = series[w];
        const tip = lg.label + " \u00b7 W" + String(w + 1).padStart(2, "0") + " (" + weekToApproxMonth(w + 1) + "): " + v + " role" + (v === 1 ? "" : "s");
        cells.push('<span class="gsr-hm-cell' + ((w + 1) === curWeek ? " now" : "") + '" style="background:' + heatColor(v, maxV) + '" title="' + escHtml(tip) + '"></span>');
      }

      rows.push(
        '<button type="button" class="gsr-hm-row' + (isSel ? " selected" : "") + '" data-league-id="' + escHtml(lg.league_id) + '">' +
          '<span class="gsr-hm-lbl" title="' + escHtml(lg.label + " (" + total + " roles, " + lg.unique_clubs + " clubs)") + '">' +
            '<span class="gsr-cal-dot" style="background:' + calDot + '"></span>' +
            '<span class="name">' + escHtml(lg.label) + "</span>" +
            '<span class="cnt">' + total + "</span>" +
          "</span>" +
          '<span class="gsr-hm-grid">' + cells.join("") + "</span>" +
          badgeHtml +
        "</button>"
      );
    }

    return '<div class="gsr-hm-wrap">' + rows.join("") + "</div>";
  }

  function renderWavesPanel(container) {
    const data = state.data;
    if (!data) {
      container.innerHTML =
        '<div class="gsr-dos-card"><p style="margin:0;color:#94a3b8">No <code>data/seasonal_hiring.json</code> found yet. Run <code>python registry_tools/export_seasonal_hiring.py</code> to build 52-week league waves from <code>scouting_history.db</code>.</p></div>';
      return;
    }

    const cov = data.coverage || {};
    const curWeek = Number(data.current_iso_week || 1);
    const active = getActiveSeries(data);
    const totalActive = active.weeks.reduce((a, b) => a + b, 0);
    const maxWVal = Math.max(0, Math.max.apply(null, active.weeks));
    const peakW = maxWVal > 0 ? (active.weeks.indexOf(maxWVal) + 1) : null;
    const peakTxt = peakW ? ("W" + String(peakW).padStart(2, "0") + " (" + weekToApproxMonth(peakW) + ", " + maxWVal + ")") : "--";

    const autN = data.by_calendar && data.by_calendar.autumn_spring ? data.by_calendar.autumn_spring.total_roles : 0;
    const sprN = data.by_calendar && data.by_calendar.spring_autumn ? data.by_calendar.spring_autumn.total_roles : 0;

    const btn = (attr, val, lbl, activeVal) =>
      '<button type="button" class="gsr-tel-tab' + (activeVal === val ? " active" : "") + '" ' + attr + '="' + escHtml(val) + '">' + escHtml(lbl) + "</button>";

    const sparseBanner = cov.is_sparse
      ? '<div class="gsr-sparse-note"><b>Accumulating longitudinal baseline:</b> ' +
        escHtml(cov.observed_weeks_count || 0) + " unique ISO week(s) logged so far (" +
        escHtml(cov.earliest_date || "?") + " to " + escHtml(cov.latest_date || "?") +
        "). Toggle <b>Windows</b> to compare observed spikes against standard European &amp; MLS/Nordic hiring peaks as weekly history grows.</div>"
      : "";

    container.innerHTML =
      '<div class="gsr-tel-controls">' +
        '<div class="gsr-tel-tabs">' +
          btn("data-sc-cal", "all", "All Leagues", state.calFilter) +
          btn("data-sc-cal", "autumn_spring", "Europe Autumn-Spring (" + autN + ")", state.calFilter) +
          btn("data-sc-cal", "spring_autumn", "MLS / Nordic / LatAm (" + sprN + ")", state.calFilter) +
        "</div>" +
        '<div class="gsr-tel-tabs">' +
          btn("data-sc-track", "ALL", "All Tracks", state.trackFilter) +
          btn("data-sc-track", "Scouting / Talent ID", "Scouting", state.trackFilter) +
          btn("data-sc-track", "Video Analysis", "Video", state.trackFilter) +
          btn("data-sc-track", "Data / Quantitative", "Data / ML", state.trackFilter) +
        "</div>" +
      "</div>" +
      sparseBanner +
      '<div class="gsr-dos-grid">' +
        '<div class="gsr-dos-kpi"><div class="k">Roles In View</div><div class="v">' + escHtml(totalActive) + '</div><div style="font-size:9.5px;color:#94a3b8">' + escHtml(active.label) + "</div></div>" +
        '<div class="gsr-dos-kpi"><div class="k">Peak Hiring Week</div><div class="v" style="color:#34d399">' + escHtml(peakTxt) + "</div></div>" +
        '<div class="gsr-dos-kpi"><div class="k">History Depth</div><div class="v">' + escHtml(cov.observed_weeks_count || 0) + ' wks</div><div style="font-size:9.5px;color:#94a3b8">' + escHtml(cov.db_history_rows || 0) + " SQLite rows</div></div>" +
        '<div class="gsr-dos-kpi"><div class="k">Current ISO Week</div><div class="v" style="color:#fbbf24">W' + String(curWeek).padStart(2, "0") + " \u00b7 " + weekToApproxMonth(curWeek) + "</div></div>" +
      "</div>" +
      '<div class="gsr-dos-card">' +
        '<h4>' +
          '<span>Weekly Hiring Wave: ' + escHtml(active.label) + (state.selectedLeague ? ' <button type="button" class="gsr-clr-lg" id="gsrScClearLeague">Show All</button>' : "") + "</span>" +
          '<span style="display:flex;gap:5px;align-items:center">' +
            '<button type="button" class="gsr-mini-tog' + (state.viewMode === "weekly" ? " on" : "") + '" data-sc-view="weekly">52w</button>' +
            '<button type="button" class="gsr-mini-tog' + (state.viewMode === "monthly" ? " on" : "") + '" data-sc-view="monthly">12m</button>' +
            '<button type="button" class="gsr-mini-tog' + (state.showBenchmarks ? " on" : "") + '" id="gsrScBenchBtn" title="Overlay football transfer/pre-season hiring window benchmarks">Windows</button>' +
          "</span>" +
        "</h4>" +
        (state.viewMode === "monthly"
          ? buildMonthlySvg(active.months, curWeek)
          : buildWeeklySvg(active.weeks, curWeek, data.benchmarks, state.calFilter)) +
        '<div class="gsr-wave-legend">' +
          '<span><i style="background:#34d399"></i>Peak Week</span>' +
          '<span><i style="background:#7c3aed"></i>Observed Roles</span>' +
          '<span><i style="background:#fbbf24"></i>Current Week (W' + String(curWeek).padStart(2, "0") + ")</span>" +
          (state.showBenchmarks ? '<span><i style="background:rgba(167,139,250,0.45)"></i>Europe Window</span><span><i style="background:rgba(34,211,238,0.45)"></i>MLS/Nordic Window</span>' : "") +
        "</div>" +
      "</div>" +
      '<div class="gsr-dos-card">' +
        '<h4><span>League x 52-Week Hiring Heatmap</span><span style="font-size:9.5px;color:#94a3b8;text-transform:none">Hover cells for counts \u00b7 Click league to chart</span></h4>' +
        renderHeatmapRows(active.leagues, curWeek) +
      "</div>";

    container.querySelectorAll("[data-sc-cal]").forEach((b) => {
      b.addEventListener("click", () => { state.calFilter = b.getAttribute("data-sc-cal"); state.selectedLeague = null; renderWavesPanel(container); });
    });
    container.querySelectorAll("[data-sc-track]").forEach((b) => {
      b.addEventListener("click", () => { state.trackFilter = b.getAttribute("data-sc-track"); renderWavesPanel(container); });
    });
    container.querySelectorAll("[data-sc-view]").forEach((b) => {
      b.addEventListener("click", () => { state.viewMode = b.getAttribute("data-sc-view"); renderWavesPanel(container); });
    });
    const benchBtn = document.getElementById("gsrScBenchBtn");
    if (benchBtn) benchBtn.addEventListener("click", () => { state.showBenchmarks = !state.showBenchmarks; renderWavesPanel(container); });
    const clrBtn = document.getElementById("gsrScClearLeague");
    if (clrBtn) clrBtn.addEventListener("click", () => { state.selectedLeague = null; renderWavesPanel(container); });
    container.querySelectorAll(".gsr-hm-row").forEach((rowBtn) => {
      rowBtn.addEventListener("click", () => {
        const lid = rowBtn.getAttribute("data-league-id");
        state.selectedLeague = state.selectedLeague === lid ? null : lid;
        renderWavesPanel(container);
      });
    });
  }

  function injectStyles() {
    if (document.getElementById("gsrSeasonalStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrSeasonalStyles";
    style.textContent = `
      .gsr-mi-tabbar {
        display: flex; gap: 6px; padding: 8px 16px;
        border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(13,13,22,0.75);
      }
      .gsr-mi-tab {
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.14);
        color: #cbd5e1; border-radius: 999px; padding: 5px 12px;
        font-size: 11px; font-weight: 800; cursor: pointer;
      }
      .gsr-mi-tab.active {
        background: linear-gradient(135deg, #7c3aed, #5b21b6);
        border-color: #a78bfa; color: #ffffff;
      }
      #gsrSeasonalTabPane {
        padding: 14px 16px; overflow-y: auto; -webkit-overflow-scrolling: touch;
        display: none; flex-direction: column; gap: 11px; font-size: 12px;
      }
      #gsrSeasonalTabPane.open { display: flex; }

      .gsr-sparse-note {
        padding: 7px 10px; border-radius: 8px; font-size: 10.5px; line-height: 1.38;
        background: rgba(245,158,11,0.12); border: 1px solid rgba(245,158,11,0.38); color: #fde68a;
      }
      .gsr-wave-svg { width: 100%; height: auto; display: block; }
      .gsr-wave-legend { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 6px; font-size: 10px; color: #94a3b8; }
      .gsr-wave-legend span { display: inline-flex; align-items: center; gap: 4px; }
      .gsr-wave-legend i { width: 9px; height: 9px; border-radius: 2px; display: inline-block; }
      .gsr-mini-tog {
        background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.15);
        color: #94a3b8; border-radius: 5px; padding: 2px 7px; font-size: 9.5px; font-weight: 800;
        cursor: pointer; text-transform: none;
      }
      .gsr-mini-tog.on { background: rgba(124,58,237,0.3); border-color: #a78bfa; color: #fff; }
      .gsr-clr-lg {
        margin-left: 6px; background: rgba(52,211,153,0.16); border: 1px solid #34d399;
        color: #a7f3d0; border-radius: 5px; padding: 1px 6px; font-size: 9.5px; font-weight: 800; cursor: pointer;
      }

      .gsr-hm-wrap { display: flex; flex-direction: column; gap: 4px; overflow-x: auto; -webkit-overflow-scrolling: touch; }
      .gsr-hm-hdr {
        display: grid; grid-template-columns: 168px minmax(260px, 1fr) 74px; gap: 8px;
        font-size: 9.5px; font-weight: 700; color: #64748b; padding: 0 4px 3px; min-width: 520px;
      }
      .gsr-hm-months { display: grid; grid-template-columns: repeat(12, 1fr); font-size: 9px; }
      .gsr-hm-row {
        display: grid; grid-template-columns: 168px minmax(260px, 1fr) 74px; gap: 8px;
        align-items: center; width: 100%; min-width: 520px;
        background: rgba(255,255,255,0.025); border: 1px solid rgba(255,255,255,0.06);
        border-radius: 7px; padding: 4px 6px; color: #e2e8f0; cursor: pointer; text-align: left;
      }
      .gsr-hm-row:hover { border-color: rgba(167,139,250,0.45); background: rgba(124,58,237,0.10); }
      .gsr-hm-row.selected { border-color: #34d399; background: rgba(16,185,129,0.14); }
      .gsr-hm-lbl { display: flex; align-items: center; gap: 5px; font-size: 10.5px; font-weight: 700; overflow: hidden; }
      .gsr-hm-lbl .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
      .gsr-hm-lbl .cnt { font-size: 9.5px; color: #94a3b8; font-weight: 800; }
      .gsr-cal-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
      .gsr-hm-grid { display: grid; grid-template-columns: repeat(52, 1fr); gap: 1.5px; height: 14px; align-items: stretch; }
      .gsr-hm-cell { border-radius: 2px; display: block; }
      .gsr-hm-cell.now { outline: 1px solid #fbbf24; outline-offset: -0.5px; }
      .gsr-hm-peak { text-align: right; font-size: 9.5px; font-weight: 800; color: #cbd5e1; white-space: nowrap; }
      .gsr-hm-peak.now { color: #34d399; }
      .gsr-hm-peak.prep { color: #fbbf24; }
    `;
    document.head.appendChild(style);
  }

  function applyTabVisibility() {
    const box = document.getElementById("gsrTelemetryModal");
    if (!box) return;
    const skillsBody = box.querySelector(".gsr-modal-body");
    const wavesPane = document.getElementById("gsrSeasonalTabPane");
    const gapPane = document.getElementById("gsrSkillGapTabPane");
    const tabSkills = document.getElementById("gsrMiTabSkills");
    const tabGap = document.getElementById("gsrMiTabSkillGap");
    const tabWaves = document.getElementById("gsrMiTabWaves");

    const showWaves = state.activeTab === "waves";
    const showGap = state.activeTab === "skillgap";
    const showSkills = !showWaves && !showGap;

    if (skillsBody) skillsBody.style.display = showSkills ? "flex" : "none";
    if (wavesPane) wavesPane.classList.toggle("open", showWaves);
    if (gapPane) gapPane.style.display = showGap ? "flex" : "none";
    if (tabSkills) tabSkills.classList.toggle("active", showSkills);
    if (tabGap) tabGap.classList.toggle("active", showGap);
    if (tabWaves) tabWaves.classList.toggle("active", showWaves);

    if (showWaves && wavesPane) {
      loadSeasonalData(false).finally(() => renderWavesPanel(wavesPane));
    }
    if (showGap && gapPane && window.GSRPrepDossier && typeof window.GSRPrepDossier.renderSkillGapPane === "function") {
      window.GSRPrepDossier.renderSkillGapPane(gapPane);
    }
  }

  function enhanceTelemetryModal() {
    const box = document.getElementById("gsrTelemetryModal");
    if (!box) return;
    const hdr = box.querySelector(".gsr-modal-hdr");
    const body = box.querySelector(".gsr-modal-body");
    if (!hdr || !body) return;

    if (!box.querySelector(".gsr-mi-tabbar")) {
      const bar = document.createElement("div");
      bar.className = "gsr-mi-tabbar";
      bar.innerHTML =
        '<button type="button" class="gsr-mi-tab" id="gsrMiTabSkills">Skills, Badges &amp; Salaries</button>' +
        '<button type="button" class="gsr-mi-tab" id="gsrMiTabSkillGap">CV Skill-Gap Roadmap</button>' +
        '<button type="button" class="gsr-mi-tab" id="gsrMiTabWaves">Seasonal Hiring Waves (52w)</button>';
      hdr.insertAdjacentElement("afterend", bar);

      document.getElementById("gsrMiTabSkills").addEventListener("click", () => {
        state.activeTab = "skills";
        applyTabVisibility();
      });
      document.getElementById("gsrMiTabSkillGap").addEventListener("click", () => {
        state.activeTab = "skillgap";
        applyTabVisibility();
      });
      document.getElementById("gsrMiTabWaves").addEventListener("click", () => {
        state.activeTab = "waves";
        applyTabVisibility();
      });
    }

    if (!document.getElementById("gsrSkillGapTabPane")) {
      const gPane = document.createElement("div");
      gPane.id = "gsrSkillGapTabPane";
      gPane.style.cssText = "display:none;flex-direction:column;gap:12px;padding:14px 16px;overflow-y:auto;font-size:12px;";
      box.appendChild(gPane);
    }

    if (!document.getElementById("gsrSeasonalTabPane")) {
      const pane = document.createElement("div");
      pane.id = "gsrSeasonalTabPane";
      box.appendChild(pane);
    }

    applyTabVisibility();
  }

  window.addEventListener("gsr-open-skillgap-tab", () => {
    state.activeTab = "skillgap";
    setTimeout(enhanceTelemetryModal, 60);
  });

  function openSeasonalTab() {
    state.activeTab = "waves";
    if (window.GSRPrepDossier && typeof window.GSRPrepDossier.openTelemetry === "function") {
      window.GSRPrepDossier.openTelemetry();
      setTimeout(enhanceTelemetryModal, 60);
    }
  }

  function init() {
    injectStyles();
    loadSeasonalData(false);

    if (typeof MutationObserver !== "undefined" && !state.observer) {
      state.observer = new MutationObserver(() => {
        const box = document.getElementById("gsrTelemetryModal");
        if (box && !box.querySelector(".gsr-mi-tabbar")) {
          enhanceTelemetryModal();
        }
      });
      state.observer.observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRSeasonalCalendar = {
    open: openSeasonalTab,
    refresh: () => loadSeasonalData(true),
    getData: () => state.data
  };
})();
