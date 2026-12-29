(function initGsrCvVault() {
  "use strict";

  const TRACK_OPTIONS = [
    "Scouting / Talent ID",
    "Video Analysis",
    "Data / Quantitative"
  ];

  const DEFAULT_TARGET_SKILLS = [
    "Wyscout",
    "Hudl / SportsCode",
    "FA Talent ID",
    "UEFA Licence",
    "StatsBomb",
    "Metrica Tracking",
    "SkillCorner",
    "Impect",
    "Opta",
    "Tableau",
    "Power BI",
    "SQL",
    "Python",
    "PyTorch",
    "R",
    "Git / Software Engineering",
    "Staff Leadership",
    "BASES / UKSCA",
    "Spark"
  ];

  const DISCIPLINE_META = {
    general: { short: "S1", tag: "General", accent: "#a78bfa" },
    scouting: { short: "S2", tag: "Scouting", accent: "#34d399" },
    video: { short: "S3", tag: "Video", accent: "#38bdf8" },
    data: { short: "S4", tag: "Data / ML", accent: "#f472b6" },
    custom: { short: "S5", tag: "Custom", accent: "#fbbf24" }
  };

  const state = {
    vault: null,
    editingRenameSlot: null,
    openProjSlot: null,
    confirmDeleteSlot: null,
    confirmClearProjSlot: null,
    projDrafts: {},
    projImpactCache: {},
    gapSuggestionsCache: {},
    toastMsg: "",
    toastKind: "info"
  };

  function getApi() {
    return (window.pywebview && window.pywebview.api) ? window.pywebview.api : null;
  }

  function isDesktopBridge() {
    const api = getApi();
    return !!(api && typeof api.get_cv_vault === "function");
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setToast(msg, kind) {
    state.toastMsg = msg || "";
    state.toastKind = kind || "info";
    const el = document.getElementById("gsrVaultToast");
    if (el) {
      el.textContent = state.toastMsg;
      el.className = "gsr-v-toast " + (state.toastMsg ? ("show " + state.toastKind) : "");
    }
    if (state.toastMsg) {
      setTimeout(() => {
        if (state.toastMsg === msg) {
          state.toastMsg = "";
          const cur = document.getElementById("gsrVaultToast");
          if (cur) cur.className = "gsr-v-toast";
        }
      }, 4200);
    }
  }

  function injectStyles() {
    if (document.getElementById("gsrCvVaultStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrCvVaultStyles";
    st.textContent = `
      #gsrCvVaultBackdrop, #gsrCvPdfBackdrop {
        position: fixed; inset: 0;
        background: rgba(6, 6, 12, 0.8); backdrop-filter: blur(5px);
        display: none; align-items: center; justify-content: center; padding: 16px;
      }
      #gsrCvVaultBackdrop { z-index: 10040; }
      #gsrCvPdfBackdrop { z-index: 10090; }
      #gsrCvVaultBackdrop.open, #gsrCvPdfBackdrop.open { display: flex; }

      #gsrCvVaultModal {
        width: min(1040px, 96vw); max-height: 91vh; overflow: hidden;
        background: #0d0d13; color: #e2e8f0;
        border: 1px solid rgba(167, 139, 250, 0.45); border-radius: 14px;
        box-shadow: 0 24px 70px rgba(0, 0, 0, 0.72);
        display: flex; flex-direction: column;
      }
      #gsrCvPdfModal {
        width: min(980px, 95vw); height: 88vh; overflow: hidden;
        background: #0d0d13; color: #e2e8f0;
        border: 1px solid rgba(45, 212, 191, 0.5); border-radius: 14px;
        box-shadow: 0 28px 80px rgba(0, 0, 0, 0.82);
        display: flex; flex-direction: column;
      }
      .gsr-v-hdr {
        padding: 13px 16px; border-bottom: 1px solid rgba(255,255,255,0.1);
        background: linear-gradient(135deg, rgba(124,58,237,0.2), rgba(13,13,19,0.95));
        display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      }
      .gsr-v-hdr h3 { margin: 0; font-size: 15px; font-weight: 800; color: #f8fafc; }
      .gsr-v-hdr .sub { font-size: 11px; color: #94a3b8; margin-top: 3px; }
      .gsr-v-hdr-acts { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }

      .gsr-v-body {
        padding: 14px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
      }
      .gsr-v-toast {
        display: none; padding: 8px 12px; border-radius: 8px; font-size: 11.5px; font-weight: 700;
      }
      .gsr-v-toast.show { display: block; }
      .gsr-v-toast.info { background: rgba(124,58,237,0.18); border: 1px solid rgba(167,139,250,0.45); color: #e9d5ff; }
      .gsr-v-toast.ok { background: rgba(16,185,129,0.18); border: 1px solid rgba(52,211,153,0.45); color: #a7f3d0; }
      .gsr-v-toast.warn { background: rgba(245,158,11,0.18); border: 1px solid rgba(251,191,36,0.5); color: #fde68a; }
      .gsr-v-toast.err { background: rgba(244,63,94,0.18); border: 1px solid rgba(251,113,133,0.5); color: #fecdd3; }

      .gsr-v-grid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 11px;
      }
      .gsr-v-card {
        background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.1);
        border-radius: 11px; padding: 12px; display: flex; flex-direction: column; gap: 9px;
      }
      .gsr-v-card.loaded { border-color: rgba(167,139,250,0.38); }
      .gsr-v-card.proj-on { box-shadow: inset 0 0 0 1px rgba(245,158,11,0.38); }

      .gsr-v-card-top {
        display: flex; align-items: flex-start; justify-content: space-between; gap: 8px;
      }
      .gsr-v-slot-badge {
        display: inline-flex; align-items: center; gap: 5px;
        padding: 2px 8px; border-radius: 999px; font-size: 10px; font-weight: 800;
        text-transform: uppercase; letter-spacing: 0.04em;
        background: rgba(255,255,255,0.07); color: #e2e8f0; border: 1px solid rgba(255,255,255,0.15);
      }
      .gsr-v-name { font-size: 13.5px; font-weight: 800; color: #f8fafc; margin-top: 4px; }
      .gsr-v-file { font-size: 11px; color: #cbd5e1; word-break: break-word; }
      .gsr-v-meta { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
      .gsr-v-pill {
        font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 999px;
        background: rgba(255,255,255,0.06); color: #cbd5e1; border: 1px solid rgba(255,255,255,0.12);
      }
      .gsr-v-pill.ok { background: rgba(16,185,129,0.16); color: #6ee7b7; border-color: rgba(52,211,153,0.4); }
      .gsr-v-pill.adapt { background: rgba(245,158,11,0.16); color: #fde68a; border-color: rgba(251,191,36,0.4); }
      .gsr-v-pill.track { background: rgba(124,58,237,0.18); color: #ddd6fe; border-color: rgba(167,139,250,0.4); }
      .gsr-v-pill.proj { background: rgba(245,158,11,0.22); color: #fcd34d; border-color: rgba(251,191,36,0.55); }

      .gsr-v-acts { display: flex; flex-wrap: wrap; gap: 6px; margin-top: auto; }
      .gsr-v-btn {
        border-radius: 7px; padding: 5px 9px; font-size: 11px; font-weight: 800;
        cursor: pointer; border: 1px solid rgba(255,255,255,0.18);
        background: rgba(255,255,255,0.06); color: #f1f5f9; white-space: nowrap;
      }
      .gsr-v-btn:hover:not(:disabled) { border-color: #a78bfa; background: rgba(124,58,237,0.22); }
      .gsr-v-btn:disabled { opacity: 0.42; cursor: not-allowed; }
      .gsr-v-btn.primary { background: linear-gradient(135deg,#7c3aed,#5b21b6); border-color: #c4b5fd; color: #fff; }
      .gsr-v-btn.teal { background: rgba(20,184,166,0.18); border-color: rgba(45,212,191,0.5); color: #99f6e4; }
      .gsr-v-btn.amber { background: rgba(245,158,11,0.18); border-color: rgba(251,191,36,0.5); color: #fde68a; }
      .gsr-v-btn.danger { background: rgba(244,63,94,0.14); border-color: rgba(251,113,133,0.45); color: #fda4af; }
      .gsr-v-btn.danger.confirm { background: #e11d48; border-color: #fda4af; color: #fff; }

      .gsr-v-rename-box {
        background: rgba(10,10,16,0.75); border: 1px solid rgba(167,139,250,0.35);
        border-radius: 8px; padding: 8px; display: flex; flex-direction: column; gap: 7px;
      }
      .gsr-v-input, .gsr-v-textarea {
        width: 100%; box-sizing: border-box; background: #09090f; color: #f8fafc;
        border: 1px solid rgba(255,255,255,0.2); border-radius: 6px; padding: 6px 8px;
        font-size: 11.5px; font-family: inherit;
      }
      .gsr-v-input:focus, .gsr-v-textarea:focus { outline: none; border-color: #a78bfa; }

      .gsr-v-proj-drawer {
        grid-column: 1 / -1;
        background: linear-gradient(180deg, rgba(245,158,11,0.08), rgba(13,13,20,0.95));
        border: 1px solid rgba(251,191,36,0.48); border-radius: 11px; padding: 13px;
        display: flex; flex-direction: column; gap: 10px;
      }
      .gsr-v-guard {
        padding: 7px 10px; border-radius: 7px; font-size: 11px; line-height: 1.4;
        background: rgba(245,158,11,0.16); border: 1px solid rgba(251,191,36,0.5); color: #fde68a;
      }
      .gsr-v-chip-pool { display: flex; flex-wrap: wrap; gap: 5px; }
      .gsr-v-chip {
        padding: 3px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.05); color: #cbd5e1;
      }
      .gsr-v-chip.on {
        background: rgba(245,158,11,0.26); border-color: #fbbf24; color: #fef3c7;
      }
      .gsr-v-impact {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 8px;
        padding: 9px; border-radius: 8px;
        background: rgba(16,185,129,0.08); border: 1px solid rgba(52,211,153,0.35);
      }
      .gsr-v-impact-cell .k { font-size: 10px; text-transform: uppercase; color: #94a3b8; font-weight: 700; }
      .gsr-v-impact-cell .v { font-size: 14px; font-weight: 800; color: #f8fafc; margin-top: 2px; }

      .gsr-v-pdf-frame {
        flex: 1; width: 100%; border: none; background: #14141c;
      }
      .gsr-v-topbtn {
        background: linear-gradient(135deg, rgba(124,58,237,0.28), rgba(20,184,166,0.22));
        color: #f5f3ff; border: 1px solid rgba(167,139,250,0.6); border-radius: 8px;
        padding: 5px 10px; font-size: 11.5px; font-weight: 800; cursor: pointer;
        display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
      }
      .gsr-v-topbtn:hover { background: linear-gradient(135deg, #7c3aed, #0d9488); color: #fff; }
      .gsr-v-topbtn.floating {
        position: fixed; top: 12px; right: 14px; z-index: 9500;
        box-shadow: 0 8px 24px rgba(0,0,0,0.45);
      }
    `;
    document.head.appendChild(st);
  }

  async function fetchVault(force) {
    if (!force && state.vault) return state.vault;
    const api = getApi();
    if (api && typeof api.get_cv_vault === "function") {
      try {
        const res = await api.get_cv_vault();
        if (res && res.ok) {
          state.vault = res;
          updateTopButtonLabel();
          return res;
        }
      } catch (_) {}
    }
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      try {
        const r = await fetch("/api/v1/cv/vault", { cache: "no-store" });
        if (r.ok) {
          const j = await r.json();
          if (j && j.ok) {
            state.vault = j;
            updateTopButtonLabel();
            return j;
          }
        }
      } catch (_) {}
    }
    return null;
  }

  function updateTopButtonLabel() {
    const btn = document.getElementById("gsrCvVaultBtn");
    if (!btn) return;
    const v = state.vault;
    if (v && typeof v.loaded_count === "number") {
      const simBit = v.projected_count > 0 ? (" \u00b7 " + v.projected_count + " Sim") : "";
      btn.textContent = "CV Vault (" + v.loaded_count + "/" + (v.max_slots || 5) + simBit + ")";
    } else {
      btn.textContent = "CV Vault";
    }
  }

  function ensurePdfModal() {
    injectStyles();
    let bd = document.getElementById("gsrCvPdfBackdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gsrCvPdfBackdrop";
      bd.innerHTML = '<div id="gsrCvPdfModal"></div>';
      bd.addEventListener("click", (ev) => { if (ev.target === bd) closePdfViewer(); });
      document.body.appendChild(bd);
    }
    return bd;
  }

  function closePdfViewer() {
    const bd = document.getElementById("gsrCvPdfBackdrop");
    if (bd) {
      bd.classList.remove("open");
      const frame = bd.querySelector("iframe");
      if (frame) frame.src = "about:blank";
    }
  }

  function openPdfViewer(slotId, kind, title, filename) {
    const bd = ensurePdfModal();
    const modal = document.getElementById("gsrCvPdfModal");
    const k = kind === "proj" ? "proj" : "real";
    const fileUrl = "/api/v1/cv/vault/" + encodeURIComponent(slotId) + "/file?kind=" + encodeURIComponent(k) + "&t=" + Date.now();
    const api = getApi();
    const canExternal = !!(api && typeof api.open_cv_slot_external === "function");

    modal.innerHTML =
      '<div class="gsr-v-hdr">' +
        "<div>" +
          "<h3>" + esc(title || slotId) + (k === "proj" ? " (Future Draft Simulation)" : "") + "</h3>" +
          '<div class="sub">' + esc(filename || "Stored local copy inside %APPDATA%\\GlobalScoutingRadar\\cv_vault") + "</div>" +
        "</div>" +
        '<div class="gsr-v-hdr-acts">' +
          (canExternal ? '<button type="button" class="gsr-v-btn teal" id="gsrPdfExtBtn">Open in System Viewer \u2197</button>' : "") +
          '<button type="button" class="gsr-v-btn" id="gsrPdfReloadBtn">Reload</button>' +
          '<button type="button" class="gsr-v-btn" id="gsrPdfCloseBtn">\u00d7</button>' +
        "</div>" +
      "</div>" +
      '<iframe class="gsr-v-pdf-frame" id="gsrPdfFrame" src="' + esc(fileUrl) + '" title="CV Document Preview"></iframe>';

    document.getElementById("gsrPdfCloseBtn").onclick = closePdfViewer;
    document.getElementById("gsrPdfReloadBtn").onclick = () => {
      const fr = document.getElementById("gsrPdfFrame");
      if (fr) fr.src = "/api/v1/cv/vault/" + encodeURIComponent(slotId) + "/file?kind=" + encodeURIComponent(k) + "&t=" + Date.now();
    };
    const extBtn = document.getElementById("gsrPdfExtBtn");
    if (extBtn && canExternal) {
      extBtn.onclick = async () => {
        extBtn.textContent = "Opening...";
        try {
          const res = await api.open_cv_slot_external(slotId, k);
          extBtn.textContent = (res && res.ok) ? "Opened!" : "Open Failed";
        } catch (_) {
          extBtn.textContent = "Open Failed";
        }
        setTimeout(() => { if (extBtn) extBtn.textContent = "Open in System Viewer \u2197"; }, 1800);
      };
    }

    bd.classList.add("open");
  }

  function getOrInitProjDraft(slot) {
    const sid = slot.slot_id;
    if (!state.projDrafts[sid]) {
      const p = slot.projection || {};
      state.projDrafts[sid] = {
        enabled: !!p.enabled,
        label: p.label || (slot.display_name + " (Future)"),
        added: Array.isArray(p.added_direct_skills) ? p.added_direct_skills.slice() : [],
        promoted: Array.isArray(p.promoted_from_adaptable) ? p.promoted_from_adaptable.slice() : [],
        bulletsText: Array.isArray(p.hypothetical_bullets) ? p.hypothetical_bullets.join("\n") : ""
      };
    }
    return state.projDrafts[sid];
  }

  async function loadGapSuggestionsForSlot(slotId) {
    if (state.gapSuggestionsCache[slotId]) return state.gapSuggestionsCache[slotId];
    const api = getApi();
    let res = null;
    if (api && typeof api.get_skill_gap_roadmap === "function") {
      try { res = await api.get_skill_gap_roadmap(slotId, slotId, true); } catch (_) {}
    } else if (window.location && /^https?:$/i.test(window.location.protocol)) {
      try {
        const r = await fetch("/api/v1/skill-gap?scope=" + encodeURIComponent(slotId) + "&include_projection=1", { cache: "no-store" });
        if (r.ok) res = await r.json();
      } catch (_) {}
    }
    if (res && res.ok) {
      const gapNames = (res.gaps || []).map((g) => g.name).filter(Boolean);
      const adaptNames = (res.adaptable_skills || []).filter(Boolean);
      state.gapSuggestionsCache[slotId] = {
        gapNames: gapNames,
        adaptNames: adaptNames
      };
      if (res.projection_impact) {
        state.projImpactCache[slotId] = res.projection_impact;
      }
      return state.gapSuggestionsCache[slotId];
    }
    return { gapNames: [], adaptNames: [] };
  }

  function renderProjectionDrawer(slot) {
    const sid = slot.slot_id;
    const draft = getOrInitProjDraft(slot);
    const p = slot.projection || {};
    const sug = state.gapSuggestionsCache[sid] || { gapNames: [], adaptNames: [] };
    const impact = state.projImpactCache[sid] || null;

    const pool = Array.from(new Set(
      (sug.gapNames || []).concat(DEFAULT_TARGET_SKILLS).concat(draft.added || [])
    )).slice(0, 26);

    const skillChipsHtml = pool.map((sk) => {
      const on = draft.added.some((x) => x.toLowerCase() === sk.toLowerCase());
      return '<button type="button" class="gsr-v-chip' + (on ? " on" : "") + '" data-proj-toggle-skill="' + esc(sk) + '">' + (on ? "+ " : "") + esc(sk) + "</button>";
    }).join("");

    const adaptPool = Array.from(new Set((sug.adaptNames || []).concat(draft.promoted || [])));
    const adaptHtml = adaptPool.length
      ? '<div><div style="font-size:10.5px;font-weight:800;color:#fcd34d;margin-bottom:5px;text-transform:uppercase">Promote Adaptable Tools to Direct Experience</div><div class="gsr-v-chip-pool">' +
        adaptPool.map((sk) => {
          const on = draft.promoted.some((x) => x.toLowerCase() === sk.toLowerCase());
          return '<button type="button" class="gsr-v-chip' + (on ? " on" : "") + '" data-proj-promote="' + esc(sk) + '">' + (on ? "\u2713 " : "") + esc(sk) + "</button>";
        }).join("") +
        "</div></div>"
      : "";

    const impactHtml = impact && impact.enabled
      ? '<div class="gsr-v-impact">' +
          '<div class="gsr-v-impact-cell"><div class="k">Projected Avg Fit</div><div class="v" style="color:#6ee7b7">' + esc(impact.real_avg_fit_pct) + "% \u2192 " + esc(impact.projected_avg_fit_pct) + "% (" + (impact.avg_fit_delta >= 0 ? "+" : "") + esc(impact.avg_fit_delta) + "%)</div></div>" +
          '<div class="gsr-v-impact-cell"><div class="k">0-Gap Roles</div><div class="v" style="color:#fde68a">' + esc(impact.real_zero_gap_roles) + " \u2192 " + esc(impact.projected_zero_gap_roles) + " (" + (impact.zero_gap_delta >= 0 ? "+" : "") + esc(impact.zero_gap_delta) + ")</div></div>" +
          '<div class="gsr-v-impact-cell" style="grid-column:span 2"><div class="k">Newly Unlocked 0-Gap Clubs</div><div style="font-size:11px;color:#e2e8f0;margin-top:3px">' +
            ((impact.newly_unlocked_roles && impact.newly_unlocked_roles.length)
              ? impact.newly_unlocked_roles.slice(0, 5).map((r) => "<b>" + esc(r.org) + "</b> (" + esc(String(r.title || "").slice(0, 28)) + ")").join(" \u00b7 ")
              : "Toggle more high-demand gaps above to unlock additional 0-gap roles.") +
          "</div></div>" +
        "</div>"
      : "";

    const hasDraftFile = !!slot.has_viewable_proj_file;
    const clearConfirm = state.confirmClearProjSlot === sid;

    return (
      '<div class="gsr-v-proj-drawer" id="gsrProjDrawer">' +
        '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">' +
          '<div><div style="font-size:12.5px;font-weight:800;color:#fde68a">Simulate Future CV \u2014 ' + esc(slot.display_name) + "</div>" +
          '<div style="font-size:10.5px;color:#94a3b8;margin-top:2px">Mode: ' + (p.mode === "uploaded_draft" ? ("Uploaded Draft (" + esc(p.original_filename || "file") + ")") : "Interactive Delta Overlay") + "</div></div>" +
          '<button type="button" class="gsr-v-btn" id="gsrProjCloseBtn">Close Simulator</button>' +
        "</div>" +
        '<div class="gsr-v-guard"><b>Non-Hallucination Guardrail:</b> Future simulations benchmark hiring-manager impact only. Cover letter drafting &amp; submission are strictly locked whenever simulation mode is active.</div>' +
        '<div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:center">' +
          '<input type="text" class="gsr-v-input" id="gsrProjLabelInput" value="' + esc(draft.label) + '" placeholder="Simulation label (e.g. Q2 2027 Scouting Target)" />' +
          '<div style="display:flex;gap:6px">' +
            '<button type="button" class="gsr-v-btn teal" id="gsrProjUploadDraftBtn">Upload Future Draft (.pdf/.docx)</button>' +
            (hasDraftFile ? '<button type="button" class="gsr-v-btn" id="gsrProjViewDraftBtn">View Draft</button>' : "") +
          "</div>" +
        "</div>" +
        '<div>' +
          '<div style="font-size:10.5px;font-weight:800;color:#c4b5fd;margin-bottom:5px;text-transform:uppercase">Toggle Target Skills &amp; Badges to Add</div>' +
          '<div class="gsr-v-chip-pool">' + skillChipsHtml + "</div>" +
          '<div style="display:flex;gap:6px;margin-top:7px">' +
            '<input type="text" class="gsr-v-input" id="gsrProjCustomSkillInput" placeholder="Add any custom skill or badge (e.g. Catapult GPS, UEFA B)..." />' +
            '<button type="button" class="gsr-v-btn" id="gsrProjAddCustomBtn">+ Add</button>' +
          "</div>" +
        "</div>" +
        adaptHtml +
        '<div>' +
          '<div style="font-size:10.5px;font-weight:800;color:#c4b5fd;margin-bottom:5px;text-transform:uppercase">Hypothetical Target CV Bullets (1 per line, optional)</div>' +
          '<textarea class="gsr-v-textarea" id="gsrProjBulletsInput" rows="2" placeholder="e.g. Completed FA Talent ID Level 1 and built 25-player Wyscout u21 shortlist.">' + esc(draft.bulletsText) + "</textarea>" +
        "</div>" +
        impactHtml +
        '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center">' +
          '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
            '<button type="button" class="gsr-v-btn primary" id="gsrProjSaveBtn">Save &amp; Benchmark Impact</button>' +
            '<button type="button" class="gsr-v-btn danger' + (clearConfirm ? " confirm" : "") + '" id="gsrProjClearBtn">' + (clearConfirm ? "Confirm Clear Sim?" : "Clear Simulation") + "</button>" +
          "</div>" +
          '<span style="font-size:10.5px;color:#94a3b8">' + draft.added.length + " added \u00b7 " + draft.promoted.length + " promoted</span>" +
        "</div>" +
      "</div>"
    );
  }

  function ensureVaultModal() {
    injectStyles();
    let bd = document.getElementById("gsrCvVaultBackdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gsrCvVaultBackdrop";
      bd.innerHTML = '<div id="gsrCvVaultModal"></div>';
      bd.addEventListener("click", (ev) => { if (ev.target === bd) closeVaultModal(); });
      document.body.appendChild(bd);
    }
    return bd;
  }

  function closeVaultModal() {
    const bd = document.getElementById("gsrCvVaultBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function renderVaultModal() {
    const bd = ensureVaultModal();
    const modal = document.getElementById("gsrCvVaultModal");
    const v = state.vault;
    const desktop = isDesktopBridge();

    if (!v) {
      modal.innerHTML =
        '<div class="gsr-v-hdr">' +
          '<div><h3>Local Multi-CV Vault (5 Specialized Slots)</h3><div class="sub">100% private in %APPDATA% \u00b7 Never synced to GitHub</div></div>' +
          '<button type="button" class="gsr-v-btn" id="gsrVaultCloseBtn">\u00d7</button>' +
        "</div>" +
        '<div class="gsr-v-body">' +
          '<div class="gsr-v-guard">The Local Multi-CV Vault runs inside <b>GlobalScoutingRadar.exe</b> (Desktop mode) so your CV PDFs and personal evidence banks never leave your machine. Launch the desktop app to upload up to 5 specialized CVs, view PDFs inline, and simulate future skill upgrades.</div>' +
        "</div>";
      document.getElementById("gsrVaultCloseBtn").onclick = closeVaultModal;
      bd.classList.add("open");
      return;
    }

    const slots = Array.isArray(v.slots) ? v.slots : [];
    const cardsHtml = slots.map((sl) => {
      const sid = sl.slot_id;
      const r = sl.real || {};
      const p = sl.projection || {};
      const dMeta = DISCIPLINE_META[sl.discipline_id] || { short: "S" + sl.order, tag: sl.discipline_id, accent: "#a78bfa" };
      const isRenaming = state.editingRenameSlot === sid;
      const isDelConfirm = state.confirmDeleteSlot === sid;
      const isProjOpen = state.openProjSlot === sid;

      const tracksHtml = (sl.bound_tracks && sl.bound_tracks.length)
        ? sl.bound_tracks.map((t) => '<span class="gsr-v-pill track">' + esc(t) + "</span>").join("")
        : '<span class="gsr-v-pill">All Tracks (Fallback)</span>';

      const renameHtml = isRenaming
        ? '<div class="gsr-v-rename-box">' +
            '<input type="text" class="gsr-v-input" id="gsrRenameInput_' + esc(sid) + '" value="' + esc(sl.display_name) + '" placeholder="Slot name..." />' +
            '<div style="display:flex;flex-wrap:wrap;gap:6px;font-size:10.5px;color:#cbd5e1">' +
              TRACK_OPTIONS.map((tr) => {
                const chk = (sl.bound_tracks || []).includes(tr) ? " checked" : "";
                return '<label style="display:inline-flex;align-items:center;gap:4px;cursor:pointer"><input type="checkbox" class="gsr-ren-track" value="' + esc(tr) + '"' + chk + " /> " + esc(tr) + "</label>";
              }).join("") +
            "</div>" +
            '<div style="display:flex;gap:6px">' +
              '<button type="button" class="gsr-v-btn primary" data-ren-save="' + esc(sid) + '">Save Name</button>' +
              '<button type="button" class="gsr-v-btn" data-ren-cancel="' + esc(sid) + '">Cancel</button>' +
            "</div>" +
          "</div>"
        : "";

      const statusBody = r.loaded
        ? '<div class="gsr-v-file"><b>File:</b> ' + esc(r.original_filename || "Loaded CV") + (r.file_ext ? ' <span class="gsr-v-pill">' + esc(r.file_ext.replace(".", "").toUpperCase()) + "</span>" : "") + "</div>" +
          '<div class="gsr-v-meta">' +
            '<span class="gsr-v-pill ok">' + (r.direct_skill_count || 0) + " Direct Skills</span>" +
            (r.adaptable_skill_count ? '<span class="gsr-v-pill adapt">' + r.adaptable_skill_count + " Adaptable</span>" : "") +
            '<span class="gsr-v-pill">' + (r.bullet_count || 0) + " Bullets</span>" +
          "</div>" +
          (!sl.has_viewable_file ? '<div style="font-size:10.5px;color:#fbbf24">Migrated metadata only \u2014 click Replace to store a viewable PDF copy.</div>' : "")
        : '<div style="font-size:11.5px;color:#94a3b8;line-height:1.45">Empty slot. Upload a tailored <b>' + esc(dMeta.tag) + "</b> CV (.pdf, .docx, .md) to cross-reference against live roles.</div>";

      const card =
        '<div class="gsr-v-card' + (r.loaded ? " loaded" : "") + (p.enabled ? " proj-on" : "") + '">' +
          '<div class="gsr-v-card-top">' +
            "<div>" +
              '<span class="gsr-v-slot-badge" style="border-color:' + dMeta.accent + ";color:" + dMeta.accent + '">' + esc(dMeta.short) + " \u00b7 " + esc(dMeta.tag) + "</span>" +
              '<div class="gsr-v-name">' + esc(sl.display_name) + "</div>" +
            "</div>" +
            (p.enabled ? '<span class="gsr-v-pill proj">Future Sim ON</span>' : "") +
          "</div>" +
          '<div class="gsr-v-meta">' + tracksHtml + "</div>" +
          renameHtml +
          statusBody +
          '<div class="gsr-v-acts">' +
            '<button type="button" class="gsr-v-btn primary" data-v-upload="' + esc(sid) + '"' + (desktop ? "" : " disabled") + ">" + (r.loaded ? "Replace CV" : "Upload CV") + "</button>" +
            '<button type="button" class="gsr-v-btn teal" data-v-view="' + esc(sid) + '"' + (sl.has_viewable_file ? "" : " disabled") + ">View PDF</button>" +
            '<button type="button" class="gsr-v-btn" data-v-rename="' + esc(sid) + '"' + (desktop ? "" : " disabled") + ">Rename</button>" +
            '<button type="button" class="gsr-v-btn amber" data-v-proj="' + esc(sid) + '"' + (desktop ? "" : " disabled") + ">" + (isProjOpen ? "Hide Sim" : (p.enabled ? "Edit Future Sim" : "Simulate Future")) + "</button>" +
            (r.loaded
              ? '<button type="button" class="gsr-v-btn danger' + (isDelConfirm ? " confirm" : "") + '" data-v-del="' + esc(sid) + '"' + (desktop ? "" : " disabled") + ">" + (isDelConfirm ? "Confirm Delete?" : "Delete") + "</button>"
              : "") +
          "</div>" +
        "</div>";

      return isProjOpen ? (card + renderProjectionDrawer(sl)) : card;
    }).join("");

    modal.innerHTML =
      '<div class="gsr-v-hdr">' +
        "<div>" +
          "<h3>Local Multi-CV Vault (" + (v.loaded_count || 0) + "/" + (v.max_slots || 5) + " CVs Loaded" + (v.projected_count ? (" \u00b7 " + v.projected_count + " Future Sim" + (v.projected_count > 1 ? "s" : "")) : "") + ")</h3>" +
          '<div class="sub">Stored strictly locally in %APPDATA%\\GlobalScoutingRadar\\cv_vault \u00b7 Never synced to Git</div>' +
        "</div>" +
        '<div class="gsr-v-hdr-acts">' +
          '<button type="button" class="gsr-v-btn" id="gsrVaultRefreshBtn">Refresh</button>' +
          '<button type="button" class="gsr-v-btn" id="gsrVaultCloseBtn">\u00d7</button>' +
        "</div>" +
      "</div>" +
      '<div class="gsr-v-body">' +
        '<div id="gsrVaultToast" class="gsr-v-toast' + (state.toastMsg ? (" show " + state.toastKind) : "") + '">' + esc(state.toastMsg) + "</div>" +
        '<div class="gsr-v-grid">' + cardsHtml + "</div>" +
      "</div>";

    bindVaultModalEvents(modal, slots);
    bd.classList.add("open");
  }

  function bindVaultModalEvents(modal, slots) {
    const api = getApi();
    const byId = {};
    slots.forEach((s) => { byId[s.slot_id] = s; });

    document.getElementById("gsrVaultCloseBtn").onclick = closeVaultModal;
    document.getElementById("gsrVaultRefreshBtn").onclick = () => {
      state.gapSuggestionsCache = {};
      fetchVault(true).then(renderVaultModal);
    };

    modal.querySelectorAll("[data-v-upload]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.getAttribute("data-v-upload");
        if (!api || typeof api.upload_cv_to_slot !== "function") return;
        btn.textContent = "Selecting...";
        try {
          const res = await api.upload_cv_to_slot(sid, "real");
          if (res && res.ok && res.vault) {
            state.vault = res.vault;
            state.confirmDeleteSlot = null;
            delete state.gapSuggestionsCache[sid];
            delete state.projImpactCache[sid];
            const grads = Array.isArray(res.vault.graduated_skills) ? res.vault.graduated_skills : [];
            if (grads.length) {
              setToast("Uploaded to " + sid + "! Target skill(s) now evidenced on real CV: " + grads.join(", "), "ok");
            } else {
              setToast("Saved CV and local viewable copy into " + sid + ".", "ok");
            }
            updateTopButtonLabel();
            renderVaultModal();
          } else if (res && res.error) {
            setToast("Upload error: " + res.error, "err");
            renderVaultModal();
          } else {
            renderVaultModal();
          }
        } catch (err) {
          setToast("Upload failed: " + String(err), "err");
          renderVaultModal();
        }
      };
    });

    modal.querySelectorAll("[data-v-view]").forEach((btn) => {
      btn.onclick = () => {
        const sid = btn.getAttribute("data-v-view");
        const sl = byId[sid];
        if (!sl) return;
        openPdfViewer(sid, "real", sl.display_name, (sl.real || {}).original_filename || "");
      };
    });

    modal.querySelectorAll("[data-v-rename]").forEach((btn) => {
      btn.onclick = () => {
        const sid = btn.getAttribute("data-v-rename");
        state.editingRenameSlot = (state.editingRenameSlot === sid) ? null : sid;
        state.confirmDeleteSlot = null;
        renderVaultModal();
      };
    });

    modal.querySelectorAll("[data-ren-cancel]").forEach((btn) => {
      btn.onclick = () => {
        state.editingRenameSlot = null;
        renderVaultModal();
      };
    });

    modal.querySelectorAll("[data-ren-save]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.getAttribute("data-ren-save");
        const inp = document.getElementById("gsrRenameInput_" + sid);
        const newName = inp ? inp.value.trim() : "";
        if (!newName) { setToast("Slot name cannot be empty.", "warn"); return; }
        const tracks = [];
        btn.closest(".gsr-v-rename-box").querySelectorAll(".gsr-ren-track:checked").forEach((cb) => {
          tracks.push(cb.value);
        });
        try {
          const res = await api.rename_cv_slot(sid, newName, null, tracks);
          if (res && res.ok && res.vault) {
            state.vault = res.vault;
            state.editingRenameSlot = null;
            setToast("Renamed slot to '" + newName + "'.", "ok");
            updateTopButtonLabel();
            renderVaultModal();
          } else if (res && res.error) {
            setToast("Rename failed: " + res.error, "err");
          }
        } catch (err) {
          setToast("Rename failed: " + String(err), "err");
        }
      };
    });

    modal.querySelectorAll("[data-v-del]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.getAttribute("data-v-del");
        if (state.confirmDeleteSlot !== sid) {
          state.confirmDeleteSlot = sid;
          renderVaultModal();
          return;
        }
        try {
          const res = await api.delete_cv_slot(sid, "real");
          if (res && res.ok && res.vault) {
            state.vault = res.vault;
            state.confirmDeleteSlot = null;
            delete state.gapSuggestionsCache[sid];
            delete state.projImpactCache[sid];
            setToast("Deleted CV from " + sid + ".", "warn");
            updateTopButtonLabel();
            renderVaultModal();
          }
        } catch (err) {
          setToast("Delete failed: " + String(err), "err");
        }
      };
    });

    modal.querySelectorAll("[data-v-proj]").forEach((btn) => {
      btn.onclick = async () => {
        const sid = btn.getAttribute("data-v-proj");
        state.confirmDeleteSlot = null;
        state.confirmClearProjSlot = null;
        if (state.openProjSlot === sid) {
          state.openProjSlot = null;
          renderVaultModal();
          return;
        }
        state.openProjSlot = sid;
        renderVaultModal();
        await loadGapSuggestionsForSlot(sid);
        if (state.openProjSlot === sid) renderVaultModal();
      };
    });

    if (state.openProjSlot && byId[state.openProjSlot]) {
      const sid = state.openProjSlot;
      const sl = byId[sid];
      const draft = getOrInitProjDraft(sl);

      const syncInputs = () => {
        const lblInp = document.getElementById("gsrProjLabelInput");
        const bulInp = document.getElementById("gsrProjBulletsInput");
        if (lblInp) draft.label = lblInp.value;
        if (bulInp) draft.bulletsText = bulInp.value;
      };

      const closeP = document.getElementById("gsrProjCloseBtn");
      if (closeP) closeP.onclick = () => { syncInputs(); state.openProjSlot = null; renderVaultModal(); };

      modal.querySelectorAll("[data-proj-toggle-skill]").forEach((b) => {
        b.onclick = () => {
          syncInputs();
          const sk = b.getAttribute("data-proj-toggle-skill");
          const idx = draft.added.findIndex((x) => x.toLowerCase() === sk.toLowerCase());
          if (idx >= 0) draft.added.splice(idx, 1);
          else draft.added.push(sk);
          renderVaultModal();
        };
      });

      modal.querySelectorAll("[data-proj-promote]").forEach((b) => {
        b.onclick = () => {
          syncInputs();
          const sk = b.getAttribute("data-proj-promote");
          const idx = draft.promoted.findIndex((x) => x.toLowerCase() === sk.toLowerCase());
          if (idx >= 0) draft.promoted.splice(idx, 1);
          else draft.promoted.push(sk);
          renderVaultModal();
        };
      });

      const addCustBtn = document.getElementById("gsrProjAddCustomBtn");
      if (addCustBtn) {
        addCustBtn.onclick = () => {
          syncInputs();
          const ci = document.getElementById("gsrProjCustomSkillInput");
          const val = ci ? ci.value.trim() : "";
          if (!val) return;
          if (!draft.added.some((x) => x.toLowerCase() === val.toLowerCase())) {
            draft.added.push(val);
          }
          renderVaultModal();
        };
      }

      const upDraftBtn = document.getElementById("gsrProjUploadDraftBtn");
      if (upDraftBtn) {
        upDraftBtn.onclick = async () => {
          syncInputs();
          const res = await api.upload_cv_to_slot(sid, "proj", draft.label || undefined);
          if (res && res.ok && res.vault) {
            state.vault = res.vault;
            delete state.projImpactCache[sid];
            delete state.gapSuggestionsCache[sid];
            setToast("Uploaded future draft CV into " + sid + " simulation layer.", "ok");
            updateTopButtonLabel();
            await loadGapSuggestionsForSlot(sid);
            renderVaultModal();
          }
        };
      }

      const viewDraftBtn = document.getElementById("gsrProjViewDraftBtn");
      if (viewDraftBtn) {
        viewDraftBtn.onclick = () => {
          openPdfViewer(sid, "proj", sl.display_name, (sl.projection || {}).original_filename || "future-draft");
        };
      }

      const saveBtn = document.getElementById("gsrProjSaveBtn");
      if (saveBtn) {
        saveBtn.onclick = async () => {
          syncInputs();
          saveBtn.textContent = "Benchmarking...";
          const bullets = String(draft.bulletsText || "").split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
          const cfg = {
            enabled: true,
            mode: "delta_overlay",
            label: (draft.label || (sl.display_name + " (Future)")).trim(),
            added_direct_skills: draft.added,
            promoted_from_adaptable: draft.promoted,
            hypothetical_bullets: bullets
          };
          try {
            const res = await api.save_slot_projection(sid, cfg);
            if (res && res.ok && res.vault) {
              state.vault = res.vault;
              delete state.projImpactCache[sid];
              delete state.gapSuggestionsCache[sid];
              await loadGapSuggestionsForSlot(sid);
              setToast("Saved Future Simulation for " + sl.display_name + " and refreshed market impact.", "ok");
              updateTopButtonLabel();
              renderVaultModal();
            } else if (res && res.error) {
              setToast("Simulation save failed: " + res.error, "err");
              renderVaultModal();
            }
          } catch (err) {
            setToast("Simulation save failed: " + String(err), "err");
            renderVaultModal();
          }
        };
      }

      const clrBtn = document.getElementById("gsrProjClearBtn");
      if (clrBtn) {
        clrBtn.onclick = async () => {
          if (state.confirmClearProjSlot !== sid) {
            state.confirmClearProjSlot = sid;
            renderVaultModal();
            return;
          }
          try {
            const res = await api.delete_cv_slot(sid, "proj");
            if (res && res.ok && res.vault) {
              state.vault = res.vault;
              state.confirmClearProjSlot = null;
              delete state.projDrafts[sid];
              delete state.projImpactCache[sid];
              setToast("Cleared Future Simulation on " + sl.display_name + ".", "warn");
              updateTopButtonLabel();
              renderVaultModal();
            }
          } catch (err) {
            setToast("Clear failed: " + String(err), "err");
          }
        };
      }
    }
  }

  function openVault(focusSlotId, openProj) {
    if (focusSlotId && openProj) state.openProjSlot = focusSlotId;
    fetchVault(true).finally(() => {
      renderVaultModal();
      if (state.openProjSlot) {
        loadGapSuggestionsForSlot(state.openProjSlot).then(() => {
          if (state.openProjSlot) renderVaultModal();
        });
      }
    });
  }

  function mountTopBarTrigger() {
    injectStyles();
    if (document.getElementById("gsrCvVaultBtn")) {
      updateTopButtonLabel();
      return true;
    }
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "gsrCvVaultBtn";
    btn.className = "gsr-v-topbtn";
    btn.title = "Open Local 5-Slot Multi-CV Vault, PDF Viewer & Future Skill Simulator";
    btn.textContent = "CV Vault";
    btn.addEventListener("click", () => openVault());

    const anchorBtn =
      document.getElementById("gsrMarketIntelBtn") ||
      document.getElementById("gsrTelemetryBtn") ||
      document.getElementById("gsrCrmOpenBtn") ||
      Array.from(document.querySelectorAll("header button, .topbar button, .top-actions button, .toolbar button, button")).find((b) =>
        /market\s+intel|crm|tracker/i.test(String(b.textContent || ""))
      );

    if (anchorBtn && anchorBtn.parentElement) {
      anchorBtn.insertAdjacentElement("afterend", btn);
      updateTopButtonLabel();
      return true;
    }

    const header = document.querySelector(".top-actions, .header-actions, #topBar, header");
    if (header) {
      header.appendChild(btn);
      updateTopButtonLabel();
      return true;
    }

    btn.classList.add("floating");
    document.body.appendChild(btn);
    updateTopButtonLabel();
    return false;
  }

  function init() {
    injectStyles();
    mountTopBarTrigger();
    fetchVault(false);

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        const pdfBd = document.getElementById("gsrCvPdfBackdrop");
        if (pdfBd && pdfBd.classList.contains("open")) {
          closePdfViewer();
        } else {
          closeVaultModal();
        }
      }
    });

    window.addEventListener("pywebviewready", () => {
      fetchVault(true);
    }, { once: true });

    window.addEventListener("gsr-cv-updated", (ev) => {
      if (ev && ev.detail && Array.isArray(ev.detail.slots)) {
        state.vault = ev.detail;
        updateTopButtonLabel();
      } else {
        fetchVault(true);
      }
    });

    window.addEventListener("gsr-open-cv-vault", (ev) => {
      const d = (ev && ev.detail) || {};
      openVault(d.slot_id || null, !!d.open_projection);
    });

    let ticks = 0;
    const tmr = setInterval(() => {
      ticks++;
      const existing = document.getElementById("gsrCvVaultBtn");
      if (existing && existing.classList.contains("floating")) {
        const anchorBtn = Array.from(document.querySelectorAll("button")).find((b) =>
          b.id !== "gsrCvVaultBtn" && /market\s+intel/i.test(String(b.textContent || ""))
        );
        if (anchorBtn && anchorBtn.parentElement) {
          existing.classList.remove("floating");
          anchorBtn.insertAdjacentElement("afterend", existing);
        }
      }
      if (!state.vault && isDesktopBridge()) fetchVault(true);
      if (ticks >= 18) clearInterval(tmr);
    }, 500);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRCVVault = {
    openVault,
    closeVault: closeVaultModal,
    openPdfViewer,
    closePdfViewer,
    refreshVault: () => fetchVault(true),
    getVaultState: () => state.vault
  };
})();
