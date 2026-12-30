/* ============================================================================
 * Global Scouting Radar -- One-Click Application Prep Dossier & Market Intel
 * ============================================================================
 * 1. Injects a "Generate Prep Dossier (.md)" button inside every Leaflet popup.
 * 2. Synthesizes a tailored Markdown Application Brief combining:
 *      - Club / Tier-2 Ecosystem & Multi-Club Ownership (MCO) context
 *      - Hard-Gate Eligibility & Net Monthly Surplus stress-test (GSRSuitability)
 *      - Urgency & 90-day Hiring Cadence tactical advice
 *      - Matched Candidate Signals vs Bridgeable Skill/Badge Gaps + Interview Qs
 *      - Live Market Demand benchmarks from `data/market_telemetry.json`
 * 3. Adds a "Market Intel" button (Desktop topbar + Mobile Layers sheet) opening
 *    the Live Skill, Badge & Salary Telemetry dashboard.
 * ============================================================================ */
(function () {
  "use strict";

  const PROFILE_KEY = "gsr_candidate_profile_v1";
  const DEFAULT_SKILLS = [
    "Python", "SQL", "PyTorch", "scikit-learn", "Pandas", "Git",
    "StatsBomb", "Metrica Sports", "Tracking Data", "Computer Vision",
    "PFSA Scouting", "MSc / Master's"
  ];
  const QUICK_PROFILE_POOL = [
    "Python", "SQL", "R", "PyTorch", "Pandas", "Power BI", "Tableau", "Excel",
    "Wyscout", "Hudl", "Sportscode", "StatsBomb", "Opta / Stats Perform",
    "SkillCorner", "Impect", "Metrica Sports", "Tracking Data", "Computer Vision",
    "PFSA Scouting", "FA Talent ID L1", "FA Talent ID L2", "UEFA B", "UEFA A",
    "BSc / Bachelor's", "MSc / Master's", "PhD"
  ];

  const MCO_GROUPS = [
    { group: "City Football Group", clubs: ["manchester city", "girona", "palermo", "troyes", "lommel", "new york city", "melbourne city", "bahia", "yokohama"] },
    { group: "Red Bull Global Soccer", clubs: ["rb leipzig", "red bull salzburg", "new york red bulls", "red bull bragantino", "paris fc", "leeds united"] },
    { group: "BlueCo", clubs: ["chelsea", "strasbourg", "rc strasbourg"] },
    { group: "Eagle Football Group", clubs: ["olympique lyonnais", "lyon", "botafogo", "rwd molenbeek", "crystal palace"] },
    { group: "INEOS Sport", clubs: ["manchester united", "ogc nice", "nice", "lausanne"] },
    { group: "Tony Bloom / Starlizard Network", clubs: ["brighton", "royale union saint-gilloise", "union saint-gilloise", "hearts"] },
    { group: "49ers Enterprises", clubs: ["leeds united", "rangers"] },
    { group: "Black Knight Football Club", clubs: ["bournemouth", "lorient", "hibernian", "auckland"] },
    { group: "Friedkin Group", clubs: ["as roma", "roma", "everton", "cannes"] },
    { group: "Sport Republic", clubs: ["southampton", "valenciennes", "goztepe"] },
    { group: "V Sports", clubs: ["aston villa", "vitoria"] },
    { group: "Right to Dream", clubs: ["fc nordsjaelland", "nordsj", "san diego fc"] },
    { group: "Fosun / Wolves Network", clubs: ["wolverhampton", "wolves", "grasshopper"] }
  ];

  const GAP_PLAYBOOK = {
    "Wyscout": "Prepare a 2-page PDF shadow scouting report using open FBref/StatsBomb metrics + video timestamps to prove workflow parity with Wyscout.",
    "Hudl": "Demonstrate structured match-tagging taxonomy (events, transitions, set pieces) via Python/video clips to show rapid onboarding onto Hudl.",
    "Sportscode": "Highlight scripting & data-pipeline fluency; Sportscode code-window logic maps directly onto Python event tagging.",
    "Power BI": "Bring 2 clean interactive dashboards or dark-mode scouting visual briefs showing clear coach-facing storytelling.",
    "Tableau": "Bring 2 clean interactive recruitment charts translating complex metrics into non-technical staff decisions.",
    "R": "Emphasize Python (Pandas/SciPy/scikit-learn) equivalence and readiness to read/port existing R scripts.",
    "SQL": "Prepare a short GitHub repo demonstrating CTEs, window functions, and relational match-event queries on SQLite/Postgres.",
    "FA Talent ID L2": "Pair PFSA / practical scouting reports with willingness to complete FA Talent ID Level 2 within probation.",
    "UEFA B": "Frame tactical analysis depth via match-model frameworks (pressing triggers, rest-defence, spatial generation) alongside coaching staff."
  };

  const state = {
    oppsList: [],
    oppsById: new Map(),
    oppsByUrl: new Map(),
    telemetry: null,
    telemetryPromise: null,
    profileSkills: loadProfileSkills(),
    currentOpp: null,
    currentMarkdown: "",
    telScope: "live",
    telTrack: "ALL",
    mapHooked: false
  };

  function loadProfileSkills() {
    try {
      const saved = JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
      if (Array.isArray(saved)) return saved.map(String);
    } catch (_) {}
    return DEFAULT_SKILLS.slice();
  }

  function saveProfileSkills() {
    try { localStorage.setItem(PROFILE_KEY, JSON.stringify(state.profileSkills)); } catch (_) {}
  }

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function slugify(s) {
    return String(s || "role").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48) || "role";
  }

  function indexOpportunities(items) {
    if (!Array.isArray(items) || !items.length) return;
    state.oppsList = items;
    state.oppsById.clear();
    state.oppsByUrl.clear();
    for (const o of items) {
      if (!o || typeof o !== "object") continue;
      if (o.id != null) state.oppsById.set(String(o.id), o);
      const u = String(o.url || o.apply_url || "").trim();
      if (u) state.oppsByUrl.set(u, o);
    }
  }

  function interceptFetch() {
    if (!window.fetch || window.fetch.__gsrDossierWrapped) return;
    const prevFetch = window.fetch.bind(window);
    const wrapped = function (input, init) {
      const urlStr = typeof input === "string" ? input : (input && input.url ? input.url : "");
      const p = prevFetch(input, init);
      if (urlStr.toLowerCase().includes("opportunities.json")) {
        p.then((resp) => {
          if (!resp || !resp.ok) return;
          resp.clone().json().then((payload) => {
            const list = Array.isArray(payload) ? payload : (payload && Array.isArray(payload.opportunities) ? payload.opportunities : []);
            if (list.length) indexOpportunities(list);
          }).catch(() => {});
        }).catch(() => {});
      }
      return p;
    };
    wrapped.__gsrDossierWrapped = true;
    window.fetch = wrapped;
  }

  function loadTelemetry(force) {
    if (!force && state.telemetry) return Promise.resolve(state.telemetry);
    if (!force && state.telemetryPromise) return state.telemetryPromise;

    const candidates = window.GSR_IS_ANDROID_APP
      ? ["./data/market_telemetry.json"]
      : [
          "../data/market_telemetry.json",
          "./data/market_telemetry.json",
          "/data/market_telemetry.json",
          "https://savalionofficial-code.github.io/global-scouting-radar/data/market_telemetry.json"
        ];

    const attempt = (idx) => {
      if (idx >= candidates.length) return Promise.resolve(null);
      return fetch(candidates[idx], { cache: "no-store" })
        .then((r) => (r && r.ok ? r.json() : Promise.reject(new Error("HTTP " + (r ? r.status : 0)))))
        .then((data) => {
          if (data && data.live) {
            state.telemetry = data;
            return data;
          }
          return attempt(idx + 1);
        })
        .catch(() => attempt(idx + 1));
    };

    state.telemetryPromise = attempt(0);
    return state.telemetryPromise;
  }

  function resolveOppFromNode(node) {
    if (!node) return null;
    const links = node.querySelectorAll("a[href]");
    for (const a of links) {
      const href = String(a.getAttribute("href") || "").trim();
      if (href && state.oppsByUrl.has(href)) return state.oppsByUrl.get(href);
    }
    const text = (node.textContent || "").toLowerCase();
    if (text.length >= 6) {
      for (const o of state.oppsList) {
        const title = String(o.title || "").trim().toLowerCase();
        const org = String(o.org || o.club || "").trim().toLowerCase();
        if (title.length >= 5 && text.includes(title) && (!org || text.includes(org))) return o;
      }
    }
    return null;
  }

  function detectMcoContext(orgName) {
    const low = String(orgName || "").toLowerCase();
    if (!low) return null;
    for (const entry of MCO_GROUPS) {
      if (entry.clubs.some((c) => low.includes(c))) return entry;
    }
    return null;
  }

  function getMarketToolPct(toolName) {
    if (!state.telemetry || !state.telemetry.live) return null;
    const arr = state.telemetry.live.tools_top || [];
    const hit = arr.find((x) => String(x.name || "").toLowerCase() === String(toolName || "").toLowerCase());
    return hit ? hit.pct : null;
  }

  function buildDossierModel(opp) {
    const jd = (window.GSRSuitability && window.GSRSuitability.getStructured)
      ? window.GSRSuitability.getStructured(opp)
      : (opp.jd_structured || {});
    const surplus = (window.GSRSuitability && window.GSRSuitability.computeNetSurplus)
      ? window.GSRSuitability.computeNetSurplus(opp)
      : null;
    const gate = (window.GSRSuitability && window.GSRSuitability.evaluateHardGates)
      ? window.GSRSuitability.evaluateHardGates(opp)
      : { pass: true, reasons: [], rtwMatch: true };

    const org = String(opp.org || opp.club || "Organization").trim();
    const title = String(opp.title || "Role").trim();
    const location = String(opp.location || opp.country || "Location unspecified").trim();
    const url = String(opp.url || opp.apply_url || "").trim();
    const track = String(opp.track || opp.category || "Football Analytics / Scouting").trim();
    const isTier2 = opp.source_type === "ecosystem_tier2";
    const mco = detectMcoContext(org);

    const userSet = new Set(state.profileSkills.map((s) => s.toLowerCase()));
    const reqItems = []
      .concat(jd.tools_required || [])
      .concat(jd.badges_required || [])
      .concat(jd.degrees_mentioned || []);
    const niceItems = (jd.tools_nice_to_have || []).slice();
    const allSkills = Array.from(new Set(reqItems.concat(niceItems)));

    const matched = allSkills.filter((x) => userSet.has(String(x).toLowerCase()));
    const missingReq = Array.from(new Set(reqItems)).filter((x) => !userSet.has(String(x).toLowerCase()));
    const missingNice = Array.from(new Set(niceItems)).filter((x) => !userSet.has(String(x).toLowerCase()));

    const daysOpen = opp.days_open != null ? Number(opp.days_open) : null;
    const repostCount = Number(opp.repost_count || 0);
    const isReposted = Boolean(opp.is_reposted || repostCount > 0);
    const cadence90 = Number(opp.club_hiring_cadence_90d || 0);
    const totalSeen = Number(opp.club_total_roles_seen || 0);

    const timingNotes = [];
    if (isReposted) {
      timingNotes.push("Reposted role (repost count: " + Math.max(1, repostCount) + "): First shortlist likely missed a specific skill or culture fit -- emphasize immediate Day-1 deliverables in your cover note.");
    } else if (daysOpen !== null && daysOpen <= 2) {
      timingNotes.push("Fresh listing (" + daysOpen + "d open): Applying within 48h gives a major screening advantage before shortlists fill.");
    } else if (daysOpen !== null && daysOpen >= 21) {
      timingNotes.push("Open " + daysOpen + " days: Pipeline may still be open for niche profiles -- consider a concise direct outreach to the hiring manager alongside your application.");
    }
    if (cadence90 >= 3) {
      timingNotes.push("Active hirer (" + cadence90 + " roles in 90d, " + totalSeen + " all-time): Department appears to be expanding -- highlight cross-functional scalability and workflow automation.");
    }

    const gapActions = missingReq.map((gap) => ({
      gap,
      tip: GAP_PLAYBOOK[gap] || ("Address '" + gap + "' proactively: show transferable football project evidence or outline a fast 2-week ramp plan.")
    }));

    const questions = [];
    if (!surplus || !surplus.isPosted) {
      questions.push("Compensation was unlisted in the JD -- ask early about the salary band, performance bonuses, and travel/match-day expense reimbursement.");
    }
    if (jd.visa_friction === "unspecified" && !gate.rtwMatch) {
      questions.push("Clarify right-to-work / sponsorship support before investing heavy time into a technical take-home test.");
    }
    if (mco) {
      questions.push("How closely does " + org + " share scouting databases, data models, or player-loan pathways across the wider " + mco.group + " network?");
    } else if (isTier2) {
      questions.push("Which club tiers/leagues are the primary consumers of this team's output, and how is technical feedback from coaches/scouts looped into product iteration?");
    } else {
      questions.push("What data providers (event + tracking) and video platforms currently anchor " + org + "'s recruitment workflow, and what is the biggest bottleneck for the next window?");
    }
    if (jd.driving_required) {
      questions.push("Confirm expected weekly fixture travel radius, evening/weekend schedule, and mileage allowance.");
    }

    const today = new Date().toISOString().slice(0, 10);
    const md = [];
    md.push("# Application Prep Dossier: " + org + " -- " + title);
    md.push("");
    md.push("- **Prepared:** " + today + " via Global Scouting Radar");
    md.push("- **Organization:** " + org + (isTier2 ? " (Tier-2 Ecosystem: " + (opp.org_category || "vendor") + ")" : " (Club Portal)"));
    md.push("- **Track:** " + track);
    md.push("- **Location:** " + location);
    if (url) md.push("- **Apply Link:** " + url);
    if (mco) md.push("- **MCO Network:** " + mco.group + " (sister clubs: " + mco.clubs.slice(0, 5).join(", ") + ")");
    md.push("");

    md.push("## 1. Eligibility & Financial Viability");
    md.push("- **Hard-Gate Verdict:** " + (gate.pass ? "PASS (Eligible under active gates)" : "FLAGGED -- " + gate.reasons.join("; ")));
    md.push("- **JD Data Confidence:** " + String(jd.jd_confidence || "low").toUpperCase() + " (" + Number(jd.jd_char_count || 0) + " chars parsed)");
    md.push("- **Visa / Work Auth:** " + String(jd.visa_friction || "unspecified") + (jd.visa_signals && jd.visa_signals.length ? " (\"" + jd.visa_signals[0] + "\")" : ""));
    if (jd.driving_required || jd.safeguarding_dbs_required) {
      const logFlags = [];
      if (jd.driving_required) logFlags.push("Full Driving Licence / Car");
      if (jd.safeguarding_dbs_required) logFlags.push("Enhanced DBS / Safeguarding");
      md.push("- **Logistics Required:** " + logFlags.join(", "));
    }
    if (surplus) {
      md.push("- **Compensation Basis:** " + surplus.basis);
      if (surplus.monthlyNetGbp != null) {
        const sgn = surplus.monthlySurplusGbp >= 0 ? "+" : "-";
        md.push("- **Net Monthly Stress-Test:** Est. GBP " + surplus.monthlyNetGbp.toLocaleString() + "/mo net - GBP " + surplus.monthlyCostGbp.toLocaleString() + "/mo 1-bed living = **" + sgn + "GBP " + Math.abs(surplus.monthlySurplusGbp).toLocaleString() + "/mo surplus** (" + surplus.status.toUpperCase() + ")");
      } else {
        md.push("- **Net Monthly Stress-Test:** " + surplus.shortLabel + " -- " + surplus.detailNote);
      }
    }
    md.push("");

    md.push("## 2. Market Timing & Hiring Cadence");
    md.push("- **Days Open:** " + (daysOpen !== null ? (daysOpen + " days") : "Unknown") + " | **Reposted:** " + (isReposted ? ("Yes (" + Math.max(1, repostCount) + "x)") : "No") + " | **90d Club Cadence:** " + cadence90 + " role(s)");
    for (const tn of timingNotes) md.push("- " + tn);
    md.push("");

    md.push("## 3. Skill Fit, Market Benchmarks & Gap Plan");
    const fmtTool = (t) => {
      const pct = getMarketToolPct(t);
      return pct != null ? (t + " (" + pct + "% of live JDs)") : t;
    };
    md.push("- **Matched Strengths (" + matched.length + "):** " + (matched.length ? matched.map(fmtTool).join(", ") : "None flagged in JD text -- anchor pitch on transferable football portfolio work."));
    md.push("- **Missing Required Signals (" + missingReq.length + "):** " + (missingReq.length ? missingReq.map(fmtTool).join(", ") : "None detected."));
    if (missingNice.length) md.push("- **Nice-to-Have / Bonus:** " + missingNice.map(fmtTool).join(", "));
    if (jd.languages_required && jd.languages_required.length) md.push("- **Required Languages:** " + jd.languages_required.join(", "));
    if (gapActions.length) {
      md.push("");
      md.push("### Bridgeable Gap Mitigation");
      for (const ga of gapActions) md.push("- **" + ga.gap + ":** " + ga.tip);
    }
    md.push("");

    md.push("## 4. High-Signal Questions to Ask at Interview");
    for (const q of questions) md.push("- " + q);
    md.push("");

    const summarySnippet = String(opp.summary || "").trim();
    if (summarySnippet) {
      md.push("## 5. Extracted JD Excerpt");
      md.push("> " + summarySnippet.replace(/\n+/g, " "));
      md.push("");
    }

    return {
      org, title, location, url, track, isTier2, mco, jd, surplus, gate,
      matched, missingReq, missingNice, gapActions, timingNotes, questions,
      markdown: md.join("\n")
    };
  }

  function injectStyles() {
    if (document.getElementById("gsrDossierStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrDossierStyles";
    style.textContent = `
      .gsr-pop-dossier-btn {
        margin-top: 7px; width: 100%; padding: 7px 10px; border-radius: 8px;
        background: linear-gradient(135deg, #7c3aed 0%, #5b21b6 100%);
        border: 1px solid rgba(196, 181, 253, 0.45); color: #ffffff;
        font-size: 11px; font-weight: 800; letter-spacing: 0.02em;
        cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 6px;
        box-shadow: 0 4px 14px rgba(124, 58, 237, 0.35);
      }
      .gsr-pop-dossier-btn:hover { filter: brightness(1.08); }
      .gsr-pop-dossier-btn:active { transform: scale(0.98); }

      #gsrMarketIntelTopBtn {
        background: rgba(124, 58, 237, 0.18); border-color: rgba(167, 139, 250, 0.55); color: #ede9fe;
      }

      .gsr-modal-bd {
        position: fixed; inset: 0; z-index: 9999;
        background: rgba(5, 6, 12, 0.78); backdrop-filter: blur(5px);
        display: none; align-items: center; justify-content: center; padding: 18px;
      }
      .gsr-modal-bd.open { display: flex; }
      .gsr-modal-box {
        width: min(820px, 96vw); max-height: 88vh;
        background: #0d0d14; border: 1px solid rgba(124, 58, 237, 0.52);
        border-radius: 14px; color: #e2e8f0;
        display: flex; flex-direction: column; overflow: hidden;
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.78);
        font-family: system-ui, -apple-system, sans-serif;
      }
      .gsr-modal-hdr {
        padding: 13px 16px; border-bottom: 1px solid rgba(255,255,255,0.09);
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
        background: rgba(124, 58, 237, 0.12);
      }
      .gsr-modal-hdr h3 { margin: 0; font-size: 14.5px; font-weight: 800; color: #ffffff; }
      .gsr-modal-hdr .sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
      .gsr-modal-actions { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
      .gsr-act-btn {
        background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.16);
        color: #f8fafc; border-radius: 7px; padding: 5px 10px; font-size: 11px;
        font-weight: 800; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
      }
      .gsr-act-btn.primary { background: #7c3aed; border-color: #a78bfa; color: #fff; }
      .gsr-act-btn.emerald { background: rgba(16,185,129,0.2); border-color: #34d399; color: #d1fae5; }
      .gsr-act-btn:hover { filter: brightness(1.1); }
      .gsr-modal-body {
        padding: 14px 16px; overflow-y: auto; -webkit-overflow-scrolling: touch;
        display: flex; flex-direction: column; gap: 12px; font-size: 12px;
      }

      .gsr-dos-card {
        background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 10px; padding: 10px 12px;
      }
      .gsr-dos-card h4 {
        margin: 0 0 7px 0; font-size: 11px; font-weight: 800; text-transform: uppercase;
        letter-spacing: 0.05em; color: #c4b5fd; display: flex; justify-content: space-between; align-items: center;
      }
      .gsr-dos-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px; }
      .gsr-dos-kpi {
        background: rgba(13,13,22,0.75); border: 1px solid rgba(255,255,255,0.08);
        border-radius: 8px; padding: 7px 9px;
      }
      .gsr-dos-kpi .k { font-size: 9.5px; color: #94a3b8; font-weight: 700; text-transform: uppercase; }
      .gsr-dos-kpi .v { font-size: 13px; font-weight: 800; color: #fff; margin-top: 2px; }
      .gsr-dos-list { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 4px; color: #cbd5e1; line-height: 1.4; }
      .gsr-prof-wrap { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
      .gsr-prof-chip {
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.14);
        color: #94a3b8; border-radius: 999px; padding: 3px 8px; font-size: 10px; font-weight: 700; cursor: pointer;
      }
      .gsr-prof-chip.on { background: rgba(16,185,129,0.2); border-color: #34d399; color: #a7f3d0; }
      .gsr-md-pre {
        margin: 0; padding: 10px; border-radius: 8px; background: #07070c;
        border: 1px solid rgba(255,255,255,0.1); color: #cbd5e1;
        font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
        font-size: 10.5px; white-space: pre-wrap; max-height: 220px; overflow-y: auto;
      }

      .gsr-tel-controls { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between; }
      .gsr-tel-tabs { display: flex; flex-wrap: wrap; gap: 4px; }
      .gsr-tel-tab {
        background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14);
        color: #cbd5e1; border-radius: 999px; padding: 4px 10px; font-size: 10.5px; font-weight: 700; cursor: pointer;
      }
      .gsr-tel-tab.active { background: #7c3aed; border-color: #a78bfa; color: #fff; }
      .gsr-bar-list { display: flex; flex-direction: column; gap: 6px; }
      .gsr-bar-row { display: grid; grid-template-columns: 138px 1fr 70px; gap: 8px; align-items: center; font-size: 11px; }
      .gsr-bar-name { font-weight: 700; color: #f8fafc; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .gsr-bar-track { height: 9px; border-radius: 999px; background: rgba(255,255,255,0.08); overflow: hidden; }
      .gsr-bar-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #7c3aed, #34d399); }
      .gsr-bar-val { text-align: right; font-weight: 800; color: #a7f3d0; font-size: 10.5px; }

      @media (max-width: 900px) {
        #gsrMarketIntelTopBtn { display: none !important; }
        .gsr-modal-bd { padding: 0; align-items: flex-end; }
        .gsr-modal-box { width: 100vw; max-height: 91vh; border-radius: 16px 16px 0 0; padding-bottom: env(safe-area-inset-bottom, 0px); }
        .gsr-bar-row { grid-template-columns: 112px 1fr 64px; }
      }
    `;
    document.head.appendChild(style);
  }

  function copyToClipboard(text, btn) {
    const done = () => {
      if (!btn) return;
      const orig = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = orig; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, cb) {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      if (cb) cb();
    } catch (_) {}
  }

  function downloadMarkdown(filename, content, btn) {
    const flash = (msg) => {
      if (!btn) return;
      const orig = btn.textContent;
      btn.textContent = msg;
      setTimeout(() => { btn.textContent = orig; }, 1800);
    };
    if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.save_text_file === "function") {
      window.pywebview.api.save_text_file(filename, content).then((res) => {
        if (res && res.saved) flash("Saved!");
        else if (res && res.cancelled) flash("Cancelled");
        else flash("Save failed");
      }).catch(() => flash("Save failed"));
      return;
    }
    try {
      const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      flash("Downloaded!");
    } catch (_) {
      copyToClipboard(content, btn);
    }
  }

  function ensureDossierModal() {
    let bd = document.getElementById("gsrDossierBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsrDossierBackdrop";
    bd.className = "gsr-modal-bd";
    bd.innerHTML = '<div class="gsr-modal-box" id="gsrDossierModal"></div>';
    bd.addEventListener("click", (e) => { if (e.target === bd) closeDossierModal(); });
    document.body.appendChild(bd);
    return bd;
  }

  function closeDossierModal() {
    const bd = document.getElementById("gsrDossierBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function renderDossierModal(opp) {
    state.currentOpp = opp;
    const m = buildDossierModel(opp);
    state.currentMarkdown = m.markdown;

    const bd = ensureDossierModal();
    const box = document.getElementById("gsrDossierModal");

    const surpLabel = m.surplus ? m.surplus.shortLabel : "Unlisted";
    const confLabel = String((m.jd && m.jd.jd_confidence) || "low").toUpperCase() + " JD";
    const mcoHtml = m.mco
      ? '<div class="gsr-dos-kpi"><div class="k">MCO Network</div><div class="v" style="color:#c4b5fd">' + escHtml(m.mco.group) + "</div></div>"
      : '<div class="gsr-dos-kpi"><div class="k">Org Type</div><div class="v">' + escHtml(m.isTier2 ? ("Tier-2 " + (opp.org_category || "Vendor")) : "Club Portal") + "</div></div>";

    const profileChips = QUICK_PROFILE_POOL.map((sk) => {
      const on = state.profileSkills.some((x) => x.toLowerCase() === sk.toLowerCase());
      return '<button type="button" class="gsr-prof-chip' + (on ? " on" : "") + '" data-prof-skill="' + escHtml(sk) + '">' + escHtml(sk) + "</button>";
    }).join("");

    const matchedHtml = m.matched.length
      ? m.matched.map((t) => '<span class="gsr-pop-chip badge">' + escHtml(t) + "</span>").join(" ")
      : '<span style="color:#94a3b8">No overlap detected in JD text yet</span>';
    const gapHtml = m.missingReq.length
      ? m.missingReq.map((t) => '<span class="gsr-pop-chip warn">' + escHtml(t) + "</span>").join(" ")
      : '<span style="color:#34d399;font-weight:700">Zero missing required skills/badges</span>';

    box.innerHTML =
      '<div class="gsr-modal-hdr">' +
        '<div>' +
          '<h3>Application Prep Dossier</h3>' +
          '<div class="sub">' + escHtml(m.org) + " \u00b7 " + escHtml(m.title) + " (" + escHtml(m.location) + ")</div>" +
        '</div>' +
        '<div class="gsr-modal-actions">' +
          '<button type="button" class="gsr-act-btn primary" id="gsrDosCopyBtn">Copy Markdown</button>' +
          '<button type="button" class="gsr-act-btn emerald" id="gsrDosDlBtn">Download .md</button>' +
          (m.url ? '<a class="gsr-act-btn" href="' + escHtml(m.url) + '" target="_blank" rel="noopener noreferrer">Open JD</a>' : "") +
          '<button type="button" class="gsr-act-btn" id="gsrDosCloseBtn">\u00d7</button>' +
        '</div>' +
      '</div>' +
      '<div class="gsr-modal-body">' +
        '<div class="gsr-dos-grid">' +
          '<div class="gsr-dos-kpi"><div class="k">Hard-Gate Verdict</div><div class="v" style="color:' + (m.gate.pass ? "#34d399" : "#f87171") + '">' + (m.gate.pass ? "Eligible" : "Flagged") + "</div></div>" +
          '<div class="gsr-dos-kpi"><div class="k">Net Surplus Est.</div><div class="v">' + escHtml(surpLabel) + "</div></div>" +
          '<div class="gsr-dos-kpi"><div class="k">Data Confidence</div><div class="v">' + escHtml(confLabel) + "</div></div>" +
          mcoHtml +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Matched Strengths vs Bridgeable Gaps</h4>' +
          '<div style="display:flex;flex-direction:column;gap:6px">' +
            '<div><b style="color:#a7f3d0">Matched:</b> ' + matchedHtml + "</div>" +
            '<div><b style="color:#fdba74">Required Gaps:</b> ' + gapHtml + "</div>" +
            (m.gapActions.length
              ? '<ul class="gsr-dos-list" style="margin-top:4px">' + m.gapActions.map((g) => "<li><b>" + escHtml(g.gap) + ":</b> " + escHtml(g.tip) + "</li>").join("") + "</ul>"
              : "") +
          '</div>' +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Timing, Cadence &amp; Interview Questions</h4>' +
          '<ul class="gsr-dos-list">' +
            m.timingNotes.map((t) => "<li>" + escHtml(t) + "</li>").join("") +
            m.questions.map((q) => "<li><b>Ask:</b> " + escHtml(q) + "</li>").join("") +
          '</ul>' +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4><span>My Profile Skills &amp; Badges (Click to Toggle)</span><span style="font-size:10px;color:#94a3b8;text-transform:none">Saved locally</span></h4>' +
          '<div class="gsr-prof-wrap">' + profileChips + "</div>" +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Raw Markdown Brief</h4>' +
          '<pre class="gsr-md-pre">' + escHtml(m.markdown) + "</pre>" +
        '</div>' +
      '</div>';

    document.getElementById("gsrDosCloseBtn").addEventListener("click", closeDossierModal);
    document.getElementById("gsrDosCopyBtn").addEventListener("click", (ev) => copyToClipboard(state.currentMarkdown, ev.currentTarget));
    document.getElementById("gsrDosDlBtn").addEventListener("click", (ev) => {
      downloadMarkdown("prep-dossier-" + slugify(m.org) + "-" + slugify(m.title) + ".md", state.currentMarkdown, ev.currentTarget);
    });
    box.querySelectorAll(".gsr-prof-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sk = btn.getAttribute("data-prof-skill");
        if (!sk) return;
        const idx = state.profileSkills.findIndex((x) => x.toLowerCase() === sk.toLowerCase());
        if (idx >= 0) state.profileSkills.splice(idx, 1);
        else state.profileSkills.push(sk);
        saveProfileSkills();
        renderDossierModal(opp);
      });
    });

    bd.classList.add("open");
  }

  function openDossier(opp) {
    loadTelemetry(false).finally(() => renderDossierModal(opp));
  }

  function ensureTelemetryModal() {
    let bd = document.getElementById("gsrTelemetryBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsrTelemetryBackdrop";
    bd.className = "gsr-modal-bd";
    bd.innerHTML = '<div class="gsr-modal-box" id="gsrTelemetryModal"></div>';
    bd.addEventListener("click", (e) => { if (e.target === bd) closeTelemetryModal(); });
    document.body.appendChild(bd);
    return bd;
  }

  function closeTelemetryModal() {
    const bd = document.getElementById("gsrTelemetryBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function renderBars(items, maxPct, emptyMsg) {
    if (!items || !items.length) {
      return '<div style="color:#94a3b8;font-size:11px">' + escHtml(emptyMsg) + "</div>";
    }
    const ceiling = Math.max(10, maxPct || Math.max.apply(null, items.map((x) => Number(x.pct || 0))));
    const mySet = new Set(state.profileSkills.map((s) => String(s).toLowerCase()));
    return '<div class="gsr-bar-list">' + items.slice(0, 12).map((it) => {
      const w = Math.max(4, Math.min(100, Math.round((Number(it.pct || 0) / ceiling) * 100)));
      const hasSkill = mySet.has(String(it.name || "").toLowerCase());
      const fillStyle = hasSkill
        ? "width:" + w + "%;background:linear-gradient(90deg,#059669,#34d399)"
        : "width:" + w + "%;background:linear-gradient(90deg,#7c3aed,#f59e0b)";
      const tag = hasSkill
        ? '<span style="color:#34d399;margin-right:4px" title="In your saved profile">✓</span>'
        : '<span style="color:#fbbf24;margin-right:4px" title="Skill gap vs market demand">○</span>';
      return (
        '<div class="gsr-bar-row">' +
          '<span class="gsr-bar-name gsr-sp-clickable" data-pathway-skill="' + escHtml(it.name) + '" data-pathway-count="' + escHtml(it.count) + '" data-pathway-pct="' + escHtml(it.pct) + '" title="' + escHtml(it.name) + ' -- Click for Learning Pathway & Portfolio Brief">' + tag + escHtml(it.name) + "</span>" +
          '<div class="gsr-bar-track"><div class="gsr-bar-fill" style="' + fillStyle + '"></div></div>' +
          '<span class="gsr-bar-val" style="color:' + (hasSkill ? "#6ee7b7" : "#fde68a") + '">' + escHtml(it.pct) + "% (" + escHtml(it.count) + ")</span>" +
        "</div>"
      );
    }).join("") + "</div>";
  }

  function renderTelemetryModal() {
    const bd = ensureTelemetryModal();
    const box = document.getElementById("gsrTelemetryModal");
    const tel = state.telemetry;

    if (!tel) {
      box.innerHTML =
        '<div class="gsr-modal-hdr"><div><h3>Market Skill, Badge &amp; Salary Intel</h3></div>' +
        '<button type="button" class="gsr-act-btn" id="gsrTelCloseBtn">\u00d7</button></div>' +
        '<div class="gsr-modal-body"><p style="color:#94a3b8">No <code>data/market_telemetry.json</code> found yet. Run <code>python registry_tools/export_market_telemetry.py</code> to generate live telemetry from <code>scouting_history.db</code>.</p></div>';
      document.getElementById("gsrTelCloseBtn").addEventListener("click", closeTelemetryModal);
      bd.classList.add("open");
      return;
    }

    const bucket = state.telScope === "all_time" ? tel.all_time : tel.live;
    const trObj = state.telTrack !== "ALL" && bucket.by_track ? bucket.by_track[state.telTrack] : null;
    const tools = trObj ? trObj.tools : bucket.tools_top;
    const badges = trObj ? trObj.badges : bucket.badges_top;
    const sal = trObj ? trObj.salary_gbp : (bucket.salary_summary ? bucket.salary_summary.overall_gbp : { count: 0 });
    const roleCount = trObj ? trObj.count : bucket.total_roles;

    const salDisplay = sal && sal.count > 0
      ? ("\u00a3" + Number(sal.median_gbp).toLocaleString() + " (n=" + sal.count + ")")
      : "No posted ranges";
    const salRange = sal && sal.count > 1
      ? ("P25 \u00a3" + Number(sal.p25_gbp).toLocaleString() + " \u2013 P75 \u00a3" + Number(sal.p75_gbp).toLocaleString())
      : (bucket.salary_summary ? (bucket.salary_summary.explicit_salary_pct + "% explicit") : "");

    const scopeBtn = (val, lbl) =>
      '<button type="button" class="gsr-tel-tab' + (state.telScope === val ? " active" : "") + '" data-tel-scope="' + val + '">' + lbl + "</button>";
    const trackBtn = (val, lbl) =>
      '<button type="button" class="gsr-tel-tab' + (state.telTrack === val ? " active" : "") + '" data-tel-track="' + escHtml(val) + '">' + escHtml(lbl) + "</button>";

    box.innerHTML =
      '<div class="gsr-modal-hdr">' +
        '<div>' +
          '<h3>Live Market Skill, Badge &amp; Salary Telemetry</h3>' +
          '<div class="sub">Exported from scouting_history.db (job_jd_enrichment) \u00b7 Updated ' + escHtml((tel.generated_utc || "").slice(0, 16).replace("T", " ")) + ' UTC</div>' +
        '</div>' +
        '<button type="button" class="gsr-act-btn" id="gsrTelCloseBtn">\u00d7</button>' +
      '</div>' +
      '<div class="gsr-modal-body">' +
        '<div class="gsr-tel-controls">' +
          '<div class="gsr-tel-tabs">' +
            scopeBtn("live", "Live Feed (" + tel.live.total_roles + ")") +
            scopeBtn("all_time", "All-Time DB (" + tel.all_time.total_roles + ")") +
          '</div>' +
          '<div class="gsr-tel-tabs">' +
            trackBtn("ALL", "All Tracks") +
            trackBtn("Scouting / Talent ID", "Scouting") +
            trackBtn("Video Analysis", "Video") +
            trackBtn("Data / Quantitative", "Data / ML") +
          '</div>' +
        '</div>' +
        '<div class="gsr-dos-grid">' +
          '<div class="gsr-dos-kpi"><div class="k">Roles Analyzed</div><div class="v">' + escHtml(roleCount) + "</div></div>" +
          '<div class="gsr-dos-kpi"><div class="k">High / Med JD Conf.</div><div class="v" style="color:#34d399">' + escHtml(bucket.confidence.high_or_medium_pct) + "%</div></div>" +
          '<div class="gsr-dos-kpi"><div class="k">Median Posted Salary</div><div class="v">' + escHtml(salDisplay) + '</div><div style="font-size:9.5px;color:#94a3b8">' + escHtml(salRange) + "</div></div>" +
          '<div class="gsr-dos-kpi"><div class="k">Driving / DBS Req.</div><div class="v">' + escHtml(bucket.logistics.driving_required_pct) + "% / " + escHtml(bucket.logistics.dbs_required_pct) + "%</div></div>" +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Top Tools &amp; Tech Stack Demand</h4>' +
          renderBars(tools, null, "No tools extracted for this filter yet.") +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Badges, Licenses &amp; Degrees</h4>' +
          renderBars((badges || []).concat(state.telTrack === "ALL" ? (bucket.degrees_top || []) : []), null, "No badges or degrees extracted for this filter yet.") +
        '</div>' +
        '<div class="gsr-dos-card">' +
          '<h4>Languages &amp; Posted Salary Samples</h4>' +
          '<div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px">' +
            ((bucket.languages_top || []).map((l) => '<span class="gsr-pop-chip lang">' + escHtml(l.name) + ": " + escHtml(l.pct) + "% (" + escHtml(l.count) + ")</span>").join("") || '<span style="color:#94a3b8">No language tags yet</span>') +
          '</div>' +
          ((bucket.salary_summary && bucket.salary_summary.samples && bucket.salary_summary.samples.length)
            ? '<ul class="gsr-dos-list">' + bucket.salary_summary.samples.slice(0, 6).map((s) =>
                "<li><b>" + escHtml(s.org) + "</b> -- " + escHtml(s.title) + ": <span style=\"color:#6ee7b7;font-weight:700\">" + escHtml(s.raw) + "</span> (est. \u00a3" + Number(s.annual_gbp_mid).toLocaleString() + "/yr)</li>"
              ).join("") + "</ul>"
            : '<div style="color:#94a3b8;font-size:11px">Run <code>jd_intelligence.py --enrich-live</code> &amp; <code>ecosystem_scraper.py --merge</code> to capture explicit posted ranges.</div>') +
        '</div>' +
      '</div>';

    document.getElementById("gsrTelCloseBtn").addEventListener("click", closeTelemetryModal);
    box.querySelectorAll("[data-tel-scope]").forEach((b) => {
      b.addEventListener("click", () => { state.telScope = b.getAttribute("data-tel-scope"); renderTelemetryModal(); });
    });
    box.querySelectorAll("[data-tel-track]").forEach((b) => {
      b.addEventListener("click", () => { state.telTrack = b.getAttribute("data-tel-track"); renderTelemetryModal(); });
    });

    bd.classList.add("open");
  }

  function openTelemetry() {
    loadTelemetry(false).finally(renderTelemetryModal);
  }

  function injectPopupButtons() {
    document.querySelectorAll(".leaflet-popup-content").forEach((node) => {
      if (node.querySelector(".gsr-pop-dossier-btn")) return;
      const opp = resolveOppFromNode(node);
      if (!opp) return;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gsr-pop-dossier-btn";
      btn.textContent = "Generate Prep Dossier (.md)";
      btn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        openDossier(opp);
      });
      node.appendChild(btn);
    });
  }

  function mountTriggers() {
    const topbar = document.querySelector(".topbar");
    if (topbar && !document.getElementById("gsrMarketIntelTopBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrMarketIntelTopBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.textContent = "Market Intel";
      btn.title = "View live skill, badge & salary telemetry from scouting_history.db";
      btn.addEventListener("click", openTelemetry);
      topbar.appendChild(btn);
    }

    const grid = document.querySelector("#gsrMobileToolsSheet .gsr-msheet-grid");
    if (grid && !document.getElementById("gsrMToolMarket")) {
      const card = document.createElement("button");
      card.type = "button";
      card.id = "gsrMToolMarket";
      card.className = "gsr-msheet-card";
      card.innerHTML = '<span class="t" style="color:#a78bfa">Market Intel</span><span class="s">Live skills, badges &amp; salaries</span>';
      card.addEventListener("click", () => {
        if (window.GSRPWA && window.GSRPWA.closeTools) window.GSRPWA.closeTools();
        openTelemetry();
      });
      grid.appendChild(card);
    }
  }

  function hookMap() {
    if (state.mapHooked || !window.GSR_MAP || typeof window.GSR_MAP.on !== "function") return;
    state.mapHooked = true;
    window.GSR_MAP.on("popupopen", () => {
      setTimeout(injectPopupButtons, 95);
    });
  }

  function hydrateFromGlobal() {
    const st = window.GSR_STATE;
    if (!st || typeof st !== "object") return;
    const list = st.opportunities || st.allOpportunities || st.rawOpportunities || st.items;
    if (Array.isArray(list) && list.length) indexOpportunities(list);
  }

  function init() {
    injectStyles();
    mountTriggers();
    hydrateFromGlobal();
    hookMap();
    loadTelemetry(false);

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        closeDossierModal();
        closeTelemetryModal();
      }
    });

    let ticks = 0;
    const tmr = setInterval(() => {
      ticks++;
      if (!state.oppsList.length) hydrateFromGlobal();
      mountTriggers();
      hookMap();
      if ((state.oppsList.length > 0 && state.mapHooked && document.getElementById("gsrMToolMarket")) || ticks >= 25) {
        clearInterval(tmr);
      }
    }, 400);
  }

  interceptFetch();

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  // CV-vs-Market Skill-Gap Roadmap (Multi-CV Vault Union / Per-Slot Leaks / Projection Impact)
  const sgState = {
    data: null,
    vault: null,
    scope: "portfolio_union",
    includeProjection: true,
    filter: "all"
  };

  function ensureSkillGapStyles() {
    if (document.getElementById("gsrSkillGapStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrSkillGapStyles";
    st.textContent = `
      .gsr-sg-topbar {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 8px; padding: 9px 11px; border-radius: 9px;
        background: rgba(124, 58, 237, 0.12); border: 1px solid rgba(167, 139, 250, 0.35);
      }
      .gsr-sg-scopebar {
        display: flex; flex-wrap: wrap; align-items: center; gap: 5px;
      }
      .gsr-sg-scope-btn {
        border-radius: 999px; padding: 4px 10px; font-size: 10.5px; font-weight: 800; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.05); color: #cbd5e1;
      }
      .gsr-sg-scope-btn:hover { border-color: #a78bfa; color: #fff; }
      .gsr-sg-scope-btn.active {
        background: linear-gradient(135deg,#7c3aed,#5b21b6); border-color: #c4b5fd; color: #fff;
      }
      .gsr-sg-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; }
      .gsr-sg-impact-card {
        background: linear-gradient(135deg, rgba(245,158,11,0.14), rgba(16,185,129,0.1));
        border: 1px solid rgba(251,191,36,0.48); border-radius: 10px; padding: 11px 12px;
        display: flex; flex-direction: column; gap: 8px;
      }
      .gsr-sg-item {
        background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 9px; padding: 10px 11px; display: flex; flex-direction: column; gap: 6px;
      }
      .gsr-sg-item.leak { border-color: rgba(45,212,191,0.42); background: rgba(20,184,166,0.05); }
      .gsr-sg-item-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px; }
      .gsr-sg-name { font-size: 12.5px; font-weight: 800; color: #f8fafc; }
      .gsr-sg-tag {
        display: inline-block; padding: 2px 7px; border-radius: 999px;
        font-size: 10px; font-weight: 800; white-space: nowrap;
      }
      .gsr-sg-tag.gap { background: rgba(244,63,94,0.18); color: #fda4af; border: 1px solid rgba(251,113,133,0.45); }
      .gsr-sg-tag.adapt { background: rgba(245,158,11,0.18); color: #fde68a; border: 1px solid rgba(251,191,36,0.45); }
      .gsr-sg-tag.leak { background: rgba(20,184,166,0.22); color: #5eead4; border: 1px solid rgba(45,212,191,0.55); }
      .gsr-sg-tag.unlock { background: rgba(16,185,129,0.18); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.45); }
      .gsr-sg-tag.cat { background: rgba(148,163,184,0.15); color: #cbd5e1; border: 1px solid rgba(148,163,184,0.3); }
      .gsr-sg-note { font-size: 11px; color: #94a3b8; line-height: 1.4; }
      .gsr-sg-roles { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 2px; }
      .gsr-sg-role-chip {
        background: rgba(124,58,237,0.16); color: #ddd6fe; border: 1px solid rgba(167,139,250,0.4);
        border-radius: 6px; padding: 3px 8px; font-size: 10.5px; font-weight: 700; cursor: pointer;
      }
      .gsr-sg-role-chip:hover { background: #7c3aed; color: #fff; border-color: #c4b5fd; }
      .gsr-sg-qw-row {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 8px; padding: 7px 9px; border-radius: 7px;
        background: rgba(16,185,129,0.07); border: 1px solid rgba(52,211,153,0.25);
      }
    `;
    document.head.appendChild(st);
  }

  function buildClientFallbackSkillGap() {
    const list = (window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) && window.GSR_STATE.opportunities.length)
      ? window.GSR_STATE.opportunities
      : (state.oppsList || []);
    const mySet = new Set((state.profileSkills || []).map((s) => String(s).toLowerCase()));
    const gapMap = new Map();
    const strMap = new Map();
    const quickWins = [];
    let zeroGap = 0;
    let almostUnlocked = 0;
    let evalCount = 0;
    const fits = [];

    for (const opp of list) {
      if (!opp || typeof opp !== "object") continue;
      const jd = (window.GSRSuitability && window.GSRSuitability.getStructured)
        ? window.GSRSuitability.getStructured(opp)
        : (opp.jd_structured || opp.jd_intel || {});
      const reqs = [].concat(jd.tools_required || [], jd.badges_required || [], jd.degrees_required || []);
      const nices = [].concat(jd.tools_nice || []);
      const uniq = Array.from(new Set(reqs.concat(nices).map((x) => String(x || "").trim()).filter(Boolean)));
      if (!uniq.length) continue;

      evalCount++;
      const matched = uniq.filter((x) => mySet.has(x.toLowerCase()));
      const missing = uniq.filter((x) => !mySet.has(x.toLowerCase()));
      const fitPct = Math.round((matched.length / uniq.length) * 100);
      fits.push(fitPct);

      const roleRef = {
        id: String(opp.id || ""),
        org: String(opp.org || opp.club || "Club"),
        title: String(opp.title || "Role"),
        location: String(opp.location || ""),
        fit_pct: fitPct,
        missing_count: missing.length
      };

      if (!missing.length) zeroGap++;
      else if (missing.length <= 2) {
        almostUnlocked++;
        quickWins.push({
          id: roleRef.id, org: roleRef.org, title: roleRef.title, location: roleRef.location,
          fit_pct: fitPct, missing_skills: missing, transferable_skills: []
        });
      }

      for (const sk of matched) {
        const k = sk.toLowerCase();
        const cur = strMap.get(k) || { name: sk, category: "Tool / Skill", roles_count: 0, roles: [] };
        cur.roles_count++;
        if (cur.roles.length < 8) cur.roles.push(roleRef);
        strMap.set(k, cur);
      }
      for (const sk of missing) {
        const k = sk.toLowerCase();
        const cur = gapMap.get(k) || {
          name: sk, category: "Tool / Skill", status: "gap", is_tailoring_leak: false, covered_in_slots: [],
          bridge_note: (typeof GAP_PLAYBOOK !== "undefined" && GAP_PLAYBOOK[sk]) || "Not selected in your Quick Profile -- toggle in Prep Dossier or upload full CV on Desktop.",
          roles_count: 0, essential_count: 0, unlock_1gap_count: 0, roles: []
        };
        cur.roles_count++;
        if (reqs.some((r) => String(r).toLowerCase() === k)) cur.essential_count++;
        if (missing.length === 1) cur.unlock_1gap_count++;
        if (cur.roles.length < 10) cur.roles.push(roleRef);
        gapMap.set(k, cur);
      }
    }

    const denom = Math.max(1, list.length);
    const gaps = Array.from(gapMap.values()).sort((a, b) => (b.roles_count - a.roles_count) || a.name.localeCompare(b.name));
    gaps.forEach((g) => { g.pct_of_market = Math.round((g.roles_count / denom) * 1000) / 10; });
    const strengths = Array.from(strMap.values()).sort((a, b) => (b.roles_count - a.roles_count) || a.name.localeCompare(b.name));
    strengths.forEach((s) => { s.pct_of_market = Math.round((s.roles_count / denom) * 1000) / 10; });
    quickWins.sort((a, b) => (a.missing_skills.length - b.missing_skills.length) || (b.fit_pct - a.fit_pct));

    return {
      ok: true,
      mode: "profile_fallback",
      scope: "profile_fallback",
      cv_loaded: false,
      cv_filename: "Browser Quick Profile (" + (state.profileSkills || []).length + " tags)",
      direct_skills_count: (state.profileSkills || []).length,
      adaptable_skills_count: 0,
      total_roles: list.length,
      roles_evaluated: evalCount,
      roles_with_spec: 0,
      avg_fit_pct: fits.length ? Math.round(fits.reduce((a, b) => a + b, 0) / fits.length) : null,
      zero_gap_roles: zeroGap,
      almost_unlocked_roles: almostUnlocked,
      tailoring_leak_count: 0,
      gaps: gaps.slice(0, 20),
      strengths: strengths.slice(0, 14),
      quick_wins: quickWins.slice(0, 10),
      projection_impact: null
    };
  }

  async function fetchVaultForSkillGap(force) {
    if (!force && sgState.vault) return sgState.vault;
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api.get_cv_vault === "function") {
      try {
        const v = await api.get_cv_vault();
        if (v && v.ok) { sgState.vault = v; return v; }
      } catch (_) {}
    }
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      try {
        const r = await fetch("/api/v1/cv/vault", { cache: "no-store" });
        if (r.ok) {
          const v = await r.json();
          if (v && v.ok) { sgState.vault = v; return v; }
        }
      } catch (_) {}
    }
    return null;
  }

  async function fetchSkillGapData(force) {
    if (!force && sgState.data) return sgState.data;
    await fetchVaultForSkillGap(force);
    const api = window.pywebview && window.pywebview.api;
    const sc = sgState.scope || "portfolio_union";
    const slotArg = sc.startsWith("slot_") ? sc : null;
    const incProj = !!sgState.includeProjection;

    if (api && typeof api.get_skill_gap_roadmap === "function") {
      try {
        const res = await api.get_skill_gap_roadmap(sc, slotArg, incProj);
        if (res && res.ok) {
          res.mode = "desktop_cv_bank";
          sgState.data = res;
          return res;
        }
      } catch (_) {}
    }
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      try {
        const q = "/api/v1/skill-gap?scope=" + encodeURIComponent(sc) + "&include_projection=" + (incProj ? "1" : "0");
        const r = await fetch(q, { cache: "no-store" });
        if (r.ok) {
          const j = await r.json();
          if (j && j.ok) {
            j.mode = "local_http_cv_bank";
            sgState.data = j;
            return j;
          }
        }
      } catch (_) {}
    }
    const fb = buildClientFallbackSkillGap();
    sgState.data = fb;
    return fb;
  }

  function jumpToRoleById(roleId, fallbackOrg, fallbackTitle) {
    const all = (window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) && window.GSR_STATE.opportunities.length)
      ? window.GSR_STATE.opportunities
      : (state.oppsList || []);
    let opp = all.find((o) => o && String(o.id || "") === String(roleId || ""));
    if (!opp && fallbackOrg && fallbackTitle) {
      opp = all.find((o) => o && String(o.org || "") === fallbackOrg && String(o.title || "") === fallbackTitle);
    }
    closeTelemetryModal();
    if (opp && window.GSRInspector && typeof window.GSRInspector.open === "function") {
      window.GSRInspector.open(opp);
    }
  }

  function paintSkillGapPane(pane, d) {
    ensureSkillGapStyles();
    const isDesktop = !!(window.pywebview && window.pywebview.api && typeof window.pywebview.api.get_cv_vault === "function");
    const vaultSlots = (sgState.vault && Array.isArray(sgState.vault.slots)) ? sgState.vault.slots : [];
    const loadedSlots = vaultSlots.filter((s) => s.real && s.real.loaded);

    const allGaps = Array.isArray(d.gaps) ? d.gaps : [];
    const leakCount = allGaps.filter((x) => x.is_tailoring_leak).length;
    const shownGaps = allGaps.filter((g) => {
      if (sgState.filter === "all") return true;
      if (sgState.filter === "leak") return !!g.is_tailoring_leak;
      return g.status === sgState.filter;
    });
    const strengths = Array.isArray(d.strengths) ? d.strengths : [];
    const quickWins = Array.isArray(d.quick_wins) ? d.quick_wins : [];
    const imp = d.projection_impact || null;

    const scopeBarHtml = loadedSlots.length
      ? '<div class="gsr-sg-scopebar">' +
          '<button type="button" class="gsr-sg-scope-btn' + (sgState.scope === "portfolio_union" ? " active" : "") + '" data-sg-scope="portfolio_union">All Real CVs (' + loadedSlots.length + " Union)</button>" +
          loadedSlots.map((sl) => {
            const pDot = (sl.projection && sl.projection.enabled) ? ' <span style="color:#fde047">\u26a1</span>' : "";
            return '<button type="button" class="gsr-sg-scope-btn' + (sgState.scope === sl.slot_id ? " active" : "") + '" data-sg-scope="' + escHtml(sl.slot_id) + '">S' + escHtml(sl.order) + ": " + escHtml(String(sl.display_name || sl.slot_id).slice(0, 20)) + pDot + "</button>";
          }).join("") +
        "</div>"
      : "";

    const sourceLabel = d.cv_loaded
      ? ("Active Scope: " + escHtml(d.cv_filename || "Loaded") + " (" + (d.direct_skills_count || 0) + " direct" + (d.adaptable_skills_count ? (", " + d.adaptable_skills_count + " adaptable") : "") + ")")
      : (d.mode === "profile_fallback" ? ("Web Profile Mode: " + escHtml(d.cv_filename || "")) : "No local CV uploaded yet");

    const fBtn = (val, lbl) =>
      '<button type="button" class="gsr-tel-tab' + (sgState.filter === val ? " active" : "") + '" data-sg-filter="' + val + '">' + lbl + "</button>";

    const impactCardHtml = (imp && imp.enabled)
      ? '<div class="gsr-sg-impact-card">' +
          '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">' +
            '<div><div style="font-size:11.5px;font-weight:800;color:#fde68a">\u26a1 Future Simulation Impact \u2014 ' + escHtml(imp.label || "Projected") + "</div>" +
            '<div style="font-size:10.5px;color:#cbd5e1;margin-top:2px">Simulated Additions: ' + escHtml((imp.added_skills || []).join(", ") || "Draft CV updates") + "</div></div>" +
            '<div style="display:flex;gap:8px;align-items:center;font-size:11.5px;font-weight:800">' +
              '<span style="color:#6ee7b7">Fit: ' + escHtml(imp.real_avg_fit_pct) + "% \u2192 " + escHtml(imp.projected_avg_fit_pct) + "% (" + (imp.avg_fit_delta >= 0 ? "+" : "") + escHtml(imp.avg_fit_delta) + "%)</span>" +
              '<span style="color:#fde68a">0-Gap: ' + escHtml(imp.real_zero_gap_roles) + " \u2192 " + escHtml(imp.projected_zero_gap_roles) + " (" + (imp.zero_gap_delta >= 0 ? "+" : "") + escHtml(imp.zero_gap_delta) + ")</span>" +
            "</div>" +
          "</div>" +
          ((imp.newly_unlocked_roles && imp.newly_unlocked_roles.length)
            ? '<div class="gsr-sg-roles"><span style="font-size:10.5px;font-weight:800;color:#6ee7b7;margin-right:4px">Newly Unlocked 0-Gap:</span>' +
              imp.newly_unlocked_roles.slice(0, 6).map((r) =>
                '<button type="button" class="gsr-sg-role-chip" data-sg-rid="' + escHtml(r.id) + '" data-sg-org="' + escHtml(r.org) + '" data-sg-title="' + escHtml(r.title) + '">' +
                  escHtml(r.org) + " \u2014 " + escHtml(String(r.title || "").slice(0, 30)) +
                "</button>"
              ).join("") +
              "</div>"
            : "") +
        "</div>"
      : "";

    window.GSR_SKILL_GAP_LOOKUP = {};
    allGaps.forEach((item) => {
      if (item && item.name) window.GSR_SKILL_GAP_LOOKUP[String(item.name).toLowerCase()] = item;
    });
    const gapsHtml = shownGaps.length
      ? shownGaps.map((g) => {
          const isAdapt = g.status === "adaptable";
          const isLeak = !!g.is_tailoring_leak;
          const holders = Array.isArray(g.covered_in_slots) ? g.covered_in_slots : [];
          const holderNames = holders.map((h) => h.display_name || h.slot_id).join(", ");
          const roleChips = (g.roles || []).slice(0, 6).map((r) =>
            '<button type="button" class="gsr-sg-role-chip" data-sg-rid="' + escHtml(r.id) + '" data-sg-org="' + escHtml(r.org) + '" data-sg-title="' + escHtml(r.title) + '" title="Inspect ' + escHtml(r.title) + ' at ' + escHtml(r.org) + ' (' + (r.fit_pct != null ? r.fit_pct + "% fit" : "") + ')">' +
              escHtml(r.org) + " \u2014 " + escHtml(String(r.title || "").slice(0, 34)) +
            "</button>"
          ).join("");
          return (
            '<div class="gsr-sg-item' + (isLeak ? " leak" : "") + '">' +
              '<div class="gsr-sg-item-head">' +
                '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">' +
                  '<span class="gsr-sg-name">' + escHtml(g.name) + "</span>" +
                  '<button type="button" class="gsr-sp-trigger" data-pathway-skill="' + escHtml(g.name) + '" data-pathway-count="' + escHtml(g.roles_count || 0) + '" data-pathway-pct="' + escHtml(g.pct_of_market || 0) + '" data-pathway-cat="' + escHtml(g.category || "Skill") + '">Pathway \u2197</button>' +
                  (window.GSRSkillPathways && typeof window.GSRSkillPathways.formatProgressBadge === "function" ? window.GSRSkillPathways.formatProgressBadge(g.name) : "") +
                  '<span class="gsr-sg-tag cat">' + escHtml(g.category || "Skill") + "</span>" +
                  '<span class="gsr-sg-tag ' + (isAdapt ? "adapt" : "gap") + '">' + (isAdapt ? "Adaptable / Bridgeable" : "Direct Gap") + "</span>" +
                  (isLeak ? '<span class="gsr-sg-tag leak">Tailoring Leak \u00b7 In: ' + escHtml(holderNames) + "</span>" : "") +
                  (g.unlock_1gap_count > 0 ? '<span class="gsr-sg-tag unlock">+' + g.unlock_1gap_count + " Instant 0-Gap Unlock</span>" : "") +
                "</div>" +
                '<span style="font-size:11.5px;font-weight:800;color:' + (isLeak ? "#5eead4" : (isAdapt ? "#fde68a" : "#fda4af")) + '">' + escHtml(g.roles_count) + " roles (" + escHtml(g.pct_of_market) + "%)</span>" +
              "</div>" +
              (isLeak
                ? '<div class="gsr-sg-note" style="color:#99f6e4"><b>Quick Copy-Bullet Win:</b> Already evidenced on <b>' + escHtml(holderNames) + "</b>. Add 1 concise bullet to this CV slot instead of taking a new course.</div>"
                : (g.bridge_note ? '<div class="gsr-sg-note">' + escHtml(g.bridge_note) + "</div>" : "")) +
              (roleChips ? '<div class="gsr-sg-roles">' + roleChips + "</div>" : "") +
            "</div>"
          );
        }).join("")
      : '<div style="color:#94a3b8;font-size:11.5px">No gaps in this filter!</div>';

    const qwHtml = quickWins.length
      ? '<div style="display:flex;flex-direction:column;gap:6px">' + quickWins.slice(0, 8).map((q) =>
          '<div class="gsr-sg-qw-row">' +
            '<div><b style="color:#f8fafc">' + escHtml(q.org) + "</b> \u2014 " + escHtml(q.title) +
              ' <span style="color:#6ee7b7;font-weight:800;font-size:11px">(' + escHtml(q.fit_pct) + "% fit)</span>" +
              '<div style="font-size:10.5px;color:#fda4af;margin-top:2px">Missing: ' + escHtml((q.missing_skills || []).join(", ")) + "</div>" +
            "</div>" +
            '<button type="button" class="gsr-sg-role-chip" data-sg-rid="' + escHtml(q.id) + '" data-sg-org="' + escHtml(q.org) + '" data-sg-title="' + escHtml(q.title) + '">Inspect \u2192</button>' +
          "</div>"
        ).join("") + "</div>"
      : '<div style="color:#94a3b8;font-size:11.5px">No 1-2 gap quick-win roles found yet.</div>';

    const strBarsHtml = strengths.length
      ? '<div class="gsr-bar-list">' + strengths.slice(0, 10).map((s) => {
          const ceil = Math.max(10, strengths[0].pct_of_market || 10);
          const w = Math.max(6, Math.min(100, Math.round((Number(s.pct_of_market || 0) / ceil) * 100)));
          return (
            '<div class="gsr-bar-row">' +
              '<span class="gsr-bar-name gsr-sp-clickable" data-pathway-skill="' + escHtml(s.name) + '" data-pathway-count="' + escHtml(s.roles_count || 0) + '" data-pathway-pct="' + escHtml(s.pct_of_market || 0) + '" title="' + escHtml(s.name) + ' -- Click for Learning Pathway"><span style="color:#34d399;margin-right:4px">\u2713</span>' + escHtml(s.name) + "</span>" +
              '<div class="gsr-bar-track"><div class="gsr-bar-fill" style="width:' + w + '%;background:linear-gradient(90deg,#059669,#34d399)"></div></div>' +
              '<span class="gsr-bar-val" style="color:#6ee7b7">' + escHtml(s.pct_of_market) + "% (" + escHtml(s.roles_count) + ")</span>" +
            "</div>"
          );
        }).join("") + "</div>"
      : '<div style="color:#94a3b8;font-size:11.5px">Upload CVs into your Vault to chart your strongest market-matched skills.</div>';

    pane.innerHTML =
      '<div class="gsr-sg-topbar">' +
        '<div><div style="font-size:11.5px;font-weight:800;color:#e9d5ff">' + sourceLabel + '</div>' +
        '<div style="font-size:10.5px;color:#94a3b8;margin-top:2px">Cross-referenced against ' + escHtml(d.total_roles || 0) + " live roles" + (d.roles_with_spec ? (" (" + d.roles_with_spec + " full archived specs)") : "") + "</div></div>" +
        '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">' +
          (isDesktop ? '<button type="button" class="gsr-act-btn emerald" id="gsrSgOpenVaultBtn">Manage CV Vault (' + loadedSlots.length + "/5)</button>" : "") +
          (isDesktop && sgState.scope.startsWith("slot_") ? '<button type="button" class="gsr-act-btn" id="gsrSgSimSlotBtn" style="border-color:rgba(251,191,36,0.5);color:#fde68a">Simulate Future</button>' : "") +
          '<button type="button" class="gsr-act-btn" id="gsrSgRefreshBtn">Refresh</button>' +
        "</div>" +
      "</div>" +
      scopeBarHtml +
      impactCardHtml +
      '<div class="gsr-sg-grid">' +
        '<div class="gsr-dos-kpi"><div class="k">Avg Live Skill Fit</div><div class="v" style="color:#a78bfa">' + (d.avg_fit_pct != null ? (d.avg_fit_pct + "%") : "--") + "</div></div>" +
        '<div class="gsr-dos-kpi"><div class="k">Zero-Gap Roles</div><div class="v" style="color:#34d399">' + escHtml(d.zero_gap_roles || 0) + "</div></div>" +
        '<div class="gsr-dos-kpi"><div class="k">Almost Unlocked (1-2 Gaps)</div><div class="v" style="color:#fbbf24">' + escHtml(d.almost_unlocked_roles || 0) + "</div></div>" +
        (sgState.scope.startsWith("slot_")
          ? '<div class="gsr-dos-kpi"><div class="k">Tailoring Leaks</div><div class="v" style="color:#5eead4">' + escHtml(leakCount) + "</div></div>"
          : '<div class="gsr-dos-kpi"><div class="k">Archived Specs Scored</div><div class="v">' + escHtml(d.roles_with_spec || 0) + " / " + escHtml(d.total_roles || 0) + "</div></div>") +
      "</div>" +
      '<div class="gsr-dos-card">' +
        '<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px;margin-bottom:8px">' +
          '<h4 style="margin:0">' + (sgState.scope === "portfolio_union" ? "True Portfolio Skill &amp; Badge Gaps (Across All Real CVs)" : "Slot Skill &amp; Badge Gaps (Cross-Checked Against Other CVs)") + "</h4>" +
          '<div class="gsr-tel-tabs">' +
            fBtn("all", "All (" + allGaps.length + ")") +
            fBtn("gap", "Direct Gaps (" + allGaps.filter((x) => x.status === "gap").length + ")") +
            fBtn("adaptable", "Adaptable (" + allGaps.filter((x) => x.status === "adaptable").length + ")") +
            (leakCount > 0 ? fBtn("leak", "Tailoring Leaks (" + leakCount + ")") : "") +
          "</div>" +
        "</div>" +
        '<div style="display:flex;flex-direction:column;gap:8px">' + gapsHtml + "</div>" +
      "</div>" +
      '<div class="gsr-dos-card"><h4>Almost-Unlocked Roles (1-2 Missing Skills)</h4>' + qwHtml + "</div>" +
      '<div class="gsr-dos-card"><h4>Your Highest-Demand CV Strengths</h4>' + strBarsHtml + "</div>";

    pane.querySelectorAll("[data-sg-scope]").forEach((b) => {
      b.addEventListener("click", () => {
        const nextScope = b.getAttribute("data-sg-scope") || "portfolio_union";
        if (nextScope === sgState.scope) return;
        sgState.scope = nextScope;
        sgState.filter = "all";
        sgState.data = null;
        renderSkillGapPane(pane, true);
      });
    });
    pane.querySelectorAll("[data-sg-filter]").forEach((b) => {
      b.addEventListener("click", () => {
        sgState.filter = b.getAttribute("data-sg-filter") || "all";
        paintSkillGapPane(pane, d);
      });
    });
    pane.querySelectorAll("[data-sg-rid]").forEach((b) => {
      b.addEventListener("click", () => {
        jumpToRoleById(b.getAttribute("data-sg-rid"), b.getAttribute("data-sg-org"), b.getAttribute("data-sg-title"));
      });
    });
    const refBtn = document.getElementById("gsrSgRefreshBtn");
    if (refBtn) {
      refBtn.addEventListener("click", () => {
        sgState.vault = null;
        renderSkillGapPane(pane, true);
      });
    }
    const vaultBtn = document.getElementById("gsrSgOpenVaultBtn");
    if (vaultBtn) {
      vaultBtn.addEventListener("click", () => {
        if (window.GSRCVVault && typeof window.GSRCVVault.openVault === "function") {
          window.GSRCVVault.openVault();
        }
      });
    }
    const simBtn = document.getElementById("gsrSgSimSlotBtn");
    if (simBtn) {
      simBtn.addEventListener("click", () => {
        if (window.GSRCVVault && typeof window.GSRCVVault.openVault === "function") {
          window.GSRCVVault.openVault(sgState.scope, true);
        }
      });
    }
  }

  function renderSkillGapPane(pane, force) {
    if (!pane) return;
    if (force || !sgState.data) {
      pane.innerHTML = '<div style="padding:20px;text-align:center;color:#94a3b8">Scoring your CV Vault against live opportunities &amp; archived specs...</div>';
    }
    fetchSkillGapData(!!force).then((d) => {
      paintSkillGapPane(pane, d);
    }).catch(() => {
      paintSkillGapPane(pane, buildClientFallbackSkillGap());
    });
  }

  window.addEventListener("gsr-skill-pathway-updated", function () {
    const gPane = document.getElementById("gsrSkillGapTabPane");
    if (gPane && gPane.style.display === "flex" && sgState.data) paintSkillGapPane(gPane, sgState.data);
  });

  function openSkillGap() {
    loadTelemetry(false).finally(() => {
      renderTelemetryModal();
      window.dispatchEvent(new CustomEvent("gsr-open-skillgap-tab"));
    });
  }

  window.addEventListener("gsr-cv-updated", () => {
    sgState.data = null;
    sgState.vault = null;
    const gPane = document.getElementById("gsrSkillGapTabPane");
    if (gPane && gPane.style.display === "flex") renderSkillGapPane(gPane, true);
  });

  window.GSRPrepDossier = {
    openDossier,
    closeDossier: closeDossierModal,
    openTelemetry,
    openSkillGap,
    renderSkillGapPane,
    closeTelemetry: closeTelemetryModal,
    buildDossierModel,
    refreshTelemetry: () => loadTelemetry(true)
  };
})();
