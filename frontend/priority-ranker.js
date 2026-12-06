/* ============================================================================
 * Global Scouting Radar -- Composite Apply Priority Ranker & Weighted Sliders
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_apply_priority_v1";

  const PRESETS = {
    balanced: { label: "Balanced",  fit: 35, ppp: 30, fresh: 20, dist: 15 },
    best_fit: { label: "Best Fit",  fit: 60, ppp: 15, fresh: 15, dist: 10 },
    max_net:  { label: "Max Net",   fit: 15, ppp: 60, fresh: 15, dist: 10 },
    local:    { label: "Local",     fit: 25, ppp: 15, fresh: 15, dist: 45 },
    urgent:   { label: "Fresh+Urg", fit: 25, ppp: 15, fresh: 50, dist: 10 }
  };

  const pState = {
    enabled: true,
    expanded: false,
    preset: "balanced",
    weights: { fit: 35, ppp: 30, fresh: 20, dist: 15 }
  };

  function loadPrefs() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && typeof saved === "object") {
        if (typeof saved.enabled === "boolean") pState.enabled = saved.enabled;
        if (typeof saved.expanded === "boolean") pState.expanded = saved.expanded;
        if (typeof saved.preset === "string") pState.preset = saved.preset;
        if (saved.weights && typeof saved.weights === "object") {
          ["fit", "ppp", "fresh", "dist"].forEach((k) => {
            const v = Number(saved.weights[k]);
            if (isFinite(v) && v >= 0 && v <= 100) pState.weights[k] = Math.round(v);
          });
        }
      }
    } catch (_) {}
  }

  function savePrefs() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(pState)); } catch (_) {}
  }

  loadPrefs();

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  function scoreFit(o) {
    const map = window.GSR_STATE && window.GSR_STATE.matchesById instanceof Map ? window.GSR_STATE.matchesById : null;
    if (!map || map.size === 0) return { score: null, available: false, detail: "No CV uploaded" };
    const m = map.get(o.id);
    if (!m || typeof m.fit_score !== "number") return { score: 25, available: true, detail: "Low match" };
    const s = Math.round(clamp(m.fit_score, 0, 100));
    return { score: s, available: true, detail: `${s}% CV fit` };
  }

  function scorePPP(o) {
    if (window.GSRDecision && typeof window.GSRDecision.evaluateJobEconomics === "function") {
      const econ = window.GSRDecision.evaluateJobEconomics(o);
      if (econ && econ.band) {
        if (econ.band.isVolunteer) return { score: 15, available: true, detail: "Volunteer" };
        // Real UK-COL-adjusted net annual pay: GBP 14k -> 15, GBP 56k -> 100
        const realScore = econ.realNetGbp > 0
          ? clamp(((econ.realNetGbp - 14000) / (56000 - 14000)) * 85 + 15, 10, 100)
          : 50;
        // Local arbitrage multiple: 0.65x -> 15, 1.50x -> 100
        const arbScore = econ.vsLocalMultiple && econ.vsLocalMultiple > 0
          ? clamp(((econ.vsLocalMultiple - 0.65) / (1.50 - 0.65)) * 85 + 15, 10, 100)
          : realScore;
        const blended = Math.round(realScore * 0.55 + arbScore * 0.45);
        const multTxt = econ.vsLocalMultiple ? `${econ.vsLocalMultiple.toFixed(2)}x local` : "Est. band";
        return { score: blended, available: true, detail: multTxt };
      }
    }
    if (window.GSRPPP && typeof window.GSRPPP.findRegionAt === "function" && typeof o.lat === "number" && typeof o.lon === "number") {
      const reg = window.GSRPPP.findRegionAt(o.lat, o.lon);
      if (reg && typeof reg.net_ppp_index === "number") {
        const s = Math.round(clamp(((reg.net_ppp_index - 50) / 80) * 85 + 15, 10, 100));
        return { score: s, available: true, detail: `PPP ${reg.net_ppp_index}` };
      }
    }
    return { score: null, available: false, detail: "Pending PPP" };
  }

  function scoreFreshness(o) {
    if (window.GSRUrgency && typeof window.GSRUrgency.getUrgencyInfo === "function") {
      const u = window.GSRUrgency.getUrgencyInfo(o);
      if (u) {
        if (u.isReposted) return { score: 100, available: true, detail: `Reposted (${u.repostCount}x)` };
        const d = u.daysOpen;
        if (u.tier === "new_today" || (d !== null && d < 1)) return { score: 96, available: true, detail: "New today" };
        if (d !== null && d < 7) {
          const s = Math.round(90 - ((d - 1) / 6) * 18);
          return { score: clamp(s, 72, 92), available: true, detail: `${Math.floor(d)}d open` };
        }
        if (d !== null && d < 30) {
          const s = Math.round(68 - ((d - 7) / 23) * 38);
          return { score: clamp(s, 28, 68), available: true, detail: `${Math.floor(d)}d open` };
        }
        if (u.tier === "evergreen" || (d !== null && d >= 30)) {
          return { score: 12, available: true, detail: `Stale (${d !== null ? Math.floor(d) : "30+"}d)` };
        }
      }
    }
    return { score: 50, available: true, detail: "Active" };
  }

  function scoreDistance(o) {
    const wm = String((o && o.workMode) || "").toLowerCase();
    if (wm.includes("remote")) return { score: 92, available: true, detail: "Remote" };
    if (window.GSRCommute && typeof window.GSRCommute.getDistanceInfo === "function") {
      const d = window.GSRCommute.getDistanceInfo(o);
      if (d && typeof d.miles === "number") {
        const mi = d.miles;
        let s;
        if (mi <= 30) s = 100;
        else if (mi <= 60) s = 95 - ((mi - 30) / 30) * 15;
        else if (mi <= 100) s = 80 - ((mi - 60) / 40) * 20;
        else if (mi <= 300) s = 60 - ((mi - 100) / 200) * 25;
        else if (mi <= 1000) s = 35 - ((mi - 300) / 700) * 18;
        else s = 10;
        if (wm.includes("hybrid") && mi <= 150) s = Math.min(100, s + 10);
        return { score: Math.round(clamp(s, 8, 100)), available: true, detail: `${Math.round(mi)} mi` };
      }
    }
    return { score: null, available: false, detail: "No coords" };
  }

  function evaluatePriority(o) {
    if (!o) return null;
    const f = scoreFit(o);
    const p = scorePPP(o);
    const fr = scoreFreshness(o);
    const d = scoreDistance(o);

    const factors = [
      { key: "fit",   label: "CV Fit",    w: pState.weights.fit,   res: f,  color: "#fde68a" },
      { key: "ppp",   label: "After-Tax", w: pState.weights.ppp,   res: p,  color: "#34d399" },
      { key: "fresh", label: "Freshness", w: pState.weights.fresh, res: fr, color: "#67e8f9" },
      { key: "dist",  label: "Proximity", w: pState.weights.dist,  res: d,  color: "#c4b5fd" }
    ];

    let wSum = 0, weighted = 0;
    for (let i = 0; i < factors.length; i++) {
      const it = factors[i];
      if (it.res.available && it.res.score !== null && it.w > 0) {
        wSum += it.w;
        weighted += it.w * it.res.score;
      }
    }
    const total = wSum > 0 ? Math.round(weighted / wSum) : 50;
    return { total, hasCV: f.available, factors };
  }

  function colorForTotal(score) {
    if (score >= 80) return { fg: "#34d399", bg: "rgba(16,185,129,0.2)",  bd: "rgba(52,211,153,0.55)" };
    if (score >= 65) return { fg: "#67e8f9", bg: "rgba(34,211,238,0.16)", bd: "rgba(34,211,238,0.45)" };
    if (score >= 48) return { fg: "#ddd6fe", bg: "rgba(124,58,237,0.2)",  bd: "rgba(124,58,237,0.48)" };
    return { fg: "#fcd34d", bg: "rgba(245,158,11,0.14)", bd: "rgba(245,158,11,0.4)" };
  }

  function applySort(list) {
    if (!pState.enabled || !Array.isArray(list)) return list;
    const scored = list.map((o, idx) => {
      const ev = evaluatePriority(o);
      return { o, idx, score: ev ? ev.total : 0 };
    });
    scored.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
    return scored.map((x) => x.o);
  }

  function renderCardScore(o) {
    if (!pState.enabled || !o) return "";
    const ev = evaluatePriority(o);
    if (!ev) return "";
    const c = colorForTotal(ev.total);
    const tip = ev.factors.map((f) => `${f.label}: ${f.res.available ? f.res.score : "N/A"} (${f.res.detail})`).join(" | ");
    return `<span class="badge gsr-pri-pill" title="Apply Priority ${ev.total}/100 -- ${tip}" style="background:${c.bg};color:${c.fg};border-color:${c.bd}">P ${ev.total}</span>`;
  }

  function renderPopupScore(o) {
    if (!pState.enabled || !o) return "";
    const ev = evaluatePriority(o);
    if (!ev) return "";
    const c = colorForTotal(ev.total);
    const rows = ev.factors.map((f) => {
      const val = f.res.available && f.res.score !== null ? f.res.score : 0;
      const valTxt = f.res.available ? `${val}` : "N/A";
      return `
        <div class="gsr-pri-row">
          <span class="gsr-pri-lbl">${f.label}</span>
          <div class="gsr-pri-track"><div class="gsr-pri-fill" style="width:${Math.max(4, val)}%;background:${f.color};opacity:${f.res.available ? 1 : 0.25}"></div></div>
          <span class="gsr-pri-val">${valTxt}</span>
        </div>`;
    }).join("");

    return `
      <div class="gsr-pri-popup" style="border-color:${c.bd}">
        <div class="gsr-pri-popup-head">
          <span style="color:#e2e8f0;font-weight:800">Apply Priority Score</span>
          <span style="font-weight:900;color:${c.fg}">${ev.total} / 100</span>
        </div>
        ${rows}
      </div>`;
  }

  function triggerRerender() {
    if (typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
  }

  function syncUI() {
    const toggle = document.getElementById("gsrPriToggle");
    const body = document.getElementById("gsrPriBody");
    const chev = document.getElementById("gsrPriChev");
    const cvNote = document.getElementById("gsrPriCvNote");
    if (toggle) toggle.checked = pState.enabled;
    if (body) body.style.display = pState.expanded ? "block" : "none";
    if (chev) chev.textContent = pState.expanded ? "\u25b4" : "\u25be";

    const w = pState.weights;
    const sum = Math.max(1, w.fit + w.ppp + w.fresh + w.dist);
    ["fit", "ppp", "fresh", "dist"].forEach((k) => {
      const inp = document.getElementById(`gsrPriSlider_${k}`);
      const pct = document.getElementById(`gsrPriPct_${k}`);
      if (inp) inp.value = String(w[k]);
      if (pct) pct.textContent = `${Math.round((w[k] / sum) * 100)}%`;
    });

    document.querySelectorAll("[data-pri-preset]").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-pri-preset") === pState.preset);
    });

    if (cvNote) {
      const hasCV = window.GSR_STATE && window.GSR_STATE.matchesById instanceof Map && window.GSR_STATE.matchesById.size > 0;
      cvNote.style.display = hasCV ? "none" : "block";
    }
  }

  function applyPreset(key) {
    const pr = PRESETS[key];
    if (!pr) return;
    pState.preset = key;
    pState.weights = { fit: pr.fit, ppp: pr.ppp, fresh: pr.fresh, dist: pr.dist };
    if (!pState.enabled) pState.enabled = true;
    savePrefs();
    syncUI();
    triggerRerender();
  }

  function injectStyles() {
    if (document.getElementById("gsrPriorityStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrPriorityStyles";
    style.textContent = `
      #gsrPriorityBox { border-bottom: 1px solid rgba(255,255,255,0.08); background: rgba(124,58,237,0.07); }
      .gsr-pri-bar { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 6px 10px; }
      .gsr-pri-title-btn {
        background: none; border: none; color: #e2e8f0; font-size: 10.5px; font-weight: 800;
        text-transform: uppercase; letter-spacing: 0.05em; cursor: pointer;
        display: inline-flex; align-items: center; gap: 5px; padding: 0;
      }
      .gsr-pri-title-btn:hover { color: #fff; }
      .gsr-pri-switch { display: inline-flex; align-items: center; gap: 5px; font-size: 10.5px; font-weight: 700; color: #c4b5fd; cursor: pointer; }
      #gsrPriBody { padding: 4px 10px 9px; }
      .gsr-pri-presets { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 7px; }
      .gsr-pri-pbtn {
        padding: 2px 7px; border-radius: 999px; font-size: 9.8px; font-weight: 700;
        border: 1px solid rgba(255,255,255,0.14); background: rgba(255,255,255,0.04); color: #cbd5e1; cursor: pointer;
      }
      .gsr-pri-pbtn:hover { border-color: rgba(255,255,255,0.34); color: #fff; }
      .gsr-pri-pbtn.active { background: rgba(124,58,237,0.3); border-color: #7c3aed; color: #fff; }
      .gsr-pri-srow { display: grid; grid-template-columns: 78px 1fr 32px; align-items: center; gap: 6px; margin: 4px 0; font-size: 10.5px; color: #cbd5e1; }
      .gsr-pri-srow input[type="range"] { width: 100%; accent-color: #7c3aed; cursor: pointer; height: 4px; }
      .gsr-pri-pct { text-align: right; font-weight: 800; font-size: 10px; color: #f8fafc; }
      .gsr-pri-pill { font-weight: 900; letter-spacing: 0.02em; white-space: nowrap; }
      .gsr-pri-popup { background: rgba(124,58,237,0.09); border: 1px solid; border-radius: 8px; padding: 6px 8px; margin: 6px 0; }
      .gsr-pri-popup-head { display: flex; justify-content: space-between; align-items: center; font-size: 11px; margin-bottom: 4px; }
      .gsr-pri-row { display: grid; grid-template-columns: 58px 1fr 26px; align-items: center; gap: 6px; font-size: 10px; margin: 2px 0; color: #94a3b8; }
      .gsr-pri-track { height: 5px; border-radius: 999px; background: rgba(255,255,255,0.1); overflow: hidden; }
      .gsr-pri-fill { height: 100%; border-radius: 999px; }
      .gsr-pri-val { text-align: right; font-weight: 700; color: #e2e8f0; }
      body.widget-mode #gsrPriorityBox { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function mountPanel() {
    injectStyles();
    if (document.getElementById("gsrPriorityBox")) return;
    const anchor = document.getElementById("gsrUrgencyFilterBar") || document.getElementById("cardsList");
    if (!anchor || !anchor.parentElement) return;

    const box = document.createElement("div");
    box.id = "gsrPriorityBox";
    const presetHtml = Object.keys(PRESETS)
      .map((k) => `<button type="button" class="gsr-pri-pbtn" data-pri-preset="${k}">${PRESETS[k].label}</button>`)
      .join("");

    const slidersHtml = [
      ["fit",   "CV Fit",    "#fde68a"],
      ["ppp",   "After-Tax", "#34d399"],
      ["fresh", "Freshness", "#67e8f9"],
      ["dist",  "Proximity", "#c4b5fd"]
    ].map(([k, lbl, col]) => `
      <div class="gsr-pri-srow">
        <span style="color:${col};font-weight:700">${lbl}</span>
        <input type="range" id="gsrPriSlider_${k}" min="0" max="100" step="5" value="${pState.weights[k]}" />
        <span class="gsr-pri-pct" id="gsrPriPct_${k}">0%</span>
      </div>`).join("");

    box.innerHTML = `
      <div class="gsr-pri-bar">
        <button type="button" class="gsr-pri-title-btn" id="gsrPriExpandBtn" title="Configure Apply Priority weights">
          <span>Apply Priority</span>
          <span id="gsrPriChev">\u25be</span>
        </button>
        <label class="gsr-pri-switch" title="Auto-rank roles by composite Apply Priority score">
          <input type="checkbox" id="gsrPriToggle" />
          <span>Auto-Rank</span>
        </label>
      </div>
      <div id="gsrPriBody">
        <div class="gsr-pri-presets">${presetHtml}</div>
        ${slidersHtml}
        <div id="gsrPriCvNote" style="font-size:9.8px;color:#94a3b8;margin-top:4px;line-height:1.3">
          No CV uploaded yet -- CV Fit weight auto-redistributes across After-Tax, Freshness &amp; Proximity until you score a CV.
        </div>
      </div>`;

    anchor.parentElement.insertBefore(box, anchor);

    document.getElementById("gsrPriExpandBtn").addEventListener("click", () => {
      pState.expanded = !pState.expanded; savePrefs(); syncUI();
    });
    document.getElementById("gsrPriToggle").addEventListener("change", (e) => {
      pState.enabled = !!e.target.checked; savePrefs(); syncUI(); triggerRerender();
    });
    box.querySelectorAll("[data-pri-preset]").forEach((btn) => {
      btn.addEventListener("click", () => applyPreset(btn.getAttribute("data-pri-preset")));
    });
    ["fit", "ppp", "fresh", "dist"].forEach((k) => {
      document.getElementById(`gsrPriSlider_${k}`).addEventListener("input", (e) => {
        pState.weights[k] = Number(e.target.value) || 0;
        pState.preset = "custom";
        if (!pState.enabled) pState.enabled = true;
        savePrefs(); syncUI(); triggerRerender();
      });
    });

    syncUI();
    if (pState.enabled) {
      triggerRerender();
      let tries = 0;
      const poll = setInterval(() => {
        tries++;
        const ready = window.GSRPPP && typeof window.GSRPPP.findRegionAt === "function" && window.GSRPPP.findRegionAt(51.5, -0.1);
        if (ready || tries >= 12) {
          clearInterval(poll);
          if (ready && pState.enabled) triggerRerender();
        }
      }, 450);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountPanel);
  else mountPanel();

  window.GSRPriority = {
    isActive: () => pState.enabled,
    evaluatePriority, applySort, applyPreset,
    refreshUI: syncUI, renderCardScore, renderPopupScore
  };
})();