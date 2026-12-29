/* ============================================================================
 * Global Scouting Radar -- Companion Widget v3 Cockpit (widget-cockpit.js)
 * ============================================================================ */
(function () {
  "use strict";

  const CRM_KEY = "gsr_app_crm_v1";
  const GATES_KEY = "gsr_suitability_gates_v2";
  const HOME_KEY = "gsr_commute_home_v1";
  const PROFILE_KEY = "gsr_candidate_profile_v1";

  const CRM_STATUS = {
    SHORTLIST: "shortlisted",
    APPLIED: "applied",
    INTERVIEW: "interviewing",
    DISMISSED: "dismissed"
  };

  const DEFAULT_SKILLS = [
    "Python", "PyTorch", "SQL", "StatsBomb", "Wyscout", "Tableau",
    "Power BI", "PFSA", "Technical Scouting", "Video Analysis", "Spatial Analytics"
  ];

  const state = {
    expanded: false,
    activeTab: "inbox",
    inboxMode: "eligible",
    opportunities: [],
    regions: null,
    seasonal: null,
    coverage: null,
    desktopStatus: {
      health_pct: null,
      health_color: "#7C3AED",
      health_label: "Health: syncing...",
      total_roles: 0,
      direct_roles: 0,
      triage_count: 0,
      widget_on_top: true,
      mute_sound: false,
      widget_start_expanded: false,
      last_sync_utc: ""
    },
    toastTimer: null
  };

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(msg) {
    const el = document.getElementById("gsrWidgetToast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => el.classList.remove("show"), 2000);
  }

  function apiCall(method) {
    const args = Array.prototype.slice.call(arguments, 1);
    try {
      const api = window.pywebview && window.pywebview.api;
      if (api && typeof api[method] === "function") {
        return Promise.resolve(api[method].apply(api, args));
      }
    } catch (_) {}
    return Promise.resolve(null);
  }

  function readJsonLS(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function loadCrmStore() {
    try {
      const raw = JSON.parse(localStorage.getItem(CRM_KEY) || "null");
      if (raw && typeof raw === "object") {
        return {
          records: (raw.records && typeof raw.records === "object") ? raw.records : {},
          outreach: Array.isArray(raw.outreach) ? raw.outreach : [],
          prefs: (raw.prefs && typeof raw.prefs === "object") ? raw.prefs : { hideDismissed: true }
        };
      }
    } catch (_) {}
    return { records: {}, outreach: [], prefs: { hideDismissed: true } };
  }

  function saveCrmStore(store) {
    try {
      const st = store || {};
      const existing = loadCrmStore();
      localStorage.setItem(CRM_KEY, JSON.stringify({
        records: (st.records && typeof st.records === "object") ? st.records : existing.records,
        outreach: Array.isArray(st.outreach) ? st.outreach : existing.outreach,
        prefs: (st.prefs && typeof st.prefs === "object") ? st.prefs : existing.prefs
      }));
      const nextOut = Array.isArray(st.outreach) ? st.outreach : existing.outreach;
      apiCall("notify_crm_updated", "widget").catch(() => {});
      apiCall("sync_outreach_schedule", nextOut).catch(() => {});
    } catch (_) {}
  }

  function getCrmStatus(roleId) {
    const st = loadCrmStore();
    const rec = st.records[String(roleId)];
    return rec && rec.status ? String(rec.status).toLowerCase() : "";
  }

  function getCrmRecord(roleId) {
    const st = loadCrmStore();
    return st.records[String(roleId)] || null;
  }

  function setCrmStatus(roleId, status) {
    const id = String(roleId || "");
    if (!id) return;
    const st = loadCrmStore();
    if (!status) {
      delete st.records[id];
    } else {
      const prev = st.records[id] || {};
      const nowIso = new Date().toISOString();
      st.records[id] = Object.assign({}, prev, {
        status: status,
        updatedAt: nowIso,
        appliedAt: status === CRM_STATUS.APPLIED ? (prev.appliedAt || nowIso) : prev.appliedAt
      });
    }
    saveCrmStore(st);
    pushFilterSyncToDesktop();
    renderAll();
  }

  function loadGates() {
    const def = {
      rtwRegion: "UK",
      visaGate: "all",
      paidGate: "all",
      langGate: "all",
      logisticsGate: "all",
      minConfidence: "all"
    };
    const saved = readJsonLS(GATES_KEY, null);
    return saved ? Object.assign({}, def, saved) : def;
  }

  function loadHomeCoords() {
    const saved = readJsonLS(HOME_KEY, null);
    if (!saved) return null;
    const lat = Number(saved.lat != null ? saved.lat : saved.latitude);
    const lon = Number(saved.lon != null ? saved.lon : (saved.lng != null ? saved.lng : saved.longitude));
    return Number.isFinite(lat) && Number.isFinite(lon) ? { lat: lat, lon: lon } : null;
  }

  function loadProfileSkills() {
    try {
      const saved = JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
      if (Array.isArray(saved) && saved.length) return saved.map((x) => String(x));
    } catch (_) {}
    return DEFAULT_SKILLS.slice();
  }

  function pushFilterSyncToDesktop() {
    const st = loadCrmStore();
    const dismissed = [];
    for (const [id, rec] of Object.entries(st.records || {})) {
      if (rec && String(rec.status || "").toLowerCase() === CRM_STATUS.DISMISSED) {
        dismissed.push(id);
      }
    }
    apiCall("sync_widget_filters", { dismissed_ids: dismissed, gates: loadGates() });
  }

  function haversineMiles(lat1, lon1, lat2, lon2) {
    const R = 3958.7613;
    const rad = Math.PI / 180;
    const dLat = (lat2 - lat1) * rad;
    const dLon = (lon2 - lon1) * rad;
    const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function parseDateMs(raw) {
    if (!raw) return null;
    const t = Date.parse(String(raw));
    return Number.isFinite(t) ? t : null;
  }

  function getDeadlineDays(opp) {
    const jd = (opp && opp.jd_intel) || {};
    const raw = opp.closing_date || opp.deadline || opp.expires_at || jd.closing_date || jd.deadline || "";
    const ms = parseDateMs(raw);
    if (ms === null) return null;
    return Math.ceil((ms - Date.now()) / 86400000);
  }

  function getFreshnessHours(opp) {
    const raw = opp.first_seen_utc || opp.posted_date || opp.scraped_at_utc || opp.updated_utc || "";
    const ms = parseDateMs(raw);
    if (ms === null) return null;
    return Math.max(0, Math.round((Date.now() - ms) / 3600000));
  }

  function getCompTrack(opp) {
    const raw = String(opp.roleTrack || opp.role_track || opp.compensation || opp.type || "").toLowerCase();
    if (raw.includes("volunteer") || raw.includes("unpaid")) return "volunteer";
    if (raw.includes("intern") || raw.includes("placement")) return "intern";
    return "paid";
  }

  function passesHardGates(opp, gates) {
    const g = gates || loadGates();
    const jd = (opp && opp.jd_intel) || {};
    const track = getCompTrack(opp);

    if (g.paidGate === "paid" && track !== "paid") return false;
    if (g.paidGate === "volunteer" && track !== "volunteer") return false;
    if (g.paidGate === "intern" && track !== "intern") return false;

    if (g.langGate && g.langGate !== "all") {
      const langs = Array.isArray(jd.languages_required) ? jd.languages_required : [];
      const nonEng = langs.filter((l) => !String(l).toLowerCase().includes("english"));
      if (g.langGate === "english_only" && nonEng.length > 0) return false;
    }

    if (g.minConfidence === "high" && String(jd.confidence || "").toLowerCase() !== "high") return false;
    if (g.minConfidence === "medium") {
      const c = String(jd.confidence || "").toLowerCase();
      if (c !== "high" && c !== "medium") return false;
    }

    if (g.visaGate && g.visaGate !== "all" && g.rtwRegion === "UK") {
      const loc = String(opp.location || "").toLowerCase();
      const cont = String(opp.continent || "").toLowerCase();
      const wm = String(opp.work_mode || "").toLowerCase();
      const lat = Number(opp.lat), lon = Number(opp.lon != null ? opp.lon : opp.lng);
      const isUkGeo = Number.isFinite(lat) && Number.isFinite(lon) && lat >= 49.8 && lat <= 60.9 && lon >= -8.2 && lon <= 1.8;
      const isUkText = loc.includes("uk") || loc.includes("united kingdom") || loc.includes("england") || loc.includes("scotland") || loc.includes("wales");
      if (wm !== "remote" && !isUkGeo && !isUkText && cont && !cont.includes("remote")) {
        if (String(g.visaGate).toLowerCase().includes("rtw") || String(g.visaGate).toLowerCase().includes("eligible")) {
          return false;
        }
      }
    }
    return true;
  }

  function resolveRegion(opp) {
    if (!state.regions || !state.regions.regions || !opp) return null;
    const regs = state.regions.regions;
    const cmap = state.regions.club_to_region || {};
    const id = String(opp.id || "");
    const m = id.match(/^dir-([a-z0-9_]+)-[0-9a-f]{6,}$/i);
    const cid = opp.club_id || (m ? m[1] : "");
    if (cid && cmap[cid] && regs[cmap[cid]]) return regs[cmap[cid]];
    const lat = Number(opp.lat), lon = Number(opp.lon != null ? opp.lon : opp.lng);
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      let best = null, bestD = 25;
      for (const r of Object.values(regs)) {
        if (!r || !Number.isFinite(Number(r.lat))) continue;
        const d = haversineMiles(lat, lon, Number(r.lat), Number(r.lon));
        if (d < bestD) { bestD = d; best = r; }
      }
      return best;
    }
    return null;
  }

  function computeSkillOverlap(opp, profileSkills) {
    const jd = (opp && opp.jd_intel) || {};
    const hay = (
      String(opp.title || "") + " " +
      String(opp.summary || "") + " " +
      (Array.isArray(jd.tools) ? jd.tools.join(" ") : "") + " " +
      (Array.isArray(jd.skills) ? jd.skills.join(" ") : "") + " " +
      (Array.isArray(jd.certifications) ? jd.certifications.join(" ") : "")
    ).toLowerCase();
    const matched = [];
    profileSkills.forEach((sk) => {
      const s = String(sk).trim();
      if (s.length >= 2 && hay.includes(s.toLowerCase())) matched.push(s);
    });
    return matched;
  }

  function generateMarkdownDossier(opp) {
    const jd = (opp && opp.jd_intel) || {};
    const reg = resolveRegion(opp);
    const skills = loadProfileSkills();
    const matched = computeSkillOverlap(opp, skills);
    const home = loadHomeCoords();
    const lat = Number(opp.lat), lon = Number(opp.lon != null ? opp.lon : opp.lng);
    const dist = (home && Number.isFinite(lat) && Number.isFinite(lon))
      ? Math.round(haversineMiles(home.lat, home.lon, lat, lon))
      : null;

    const lines = [
      "# Prep Dossier: " + (opp.title || "Scouting Role"),
      "",
      "- **Organisation:** " + (opp.org || opp.club || "Club"),
      "- **Location:** " + (opp.location || "N/A") + (dist != null ? (" (" + dist + " miles from home)") : ""),
      "- **Track / Mode:** " + getCompTrack(opp).toUpperCase() + (opp.work_mode ? (" | " + opp.work_mode) : ""),
      "- **Listing URL:** " + (opp.url || opp.applyUrl || "N/A"),
      "- **Generated:** " + new Date().toISOString().slice(0, 10),
      "",
      "## 1. Candidate Skill Alignment",
      matched.length ? ("- **Direct Profile Hits:** " + matched.join(", ")) : "- **Direct Profile Hits:** Review JD keywords manually",
      (Array.isArray(jd.tools) && jd.tools.length) ? ("- **JD Tools Mentioned:** " + jd.tools.join(", ")) : "- **JD Tools Mentioned:** Standard scouting / analysis workflow",
      (Array.isArray(jd.certifications) && jd.certifications.length) ? ("- **Badges / Certs:** " + jd.certifications.join(", ")) : "",
      "",
      "## 2. Role Summary",
      opp.summary || jd.summary || "No structured summary extracted yet.",
      ""
    ];

    if (reg) {
      const mb = reg.migration_baseline || {};
      const cl = mb.club_cluster_35mi;
      const ap = mb.nearest_airport;
      const sch = reg.domestic_schools;
      const imd = reg.domestic_imd;
      lines.push("## 3. Regional & Relocation Intelligence (" + reg.city + ")");
      if (cl) lines.push("- **Career Safety Net (35 mi):** " + cl.count_35mi + " pro clubs (" + cl.tier + ") -- " + (cl.sample_clubs || []).slice(0, 4).join(", "));
      if (ap) lines.push("- **Nearest Airport:** " + ap.iata + " (" + ap.name + ", " + ap.distance_miles + " mi)");
      if (sch && sch.rated_schools) {
        lines.push("- **Local State Schools (Ofsted):** " + sch.rated_schools + " rated within " + sch.radius_miles + " mi (" + sch.good_or_better_pct + "% Good/Expected+, " + sch.top_tier_count + " Strong/Outstanding)");
      }
      if (imd && imd.lsoas_analyzed) {
        lines.push("- **Neighbourhood Context (IMD 2025):** Median Decile " + imd.median_decile + "/10 (" + imd.profile_band + ", " + imd.least_deprived_pct + "% D7-10)");
      }
      if (Array.isArray(reg.commuter_towns) && reg.commuter_towns.length) {
        lines.push("- **Commuter Belt Options:** " + reg.commuter_towns.map((t) => t.name + " (" + t.distance_miles + "m)").join(", "));
      }
      lines.push("");
    }

    lines.push("## 4. Interview Preparation Prompts");
    lines.push("- Prepare a 2-minute breakdown linking spatial / event data insights to practical scouting reports.");
    lines.push("- Clarify reporting line (Head of Recruitment vs. First Team / Academy) and live vs. video workload split.");
    lines.push("- Confirm contract length, relocation support, and matchday travel expectations.");
    lines.push("");

    return lines.filter((l) => l !== null && l !== undefined).join("\n");
  }

  async function exportDossier(opp) {
    const packRes = await apiCall("generate_application_pack", opp, true);
    if (packRes && packRes.ok) {
      if (packRes.saved) {
        const st = packRes.stats || {};
        const fitTxt = st.fit_pct != null ? (" (" + st.fit_pct + "% fit)") : "";
        showToast("Saved Apply Pack" + fitTxt);
        return;
      }
      if (packRes.cancelled) return;
    }

    const md = generateMarkdownDossier(opp);
    const slug = String((opp.org || "club") + "-" + (opp.title || "role"))
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 56);
    const fname = "prep-dossier-" + (slug || "role") + ".md";

    const res = await apiCall("save_text_file", fname, md);
    if (res && res.saved) {
      showToast("Saved Dossier: " + fname);
      return;
    }
    if (res && res.cancelled) return;

    try {
      await navigator.clipboard.writeText(md);
      showToast("Prep Dossier copied to clipboard!");
    } catch (_) {
      showToast("Could not save Dossier");
    }
  }

  async function fetchJsonSafe(urls) {
    for (const u of urls) {
      if (!u) continue;
      try {
        const sep = u.includes("?") ? "&" : "?";
        const resp = await fetch(u + sep + "t=" + Date.now(), { cache: "no-store" });
        if (!resp.ok) continue;
        return await resp.json();
      } catch (_) {}
    }
    return null;
  }

  async function refreshAllData() {
    const feedUrl = window.GSR_FEED_URL || state.desktopStatus.feed_url || "";
    const covUrl = window.GSR_COVERAGE_URL || state.desktopStatus.coverage_url || "";

    const [oppsRaw, covRaw, seasRaw, specMapRaw] = await Promise.all([
      fetchJsonSafe([feedUrl, "/data/opportunities.json"]),
      fetchJsonSafe([covUrl, "/data/coverage_summary.json"]),
      fetchJsonSafe(["/data/seasonal_hiring.json"]),
      fetchJsonSafe(["/api/v1/spec-intel"])
    ]);

    if (oppsRaw) {
      const list = Array.isArray(oppsRaw) ? oppsRaw : (oppsRaw.opportunities || oppsRaw.items || []);
      if (Array.isArray(list)) state.opportunities = list.filter((x) => x && typeof x === "object");
    }
    if (covRaw && typeof covRaw === "object") state.coverage = covRaw;
    if (seasRaw && typeof seasRaw === "object") state.seasonal = seasRaw;
    if (specMapRaw && specMapRaw.ok) state.localSpecMap = specMapRaw;

    if (!state.regions) {
      fetchJsonSafe(["/data/region_profiles.json"]).then((rp) => {
        if (rp && typeof rp.regions === "object") {
          state.regions = rp;
          renderAll();
        }
      });
    }

    pushFilterSyncToDesktop();
    renderAll();
  }

  function partitionRoles() {
    const gates = loadGates();
    const inboxEligible = [];
    const inboxAll = [];
    const pipeline = [];
    let urgentClosing = 0;

    for (const opp of state.opportunities) {
      const id = String(opp.id || "");
      const st = getCrmStatus(id);
      if (st === CRM_STATUS.DISMISSED) continue;

      const dDays = getDeadlineDays(opp);
      const inPipe = (st === CRM_STATUS.SHORTLIST || st === CRM_STATUS.APPLIED || st === CRM_STATUS.INTERVIEW);

      if (inPipe) {
        pipeline.push({ opp: opp, status: st, rec: getCrmRecord(id), dDays: dDays });
        if (dDays !== null && dDays >= 0 && dDays <= 3) urgentClosing++;
      } else {
        const eligible = passesHardGates(opp, gates);
        const item = { opp: opp, eligible: eligible, dDays: dDays, freshHrs: getFreshnessHours(opp) };
        inboxAll.push(item);
        if (eligible) {
          inboxEligible.push(item);
          if (dDays !== null && dDays >= 0 && dDays <= 3) urgentClosing++;
        }
      }
    }

    const sortInbox = (a, b) => {
      const ac = (a.dDays !== null && a.dDays >= 0 && a.dDays <= 7) ? a.dDays : 999;
      const bc = (b.dDays !== null && b.dDays >= 0 && b.dDays <= 7) ? b.dDays : 999;
      if (ac !== bc) return ac - bc;
      const af = a.freshHrs != null ? a.freshHrs : 99999;
      const bf = b.freshHrs != null ? b.freshHrs : 99999;
      return af - bf;
    };
    inboxEligible.sort(sortInbox);
    inboxAll.sort(sortInbox);

    const stageWeight = {};
    stageWeight[CRM_STATUS.INTERVIEW] = 0;
    stageWeight[CRM_STATUS.SHORTLIST] = 1;
    stageWeight[CRM_STATUS.APPLIED] = 2;
    pipeline.sort((a, b) => {
      const ac = (a.dDays !== null && a.dDays >= 0 && a.dDays <= 3) ? -10 : 0;
      const bc = (b.dDays !== null && b.dDays >= 0 && b.dDays <= 3) ? -10 : 0;
      const wa = (stageWeight[a.status] != null ? stageWeight[a.status] : 5) + ac;
      const wb = (stageWeight[b.status] != null ? stageWeight[b.status] : 5) + bc;
      return wa - wb;
    });

    return { inboxEligible, inboxAll, pipeline, urgentClosing };
  }

  const SPEC_FLAG_LABELS = {
    years_lowered: "Exp Lowered",
    essential_to_desirable: "Ess->Des",
    criteria_trimmed: "Criteria Trimmed",
    hybrid_or_remote_unlocked: "Hybrid/Remote Added",
    salary_disclosed_or_raised: "Salary Added/Up",
    immediate_start: "Immediate Start",
    rolling_interviews: "Rolling Interviews",
    urgent_hire: "Urgent Hire",
    closing_date_changed: "Deadline Shifted"
  };

  function fmtSpecFlag(k) {
    return SPEC_FLAG_LABELS[k] || String(k || "").replace(/_/g, " ");
  }

  function resolveLocalSpec(opp) {
    if (!opp) return null;
    if (opp.jd_intel && opp.jd_intel.spec_intel) return opp.jd_intel.spec_intel;
    const m = state.localSpecMap;
    if (!m) return null;
    const rid = String(opp.id || "");
    const url = String(opp.url || opp.applyUrl || "");
    const org = String(opp.club_id || opp.org || opp.club || "unknown").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "unknown";
    const title = String(opp.title || "role").toLowerCase().replace(/\([^)]*\)/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
    const base = org + "|" + title;
    return (m.by_id && m.by_id[rid]) || (m.by_url && m.by_url[url]) || (m.by_base && m.by_base[base]) || null;
  }

  function buildSpecIntelChips(opp) {
    const si = resolveLocalSpec(opp);
    if (!si || typeof si !== "object") return [];
    const out = [];
    if (si.has_attachment && si.attachment_url) {
      const kind = String(si.source_kind || "").includes("docx") ? "DOCX Spec" : "PDF Spec";
      out.push(
        '<button type="button" class="rchip spec-pdf" data-spec-pdf="' + escHtml(si.attachment_url) +
        '" title="Open attached club job pack directly">' + kind + ' \u2197</button>'
      );
    }
    const soft = Array.isArray(si.softening_flags) ? si.softening_flags : [];
    if (soft.length) {
      const tip = soft.map(fmtSpecFlag).join(", ");
      out.push('<span class="rchip soft" title="' + escHtml(si.diff_summary || tip) + '">Spec Softened</span>');
    }
    const urg = Array.isArray(si.urgency_flags) ? si.urgency_flags : [];
    if (urg.length) {
      const tip = urg.map(fmtSpecFlag).join(", ");
      out.push('<span class="rchip urg" title="' + escHtml(tip) + '">Urgency Creep</span>');
    }
    return out;
  }

  function buildSpecDiffHtml(opp) {
    const si = resolveLocalSpec(opp);
    if (!si || typeof si !== "object") return "";
    const soft = Array.isArray(si.softening_flags) ? si.softening_flags : [];
    const hasDrift = Boolean(si.diff_summary) || Number(si.snapshot_count || 0) > 1 || soft.length > 0;
    if (!hasDrift) return "";
    const ver = Number(si.snapshot_count || 1);
    const badge = soft.length ? "Spec Softened" : (ver > 1 ? ("v" + ver + " Drift") : "Spec Updated");
    return (
      '<details class="w-diff-log" data-diff-rid="' + escHtml(String(opp.id || "")) + '">' +
        '<summary><span>What Changed (' + escHtml(badge) + ')</span><span style="color:#94a3b8;font-weight:700">\u25be</span></summary>' +
        '<div class="w-diff-body">' +
          (si.diff_summary ? '<div class="w-diff-sum">' + escHtml(si.diff_summary) + '</div>' : "") +
          '<div class="w-diff-lines" style="color:#94a3b8">Expanding diff history...</div>' +
        '</div>' +
      '</details>'
    );
  }

  function bindSpecIntelHandlers(container) {
    if (!container) return;
    container.querySelectorAll("[data-spec-pdf]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const u = btn.getAttribute("data-spec-pdf");
        if (u) apiCall("open_external_url", u);
      });
    });
    container.querySelectorAll("details.w-diff-log[data-diff-rid]").forEach((det) => {
      det.addEventListener("toggle", async () => {
        if (!det.open || det.getAttribute("data-loaded") === "1") return;
        det.setAttribute("data-loaded", "1");
        const rid = det.getAttribute("data-diff-rid");
        const opp = state.opportunities.find((x) => String(x.id) === rid);
        const host = det.querySelector(".w-diff-lines");
        if (!host || !opp) return;
        const res = await apiCall("get_spec_diff_history", opp);
        if (!res || !Array.isArray(res.diffs) || !res.diffs.length) {
          host.textContent = "Line-level diff archive not available locally for this snapshot.";
          return;
        }
        const latest = res.diffs[0];
        const parts = [];
        if (latest.diff_utc) {
          parts.push('<div style="color:#94a3b8;font-size:9.5px">Captured ' + escHtml(latest.diff_utc.slice(0, 10)) + ' (' + Math.round((latest.change_ratio || 0) * 100) + '% delta)</div>');
        }
        (latest.added_lines || []).slice(0, 4).forEach((ln) => {
          parts.push('<div class="w-diff-line w-diff-add">+ ' + escHtml(ln) + '</div>');
        });
        (latest.removed_lines || []).slice(0, 4).forEach((ln) => {
          parts.push('<div class="w-diff-line w-diff-rem">- ' + escHtml(ln) + '</div>');
        });
        host.innerHTML = parts.length ? parts.join("") : "No line-level additions/removals recorded.";
      });
    });
  }

  function todayIsoW() {
    return new Date().toISOString().slice(0, 10);
  }

  function addDaysIsoW(baseIso, days) {
    const d = baseIso ? new Date(baseIso + "T12:00:00Z") : new Date();
    if (isNaN(d.getTime())) return todayIsoW();
    d.setUTCDate(d.getUTCDate() + Number(days || 0));
    return d.toISOString().slice(0, 10);
  }

  function getWidgetOutreachFollowUpState(item) {
    if (!item) return { kind: "none", label: "", days: null };
    const st = String(item.status || "");
    if (st === "replied" || st === "call_booked" || st === "closed") {
      return { kind: "done", label: st, days: null };
    }
    if (!item.nextFollowUpDate) return { kind: "none", label: "", days: null };
    const a = new Date(todayIsoW() + "T12:00:00Z").getTime();
    const b = new Date(String(item.nextFollowUpDate) + "T12:00:00Z").getTime();
    if (isNaN(a) || isNaN(b)) return { kind: "none", label: "", days: null };
    const diff = Math.round((b - a) / 86400000);
    if (diff < 0) return { kind: "overdue", label: "Overdue " + Math.abs(diff) + "d", days: diff };
    if (diff === 0) return { kind: "today", label: "Due Today", days: 0 };
    return { kind: "upcoming", label: "In " + diff + "d", days: diff };
  }

  function getWidgetDueOutreach() {
    const store = loadCrmStore();
    const all = Array.isArray(store.outreach) ? store.outreach : [];
    const dueItems = [];
    let overdue = 0;
    let dueToday = 0;
    all.forEach((it) => {
      const fs = getWidgetOutreachFollowUpState(it);
      if (fs.kind === "overdue" || fs.kind === "today") {
        if (fs.kind === "overdue") overdue++;
        else dueToday++;
        dueItems.push({ item: it, fs: fs });
      }
    });
    dueItems.sort((a, b) => {
      if (a.fs.kind !== b.fs.kind) return a.fs.kind === "overdue" ? -1 : 1;
      return String(a.item.nextFollowUpDate || "").localeCompare(String(b.item.nextFollowUpDate || ""));
    });
    return { overdue, dueToday, totalDue: overdue + dueToday, dueItems, totalContacts: all.length };
  }

  function updateWidgetOutreach(oid, patch, toastMsg) {
    const store = loadCrmStore();
    const list = Array.isArray(store.outreach) ? store.outreach.slice() : [];
    const idx = list.findIndex((x) => x && String(x.id) === String(oid));
    if (idx < 0) return;
    list[idx] = Object.assign({}, list[idx], patch || {}, { updatedAt: new Date().toISOString() });
    store.outreach = list;
    saveCrmStore(store);
    renderAll();
    if (toastMsg) showToast(toastMsg);
  }

  function renderPill(parts) {
    const dotColor = state.desktopStatus.health_color || "#7C3AED";
    const pillDot = document.getElementById("gsrPillDot");
    const ckDot = document.getElementById("gsrCockpitDot");
    if (pillDot) { pillDot.style.background = dotColor; pillDot.style.color = dotColor; }
    if (ckDot) { ckDot.style.background = dotColor; ckDot.style.color = dotColor; }

    const fitEl = document.getElementById("gsrPillFit");
    const chipEl = document.getElementById("gsrPillChip");
    if (fitEl) {
      fitEl.textContent = state.opportunities.length
        ? (parts.inboxEligible.length + " Fit")
        : "Syncing...";
    }
    const outDue = getWidgetDueOutreach();
    if (chipEl) {
      chipEl.classList.remove("urgent");
      if (outDue.overdue > 0) {
        chipEl.textContent = outDue.overdue + " Overdue";
        chipEl.classList.add("urgent");
      } else if (outDue.dueToday > 0) {
        chipEl.textContent = outDue.dueToday + " Follow-Up";
        chipEl.classList.add("urgent");
      } else if (parts.urgentClosing > 0) {
        chipEl.textContent = parts.urgentClosing + " Closing";
        chipEl.classList.add("urgent");
      } else if (parts.pipeline.length > 0) {
        chipEl.textContent = parts.pipeline.length + " Pipeline";
      } else if (state.desktopStatus.health_pct != null) {
        chipEl.textContent = Math.round(state.desktopStatus.health_pct) + "% Live";
      } else {
        chipEl.textContent = "Radar";
      }
    }
    const pipeTabBtn = document.getElementById("gsrTabPipeline");
    if (pipeTabBtn) {
      pipeTabBtn.textContent = outDue.totalDue > 0
        ? ("Pipeline (" + parts.pipeline.length + " \u00b7 " + outDue.totalDue + " Due)")
        : ("Pipeline (" + parts.pipeline.length + ")");
    }

    const sub = document.getElementById("gsrCockpitSub");
    if (sub) {
      const pct = state.desktopStatus.health_pct != null ? (state.desktopStatus.health_pct.toFixed(1) + "% health") : "Live feed";
      sub.textContent = state.opportunities.length + " roles \u00b7 " + pct;
    }

    const pinBtn = document.getElementById("gsrCkPinBtn");
    if (pinBtn) pinBtn.classList.toggle("active", Boolean(state.desktopStatus.widget_on_top));
  }

  function renderInbox(parts) {
    const toolbar = document.getElementById("gsrCkToolbar");
    const body = document.getElementById("gsrCkBody");
    const list = state.inboxMode === "all" ? parts.inboxAll : parts.inboxEligible;
    const home = loadHomeCoords();
    const skills = loadProfileSkills();

    toolbar.innerHTML =
      '<div class="ck-filter-pills">' +
        '<button type="button" class="mini-pill' + (state.inboxMode === "eligible" ? " active" : "") + '" data-imode="eligible">Eligible (' + parts.inboxEligible.length + ")</button>" +
        '<button type="button" class="mini-pill' + (state.inboxMode === "all" ? " active" : "") + '" data-imode="all">All (' + parts.inboxAll.length + ")</button>" +
      "</div>" +
      "<span>\u2605 Shortlist \u00b7 \u2715 Dismiss</span>";

    toolbar.querySelectorAll("[data-imode]").forEach((b) => {
      b.addEventListener("click", () => {
        state.inboxMode = b.getAttribute("data-imode");
        renderAll();
      });
    });

    if (!list.length) {
      body.innerHTML =
        '<div class="empty-box">' +
          '<strong style="color:var(--gsr-text-primary,#fff)">Inbox Zero</strong><br />' +
          "No unseen roles match your current Hard Gates.<br />Switch to <strong>All</strong> or check <strong>Pipeline</strong> for active applications." +
        "</div>";
      return;
    }

    body.innerHTML = list.slice(0, 35).map((item) => {
      const o = item.opp;
      const id = String(o.id || "");
      const lat = Number(o.lat), lon = Number(o.lon != null ? o.lon : o.lng);
      const dist = (home && Number.isFinite(lat) && Number.isFinite(lon))
        ? Math.round(haversineMiles(home.lat, home.lon, lat, lon))
        : null;
      const reg = resolveRegion(o);
      const cl = reg && reg.migration_baseline && reg.migration_baseline.club_cluster_35mi;
      const matched = computeSkillOverlap(o, skills);
      const track = getCompTrack(o);

      const chips = [];
      if (item.dDays !== null && item.dDays >= 0 && item.dDays <= 7) {
        chips.push('<span class="rchip warn">Closes ' + (item.dDays === 0 ? "today" : (item.dDays + "d")) + "</span>");
      } else if (item.freshHrs !== null && item.freshHrs <= 48) {
        chips.push('<span class="rchip fresh">New ' + (item.freshHrs < 24 ? (item.freshHrs + "h") : "1d") + "</span>");
      }
      chips.push('<span class="rchip ' + (track === "paid" ? "purp" : "") + '">' + escHtml(track.toUpperCase()) + "</span>");
      if (dist !== null) {
        if (dist <= 45) chips.push('<span class="rchip teal">' + dist + " mi commute</span>");
        else chips.push('<span class="rchip">' + dist + " mi" + (cl ? (" \u00b7 " + cl.count_35mi + " clubs") : "") + "</span>");
      } else if (cl) {
        chips.push('<span class="rchip teal">' + cl.count_35mi + " clubs/35m</span>");
      }
      if (matched.length) {
        chips.push('<span class="rchip fresh">' + matched.length + " skill" + (matched.length > 1 ? "s" : "") + " fit</span>");
      }
      buildSpecIntelChips(o).forEach((c) => chips.push(c));

      const closingCls = (item.dDays !== null && item.dDays >= 0 && item.dDays <= 3) ? " closing" : "";
      return (
        '<div class="rcard' + closingCls + '" data-rid="' + escHtml(id) + '">' +
          '<div class="rc-top">' +
            '<div style="min-width:0">' +
              '<div class="rc-title">' + escHtml(o.title || "Role") + "</div>" +
              '<div class="rc-org">' + escHtml(o.org || o.club || "Club") + (o.location ? (" \u00b7 " + escHtml(o.location)) : "") + "</div>" +
            "</div>" +
          "</div>" +
          '<div class="rc-badges">' + chips.join("") + "</div>" +
          buildSpecDiffHtml(o) +
          '<div class="rc-actions">' +
            '<button type="button" class="act-btn star" data-act="shortlist" title="Add to CRM Shortlist">\u2605 Shortlist</button>' +
            '<button type="button" class="act-btn" data-act="inspect" title="Open Role Fit in Full Map">Inspect \u2197</button>' +
            '<button type="button" class="act-btn live" data-act="live" title="Open Live Here relocation view in Full Map">Live Here</button>' +
            '<button type="button" class="act-btn dismiss" data-act="dismiss" title="Dismiss across Widget & Map">\u2715</button>' +
          "</div>" +
        "</div>"
      );
    }).join("");

    body.querySelectorAll(".rcard").forEach((card) => {
      const rid = card.getAttribute("data-rid");
      card.querySelectorAll("[data-act]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.getAttribute("data-act");
          if (act === "shortlist") {
            setCrmStatus(rid, CRM_STATUS.SHORTLIST);
            showToast("Shortlisted to Pipeline");
          } else if (act === "dismiss") {
            setCrmStatus(rid, CRM_STATUS.DISMISSED);
            showToast("Role dismissed");
          } else if (act === "inspect") {
            apiCall("open_role_in_full_app", rid, "fit");
          } else if (act === "live") {
            apiCall("open_role_in_full_app", rid, "live");
          }
        });
      });
    });
    bindSpecIntelHandlers(body);
  }

  function renderPipeline(parts) {
    const toolbar = document.getElementById("gsrCkToolbar");
    const body = document.getElementById("gsrCkBody");

    const cntS = parts.pipeline.filter((x) => x.status === CRM_STATUS.SHORTLIST).length;
    const cntA = parts.pipeline.filter((x) => x.status === CRM_STATUS.APPLIED).length;
    const cntI = parts.pipeline.filter((x) => x.status === CRM_STATUS.INTERVIEW).length;
    const outDue = getWidgetDueOutreach();

    toolbar.innerHTML =
      "<span>S:<strong>" + cntS + "</strong> \u00b7 A:<strong>" + cntA + "</strong> \u00b7 I:<strong>" + cntI + "</strong>" +
        (outDue.totalDue > 0 ? (' \u00b7 <strong style="color:var(--gsr-gap-text,#fda4af)">' + outDue.totalDue + " Due</strong>") : "") +
      "</span>" +
      '<button type="button" class="mini-pill" id="gsrWkOpenOutreachBtn" title="Open Hiring-Manager Outreach & Contacts in Full App">Outreach (' + outDue.totalContacts + ") \u2197</button>";

    const openOutBtn = document.getElementById("gsrWkOpenOutreachBtn");
    if (openOutBtn) {
      openOutBtn.addEventListener("click", () => {
        apiCall("open_outreach_crm", "", outDue.totalDue > 0 ? "due" : "all");
      });
    }

    const dueHtml = outDue.dueItems.length
      ? '<div class="pcard" id="gsrWidgetOutreachDueBox" style="border-color:var(--gsr-gap-border,rgba(251,113,133,0.5))">' +
          '<h4><span>Outreach Follow-Ups Due (' + outDue.totalDue + ')</span><span style="color:var(--gsr-gap-text,#fda4af);text-transform:none">' +
            (outDue.overdue > 0 ? (outDue.overdue + " Overdue") : "Due Today") +
          "</span></h4>" +
          outDue.dueItems.map((entry) => {
            const it = entry.item;
            const fs = entry.fs;
            const badgeCls = fs.kind === "overdue" ? "urg" : "warn";
            const slotChip = it.cvSlotLabel
              ? '<span class="rchip purp">' + escHtml(String(it.cvSlotLabel).slice(0, 22)) + "</span>"
              : "";
            return (
              '<div class="rcard closing" data-oid="' + escHtml(it.id) + '">' +
                '<div class="rc-top">' +
                  '<div style="min-width:0">' +
                    '<div class="rc-title">' + escHtml(it.contactName || "Hiring Manager") + (it.contactTitle ? (" \u00b7 " + escHtml(it.contactTitle)) : "") + "</div>" +
                    '<div class="rc-org">' + escHtml(it.org || "Club") + (it.roleTitle ? (" \u2014 " + escHtml(it.roleTitle)) : "") + "</div>" +
                  "</div>" +
                  '<span class="rchip ' + badgeCls + '">' + escHtml(fs.label) + "</span>" +
                "</div>" +
                '<div class="rc-badges">' +
                  (it.channel ? '<span class="rchip">' + escHtml(String(it.channel).toUpperCase()) + "</span>" : "") +
                  slotChip +
                "</div>" +
                (it.notes ? '<div style="font-size:10px;color:var(--gsr-text-secondary,#cbd5e1);line-height:1.35">' + escHtml(String(it.notes).slice(0, 120)) + "</div>" : "") +
                '<div class="rc-actions">' +
                  '<button type="button" class="act-btn star" data-oact="bump" title="Log follow-up sent today and schedule next in +7 days">Log +7d</button>' +
                  '<button type="button" class="act-btn live" data-oact="replied" title="Mark contact as Replied">Replied</button>' +
                  '<button type="button" class="act-btn" data-oact="crm" title="Open in Pipeline CRM Outreach tab">Open CRM \u2197</button>' +
                  (it.roleId ? '<button type="button" class="act-btn" data-oact="role" data-rid="' + escHtml(it.roleId) + '">Role \u2197</button>' : "") +
                "</div>" +
              "</div>"
            );
          }).join("") +
        "</div>"
      : "";

    function bindOutreachDueActions() {
      body.querySelectorAll("[data-oid]").forEach((card) => {
        const oid = card.getAttribute("data-oid");
        card.querySelectorAll("[data-oact]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const act = btn.getAttribute("data-oact");
            if (act === "bump") {
              updateWidgetOutreach(oid, {
                status: "followed_up",
                lastTouchDate: todayIsoW(),
                nextFollowUpDate: addDaysIsoW(todayIsoW(), 7)
              }, "Follow-up logged (+7d)");
            } else if (act === "replied") {
              updateWidgetOutreach(oid, {
                status: "replied",
                lastTouchDate: todayIsoW()
              }, "Marked Replied");
            } else if (act === "crm") {
              apiCall("open_outreach_crm", "", "due");
            } else if (act === "role") {
              const rid = btn.getAttribute("data-rid");
              if (rid) apiCall("open_role_in_full_app", rid, "fit");
            }
          });
        });
      });
    }

    if (!parts.pipeline.length && !outDue.dueItems.length) {
      body.innerHTML =
        '<div class="empty-box">' +
          '<strong style="color:var(--gsr-text-primary,#fff)">Your Pipeline is Empty</strong><br />' +
          "Click <strong>\u2605 Shortlist</strong> on any role in Inbox (or in the Full Map) to track closing deadlines, follow-ups, and export 1-click Apply Packs." +
        "</div>";
      return;
    }

    if (!parts.pipeline.length && outDue.dueItems.length) {
      body.innerHTML = dueHtml;
      bindOutreachDueActions();
      return;
    }

    body.innerHTML = dueHtml + parts.pipeline.map((item) => {
      const o = item.opp;
      const id = String(o.id || "");
      const rec = item.rec || {};
      const chips = [];

      if (item.dDays !== null && item.dDays >= 0 && item.dDays <= 5) {
        chips.push('<span class="rchip warn">Closes ' + (item.dDays === 0 ? "today" : ("in " + item.dDays + "d")) + "</span>");
      }
      if (item.status === CRM_STATUS.APPLIED && (rec.appliedAt || rec.updatedAt)) {
        const ms = parseDateMs(rec.appliedAt || rec.updatedAt);
        if (ms) {
          const daysAgo = Math.floor((Date.now() - ms) / 86400000);
          if (daysAgo >= 10) chips.push('<span class="rchip warn">Applied ' + daysAgo + "d ago \u00b7 Follow up?</span>");
          else chips.push('<span class="rchip">Applied ' + daysAgo + "d ago</span>");
        }
      }
      if (item.status === CRM_STATUS.INTERVIEW) {
        chips.push('<span class="rchip fresh">Interview Stage</span>');
      }
      const roleDueCnt = outDue.dueItems.filter((e) => (e.item.roleId && String(e.item.roleId) === id) || (e.item.org && String(e.item.org).toLowerCase() === String(o.org || o.club || '').toLowerCase())).length;
      if (roleDueCnt > 0) chips.push('<span class="rchip urg">' + roleDueCnt + ' Outreach Due</span>');
      buildSpecIntelChips(o).forEach((c) => chips.push(c));

      const closingCls = (item.dDays !== null && item.dDays >= 0 && item.dDays <= 3) ? " closing" : "";
      const jdUrl = o.url || o.applyUrl || "";
      return (
        '<div class="rcard' + closingCls + '" data-rid="' + escHtml(id) + '">' +
          '<div class="rc-top">' +
            '<div style="min-width:0">' +
              '<div class="rc-title">' + escHtml(o.title || "Role") + "</div>" +
              '<div class="rc-org">' + escHtml(o.org || o.club || "Club") + (o.location ? (" \u00b7 " + escHtml(o.location)) : "") + "</div>" +
            "</div>" +
            '<select class="stage-sel" data-stage-sel="' + escHtml(id) + '" title="Update CRM Stage">' +
              '<option value="' + escHtml(CRM_STATUS.SHORTLIST) + '"' + (item.status === CRM_STATUS.SHORTLIST ? " selected" : "") + ">Shortlist</option>" +
              '<option value="' + escHtml(CRM_STATUS.APPLIED) + '"' + (item.status === CRM_STATUS.APPLIED ? " selected" : "") + ">Applied</option>" +
              '<option value="' + escHtml(CRM_STATUS.INTERVIEW) + '"' + (item.status === CRM_STATUS.INTERVIEW ? " selected" : "") + ">Interview</option>" +
              '<option value="">Remove</option>' +
            "</select>" +
          "</div>" +
          (chips.length ? '<div class="rc-badges">' + chips.join("") + "</div>" : "") +
          buildSpecDiffHtml(o) +
          '<div class="rc-actions">' +
            '<button type="button" class="act-btn star" data-pact="dossier" title="Save or copy Markdown Prep Dossier">Apply Pack .md</button>' +
            '<button type="button" class="act-btn" data-pact="inspect">Inspect \u2197</button>' +
            (jdUrl ? '<button type="button" class="act-btn live" data-pact="jd" data-url="' + escHtml(jdUrl) + '">Open JD \u2197</button>' : "") +
          "</div>" +
        "</div>"
      );
    }).join("");

    body.querySelectorAll("[data-stage-sel]").forEach((sel) => {
      sel.addEventListener("change", () => {
        const rid = sel.getAttribute("data-stage-sel");
        setCrmStatus(rid, sel.value);
        showToast(sel.value ? ("Stage -> " + sel.options[sel.selectedIndex].text) : "Removed from Pipeline");
      });
    });

    body.querySelectorAll(".rcard[data-rid]").forEach((card) => {
      const rid = card.getAttribute("data-rid");
      const opp = state.opportunities.find((x) => String(x.id) === rid);
      card.querySelectorAll("[data-pact]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.getAttribute("data-pact");
          if (act === "dossier" && opp) exportDossier(opp);
          else if (act === "inspect") apiCall("open_role_in_full_app", rid, "fit");
          else if (act === "jd") {
            const u = btn.getAttribute("data-url");
            if (u) apiCall("open_external_url", u);
          }
        });
      });
    });
    bindOutreachDueActions();
    bindSpecIntelHandlers(body);
  }

  function renderPulse() {
    const toolbar = document.getElementById("gsrCkToolbar");
    const body = document.getElementById("gsrCkBody");

    const ds = state.desktopStatus;
    const hl = (state.coverage && state.coverage.headline) || {};
    const pct = ds.health_pct != null ? ds.health_pct : Number(hl.verified_working_pct_mapped || 0);
    const barColor = pct >= 90 ? "#10b981" : (pct >= 80 ? "#f59e0b" : "#ef4444");
    const verified = hl.verified_working != null ? hl.verified_working : "--";
    const mapped = hl.mapped_clubs != null ? hl.mapped_clubs : "--";

    toolbar.innerHTML =
      "<span>Last sync: <strong>" + escHtml(ds.last_sync_utc || "Live") + "</strong></span>" +
      '<button type="button" class="mini-pill active" id="gsrPulseSyncBtn">Sync Now</button>';

    let seasHtml = '<div class="kv-row"><span>Seasonal feed</span><strong>Loading...</strong></div>';
    if (state.seasonal) {
      const ov = state.seasonal.overall || state.seasonal.summary || state.seasonal;
      const peak = ov.peak_week_label || ov.peak_week || "Active";
      const topLeagues = Array.isArray(state.seasonal.top_leagues) ? state.seasonal.top_leagues : [];
      const topTxt = topLeagues.slice(0, 3).map((l) => (l.league || l.name || "") + (l.count ? (" (" + l.count + ")") : "")).filter(Boolean).join(", ");
      seasHtml =
        '<div class="kv-row"><span>Observed Peak Window</span><strong>' + escHtml(peak) + "</strong></div>" +
        (topTxt ? '<div style="font-size:10.5px;color:var(--gsr-text-secondary,#cbd5e1);line-height:1.4">Top active leagues: ' + escHtml(topTxt) + "</div>" : "");
    }

    body.innerHTML =
      '<div class="pcard">' +
        '<h4><span>Scraper Reliability</span><span style="color:' + barColor + '">' + (pct ? pct.toFixed(1) + "%" : "--") + "</span></h4>" +
        '<div class="bar-track"><div class="bar-fill" style="width:' + Math.max(4, Math.min(100, pct || 0)) + "%;background:" + barColor + '"></div></div>' +
        '<div class="kv-row"><span>Verified Clubs</span><strong>' + escHtml(verified + " / " + mapped) + "</strong></div>" +
        '<div class="kv-row"><span>Live Roles Indexed</span><strong>' + escHtml(state.opportunities.length) + "</strong></div>" +
        '<div class="kv-row"><span>Clubs Needing Triage</span><strong>' + escHtml(ds.triage_count) + "</strong></div>" +
        '<div class="rc-actions">' +
          '<button type="button" class="act-btn star" id="gsrPulseHealthBtn">Coverage &amp; Health Tab \u2197</button>' +
          '<button type="button" class="act-btn" id="gsrPulseMapBtn">Open Full Map \u2197</button>' +
        "</div>" +
      "</div>" +
      '<div class="pcard">' +
        '<h4><span>Market Hiring Pulse</span><span style="color:var(--gsr-leak-text,#5eead4);text-transform:none">Seasonal</span></h4>' +
        seasHtml +
      "</div>" +
      (function () {
        const cv = (ds && ds.cv_status) || { loaded: false };
        const badge = cv.loaded ? ('<span style="color:var(--gsr-ok-text,#34d399);text-transform:none">Loaded</span>') : ('<span style="color:var(--gsr-warn-text,#fbbf24);text-transform:none">Not Set</span>');
        const detail = cv.loaded
          ? '<div class="kv-row"><span>File</span><strong>' + escHtml(cv.filename) + '</strong></div>' +
            '<div class="kv-row"><span>Evidence Bank</span><strong>' + escHtml(cv.bullet_count + " bullets / " + cv.skill_count + " skills") + '</strong></div>' +
            '<div style="font-size:10px;color:#94a3b8;line-height:1.35">Private in %APPDATA% (never pushed to Git).</div>'
          : '<div style="font-size:10.5px;color:var(--gsr-text-secondary,#cbd5e1);line-height:1.4">Upload your CV (.pdf, .docx, .md) locally to unlock 1-click Rubric Scorecards &amp; grounded Cover Letter Packs.</div>';
        return (
          '<div class="pcard" id="gsrPulseCvCard">' +
            '<h4><span>Local CV Evidence Bank</span>' + badge + '</h4>' +
            detail +
            '<div class="rc-actions">' +
              '<button type="button" class="act-btn star" id="gsrPulseUploadCvBtn">' + (cv.loaded ? "Replace CV..." : "Upload CV...") + '</button>' +
              (cv.loaded ? '<button type="button" class="act-btn dismiss" id="gsrPulseClearCvBtn" title="Remove local CV bank">Clear</button>' : "") +
            '</div>' +
          '</div>'
        );
      })() +
      '<div class="pcard">' +
        '<h4><span>Companion Preferences</span></h4>' +
        '<label class="toggle-row"><span>Always on Top</span><input type="checkbox" id="gsrPrefOnTop"' + (ds.widget_on_top ? " checked" : "") + " /></label>" +
        '<label class="toggle-row"><span>Mute Toast Sound</span><input type="checkbox" id="gsrPrefMute"' + (ds.mute_sound ? " checked" : "") + " /></label>" +
        '<label class="toggle-row"><span>Launch Collapsed (Ambient Pill)</span><input type="checkbox" id="gsrPrefCollapsed"' + (!ds.widget_start_expanded ? " checked" : "") + " /></label>" +
      "</div>";

    const syncBtn = document.getElementById("gsrPulseSyncBtn");
    if (syncBtn) {
      syncBtn.addEventListener("click", () => {
        showToast("Syncing live feed & health...");
        apiCall("check_now");
        refreshAllData();
      });
    }
    const hBtn = document.getElementById("gsrPulseHealthBtn");
    if (hBtn) hBtn.addEventListener("click", () => apiCall("open_health_tab"));
    const mBtn = document.getElementById("gsrPulseMapBtn");
    if (mBtn) mBtn.addEventListener("click", () => apiCall("open_full_app"));

    const chkTop = document.getElementById("gsrPrefOnTop");
    if (chkTop) chkTop.addEventListener("change", () => apiCall("toggle_on_top"));
    const chkMute = document.getElementById("gsrPrefMute");
    if (chkMute) chkMute.addEventListener("change", () => apiCall("toggle_mute"));
    const chkCol = document.getElementById("gsrPrefCollapsed");
    if (chkCol) chkCol.addEventListener("change", () => apiCall("set_start_expanded", !chkCol.checked));
    const upCvBtn = document.getElementById("gsrPulseUploadCvBtn");
    if (upCvBtn) upCvBtn.addEventListener("click", async () => {
      const res = await apiCall("upload_cv_dialog");
      if (res && res.ok && res.status) {
        state.desktopStatus.cv_status = res.status;
        showToast("CV Loaded: " + res.status.skill_count + " skills");
        renderAll();
      } else if (res && res.error) {
        showToast("CV Error: " + res.error);
      }
    });
    const clrCvBtn = document.getElementById("gsrPulseClearCvBtn");
    if (clrCvBtn) clrCvBtn.addEventListener("click", async () => {
      const res = await apiCall("clear_cv");
      if (res && res.ok) {
        state.desktopStatus.cv_status = { loaded: false };
        showToast("Local CV cleared");
        renderAll();
      }
    });
  }

  function renderAll() {
    const parts = partitionRoles();
    renderPill(parts);

    const tIn = document.getElementById("gsrTabInbox");
    const tPi = document.getElementById("gsrTabPipeline");
    const outDueTab = getWidgetDueOutreach();
    if (tIn) tIn.textContent = "Inbox (" + parts.inboxEligible.length + ")";
    if (tPi) {
      tPi.textContent = outDueTab.totalDue > 0
        ? ("Pipeline (" + parts.pipeline.length + " \u00b7 " + outDueTab.totalDue + " Due)")
        : ("Pipeline (" + parts.pipeline.length + ")");
    }

    document.querySelectorAll(".ck-tab").forEach((t) => {
      t.classList.toggle("active", t.getAttribute("data-tab") === state.activeTab);
    });

    if (state.expanded) {
      try {
        if (state.activeTab === "inbox") renderInbox(parts);
        else if (state.activeTab === "pipeline") renderPipeline(parts);
        else renderPulse();
      } catch (err) {
        try { console.error("GSR widget tab render error:", err); } catch (_) {}
      }
    }
  }

  function setExpandedUI(expanded) {
    state.expanded = Boolean(expanded);
    document.body.classList.toggle("expanded", state.expanded);
    renderAll();
  }

  async function toggleExpanded(targetState) {
    const next = typeof targetState === "boolean" ? targetState : !state.expanded;
    const resizePromise = apiCall("set_widget_expanded", next);
    try {
      setExpandedUI(next);
    } catch (err) {
      try { console.error("GSR widget setExpandedUI error:", err); } catch (_) {}
    }
    await resizePromise;
  }

  function bindUI() {
    // Mount Display Settings gear button in both collapsed Pill and expanded Cockpit headers
    function openDisplaySettingsFromWidget() {
      apiCall("open_display_settings").catch(() => {
        apiCall("show_full_app");
      });
    }
    const pillExp = document.getElementById("gsrPillExpandBtn");
    if (pillExp && pillExp.parentElement && !document.getElementById("gsrPillSettingsBtn")) {
      const g1 = document.createElement("button");
      g1.type = "button";
      g1.id = "gsrPillSettingsBtn";
      g1.className = "icon-btn";
      g1.title = "Open Display Settings (Themes & Skins)";
      g1.textContent = "\u2699";
      g1.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openDisplaySettingsFromWidget();
      });
      pillExp.insertAdjacentElement("beforebegin", g1);
    }
    const ckCol = document.getElementById("gsrCkCollapseBtn");
    if (ckCol && ckCol.parentElement && !document.getElementById("gsrCkSettingsBtn")) {
      const g2 = document.createElement("button");
      g2.type = "button";
      g2.id = "gsrCkSettingsBtn";
      g2.className = "icon-btn";
      g2.title = "Open Display Settings (Themes & Skins)";
      g2.textContent = "\u2699";
      g2.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openDisplaySettingsFromWidget();
      });
      ckCol.insertAdjacentElement("beforebegin", g2);
    }

    document.getElementById("gsrPillExpandBtn").addEventListener("click", () => toggleExpanded(true));
    document.getElementById("gsrPillMapBtn").addEventListener("click", () => apiCall("open_full_app"));
    document.getElementById("gsrPillDrag").addEventListener("dblclick", () => toggleExpanded(true));

    document.getElementById("gsrCkCollapseBtn").addEventListener("click", () => toggleExpanded(false));
    document.getElementById("gsrCkMapBtn").addEventListener("click", () => apiCall("open_full_app"));
    document.getElementById("gsrCkPinBtn").addEventListener("click", () => apiCall("toggle_on_top"));

    document.querySelectorAll(".ck-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        state.activeTab = tab.getAttribute("data-tab") || "inbox";
        renderAll();
      });
    });

    window.addEventListener("gsr-crm-external-sync", () => {
    renderAll();
  });

  window.addEventListener("storage", (ev) => {
      if (!ev || !ev.key) return;
      if (ev.key === CRM_KEY || ev.key === GATES_KEY || ev.key === HOME_KEY || ev.key === PROFILE_KEY) {
        pushFilterSyncToDesktop();
        renderAll();
      }
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && state.expanded) toggleExpanded(false);
    });
  }

  function onDesktopSync(statusObj, forceReloadFeed) {
    if (statusObj && typeof statusObj === "object") {
      state.desktopStatus = Object.assign({}, state.desktopStatus, statusObj);
      if (typeof statusObj.widget_expanded === "boolean" && statusObj.widget_expanded !== state.expanded) {
        setExpandedUI(statusObj.widget_expanded);
      }
    }
    if (forceReloadFeed || !state.opportunities.length) {
      refreshAllData();
    } else {
      renderAll();
    }
  }

  function init() {
    bindUI();
    const bootstrap = () => {
      apiCall("get_widget_status").then((st) => {
        if (st && typeof st === "object") {
          state.desktopStatus = Object.assign({}, state.desktopStatus, st);
          setExpandedUI(Boolean(st.widget_expanded));
        }
        refreshAllData();
      });
    };
    if (window.pywebview && window.pywebview.api) bootstrap();
    else {
      window.addEventListener("pywebviewready", bootstrap, { once: true });
      setTimeout(bootstrap, 350);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRWidget = {
    onDesktopSync: onDesktopSync,
    setExpandedUI: setExpandedUI,
    refresh: refreshAllData,
    getState: () => ({
      expanded: state.expanded,
      activeTab: state.activeTab,
      opportunities: state.opportunities.length
    })
  };
})();
