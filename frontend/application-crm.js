/* ============================================================================
 * Global Scouting Radar -- Application CRM & Pipeline Tracker (localStorage)
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_app_crm_v1";

  const STATUS_META = {
    shortlisted:  { label: "Shortlisted",  short: "Shortlist", color: "#fbbf24", cls: "pin-crm-shortlisted",  zBoost: 240 },
    applied:      { label: "Applied",      short: "Applied",   color: "#38bdf8", cls: "pin-crm-applied",      zBoost: 290 },
    interviewing: { label: "Interviewing", short: "Interview", color: "#22c55e", cls: "pin-crm-interviewing", zBoost: 360 },
    dismissed:    { label: "Dismissed",    short: "Dismiss",   color: "#64748b", cls: "pin-crm-dismissed",    zBoost: -200 }
  };

  const VALID_STATUSES = Object.keys(STATUS_META);

  const crmState = {
    records: {},
    prefs: { hideDismissed: true },
    open: false,
    activeTab: "active",
    sortBy: "stage",
    sortDir: "asc"
  };

  function loadStore() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (raw && typeof raw === "object") {
        if (raw.records && typeof raw.records === "object") crmState.records = raw.records;
        if (raw.prefs && typeof raw.prefs === "object" && typeof raw.prefs.hideDismissed === "boolean") {
          crmState.prefs.hideDismissed = raw.prefs.hideDismissed;
        }
      }
    } catch (_) {}
  }

  function saveStore() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        records: crmState.records,
        prefs: crmState.prefs
      }));
    } catch (_) {}
  }

  loadStore();

  function getAllOpportunities() {
    return window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) ? window.GSR_STATE.opportunities : [];
  }

  function getOppById(id) {
    const all = getAllOpportunities();
    for (let i = 0; i < all.length; i++) if (all[i].id === id) return all[i];
    return null;
  }

  function getMatchFor(id) {
    return window.GSR_STATE && window.GSR_STATE.matchesById instanceof Map ? (window.GSR_STATE.matchesById.get(id) || null) : null;
  }

  function todayIso() { return new Date().toISOString().slice(0, 10); }

  function makeSnapshot(o) {
    if (!o) return {};
    return {
      org: o.org || "", title: o.title || "", competition: o.competition || "",
      location: o.location || "", workMode: o.workMode || "", discipline: o.discipline || "", url: o.url || "",
      lat: typeof o.lat === "number" ? o.lat : null, lon: typeof o.lon === "number" ? o.lon : null,
      detectedTools: (window.GSRStack && typeof window.GSRStack.getLabels === "function") ? window.GSRStack.getLabels(o).tools.join("; ") : "",
      jdLanguage: (window.GSRStack && typeof window.GSRStack.getLabels === "function") ? window.GSRStack.getLabels(o).langDisplay : ""
    };
  }

  function getRecord(id) { return (id && crmState.records[id]) ? crmState.records[id] : null; }

  function getStatus(id) {
    const rec = getRecord(id);
    return rec && VALID_STATUSES.includes(rec.status) ? rec.status : "";
  }

  function refreshMapAndUI() {
    updateTopButtonCount();
    syncPopupControls();
    if (typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
    if (crmState.open) renderModal();
  }

  function setStatus(id, status, toggleOffIfSame) {
    if (!id) return;
    const popupWasOpen = !!document.querySelector(`[data-crm-box="${String(id).replace(/"/g, '\\"')}"]`);
    const existing = getRecord(id);
    if (!status || (toggleOffIfSame && existing && existing.status === status)) {
      delete crmState.records[id];
      saveStore();
      refreshMapAndUI();
      if (popupWasOpen && typeof window.GSR_OPEN_POPUP === "function") {
        setTimeout(() => window.GSR_OPEN_POPUP(id), 20);
      }
      return;
    }
    if (!VALID_STATUSES.includes(status)) return;

    const liveOpp = getOppById(id);
    const snap = liveOpp ? makeSnapshot(liveOpp) : (existing && existing.snapshot) || {};
    const prevDate = (existing && existing.appliedDate) || "";
    const appliedDate = (status === "applied" || status === "interviewing") ? (prevDate || todayIso()) : prevDate;

    crmState.records[id] = {
      id: id,
      status: status,
      updatedAt: new Date().toISOString(),
      appliedDate: appliedDate,
      notes: (existing && existing.notes) || "",
      snapshot: snap
    };
    saveStore();
    refreshMapAndUI();

    const shouldKeepOpen = popupWasOpen && !(status === "dismissed" && crmState.prefs.hideDismissed);
    if (shouldKeepOpen && typeof window.GSR_OPEN_POPUP === "function") {
      setTimeout(() => window.GSR_OPEN_POPUP(id), 20);
    }
  }

  function updateField(id, field, value) {
    const rec = getRecord(id);
    if (!rec) return;
    if (field === "notes") rec.notes = String(value || "");
    else if (field === "appliedDate") rec.appliedDate = String(value || "");
    rec.updatedAt = new Date().toISOString();
    saveStore();
  }

  function setHideDismissed(hide) {
    crmState.prefs.hideDismissed = !!hide;
    saveStore();
    refreshMapAndUI();
  }

  function isHidden(o) {
    if (!o || !o.id) return false;
    return crmState.prefs.hideDismissed && getStatus(o.id) === "dismissed";
  }

  function getPinMeta(o) {
    if (!o || !o.id) return null;
    const st = getStatus(o.id);
    if (!st) return null;
    const meta = STATUS_META[st];
    if (!meta) return null;
    return { status: st, cls: meta.cls, zBoost: meta.zBoost, opacity: st === "dismissed" ? 0.28 : null };
  }

  function escHtml(s) {
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function escJsStr(s) { return String(s || "").replace(/\\/g, "\\\\").replace(/'/g, "\\'"); }

  function renderPopupControls(o) {
    if (!o || !o.id) return "";
    const rec = getRecord(o.id);
    const cur = rec ? rec.status : "";
    const jsId = escJsStr(o.id);
    const safeId = escHtml(o.id);

    const pills = [
      ["shortlisted",  "\u2605 Shortlist"],
      ["applied",      "\u2713 Applied"],
      ["interviewing", "\u25c9 Interview"],
      ["dismissed",    "\u2715 Dismiss"]
    ].map(([st, lbl]) => {
      const active = cur === st;
      return `<button type="button" class="gsr-crm-pill gsr-crm-pill-${st}${active ? " active" : ""}" data-crm-pill="${safeId}" data-crm-st="${st}" onclick="window.GSRCRM && window.GSRCRM.setStatus('${jsId}','${st}',true)">${lbl}</button>`;
    }).join("");

    const noteVal = rec ? escHtml(rec.notes || "") : "";
    const dateVal = rec ? escHtml(rec.appliedDate || "") : "";
    const showDetails = !!cur && cur !== "dismissed";

    return `
      <div class="gsr-crm-popup-box" data-crm-box="${safeId}">
        <div class="gsr-crm-popup-row">${pills}</div>
        ${showDetails ? `
          <div class="gsr-crm-popup-meta">
            <input type="text" class="gsr-crm-note-inp" placeholder="Add note (contact, dossier, next step)..." value="${noteVal}" onchange="window.GSRCRM && window.GSRCRM.updateField('${jsId}','notes',this.value)" />
            <input type="date" class="gsr-crm-date-inp" title="Applied / Target Date" value="${dateVal}" onchange="window.GSRCRM && window.GSRCRM.updateField('${jsId}','appliedDate',this.value)" />
          </div>` : ""}
      </div>`;
  }

  function syncPopupControls() {
    document.querySelectorAll("[data-crm-pill]").forEach((btn) => {
      const id = btn.getAttribute("data-crm-pill");
      const st = btn.getAttribute("data-crm-st");
      btn.classList.toggle("active", getStatus(id) === st);
    });
  }

  function csvCell(v) {
    const s = String(v == null ? "" : v);
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  }

  function exportCSV() {
    const recs = Object.values(crmState.records);
    if (!recs.length) return;
    const order = { interviewing: 0, applied: 1, shortlisted: 2, dismissed: 3 };
    recs.sort((a, b) => (order[a.status] ?? 9) - (order[b.status] ?? 9) || String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")));

    const header = [
      "Status", "Club / Organization", "Role Title", "League", "Location",
      "Listing State", "Applied Date", "Apply Priority", "Priority Breakdown", "CV Fit %", "Est. Monthly Net",
      "MCO Network", "Urgency Tier", "Repost Count", "Club Cadence (90d)", "Distance from Home (mi)", "Commute Zone", "Detected Tools", "JD Language", "Notes", "Last Updated UTC", "Official URL"
    ];
    const rows = [header.map(csvCell).join(",")];

    for (let i = 0; i < recs.length; i++) {
      const rec = recs[i];
      const live = getOppById(rec.id);
      const src = live || rec.snapshot || {};
      const match = getMatchFor(rec.id);
      const mco = window.GSRDecision && src.org ? window.GSRDecision.findMCO(src.org) : null;
      const urg = live && window.GSRUrgency ? window.GSRUrgency.getUrgencyInfo(live) : null;
      const dist = window.GSRCommute && typeof window.GSRCommute.getDistanceInfo === "function" ? window.GSRCommute.getDistanceInfo(live || src) : null;
      const pri = live && window.GSRPriority && typeof window.GSRPriority.evaluatePriority === "function" ? window.GSRPriority.evaluatePriority(live) : null;
      const priBreakdown = pri ? pri.factors.map((f) => `${f.label}:${f.res.available ? f.res.score : "N/A"}`).join(" | ") : "";
      const stk = live && window.GSRStack && typeof window.GSRStack.getLabels === "function" ? window.GSRStack.getLabels(live) : null;
      const detectedToolsTxt = stk ? stk.tools.join("; ") : (src.detectedTools || "");
      const jdLangTxt = stk ? stk.langDisplay : (src.jdLanguage || "");
      let netTxt = "";
      if (live && window.GSRDecision && typeof window.GSRDecision.evaluateJobEconomics === "function") {
        const econ = window.GSRDecision.evaluateJobEconomics(live);
        if (econ && !econ.band.isVolunteer && econ.netMonthlyLocal > 0) netTxt = `${econ.currency} ${Math.round(econ.netMonthlyLocal)}/mo`;
        else if (econ && econ.band.isVolunteer) netTxt = "Volunteer";
      }
      rows.push([
        (STATUS_META[rec.status] && STATUS_META[rec.status].label) || rec.status,
        src.org || "", src.title || "", src.competition || "", src.location || "",
        live ? "Live" : "Closed / Archived", rec.appliedDate || "",
        pri ? pri.total : "", priBreakdown,
        match ? Math.round(match.fit_score) : "", netTxt,
        mco ? mco.name : "Independent",
        urg ? urg.tier : "", urg ? urg.repostCount : "", urg ? urg.cadence90d : "",
        dist ? Number(dist.miles.toFixed(1)) : "", dist ? dist.zone.label : "",
        detectedToolsTxt, jdLangTxt,
        rec.notes || "", rec.updatedAt || "", src.url || ""
      ].map(csvCell).join(","));
    }

    const blob = new Blob(["\uFEFF" + rows.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `scouting-pipeline-${todayIso()}.csv`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function exportJSONBackup() {
    const payload = JSON.stringify({
      exported_utc: new Date().toISOString(), schema: "gsr_app_crm_v1",
      prefs: crmState.prefs, records: crmState.records
    }, null, 2);
    const blob = new Blob([payload], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = `scouting-pipeline-backup-${todayIso()}.json`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function importJSONBackup(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function () {
      try {
        const parsed = JSON.parse(String(reader.result || "{}"));
        const incoming = parsed.records || parsed;
        if (!incoming || typeof incoming !== "object") return;
        let merged = 0;
        Object.keys(incoming).forEach((k) => {
          const r = incoming[k];
          if (r && VALID_STATUSES.includes(r.status)) { crmState.records[k] = r; merged++; }
        });
        if (parsed.prefs && typeof parsed.prefs.hideDismissed === "boolean") {
          crmState.prefs.hideDismissed = parsed.prefs.hideDismissed;
        }
        saveStore();
        refreshMapAndUI();
        const note = document.getElementById("gsrCrmImportMsg");
        if (note) note.textContent = `Imported ${merged} record(s).`;
      } catch (_) {}
    };
    reader.readAsText(file);
  }

  function injectStyles() {
    if (document.getElementById("gsrCrmStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrCrmStyles";
    style.textContent = `
      .pin-crm-shortlisted  { outline: 2.5px dashed #fbbf24; outline-offset: 3px; }
      .pin-crm-applied      { outline: 2.5px solid #38bdf8;  outline-offset: 3px; box-shadow: 0 0 12px rgba(56,189,248,0.55); }
      .pin-crm-interviewing { outline: 3px solid #22c55e;    outline-offset: 3px; box-shadow: 0 0 16px rgba(34,197,94,0.72); }
      .pin-crm-dismissed    { filter: grayscale(0.95); outline: 1.5px dotted rgba(148,163,184,0.65); outline-offset: 2px; }
      #gsrCrmTopBtn.has-active { background: rgba(56,189,248,0.2); border-color: #38bdf8; color: #f0f9ff; box-shadow: 0 0 12px rgba(56,189,248,0.35); }
      .gsr-crm-popup-box { margin: 7px 0 4px; padding: 6px 7px; border-radius: 8px; background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.1); }
      .gsr-crm-popup-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
      .gsr-crm-pill { border: 1px solid rgba(255,255,255,0.14); background: rgba(15,23,42,0.65); color: #94a3b8; border-radius: 6px; padding: 4px 3px; font-size: 9.8px; font-weight: 700; cursor: pointer; text-align: center; white-space: nowrap; }
      .gsr-crm-pill:hover { color: #fff; border-color: rgba(255,255,255,0.35); }
      .gsr-crm-pill-shortlisted.active  { background: rgba(251,191,36,0.22); border-color: #fbbf24; color: #fef3c7; }
      .gsr-crm-pill-applied.active      { background: rgba(56,189,248,0.22); border-color: #38bdf8; color: #e0f2fe; }
      .gsr-crm-pill-interviewing.active { background: rgba(34,197,94,0.24);  border-color: #22c55e; color: #dcfce7; }
      .gsr-crm-pill-dismissed.active    { background: rgba(100,116,139,0.3); border-color: #94a3b8; color: #e2e8f0; }
      .gsr-crm-popup-meta { display: flex; gap: 4px; margin-top: 5px; }
      .gsr-crm-note-inp, .gsr-crm-date-inp { background: #101019; border: 1px solid rgba(255,255,255,0.16); color: #f8fafc; border-radius: 5px; padding: 3px 6px; font-size: 10.5px; outline: none; }
      .gsr-crm-note-inp { flex: 1; min-width: 0; }
      .gsr-crm-date-inp { width: 108px; }
      .gsr-crm-note-inp:focus, .gsr-crm-date-inp:focus { border-color: #7c3aed; }
      #gsrCrmBackdrop { position: fixed; inset: 0; z-index: 1220; background: rgba(5,6,10,0.76); backdrop-filter: blur(6px); display: none; align-items: center; justify-content: center; padding: 18px; }
      #gsrCrmBackdrop.open { display: flex; }
      #gsrCrmModal { width: min(1160px, 96vw); max-height: 88vh; overflow: hidden; display: flex; flex-direction: column; background: #0d0d14; border: 1px solid rgba(56,189,248,0.45); border-radius: 14px; color: #e2e8f0; box-shadow: 0 24px 64px rgba(0,0,0,0.78); }
      .gsr-crm-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 12px 16px; border-bottom: 1px solid rgba(255,255,255,0.1); background: rgba(56,189,248,0.07); }
      .gsr-crm-tabs { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 10px 16px; border-bottom: 1px solid rgba(255,255,255,0.08); }
      .gsr-crm-tab { background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.12); color: #94a3b8; border-radius: 999px; padding: 4px 10px; font-size: 11px; font-weight: 700; cursor: pointer; }
      .gsr-crm-tab.active { background: rgba(124,58,237,0.28); border-color: #7c3aed; color: #fff; }
      .gsr-crm-body { overflow: auto; padding: 12px 16px; }
      .gsr-crm-table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
      .gsr-crm-table th { text-align: left; font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; padding: 7px 8px; border-bottom: 1px solid rgba(255,255,255,0.12); }
      .gsr-crm-sort-th { cursor: pointer; user-select: none; white-space: nowrap; transition: color 0.15s ease; }
      .gsr-crm-sort-th:hover { color: #f8fafc; }
      .gsr-crm-sort-th.active { color: #c4b5fd; }
      .gsr-crm-pri-pill { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 10.5px; font-weight: 900; border: 1px solid; }
      .gsr-crm-table td { padding: 8px; border-bottom: 1px solid rgba(255,255,255,0.07); vertical-align: middle; }
      .gsr-crm-sel { background: #141421; border: 1px solid rgba(255,255,255,0.18); color: #f8fafc; border-radius: 6px; padding: 4px 6px; font-size: 11px; font-weight: 700; }
      .gsr-crm-ring-swatch { display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #1e293b; margin-right: 6px; vertical-align: middle; }
      body.widget-mode #gsrCrmTopBtn, body.widget-mode #gsrCrmBackdrop { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function countByStage() {
    const c = { active: 0, shortlisted: 0, applied: 0, interviewing: 0, dismissed: 0, all: 0 };
    Object.values(crmState.records).forEach((r) => {
      if (!r || !VALID_STATUSES.includes(r.status)) return;
      c[r.status]++; c.all++;
      if (r.status !== "dismissed") c.active++;
    });
    return c;
  }

  function updateTopButtonCount() {
    const btn = document.getElementById("gsrCrmTopBtn");
    if (!btn) return;
    const c = countByStage();
    btn.textContent = `Pipeline (${c.active})`;
    btn.classList.toggle("has-active", c.active > 0);
  }

  function injectLegendRows() {
    const leg = document.querySelector("#legendBox .legend-body");
    if (!leg || document.getElementById("gsrCrmLegendSection")) return;
    const div = document.createElement("div");
    div.id = "gsrCrmLegendSection";
    div.style.cssText = "margin-top:6px;padding-top:6px;border-top:1px solid rgba(255,255,255,0.1);";
    div.innerHTML = `
      <div style="font-size:9.5px;font-weight:800;color:#94a3b8;text-transform:uppercase;letter-spacing:0.04em;margin-bottom:4px;">Pipeline Rings</div>
      <div class="legend-row"><span class="gsr-crm-ring-swatch" style="outline:2px dashed #fbbf24;outline-offset:1px;"></span>Shortlisted</div>
      <div class="legend-row"><span class="gsr-crm-ring-swatch" style="outline:2px solid #38bdf8;outline-offset:1px;"></span>Applied</div>
      <div class="legend-row"><span class="gsr-crm-ring-swatch" style="outline:2px solid #22c55e;outline-offset:1px;"></span>Interviewing</div>
    `;
    leg.appendChild(div);
  }

  function jumpToRole(id) {
    closeModal();
    if (typeof window.GSR_FOCUS_OPP === "function") {
      try { window.GSR_FOCUS_OPP(id); } catch (_) {}
    }
  }

  function getPriorityForOpp(live) {
    if (!live || !window.GSRPriority || typeof window.GSRPriority.evaluatePriority !== "function") return null;
    try { return window.GSRPriority.evaluatePriority(live); } catch (_) { return null; }
  }

  function priorityColors(score) {
    if (score >= 80) return { fg: "#34d399", bg: "rgba(16,185,129,0.2)",  bd: "rgba(52,211,153,0.55)" };
    if (score >= 65) return { fg: "#67e8f9", bg: "rgba(34,211,238,0.16)", bd: "rgba(34,211,238,0.45)" };
    if (score >= 48) return { fg: "#ddd6fe", bg: "rgba(124,58,237,0.2)",  bd: "rgba(124,58,237,0.48)" };
    return { fg: "#fcd34d", bg: "rgba(245,158,11,0.14)", bd: "rgba(245,158,11,0.4)" };
  }

  function toggleModalSort(col) {
    if (crmState.sortBy === col) {
      crmState.sortDir = crmState.sortDir === "desc" ? "asc" : "desc";
    } else {
      crmState.sortBy = col;
      crmState.sortDir = (col === "priority" || col === "fit" || col === "date") ? "desc" : "asc";
    }
    renderModal();
  }

  function renderModal() {
    const tabsEl = document.getElementById("gsrCrmTabs");
    const bodyEl = document.getElementById("gsrCrmBody");
    const hideChk = document.getElementById("gsrCrmHideDismissedChk");
    if (!tabsEl || !bodyEl) return;
    if (hideChk) hideChk.checked = crmState.prefs.hideDismissed;

    const c = countByStage();
    const tabDefs = [
      ["active", `Active (${c.active})`], ["shortlisted", `Shortlisted (${c.shortlisted})`],
      ["applied", `Applied (${c.applied})`], ["interviewing", `Interviewing (${c.interviewing})`],
      ["dismissed", `Dismissed (${c.dismissed})`], ["all", `All (${c.all})`]
    ];
    tabsEl.innerHTML = tabDefs.map(([k, lbl]) =>
      `<button type="button" class="gsr-crm-tab${crmState.activeTab === k ? " active" : ""}" data-crm-tab="${k}">${lbl}</button>`
    ).join("");
    tabsEl.querySelectorAll("[data-crm-tab]").forEach((b) => {
      b.addEventListener("click", () => { crmState.activeTab = b.getAttribute("data-crm-tab"); renderModal(); });
    });

    const order = { interviewing: 0, applied: 1, shortlisted: 2, dismissed: 3 };
    const enrichedList = Object.values(crmState.records).filter((r) => {
      if (!r || !VALID_STATUSES.includes(r.status)) return false;
      if (crmState.activeTab === "all") return true;
      if (crmState.activeTab === "active") return r.status !== "dismissed";
      return r.status === crmState.activeTab;
    }).map((rec) => {
      const live = getOppById(rec.id);
      const match = getMatchFor(rec.id);
      const pri = getPriorityForOpp(live);
      return {
        rec,
        live,
        match,
        pri,
        priVal: pri ? pri.total : -1,
        fitVal: match && typeof match.fit_score === "number" ? match.fit_score : -1
      };
    });

    const dir = crmState.sortDir === "asc" ? 1 : -1;
    enrichedList.sort((a, b) => {
      const tieStage = (order[a.rec.status] ?? 9) - (order[b.rec.status] ?? 9);
      const tieUpd = String(b.rec.updatedAt || "").localeCompare(String(a.rec.updatedAt || ""));
      if (crmState.sortBy === "priority") {
        if (a.priVal === -1 && b.priVal !== -1) return 1;
        if (b.priVal === -1 && a.priVal !== -1) return -1;
        if (a.priVal !== b.priVal) return (a.priVal - b.priVal) * dir;
        return tieStage || tieUpd;
      }
      if (crmState.sortBy === "fit") {
        if (a.fitVal === -1 && b.fitVal !== -1) return 1;
        if (b.fitVal === -1 && a.fitVal !== -1) return -1;
        if (a.fitVal !== b.fitVal) return (a.fitVal - b.fitVal) * dir;
        return (b.priVal - a.priVal) || tieStage;
      }
      if (crmState.sortBy === "date") {
        const da = a.rec.appliedDate || "";
        const db = b.rec.appliedDate || "";
        if (!da && db) return 1;
        if (!db && da) return -1;
        if (da !== db) return da.localeCompare(db) * dir;
        return tieStage || tieUpd;
      }
      if (tieStage !== 0) return tieStage * dir;
      if (a.priVal !== b.priVal) return b.priVal - a.priVal;
      return tieUpd;
    });
    const list = enrichedList;

    if (!list.length) {
      bodyEl.innerHTML = `
        <div style="text-align:center;padding:38px 20px;color:#94a3b8;font-size:13px;">
          <div style="font-size:15px;font-weight:800;color:#fff;margin-bottom:6px">No roles in this pipeline stage yet</div>
          <div>Click any job pin on the map and mark it as <b>Shortlist</b>, <b>Applied</b>, <b>Interview</b>, or <b>Dismiss</b> to track applications and add map ring highlights.</div>
        </div>`;
      return;
    }

    const rowsHtml = list.map(({ rec, live, match, pri }) => {
      const src = live || rec.snapshot || {};
      const jsId = escJsStr(rec.id);
      const meta = STATUS_META[rec.status];
      let priBadge = `<span style="color:#64748b">\u2014</span>`;
      if (pri) {
        const pc = priorityColors(pri.total);
        const tip = escHtml(pri.factors.map((f) => `${f.label}: ${f.res.available ? f.res.score : "N/A"} (${f.res.detail || ""})`).join(" | "));
        priBadge = `<span class="gsr-crm-pri-pill" title="Apply Priority ${pri.total}/100 -- ${tip}" style="color:${pc.fg};background:${pc.bg};border-color:${pc.bd}">P ${pri.total}</span>`;
      }
      const fitBadge = match ? `<span style="color:#fde68a;font-weight:800">${Math.round(match.fit_score)}%</span>` : `<span style="color:#64748b">\u2014</span>`;
      const stateBadge = live
        ? `<button type="button" class="btn" style="padding:2px 7px;font-size:10px" onclick="window.GSRCRM.jumpToRole('${jsId}')">Locate</button>`
        : `<span style="font-size:10px;color:#94a3b8;border:1px solid rgba(255,255,255,0.14);border-radius:4px;padding:1px 5px">Archived</span>`;

      const opts = VALID_STATUSES.map((st) =>
        `<option value="${st}"${rec.status === st ? " selected" : ""}>${STATUS_META[st].label}</option>`
      ).join("") + `<option value="">Remove</option>`;

      return `
        <tr>
          <td style="min-width:210px">
            <div style="font-weight:800;color:#fff">${escHtml(src.title || rec.id)}</div>
            <div style="color:#c4b5fd;font-size:11px;font-weight:700">${escHtml(src.org || "")}</div>
            <div style="color:#94a3b8;font-size:10px">${escHtml(src.competition || "")}${src.location ? ` \u00b7 ${escHtml(src.location)}` : ""}</div>
          </td>
          <td><select class="gsr-crm-sel" style="border-color:${meta.color}" onchange="window.GSRCRM.setStatus('${jsId}',this.value,false)">${opts}</select></td>
          <td style="text-align:center">${priBadge}</td>
          <td style="text-align:center">${fitBadge}</td>
          <td><input type="date" class="gsr-crm-date-inp" value="${escHtml(rec.appliedDate || "")}" onchange="window.GSRCRM.updateField('${jsId}','appliedDate',this.value)" /></td>
          <td style="min-width:210px"><input type="text" class="gsr-crm-note-inp" style="width:100%" placeholder="Recruiter, dossier notes, follow-up..." value="${escHtml(rec.notes || "")}" onchange="window.GSRCRM.updateField('${jsId}','notes',this.value)" /></td>
          <td style="white-space:nowrap">${stateBadge}${src.url ? `<a href="${escHtml(src.url)}" target="_blank" rel="noopener noreferrer" style="margin-left:6px;color:#38bdf8;font-weight:700;text-decoration:none;font-size:11px">Open \u2197</a>` : ""}</td>
        </tr>`;
    }).join("");

    const sortArrow = (col) => crmState.sortBy === col ? (crmState.sortDir === "asc" ? " \u25b2" : " \u25bc") : " \u21c5";
    const sortCls = (col) => `gsr-crm-sort-th${crmState.sortBy === col ? " active" : ""}`;
    bodyEl.innerHTML = `
      <table class="gsr-crm-table">
        <thead>
          <tr>
            <th>Role &amp; Club</th>
            <th class="${sortCls("stage")}" onclick="window.GSRCRM.toggleModalSort('stage')" title="Sort by pipeline stage">Stage${sortArrow("stage")}</th>
            <th class="${sortCls("priority")}" style="text-align:center" onclick="window.GSRCRM.toggleModalSort('priority')" title="Sort by live Apply Priority score">Priority${sortArrow("priority")}</th>
            <th class="${sortCls("fit")}" style="text-align:center" onclick="window.GSRCRM.toggleModalSort('fit')" title="Sort by CV Fit %">CV Fit${sortArrow("fit")}</th>
            <th class="${sortCls("date")}" onclick="window.GSRCRM.toggleModalSort('date')" title="Sort by Applied / Target Date">Date${sortArrow("date")}</th>
            <th>Notes</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>`;
  }

  function openModal() {
    crmState.open = true;
    const bd = document.getElementById("gsrCrmBackdrop");
    if (bd) bd.classList.add("open");
    renderModal();
  }

  function closeModal() {
    crmState.open = false;
    const bd = document.getElementById("gsrCrmBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function mountUI() {
    injectStyles();
    injectLegendRows();

    if (!document.getElementById("gsrCrmTopBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrCrmTopBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.title = "Open Application Pipeline CRM (Shortlisted, Applied, Interviewing, Dismissed)";
      btn.addEventListener("click", () => (crmState.open ? closeModal() : openModal()));
      const anchor = document.getElementById("gsrCompareTopBtn") || document.getElementById("gsrPppBtn") || document.getElementById("gsrHealthBtn");
      if (anchor && anchor.parentElement) anchor.parentElement.insertBefore(btn, anchor);
      else {
        const topbar = document.querySelector(".topbar");
        if (topbar) topbar.appendChild(btn);
      }
      updateTopButtonCount();
    }

    if (!document.getElementById("gsrCrmBackdrop")) {
      const bd = document.createElement("div");
      bd.id = "gsrCrmBackdrop";
      bd.innerHTML = `
        <div id="gsrCrmModal">
          <div class="gsr-crm-head">
            <div style="font-size:14px;font-weight:800;color:#fff">Application Pipeline CRM <span id="gsrCrmImportMsg" style="font-size:11px;font-weight:600;color:#34d399;margin-left:6px"></span></div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <label style="display:flex;align-items:center;gap:5px;font-size:11px;color:#cbd5e1;cursor:pointer">
                <input type="checkbox" id="gsrCrmHideDismissedChk" ${crmState.prefs.hideDismissed ? "checked" : ""} />
                Hide Dismissed on Map
              </label>
              <button type="button" class="btn" id="gsrCrmExportCsvBtn">Export CSV</button>
              <button type="button" class="btn" id="gsrCrmBackupBtn" title="Download JSON backup to sync between Desktop & Browser">Backup JSON</button>
              <button type="button" class="btn" id="gsrCrmRestoreBtn">Restore JSON</button>
              <input type="file" id="gsrCrmRestoreInput" accept=".json,application/json" style="display:none" />
              <button type="button" class="btn" id="gsrCrmCloseBtn">\u00d7</button>
            </div>
          </div>
          <div class="gsr-crm-tabs" id="gsrCrmTabs"></div>
          <div class="gsr-crm-body" id="gsrCrmBody"></div>
        </div>`;
      document.body.appendChild(bd);

      bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
      document.getElementById("gsrCrmCloseBtn").addEventListener("click", closeModal);
      document.getElementById("gsrCrmHideDismissedChk").addEventListener("change", (e) => setHideDismissed(e.target.checked));
      document.getElementById("gsrCrmExportCsvBtn").addEventListener("click", exportCSV);
      document.getElementById("gsrCrmBackupBtn").addEventListener("click", exportJSONBackup);
      document.getElementById("gsrCrmRestoreBtn").addEventListener("click", () => document.getElementById("gsrCrmRestoreInput").click());
      document.getElementById("gsrCrmRestoreInput").addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) { importJSONBackup(e.target.files[0]); e.target.value = ""; }
      });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && crmState.open) closeModal(); });
    }

    if (Object.keys(crmState.records).length && typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountUI);
  else mountUI();

  window.addEventListener("storage", function (ev) {
    if (ev && ev.key === STORAGE_KEY) {
      loadStore();
      if (typeof window.GSR_RENDER_ALL === "function") window.GSR_RENDER_ALL();
    }
  });

  window.GSRCRM = {
    getRecord, getStatus, setStatus, updateField, setHideDismissed,
    isHidden, getPinMeta, renderPopupControls,
    openModal, closeModal, toggleModalSort, jumpToRole, exportCSV, exportJSONBackup
  };
})();