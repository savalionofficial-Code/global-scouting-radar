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

  const OUTREACH_STATUS_META = {
    drafted:     { label: "Drafted",     tone: "neutral" },
    sent:        { label: "Sent",        tone: "accent"  },
    followed_up: { label: "Followed Up", tone: "warn"    },
    replied:     { label: "Replied",     tone: "ok"      },
    call_booked: { label: "Call / Meet", tone: "ok"      },
    closed:      { label: "Closed",      tone: "muted"   }
  };
  const VALID_OUTREACH_STATUSES = Object.keys(OUTREACH_STATUS_META);

  const OUTREACH_CHANNELS = {
    linkedin: "LinkedIn",
    email:    "Direct Email",
    portal:   "Club Portal",
    matchday: "In-Person / Matchday",
    referral: "Warm Intro / Referral"
  };

  const DEFAULT_CV_SLOT_OPTS = [
    { id: "slot_1", label: "S1: General / Hybrid CV" },
    { id: "slot_2", label: "S2: Scouting / Talent ID CV" },
    { id: "slot_3", label: "S3: Video Analysis CV" },
    { id: "slot_4", label: "S4: Data / Quantitative CV" },
    { id: "slot_5", label: "S5: Custom / Emerging Track CV" }
  ];

  const crmState = {
    records: {},
    outreach: [],
    prefs: { hideDismissed: true },
    open: false,
    activeTab: "active",
    sortBy: "stage",
    sortDir: "asc",
    outreachFilter: "all",
    outreachSearch: "",
    outreachFormOpen: false,
    outreachEditId: "",
    outreachPrefill: null,
    openTemplateId: "",
    confirmDeleteOutreachId: ""
  };

  function loadStore() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (raw && typeof raw === "object") {
        if (raw.records && typeof raw.records === "object") crmState.records = raw.records;
        if (Array.isArray(raw.outreach)) crmState.outreach = raw.outreach;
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
        outreach: crmState.outreach,
        prefs: crmState.prefs
      }));
    } catch (_) {}
    try {
      if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.notify_crm_updated === "function") {
        window.pywebview.api.notify_crm_updated("main");
      }
      if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.sync_outreach_schedule === "function") {
        window.pywebview.api.sync_outreach_schedule(crmState.outreach || []);
      }
    } catch (_) {}
    try {
      window.dispatchEvent(new CustomEvent("gsr-crm-updated", {
        detail: {
          recordsCount: Object.keys(crmState.records || {}).length,
          outreachCount: (crmState.outreach || []).length,
          dueCount: countDueOutreach().totalDue
        }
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
    syncTopBtnDueBadge();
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
      cvSlotId: (existing && existing.cvSlotId) || "",
      cvFitPct: (existing && existing.cvFitPct != null) ? existing.cvFitPct : null,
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

  function renderModalCore() {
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
                    <td><select class="gsr-crm-sel gsr-crm-slot-sel" title="CV Vault slot submitted" onchange="window.GSRCRM.updateField('${jsId}','cvSlotId',this.value)">${buildCvSlotOptionsHtml(rec.cvSlotId || "")}</select></td>
          <td><input type="date" class="gsr-crm-date-inp" value="${escHtml(rec.appliedDate || "")}" onchange="window.GSRCRM.updateField('${jsId}','appliedDate',this.value)" /></td>
          <td style="min-width:185px"><input type="text" class="gsr-crm-note-inp" style="width:100%" placeholder="Recruiter, dossier notes, follow-up..." value="${escHtml(rec.notes || "")}" onchange="window.GSRCRM.updateField('${jsId}','notes',this.value)" /></td>
          <td style="white-space:nowrap">${stateBadge}<button type="button" class="btn gsr-crm-out-mini" style="margin-left:5px;padding:2px 7px;font-size:10px" onclick="window.GSRCRM.openOutreachForRole('${jsId}')" title="Log or view Hiring-Manager Outreach for this role">+ Outreach${getOutreachForRole(rec.id, src.org).length ? (" (" + getOutreachForRole(rec.id, src.org).length + ")") : ""}</button>${src.url ? `<a href="${escHtml(src.url)}" target="_blank" rel="noopener noreferrer" style="margin-left:6px;color:var(--gsr-accent,#c4b5fd);font-size:10.5px;font-weight:700;text-decoration:none">Apply ↗</a>` : ""}</td>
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
            <th>CV Slot</th>
            <th class="${sortCls("date")}" onclick="window.GSRCRM.toggleModalSort('date')" title="Sort by Applied / Target Date">Date${sortArrow("date")}</th>
            <th>Notes</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>`;
  }

  function renderModal() {
    renderModalCore();
    mountOutreachTabAndView();
  }

  // =========================================================================
  // Hiring-Manager & Scout Outreach Tracker (Follow-Up Cadence + CV Attribution)
  // =========================================================================

  function addDaysIso(baseIso, days) {
    const d = baseIso ? new Date(baseIso + "T12:00:00Z") : new Date();
    if (isNaN(d.getTime())) return todayIso();
    d.setUTCDate(d.getUTCDate() + Number(days || 0));
    return d.toISOString().slice(0, 10);
  }

  function daysBetweenIso(fromIso, toIso) {
    if (!fromIso || !toIso) return null;
    const a = new Date(fromIso + "T12:00:00Z").getTime();
    const b = new Date(toIso + "T12:00:00Z").getTime();
    if (isNaN(a) || isNaN(b)) return null;
    return Math.round((b - a) / 86400000);
  }

  function getCvSlotOptions() {
    const v = window.GSRCVVault && typeof window.GSRCVVault.getVaultState === "function"
      ? window.GSRCVVault.getVaultState()
      : null;
    if (v && Array.isArray(v.slots) && v.slots.length) {
      return v.slots.map((sl) => ({
        id: sl.slot_id,
        label: "S" + sl.order + ": " + String(sl.display_name || sl.slot_id) + (sl.real && sl.real.loaded ? "" : " (Empty)")
      }));
    }
    return DEFAULT_CV_SLOT_OPTS;
  }

  function getCvSlotLabel(slotId) {
    if (!slotId) return "";
    const opts = getCvSlotOptions();
    const hit = opts.find((o) => o.id === slotId);
    return hit ? hit.label.replace(/\s*\(Empty\)$/, "") : slotId;
  }

  function buildCvSlotOptionsHtml(selectedId) {
    const opts = getCvSlotOptions();
    let html = '<option value="">-- Unassigned --</option>';
    opts.forEach((o) => {
      const sel = o.id === selectedId ? " selected" : "";
      html += '<option value="' + escHtml(o.id) + '"' + sel + ">" + escHtml(o.label) + "</option>";
    });
    return html;
  }

  function isOutreachTerminal(st) {
    return st === "replied" || st === "call_booked" || st === "closed";
  }

  function getFollowUpState(item) {
    if (!item || isOutreachTerminal(item.status)) {
      return { kind: "done", label: (OUTREACH_STATUS_META[item && item.status] || {}).label || "Done", days: null };
    }
    if (!item.nextFollowUpDate) {
      return { kind: "none", label: "No date", days: null };
    }
    const diff = daysBetweenIso(todayIso(), item.nextFollowUpDate);
    if (diff == null) return { kind: "none", label: "No date", days: null };
    if (diff < 0) return { kind: "overdue", label: "Overdue " + Math.abs(diff) + "d", days: diff };
    if (diff === 0) return { kind: "today", label: "Due Today", days: 0 };
    return { kind: "upcoming", label: "In " + diff + "d (" + item.nextFollowUpDate + ")", days: diff };
  }

  function countDueOutreach() {
    let overdue = 0;
    let dueToday = 0;
    let replied = 0;
    (crmState.outreach || []).forEach((it) => {
      if (it.status === "replied" || it.status === "call_booked") replied++;
      const fs = getFollowUpState(it);
      if (fs.kind === "overdue") overdue++;
      else if (fs.kind === "today") dueToday++;
    });
    return { overdue, dueToday, totalDue: overdue + dueToday, replied, total: (crmState.outreach || []).length };
  }

  function getOutreachList() {
    return (crmState.outreach || []).slice();
  }

  function getOutreachForRole(roleId, orgName) {
    const rid = String(roleId || "").trim();
    const orgLc = String(orgName || "").trim().toLowerCase();
    return (crmState.outreach || []).filter((it) => {
      if (rid && it.roleId && String(it.roleId) === rid) return true;
      if (orgLc && it.org && String(it.org).trim().toLowerCase() === orgLc) return true;
      return false;
    });
  }

  function saveOutreachEntry(payload) {
    const p = payload || {};
    const org = String(p.org || "").trim();
    const contactName = String(p.contactName || "").trim();
    if (!org && !contactName) return null;

    const status = VALID_OUTREACH_STATUSES.includes(p.status) ? p.status : "drafted";
    const channel = OUTREACH_CHANNELS[p.channel] ? p.channel : "linkedin";
    const slotId = String(p.cvSlotId || "").trim();
    const nowIso = new Date().toISOString();
    const id = String(p.id || "").trim() || ("out_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 6));

    const entry = {
      id: id,
      contactName: contactName || "Hiring Manager / Recruitment",
      contactTitle: String(p.contactTitle || "").trim(),
      org: org || "Club",
      roleId: String(p.roleId || "").trim(),
      roleTitle: String(p.roleTitle || "").trim(),
      channel: channel,
      contactUrl: String(p.contactUrl || "").trim(),
      status: status,
      cvSlotId: slotId,
      cvSlotLabel: slotId ? getCvSlotLabel(slotId) : "",
      cvFitPct: (p.cvFitPct !== "" && p.cvFitPct != null && !isNaN(Number(p.cvFitPct))) ? Number(p.cvFitPct) : null,
      lastTouchDate: String(p.lastTouchDate || "").trim() || (status !== "drafted" ? todayIso() : ""),
      nextFollowUpDate: String(p.nextFollowUpDate || "").trim(),
      notes: String(p.notes || "").trim(),
      updatedAt: nowIso
    };

    const idx = crmState.outreach.findIndex((x) => x.id === id);
    if (idx >= 0) crmState.outreach[idx] = entry;
    else crmState.outreach.unshift(entry);

    if (entry.roleId && entry.cvSlotId && crmState.records[entry.roleId] && !crmState.records[entry.roleId].cvSlotId) {
      crmState.records[entry.roleId].cvSlotId = entry.cvSlotId;
    }

    saveStore();
    refreshMapAndUI();
    return entry;
  }

  function updateOutreachField(id, patch) {
    const idx = crmState.outreach.findIndex((x) => x.id === id);
    if (idx < 0) return null;
    const next = Object.assign({}, crmState.outreach[idx], patch || {}, { updatedAt: new Date().toISOString() });
    if (patch && "cvSlotId" in patch) {
      next.cvSlotLabel = next.cvSlotId ? getCvSlotLabel(next.cvSlotId) : "";
    }
    crmState.outreach[idx] = next;
    saveStore();
    refreshMapAndUI();
    return next;
  }

  function deleteOutreachEntry(id) {
    crmState.outreach = crmState.outreach.filter((x) => x.id !== id);
    if (crmState.openTemplateId === id) crmState.openTemplateId = "";
    if (crmState.outreachEditId === id) {
      crmState.outreachEditId = "";
      crmState.outreachFormOpen = false;
    }
    crmState.confirmDeleteOutreachId = "";
    saveStore();
    refreshMapAndUI();
  }

  function buildOutreachTemplates(item) {
    const fullName = String(item.contactName || "").trim();
    const firstName = (fullName && !/^(hiring|recruitment|team)/i.test(fullName))
      ? fullName.split(/\s+/)[0]
      : "there";
    const org = item.org || "your club";
    const role = item.roleTitle || "your football recruitment & analysis department";
    const slotDesc = item.cvSlotLabel
      ? item.cvSlotLabel.replace(/^S\d+:\s*/i, "").replace(/\s*CV$/i, "")
      : "football scouting and analysis";
    const lastDate = item.lastTouchDate || "earlier this week";

    const linkedinNote =
      "Hi " + firstName + ", I recently applied for the " + role + " position at " + org +
      " (background in " + slotDesc + "). Would love to connect and follow the department's work.";

    const directEmail =
      "Subject: " + role + " -- " + org + "\n\n" +
      "Hi " + firstName + ",\n\n" +
      "I recently submitted my application for the " + role + " opening at " + org +
      " and wanted to introduce myself briefly. My work focuses on " + slotDesc +
      ", and I would be glad to share a concise sample dossier or answer any questions ahead of shortlisting.\n\n" +
      "Best regards,";

    const followUp =
      "Hi " + firstName + ",\n\n" +
      "Following up briefly on my note from " + lastDate + " regarding the " + role + " role at " + org +
      ". Still very keen on the opportunity -- happy to send across any extra details or work samples if helpful.\n\n" +
      "Best regards,";

    return [
      { key: "linkedin", title: "LinkedIn Connect (" + linkedinNote.length + "/300 chars)", text: linkedinNote },
      { key: "email", title: "Direct Email / InMail Intro", text: directEmail },
      { key: "followup", title: "7-Day Polite Follow-Up Nudge", text: followUp }
    ];
  }

  function exportOutreachCSV() {
    const header = [
      "Contact Name", "Title", "Club / Org", "Linked Role", "Channel",
      "Status", "CV Vault Slot", "CV Fit %", "Last Touch", "Next Follow-Up",
      "Follow-Up Status", "Contact Link / Email", "Notes"
    ];
    const rows = (crmState.outreach || []).map((it) => [
      it.contactName, it.contactTitle, it.org, it.roleTitle,
      OUTREACH_CHANNELS[it.channel] || it.channel,
      (OUTREACH_STATUS_META[it.status] || {}).label || it.status,
      it.cvSlotLabel || it.cvSlotId || "",
      it.cvFitPct != null ? (it.cvFitPct + "%") : "",
      it.lastTouchDate || "", it.nextFollowUpDate || "",
      getFollowUpState(it).label,
      it.contactUrl || "", it.notes || ""
    ]);
    const csv = [header].concat(rows).map((r) => r.map(csvCell).join(",")).join("\r\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "gsr-outreach-contacts-" + todayIso() + ".csv";
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 250);
  }

  function copyOutreachText(str, btnEl, markSentId) {
    const finish = (ok) => {
      if (btnEl) {
        const orig = btnEl.textContent;
        btnEl.textContent = ok ? (markSentId ? "Copied & Logged!" : "Copied!") : "Copy Failed";
        setTimeout(() => { if (btnEl) btnEl.textContent = orig; }, 1600);
      }
      if (ok && markSentId) {
        const cur = crmState.outreach.find((x) => x.id === markSentId);
        if (cur) {
          const nextSt = cur.status === "drafted" ? "sent" : (cur.status === "sent" ? "followed_up" : cur.status);
          updateOutreachField(markSentId, {
            status: nextSt,
            lastTouchDate: todayIso(),
            nextFollowUpDate: addDaysIso(todayIso(), 7)
          });
        }
      }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(str).then(() => finish(true)).catch(() => finish(false));
    } else {
      try {
        const ta = document.createElement("textarea");
        ta.value = str;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
        finish(true);
      } catch (_) {
        finish(false);
      }
    }
  }

  function syncTopBtnDueBadge() {
    const btn = document.getElementById("gsrCrmTopBtn");
    if (!btn) return;
    const due = countDueOutreach();
    const existing = btn.querySelector(".gsr-crm-due-dot");
    if (existing) existing.remove();
    if (due.totalDue > 0) {
      const sp = document.createElement("span");
      sp.className = "gsr-crm-due-dot" + (due.overdue > 0 ? " overdue" : "");
      sp.textContent = due.totalDue + " Due";
      btn.appendChild(sp);
    }
  }

  function injectOutreachStyles() {
    if (document.getElementById("gsrOutreachCrmStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrOutreachCrmStyles";
    st.textContent = `
      #gsrCrmModal {
        background-color: var(--gsr-bg-modal, #110e1f) !important;
        color: var(--gsr-text-primary, #f8fafc) !important;
        border-color: var(--gsr-border-strong, rgba(167,139,250,0.45)) !important;
      }
      #gsrCrmModal .gsr-crm-head {
        background: var(--gsr-bg-elevated, #151226) !important;
        border-bottom-color: var(--gsr-border-subtle, rgba(255,255,255,0.1)) !important;
        color: var(--gsr-text-primary, #f8fafc) !important;
      }
      #gsrCrmModal .gsr-crm-tabs {
        background: var(--gsr-bg-surface, #141720) !important;
        border-bottom-color: var(--gsr-border-subtle, rgba(255,255,255,0.1)) !important;
      }
      #gsrCrmModal .gsr-crm-tab {
        color: var(--gsr-text-secondary, #cbd5e1) !important;
        background: var(--gsr-pill-bg, rgba(255,255,255,0.05)) !important;
        border-color: var(--gsr-pill-border, rgba(255,255,255,0.14)) !important;
      }
      #gsrCrmModal .gsr-crm-tab.active {
        background: linear-gradient(135deg, var(--gsr-accent, #7c3aed), var(--gsr-accent-2, #5b21b6)) !important;
        border-color: var(--gsr-accent-border, #a78bfa) !important;
        color: var(--gsr-accent-on-fill, #ffffff) !important;
      }
      #gsrCrmModal .gsr-crm-table th {
        color: var(--gsr-text-muted, #94a3b8) !important;
        border-bottom-color: var(--gsr-border-subtle, rgba(255,255,255,0.12)) !important;
      }
      #gsrCrmModal .gsr-crm-table td {
        color: var(--gsr-text-primary, #f8fafc) !important;
        border-bottom-color: var(--gsr-border-subtle, rgba(255,255,255,0.08)) !important;
      }
      #gsrCrmModal .gsr-crm-sel,
      #gsrCrmModal .gsr-crm-date-inp,
      #gsrCrmModal .gsr-crm-note-inp,
      .gsr-out-input,
      .gsr-out-select,
      .gsr-out-textarea {
        background: var(--gsr-bg-input, #0a0814) !important;
        color: var(--gsr-text-primary, #f8fafc) !important;
        border: 1px solid var(--gsr-border-subtle, rgba(255,255,255,0.18)) !important;
        border-radius: var(--gsr-radius-btn, 7px);
      }
      .gsr-crm-slot-sel { max-width: 155px; font-size: 10.5px; }

      .gsr-crm-due-dot {
        display: inline-block; margin-left: 5px; padding: 1px 6px; border-radius: 999px;
        font-size: 9.5px; font-weight: 800;
        background: var(--gsr-warn-bg); border: 1px solid var(--gsr-warn-border); color: var(--gsr-warn-text);
      }
      .gsr-crm-due-dot.overdue {
        background: var(--gsr-gap-bg); border: 1px solid var(--gsr-gap-border); color: var(--gsr-gap-text);
      }

      .gsr-out-wrap { display: flex; flex-direction: column; gap: 11px; }
      .gsr-out-kpis {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: 8px;
      }
      .gsr-out-kpi {
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-border-subtle);
        border-radius: var(--gsr-radius-card, 10px); padding: 8px 10px;
      }
      .gsr-out-kpi .k { font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--gsr-text-muted); }
      .gsr-out-kpi .v { font-size: 15px; font-weight: 800; color: var(--gsr-text-primary); margin-top: 2px; }

      .gsr-out-bar {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
      }
      .gsr-out-filters { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
      .gsr-out-fbtn {
        padding: 4px 9px; border-radius: 999px; font-size: 10.5px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-pill-border); background: var(--gsr-pill-bg); color: var(--gsr-text-secondary);
      }
      .gsr-out-fbtn.active {
        background: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }

      .gsr-out-form {
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-accent-border);
        border-radius: var(--gsr-radius-card, 11px); padding: 12px;
        display: flex; flex-direction: column; gap: 9px;
      }
      .gsr-out-fgrid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px;
      }
      .gsr-out-field { display: flex; flex-direction: column; gap: 3px; }
      .gsr-out-field label {
        font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em;
        color: var(--gsr-text-muted);
      }
      .gsr-out-input, .gsr-out-select, .gsr-out-textarea {
        width: 100%; box-sizing: border-box; padding: 6px 8px; font-size: 11.5px; font-family: inherit;
      }
      .gsr-out-cadence-row { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }

      .gsr-out-list { display: flex; flex-direction: column; gap: 8px; }
      .gsr-out-card {
        background: var(--gsr-bg-surface); background-image: var(--gsr-card-highlight);
        border: 1px solid var(--gsr-border-subtle); border-radius: var(--gsr-radius-card, 10px);
        padding: 10px 12px; display: flex; flex-direction: column; gap: 7px;
      }
      .gsr-out-card.overdue { border-color: var(--gsr-gap-border); }
      .gsr-out-card.today { border-color: var(--gsr-warn-border); }
      .gsr-out-card-top {
        display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between; gap: 8px;
      }
      .gsr-out-who { font-size: 13px; font-weight: 800; color: var(--gsr-text-primary); }
      .gsr-out-sub { font-size: 11px; color: var(--gsr-text-secondary); margin-top: 2px; }
      .gsr-out-badges { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
      .gsr-out-pill {
        font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 999px; white-space: nowrap;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border); color: var(--gsr-pill-text);
      }
      .gsr-out-pill.ok { background: var(--gsr-ok-bg); border-color: var(--gsr-ok-border); color: var(--gsr-ok-text); }
      .gsr-out-pill.warn { background: var(--gsr-warn-bg); border-color: var(--gsr-warn-border); color: var(--gsr-warn-text); }
      .gsr-out-pill.gap { background: var(--gsr-gap-bg); border-color: var(--gsr-gap-border); color: var(--gsr-gap-text); }
      .gsr-out-pill.accent { background: var(--gsr-accent-soft); border-color: var(--gsr-accent-border); color: var(--gsr-text-primary); }
      .gsr-out-pill.leak { background: var(--gsr-leak-bg); border-color: var(--gsr-leak-border); color: var(--gsr-leak-text); }

      .gsr-out-acts { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
      .gsr-out-btn {
        padding: 4px 8px; border-radius: var(--gsr-radius-btn, 6px); font-size: 10.5px; font-weight: 800;
        cursor: pointer; border: 1px solid var(--gsr-pill-border); background: var(--gsr-pill-bg);
        color: var(--gsr-text-primary); white-space: nowrap;
      }
      .gsr-out-btn:hover { border-color: var(--gsr-accent-border); }
      .gsr-out-btn.primary {
        background: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }
      .gsr-out-btn.ok { background: var(--gsr-ok-bg); border-color: var(--gsr-ok-border); color: var(--gsr-ok-text); }
      .gsr-out-btn.danger { background: var(--gsr-gap-bg); border-color: var(--gsr-gap-border); color: var(--gsr-gap-text); }

      .gsr-out-tpls {
        background: var(--gsr-bg-elevated); border: 1px solid var(--gsr-border-subtle);
        border-radius: 8px; padding: 9px; display: flex; flex-direction: column; gap: 8px;
      }
      .gsr-out-tpl-box {
        background: var(--gsr-bg-input); border: 1px solid var(--gsr-border-subtle);
        border-radius: 7px; padding: 8px; display: flex; flex-direction: column; gap: 5px;
      }
      .gsr-out-tpl-pre {
        white-space: pre-wrap; font-family: inherit; font-size: 11px; line-height: 1.45;
        color: var(--gsr-text-primary); margin: 0;
      }
      .gsr-out-attr-strip {
        display: flex; flex-wrap: wrap; gap: 5px; align-items: center; font-size: 10.5px;
        color: var(--gsr-text-secondary);
      }
    `;
    document.head.appendChild(st);
  }

  function renderOutreachFormHtml() {
    const editing = crmState.outreachEditId
      ? crmState.outreach.find((x) => x.id === crmState.outreachEditId)
      : null;
    const pre = editing || crmState.outreachPrefill || {};
    const liveOpps = getAllOpportunities();
    const roleOptions = '<option value="">-- Speculative / Cold Club Outreach --</option>' +
      liveOpps.map((o) => {
        const sel = (pre.roleId && o.id === pre.roleId) ? " selected" : "";
        return '<option value="' + escHtml(o.id) + '" data-org="' + escHtml(o.org || "") + '" data-title="' + escHtml(o.title || "") + '"' + sel + ">" +
          escHtml((o.org || "Club") + " -- " + (o.title || "Role")) + "</option>";
      }).join("");

    const chOpts = Object.keys(OUTREACH_CHANNELS).map((k) =>
      '<option value="' + k + '"' + ((pre.channel || "linkedin") === k ? " selected" : "") + ">" + escHtml(OUTREACH_CHANNELS[k]) + "</option>"
    ).join("");

    const stOpts = VALID_OUTREACH_STATUSES.map((k) =>
      '<option value="' + k + '"' + ((pre.status || "sent") === k ? " selected" : "") + ">" + escHtml(OUTREACH_STATUS_META[k].label) + "</option>"
    ).join("");

    const defaultFollowUp = pre.nextFollowUpDate || addDaysIso(todayIso(), 7);

    return (
      '<form class="gsr-out-form" id="gsrOutreachForm">' +
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px">' +
          '<div style="font-size:12.5px;font-weight:800;color:var(--gsr-text-primary)">' + (editing ? "Edit Outreach Contact" : "Log Hiring-Manager / Club Outreach") + "</div>" +
          '<button type="button" class="gsr-out-btn" id="gsrOutCancelFormBtn">Cancel</button>' +
        "</div>" +
        '<div class="gsr-out-fgrid">' +
          '<div class="gsr-out-field"><label>Contact Name</label><input class="gsr-out-input" id="gsrOutName" value="' + escHtml(pre.contactName || "") + '" placeholder="e.g. Head of Recruitment / Lead Analyst" required /></div>' +
          '<div class="gsr-out-field"><label>Contact Role / Title</label><input class="gsr-out-input" id="gsrOutTitle" value="' + escHtml(pre.contactTitle || "") + '" placeholder="e.g. Head of Recruitment" /></div>' +
          '<div class="gsr-out-field"><label>Club / Organization</label><input class="gsr-out-input" id="gsrOutOrg" value="' + escHtml(pre.org || "") + '" placeholder="e.g. Sheffield Wednesday" required /></div>' +
          '<div class="gsr-out-field"><label>Linked Live Role (Optional)</label><select class="gsr-out-select" id="gsrOutRoleId">' + roleOptions + "</select></div>" +
          '<div class="gsr-out-field"><label>Role Title</label><input class="gsr-out-input" id="gsrOutRoleTitle" value="' + escHtml(pre.roleTitle || "") + '" placeholder="e.g. Senior Academy Analyst" /></div>' +
          '<div class="gsr-out-field"><label>Channel</label><select class="gsr-out-select" id="gsrOutChannel">' + chOpts + "</select></div>" +
          '<div class="gsr-out-field"><label>Status</label><select class="gsr-out-select" id="gsrOutStatus">' + stOpts + "</select></div>" +
          '<div class="gsr-out-field"><label>CV Vault Slot Used</label><select class="gsr-out-select" id="gsrOutCvSlot">' + buildCvSlotOptionsHtml(pre.cvSlotId || "") + "</select></div>" +
          '<div class="gsr-out-field"><label>Recorded CV Fit % (Optional)</label><input type="number" min="0" max="100" class="gsr-out-input" id="gsrOutFitPct" value="' + escHtml(pre.cvFitPct != null ? pre.cvFitPct : "") + '" placeholder="e.g. 82" /></div>' +
          '<div class="gsr-out-field"><label>LinkedIn URL / Email</label><input class="gsr-out-input" id="gsrOutUrl" value="' + escHtml(pre.contactUrl || "") + '" placeholder="https://linkedin.com/in/... or name@club.com" /></div>' +
          '<div class="gsr-out-field"><label>Last Contact Date</label><input type="date" class="gsr-out-input" id="gsrOutLastDate" value="' + escHtml(pre.lastTouchDate || todayIso()) + '" /></div>' +
          '<div class="gsr-out-field"><label>Next Follow-Up Date</label><input type="date" class="gsr-out-input" id="gsrOutNextDate" value="' + escHtml(defaultFollowUp) + '" /></div>' +
        "</div>" +
        '<div class="gsr-out-cadence-row">' +
          '<span style="font-size:10.5px;font-weight:700;color:var(--gsr-text-muted)">Quick Cadence:</span>' +
          '<button type="button" class="gsr-out-btn" data-out-cadence="3">+3 Days</button>' +
          '<button type="button" class="gsr-out-btn" data-out-cadence="7">+7 Days</button>' +
          '<button type="button" class="gsr-out-btn" data-out-cadence="14">+14 Days</button>' +
          '<button type="button" class="gsr-out-btn" data-out-cadence="0">Clear Date</button>' +
        "</div>" +
        '<div class="gsr-out-field"><label>Notes &amp; Touchpoint Context</label><textarea rows="2" class="gsr-out-textarea" id="gsrOutNotes" placeholder="Key angle, mutual connection, dossier shared, response summary...">' + escHtml(pre.notes || "") + "</textarea></div>" +
        '<div style="display:flex;gap:7px;justify-content:flex-end">' +
          '<button type="submit" class="gsr-out-btn primary">' + (editing ? "Save Contact Changes" : "Save Outreach Contact") + "</button>" +
        "</div>" +
      "</form>"
    );
  }

  function renderOutreachView(bodyEl) {
    const due = countDueOutreach();
    const all = crmState.outreach || [];

    const slotStats = {};
    all.forEach((it) => {
      if (!it.cvSlotId) return;
      const s = slotStats[it.cvSlotId] || { label: it.cvSlotLabel || getCvSlotLabel(it.cvSlotId), total: 0, replies: 0 };
      s.total++;
      if (it.status === "replied" || it.status === "call_booked") s.replies++;
      slotStats[it.cvSlotId] = s;
    });
    const slotSummaryHtml = Object.keys(slotStats).length
      ? '<div class="gsr-out-attr-strip"><b>CV Slot Attribution:</b> ' +
        Object.keys(slotStats).map((k) => {
          const s = slotStats[k];
          return '<span class="gsr-out-pill accent">' + escHtml(s.label) + ": " + s.total + " sent" + (s.replies ? (" \u00b7 " + s.replies + " replied") : "") + "</span>";
        }).join("") +
        "</div>"
      : "";

    const q = String(crmState.outreachSearch || "").trim().toLowerCase();
    const filtered = all.filter((it) => {
      const fs = getFollowUpState(it);
      if (crmState.outreachFilter === "due" && fs.kind !== "overdue" && fs.kind !== "today") return false;
      if (crmState.outreachFilter === "waiting" && (it.status !== "sent" && it.status !== "followed_up")) return false;
      if (crmState.outreachFilter === "replied" && (it.status !== "replied" && it.status !== "call_booked")) return false;
      if (q) {
        const hay = [it.contactName, it.contactTitle, it.org, it.roleTitle, it.notes, it.cvSlotLabel].join(" ").toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    }).sort((a, b) => {
      const rank = (x) => {
        const k = getFollowUpState(x).kind;
        if (k === "overdue") return 0;
        if (k === "today") return 1;
        if (k === "upcoming") return 2;
        if (k === "none") return 3;
        return 4;
      };
      const ra = rank(a);
      const rb = rank(b);
      if (ra !== rb) return ra - rb;
      return String(a.nextFollowUpDate || "9999").localeCompare(String(b.nextFollowUpDate || "9999"));
    });

    const fBtn = (k, lbl) =>
      '<button type="button" class="gsr-out-fbtn' + (crmState.outreachFilter === k ? " active" : "") + '" data-out-filter="' + k + '">' + lbl + "</button>";

    const cardsHtml = filtered.length
      ? filtered.map((it) => {
          const fs = getFollowUpState(it);
          const stMeta = OUTREACH_STATUS_META[it.status] || { label: it.status, tone: "neutral" };
          const stPillCls = stMeta.tone === "ok" ? "ok" : (stMeta.tone === "warn" ? "warn" : (stMeta.tone === "accent" ? "accent" : ""));
          const fuPillCls = fs.kind === "overdue" ? "gap" : (fs.kind === "today" ? "warn" : (fs.kind === "done" ? "ok" : "leak"));
          const cardCls = fs.kind === "overdue" ? " overdue" : (fs.kind === "today" ? " today" : "");
          const isTplOpen = crmState.openTemplateId === it.id;
          const isDelConfirm = crmState.confirmDeleteOutreachId === it.id;

          const linkHtml = it.contactUrl
            ? (function () {
                const u = it.contactUrl;
                const href = /^https?:\/\//i.test(u) ? u : (u.includes("@") ? ("mailto:" + u) : ("https://" + u));
                return '<a href="' + escHtml(href) + '" target="_blank" rel="noopener noreferrer" class="gsr-out-btn" style="text-decoration:none">Contact \u2197</a>';
              })()
            : "";

          const tplHtml = isTplOpen
            ? '<div class="gsr-out-tpls">' +
                buildOutreachTemplates(it).map((tp) =>
                  '<div class="gsr-out-tpl-box">' +
                    '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap">' +
                      '<span style="font-size:10.5px;font-weight:800;color:var(--gsr-accent)">' + escHtml(tp.title) + "</span>" +
                      '<div style="display:flex;gap:5px">' +
                        '<button type="button" class="gsr-out-btn" data-out-copy-tpl="' + escHtml(it.id) + '" data-tpl-key="' + escHtml(tp.key) + '">Copy</button>' +
                        '<button type="button" class="gsr-out-btn primary" data-out-copysent-tpl="' + escHtml(it.id) + '" data-tpl-key="' + escHtml(tp.key) + '">Copy &amp; Log Sent (+7d)</button>' +
                      "</div>" +
                    "</div>" +
                    '<pre class="gsr-out-tpl-pre">' + escHtml(tp.text) + "</pre>" +
                  "</div>"
                ).join("") +
              "</div>"
            : "";

          return (
            '<div class="gsr-out-card' + cardCls + '">' +
              '<div class="gsr-out-card-top">' +
                "<div>" +
                  '<div class="gsr-out-who">' + escHtml(it.contactName) + (it.contactTitle ? (' <span style="font-weight:600;color:var(--gsr-text-secondary);font-size:11.5px">\u00b7 ' + escHtml(it.contactTitle) + "</span>") : "") + "</div>" +
                  '<div class="gsr-out-sub"><b>' + escHtml(it.org) + "</b>" + (it.roleTitle ? (" \u2014 " + escHtml(it.roleTitle)) : " \u2014 Speculative / Direct Club Outreach") + "</div>" +
                "</div>" +
                '<div class="gsr-out-badges">' +
                  '<span class="gsr-out-pill">' + escHtml(OUTREACH_CHANNELS[it.channel] || it.channel) + "</span>" +
                  '<span class="gsr-out-pill ' + stPillCls + '">' + escHtml(stMeta.label) + "</span>" +
                  (fs.kind !== "none" ? '<span class="gsr-out-pill ' + fuPillCls + '">' + escHtml(fs.label) + "</span>" : "") +
                  (it.cvSlotId ? '<span class="gsr-out-pill accent">' + escHtml(it.cvSlotLabel || getCvSlotLabel(it.cvSlotId)) + (it.cvFitPct != null ? (" (" + it.cvFitPct + "%)") : "") + "</span>" : "") +
                "</div>" +
              "</div>" +
              (it.notes ? '<div style="font-size:11px;color:var(--gsr-text-secondary);line-height:1.4">' + escHtml(it.notes) + "</div>" : "") +
              '<div class="gsr-out-acts">' +
                '<select class="gsr-out-select" style="width:auto;padding:3px 7px;font-size:10.5px" data-out-status-sel="' + escHtml(it.id) + '">' +
                  VALID_OUTREACH_STATUSES.map((k) => '<option value="' + k + '"' + (it.status === k ? " selected" : "") + ">" + escHtml(OUTREACH_STATUS_META[k].label) + "</option>").join("") +
                "</select>" +
                '<button type="button" class="gsr-out-btn" data-out-bump="' + escHtml(it.id) + '" title="Log follow-up sent today and schedule next nudge in 7 days">Log Follow-Up (+7d)</button>' +
                '<button type="button" class="gsr-out-btn ok" data-out-replied="' + escHtml(it.id) + '">Mark Replied</button>' +
                '<button type="button" class="gsr-out-btn" data-out-tpl="' + escHtml(it.id) + '">' + (isTplOpen ? "Hide Drafts" : "Message Drafts") + "</button>" +
                linkHtml +
                (it.roleId ? '<button type="button" class="gsr-out-btn" data-out-locate="' + escHtml(it.roleId) + '">Locate Role</button>' : "") +
                '<button type="button" class="gsr-out-btn" data-out-edit="' + escHtml(it.id) + '">Edit</button>' +
                '<button type="button" class="gsr-out-btn danger" data-out-del="' + escHtml(it.id) + '">' + (isDelConfirm ? "Confirm Delete?" : "Delete") + "</button>" +
              "</div>" +
              tplHtml +
            "</div>"
          );
        }).join("")
      : '<div style="padding:26px 16px;text-align:center;color:var(--gsr-text-muted);background:var(--gsr-bg-surface);border:1px dashed var(--gsr-border-subtle);border-radius:10px;font-size:12px">' +
        (all.length ? "No outreach contacts match this filter." : "No hiring-manager or club contacts logged yet. Click <b>+ Add Contact / Outreach</b> above or click <b>+ Outreach</b> inside any Role Inspector.") +
        "</div>";

    bodyEl.innerHTML =
      '<div class="gsr-out-wrap">' +
        '<div class="gsr-out-kpis">' +
          '<div class="gsr-out-kpi"><div class="k">Total Contacts</div><div class="v">' + due.total + "</div></div>" +
          '<div class="gsr-out-kpi"><div class="k">Overdue Follow-Ups</div><div class="v" style="color:' + (due.overdue > 0 ? "var(--gsr-gap-text)" : "var(--gsr-text-primary)") + '">' + due.overdue + "</div></div>" +
          '<div class="gsr-out-kpi"><div class="k">Due Today</div><div class="v" style="color:' + (due.dueToday > 0 ? "var(--gsr-warn-text)" : "var(--gsr-text-primary)") + '">' + due.dueToday + "</div></div>" +
          '<div class="gsr-out-kpi"><div class="k">Replied / Calls</div><div class="v" style="color:var(--gsr-ok-text)">' + due.replied + "</div></div>" +
        "</div>" +
        slotSummaryHtml +
        '<div class="gsr-out-bar">' +
          '<div class="gsr-out-filters">' +
            fBtn("all", "All (" + all.length + ")") +
            fBtn("due", "Due / Overdue (" + due.totalDue + ")") +
            fBtn("waiting", "Awaiting Reply") +
            fBtn("replied", "Replied / Calls (" + due.replied + ")") +
            '<input type="text" class="gsr-out-input" id="gsrOutSearchInp" style="width:190px;padding:4px 8px;font-size:11px" placeholder="Filter club or contact..." value="' + escHtml(crmState.outreachSearch || "") + '" />' +
          "</div>" +
          '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
            '<button type="button" class="gsr-out-btn" id="gsrOutExportCsvBtn">Export Outreach CSV</button>' +
            '<button type="button" class="gsr-out-btn primary" id="gsrOutNewBtn">' + (crmState.outreachFormOpen && !crmState.outreachEditId ? "Hide Form" : "+ Add Contact / Outreach") + "</button>" +
          "</div>" +
        "</div>" +
        (crmState.outreachFormOpen ? renderOutreachFormHtml() : "") +
        '<div class="gsr-out-list">' + cardsHtml + "</div>" +
      "</div>";

    bindOutreachEvents(bodyEl);
  }

  function bindOutreachEvents(bodyEl) {
    const newBtn = document.getElementById("gsrOutNewBtn");
    if (newBtn) {
      newBtn.onclick = () => {
        if (crmState.outreachFormOpen && !crmState.outreachEditId) {
          crmState.outreachFormOpen = false;
        } else {
          crmState.outreachEditId = "";
          crmState.outreachPrefill = null;
          crmState.outreachFormOpen = true;
        }
        renderOutreachView(bodyEl);
      };
    }

    const expBtn = document.getElementById("gsrOutExportCsvBtn");
    if (expBtn) expBtn.onclick = exportOutreachCSV;

    const srch = document.getElementById("gsrOutSearchInp");
    if (srch) {
      srch.oninput = () => {
        crmState.outreachSearch = srch.value;
        renderOutreachView(bodyEl);
        const again = document.getElementById("gsrOutSearchInp");
        if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
      };
    }

    bodyEl.querySelectorAll("[data-out-filter]").forEach((b) => {
      b.onclick = () => {
        crmState.outreachFilter = b.getAttribute("data-out-filter") || "all";
        renderOutreachView(bodyEl);
      };
    });

    const form = document.getElementById("gsrOutreachForm");
    if (form) {
      const cancelBtn = document.getElementById("gsrOutCancelFormBtn");
      if (cancelBtn) {
        cancelBtn.onclick = () => {
          crmState.outreachFormOpen = false;
          crmState.outreachEditId = "";
          crmState.outreachPrefill = null;
          renderOutreachView(bodyEl);
        };
      }
      const roleSel = document.getElementById("gsrOutRoleId");
      if (roleSel) {
        roleSel.onchange = () => {
          const opt = roleSel.options[roleSel.selectedIndex];
          if (opt && opt.value) {
            const orgInp = document.getElementById("gsrOutOrg");
            const rtInp = document.getElementById("gsrOutRoleTitle");
            if (orgInp && opt.getAttribute("data-org")) orgInp.value = opt.getAttribute("data-org");
            if (rtInp && opt.getAttribute("data-title")) rtInp.value = opt.getAttribute("data-title");
          }
        };
      }
      form.querySelectorAll("[data-out-cadence]").forEach((b) => {
        b.onclick = () => {
          const d = Number(b.getAttribute("data-out-cadence") || 0);
          const nextInp = document.getElementById("gsrOutNextDate");
          const base = (document.getElementById("gsrOutLastDate") || {}).value || todayIso();
          if (nextInp) nextInp.value = d > 0 ? addDaysIso(base, d) : "";
        };
      });
      form.onsubmit = (ev) => {
        ev.preventDefault();
        saveOutreachEntry({
          id: crmState.outreachEditId || "",
          contactName: (document.getElementById("gsrOutName") || {}).value,
          contactTitle: (document.getElementById("gsrOutTitle") || {}).value,
          org: (document.getElementById("gsrOutOrg") || {}).value,
          roleId: (document.getElementById("gsrOutRoleId") || {}).value,
          roleTitle: (document.getElementById("gsrOutRoleTitle") || {}).value,
          channel: (document.getElementById("gsrOutChannel") || {}).value,
          status: (document.getElementById("gsrOutStatus") || {}).value,
          cvSlotId: (document.getElementById("gsrOutCvSlot") || {}).value,
          cvFitPct: (document.getElementById("gsrOutFitPct") || {}).value,
          contactUrl: (document.getElementById("gsrOutUrl") || {}).value,
          lastTouchDate: (document.getElementById("gsrOutLastDate") || {}).value,
          nextFollowUpDate: (document.getElementById("gsrOutNextDate") || {}).value,
          notes: (document.getElementById("gsrOutNotes") || {}).value
        });
        crmState.outreachFormOpen = false;
        crmState.outreachEditId = "";
        crmState.outreachPrefill = null;
        renderModal();
      };
    }

    bodyEl.querySelectorAll("[data-out-status-sel]").forEach((sel) => {
      sel.onchange = () => {
        const oid = sel.getAttribute("data-out-status-sel");
        const nextSt = sel.value;
        const patch = { status: nextSt };
        if (nextSt === "sent" || nextSt === "followed_up") patch.lastTouchDate = todayIso();
        updateOutreachField(oid, patch);
      };
    });
    bodyEl.querySelectorAll("[data-out-bump]").forEach((b) => {
      b.onclick = () => {
        const oid = b.getAttribute("data-out-bump");
        updateOutreachField(oid, {
          status: "followed_up",
          lastTouchDate: todayIso(),
          nextFollowUpDate: addDaysIso(todayIso(), 7)
        });
      };
    });
    bodyEl.querySelectorAll("[data-out-replied]").forEach((b) => {
      b.onclick = () => {
        updateOutreachField(b.getAttribute("data-out-replied"), { status: "replied", lastTouchDate: todayIso() });
      };
    });
    bodyEl.querySelectorAll("[data-out-tpl]").forEach((b) => {
      b.onclick = () => {
        const oid = b.getAttribute("data-out-tpl");
        crmState.openTemplateId = (crmState.openTemplateId === oid) ? "" : oid;
        renderOutreachView(bodyEl);
      };
    });
    bodyEl.querySelectorAll("[data-out-copy-tpl]").forEach((b) => {
      b.onclick = () => {
        const it = crmState.outreach.find((x) => x.id === b.getAttribute("data-out-copy-tpl"));
        if (!it) return;
        const tpl = buildOutreachTemplates(it).find((t) => t.key === b.getAttribute("data-tpl-key"));
        if (tpl) copyOutreachText(tpl.text, b, null);
      };
    });
    bodyEl.querySelectorAll("[data-out-copysent-tpl]").forEach((b) => {
      b.onclick = () => {
        const oid = b.getAttribute("data-out-copysent-tpl");
        const it = crmState.outreach.find((x) => x.id === oid);
        if (!it) return;
        const tpl = buildOutreachTemplates(it).find((t) => t.key === b.getAttribute("data-tpl-key"));
        if (tpl) copyOutreachText(tpl.text, b, oid);
      };
    });
    bodyEl.querySelectorAll("[data-out-locate]").forEach((b) => {
      b.onclick = () => jumpToRole(b.getAttribute("data-out-locate"));
    });
    bodyEl.querySelectorAll("[data-out-edit]").forEach((b) => {
      b.onclick = () => {
        crmState.outreachEditId = b.getAttribute("data-out-edit");
        crmState.outreachPrefill = null;
        crmState.outreachFormOpen = true;
        renderOutreachView(bodyEl);
      };
    });
    bodyEl.querySelectorAll("[data-out-del]").forEach((b) => {
      b.onclick = () => {
        const oid = b.getAttribute("data-out-del");
        if (crmState.confirmDeleteOutreachId !== oid) {
          crmState.confirmDeleteOutreachId = oid;
          renderOutreachView(bodyEl);
          return;
        }
        deleteOutreachEntry(oid);
      };
    });
  }

  function mountOutreachTabAndView() {
    injectOutreachStyles();
    const tabsEl = document.getElementById("gsrCrmTabs");
    const bodyEl = document.getElementById("gsrCrmBody");
    if (!tabsEl || !bodyEl) return;

    const due = countDueOutreach();
    let outTab = document.getElementById("gsrCrmOutreachTabBtn");
    if (!outTab) {
      outTab = document.createElement("button");
      outTab.type = "button";
      outTab.id = "gsrCrmOutreachTabBtn";
      outTab.className = "gsr-crm-tab";
      tabsEl.appendChild(outTab);
    }
    const isAct = crmState.activeTab === "outreach";
    if (isAct) {
      tabsEl.querySelectorAll(".gsr-crm-tab").forEach((t) => {
        if (t !== outTab) t.classList.remove("active");
      });
    }
    outTab.className = "gsr-crm-tab" + (isAct ? " active" : "");
    outTab.innerHTML = "Outreach &amp; Contacts (" + due.total + ")" +
      (due.totalDue > 0 ? (' <span class="gsr-crm-due-dot' + (due.overdue > 0 ? " overdue" : "") + '">' + due.totalDue + " Due</span>") : "");
    outTab.onclick = () => {
      crmState.activeTab = "outreach";
      renderModal();
    };

    if (isAct) {
      renderOutreachView(bodyEl);
    }
    syncTopBtnDueBadge();
  }

  function openOutreachForRole(roleId, extra) {
    const opp = roleId ? getOppById(roleId) : null;
    const rec = roleId ? getRecord(roleId) : null;
    const src = opp || (rec && rec.snapshot) || {};
    const ex = extra || {};
    const existingList = getOutreachForRole(roleId, ex.org || src.org);

    crmState.activeTab = "outreach";
    crmState.outreachFilter = "all";
    crmState.outreachSearch = "";
    crmState.outreachEditId = "";
    crmState.outreachPrefill = {
      org: ex.org || src.org || "",
      roleId: roleId || "",
      roleTitle: ex.title || src.title || "",
      cvSlotId: ex.cvSlotId || (rec && rec.cvSlotId) || "",
      cvFitPct: ex.cvFitPct != null ? ex.cvFitPct : ((rec && rec.cvFitPct != null) ? rec.cvFitPct : null),
      status: "drafted",
      channel: "linkedin",
      lastTouchDate: todayIso(),
      nextFollowUpDate: addDaysIso(todayIso(), 7)
    };
    crmState.outreachFormOpen = existingList.length === 0 || !!ex.forceNew;
    openModal();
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
      injectOutreachStyles();
      updateTopButtonCount();
      syncTopBtnDueBadge();
    }

    if (!document.getElementById("gsrCrmBackdrop")) {
      const bd = document.createElement("div");
      bd.id = "gsrCrmBackdrop";
      bd.innerHTML = `
        <div id="gsrCrmModal">
          <div class="gsr-crm-head">
            <div style="font-size:14px;font-weight:800;color:var(--gsr-text-primary,#fff)">Application Pipeline CRM <span id="gsrCrmImportMsg" style="font-size:11px;font-weight:600;color:#34d399;margin-left:6px"></span></div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <label style="display:flex;align-items:center;gap:5px;font-size:11px;color:var(--gsr-text-secondary,#cbd5e1);cursor:pointer">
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

  window.addEventListener("pywebviewready", function () {
    try {
      if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.sync_outreach_schedule === "function") {
        window.pywebview.api.sync_outreach_schedule(crmState.outreach || []);
      }
    } catch (_) {}
  }, { once: true });

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountUI);
  else mountUI();

  window.addEventListener("storage", function (ev) {
    if (ev && ev.key === STORAGE_KEY) {
      loadStore();
      refreshMapAndUI();
    }
  });

  window.addEventListener("gsr-crm-external-sync", function () {
    loadStore();
    refreshMapAndUI();
  });

  window.addEventListener("gsr-open-outreach-crm", function (ev) {
    const d = (ev && ev.detail) || {};
    loadStore();
    crmState.activeTab = "outreach";
    crmState.outreachEditId = "";
    crmState.outreachFormOpen = false;
    crmState.outreachFilter = (d.filter === "due" || d.filter === "waiting" || d.filter === "replied") ? d.filter : "all";
    crmState.outreachSearch = "";
    if (d.roleId) {
      const opp = getOppById(d.roleId);
      if (opp && opp.org) crmState.outreachSearch = opp.org;
    }
    openModal();
  });

  window.GSRCRM = {
    getRecord, getStatus, setStatus, updateField, setHideDismissed,
    isHidden, getPinMeta, renderPopupControls,
    openModal, closeModal, toggleModalSort, jumpToRole, exportCSV, exportJSONBackup,
    getOutreachList, getOutreachForRole, countDueOutreach,
    saveOutreachEntry, updateOutreachField, deleteOutreachEntry,
    openOutreachForRole, exportOutreachCSV
  };
})();