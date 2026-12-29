/* ============================================================================
 * Global Scouting Radar -- Phase B: Docked Right-Hand Role Inspector Drawer
 * & Actionable-Today 1-Click Triage Preset
 * ============================================================================
 * Eliminates Leaflet popup clutter and micro-scrolling by promoting role
 * inspection into a permanent, scrollable Right-Hand Drawer (396px on desktop,
 * bottom sheet on mobile <= 900px):
 *   1. Full Suitability & Net Monthly Surplus stress-test (via GSRSuitability)
 *   2. Required vs Nice-to-Have Stack & Badges color-coded against saved profile
 *   3. Multi-Club Ownership (MCO) network & 90-day Hiring Cadence context
 *   4. Unified Action Bar: Open JD, Generate Prep Dossier (.md), CRM Stage
 *      handoff (Shortlist / Applied / Interviewing), and Compare toggle
 *   5. Fast Prev/Next role stepping (buttons + J/K keys + Esc to close)
 *   6. Slims Leaflet popups to a compact preview bubble & adds 1-click
 *      "Actionable" triage preset right on the collapsed Hard-Gate bar.
 * ============================================================================ */
(function () {
  "use strict";

  const PROFILE_KEY = "gsr_candidate_profile_v1";
  const HOME_LAT = 54.9981;
  const HOME_LON = -1.4322;

  const DEFAULT_SKILLS = [
    "Python", "SQL", "PyTorch", "scikit-learn", "Pandas", "Git",
    "StatsBomb", "Metrica Sports", "Tracking Data", "Computer Vision",
    "PFSA Scouting", "MSc / Master's"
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

  const state = {
    oppsList: [],
    oppsById: new Map(),
    oppsByUrl: new Map(),
    currentOpp: null,
    isOpen: false,
    activeTab: "fit",
    actionableActive: false,
    mapHooked: false,
    sidebarHooked: false,
    presetObserver: null,
    toastTimer: null
  };

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadProfileSet() {
    try {
      const saved = JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
      if (Array.isArray(saved)) return new Set(saved.map((x) => String(x).toLowerCase()));
    } catch (_) {}
    return new Set(DEFAULT_SKILLS.map((x) => x.toLowerCase()));
  }

  function haversineMiles(lat1, lon1, lat2, lon2) {
    const r = 3958.7613;
    const rad = Math.PI / 180;
    const p1 = lat1 * rad, p2 = lat2 * rad;
    const dp = (lat2 - lat1) * rad;
    const dl = (lon2 - lon1) * rad;
    const a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * r * Math.asin(Math.min(1, Math.sqrt(a)));
  }

  function detectMco(orgName) {
    const low = String(orgName || "").toLowerCase();
    if (!low) return null;
    for (const m of MCO_GROUPS) {
      if (m.clubs.some((c) => low.includes(c))) return m;
    }
    return null;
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
    if (!window.fetch || window.fetch.__gsrInspWrapped) return;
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
    wrapped.__gsrInspWrapped = true;
    window.fetch = wrapped;
  }

  function normText(s) {
    return String(s || "").toLowerCase().replace(/\s+/g, " ").trim();
  }

  function normUrl(u) {
    return String(u || "").trim().replace(/\/+$/, "");
  }

  function hydrateFromGlobal() {
    const st = window.GSR_STATE;
    if (!st || typeof st !== "object") return;
    const list = st.opportunities || st.allOpportunities || st.rawOpportunities || st.items;
    if (!Array.isArray(list) || !list.length) return;
    const firstId = list[0] ? String(list[0].id || "") : "";
    const lastId = list[list.length - 1] ? String(list[list.length - 1].id || "") : "";
    const sig = list.length + "|" + firstId + "|" + lastId;
    if (list !== state.oppsList || sig !== state.oppsSig) {
      state.oppsSig = sig;
      indexOpportunities(list);
    }
  }

  function resolveOppById(id) {
    hydrateFromGlobal();
    if (id == null) return null;
    const key = String(id).trim();
    if (!key) return null;
    if (state.oppsById.has(key)) return state.oppsById.get(key);
    return state.oppsList.find((o) => o && String(o.id) === key) || null;
  }

  function resolveOppFromElement(el) {
    hydrateFromGlobal();
    if (!el) return null;

    const cardEl = el.closest ? el.closest(".card[data-id], .opp-card, .role-card, .job-card, .list-item") : null;
    for (const target of [el, cardEl]) {
      if (!target || !target.getAttribute) continue;
      const idAttr = target.getAttribute("data-id") || target.getAttribute("data-opp-id") || target.getAttribute("data-opportunity-id");
      if (idAttr) {
        const byId = resolveOppById(idAttr);
        if (byId) return byId;
      }
    }

    const links = el.querySelectorAll ? el.querySelectorAll("a[href]") : [];
    for (const a of links) {
      const href = normUrl(a.getAttribute("href"));
      if (!href) continue;
      if (state.oppsByUrl.has(href)) return state.oppsByUrl.get(href);
      const hit = state.oppsList.find((o) => o && normUrl(o.url || o.apply_url) === href);
      if (hit) return hit;
    }

    const txt = normText(el.textContent);
    if (txt.length >= 5) {
      for (const o of state.oppsList) {
        const t = normText(o.title);
        const org = normText(o.org || o.club);
        if (t.length >= 4 && txt.includes(t) && (!org || txt.includes(org))) return o;
      }
      for (const o of state.oppsList) {
        const t = normText(o.title);
        if (t.length >= 6 && txt.includes(t)) return o;
      }
    }

    if (window.GSR_STATE && window.GSR_STATE.selectedId) {
      const bySel = resolveOppById(window.GSR_STATE.selectedId);
      if (bySel) return bySel;
    }
    return null;
  }

  function getVisibleSidebarCards() {
    const sb = document.getElementById("sidebar");
    if (!sb) return [];
    const selectors = [
      ".opp-card", ".role-card", ".job-card", ".card[data-id]", ".list-item",
      "#oppList > div", "#roleList > div", "#resultsList > div", "#list > div"
    ];
    for (const sel of selectors) {
      const found = Array.from(sb.querySelectorAll(sel)).filter((el) => {
        if (el.closest("#gsrHardGatesPanel")) return false;
        if (el.getAttribute("data-gsr-gate-hidden") === "1") return false;
        return el.offsetParent !== null;
      });
      if (found.length > 0) return found;
    }
    return [];
  }

  function getNavigableOpps() {
    const cards = getVisibleSidebarCards();
    const out = [];
    const seen = new Set();
    for (const c of cards) {
      const o = resolveOppFromElement(c);
      if (o && !seen.has(o)) {
        seen.add(o);
        out.push(o);
      }
    }
    return out.length ? out : state.oppsList;
  }

  function getCrmStage(opp) {
    if (!opp) return "";
    const id = String(opp.id || "");
    if (window.GSRCRM) {
      try {
        if (typeof window.GSRCRM.getStage === "function") return String(window.GSRCRM.getStage(id) || "");
        if (typeof window.GSRCRM.getStatus === "function") return String(window.GSRCRM.getStatus(id) || "");
        if (typeof window.GSRCRM.get === "function") {
          const entry = window.GSRCRM.get(id);
          return entry && (entry.stage || entry.status) ? String(entry.stage || entry.status) : "";
        }
      } catch (_) {}
    }
    const popBtns = document.querySelectorAll(".leaflet-popup-content button");
    for (const b of popBtns) {
      const cls = (b.className || "").toLowerCase();
      if (cls.includes("active") || cls.includes("selected")) {
        const t = (b.textContent || "").toLowerCase();
        if (t.includes("shortlist")) return "shortlisted";
        if (t.includes("applied")) return "applied";
        if (t.includes("interview")) return "interviewing";
      }
    }
    return "";
  }

  function triggerCrmStage(opp, stageLabel, stageKey) {
    const id = String((opp && opp.id) || "");
    let handled = false;

    if (window.GSRCRM) {
      try {
        if (typeof window.GSRCRM.setStage === "function") {
          window.GSRCRM.setStage(id, stageKey, opp);
          handled = true;
        } else if (typeof window.GSRCRM.setStatus === "function") {
          window.GSRCRM.setStatus(id, stageKey, opp);
          handled = true;
        } else if (typeof window.GSRCRM.toggleStage === "function") {
          window.GSRCRM.toggleStage(id, stageKey, opp);
          handled = true;
        }
      } catch (_) {}
    }

    if (!handled) {
      const popBtns = Array.from(document.querySelectorAll(".leaflet-popup-content button"));
      const hit = popBtns.find((b) => (b.textContent || "").toLowerCase().includes(stageLabel.toLowerCase()));
      if (hit) {
        hit.click();
        handled = true;
      }
    }

    if (handled) {
      showInspectorToast("CRM updated: " + stageLabel);
      setTimeout(() => { if (state.isOpen && state.currentOpp) renderInspector(state.currentOpp); }, 140);
    } else if (window.GSRCRM && typeof window.GSRCRM.open === "function") {
      window.GSRCRM.open();
    } else {
      showInspectorToast("Click the role pin to sync CRM stage");
    }
  }

  function triggerCompareToggle(opp) {
    const id = String((opp && opp.id) || "");
    let handled = false;
    if (window.GSRDecision) {
      try {
        if (typeof window.GSRDecision.toggleCompare === "function") {
          window.GSRDecision.toggleCompare(id, opp);
          handled = true;
        } else if (typeof window.GSRDecision.addToCompare === "function") {
          window.GSRDecision.addToCompare(id, opp);
          handled = true;
        }
      } catch (_) {}
    }
    if (!handled) {
      const popBtns = Array.from(document.querySelectorAll(".leaflet-popup-content button"));
      const hit = popBtns.find((b) => (b.textContent || "").toLowerCase().includes("compare"));
      if (hit) {
        hit.click();
        handled = true;
      }
    }
    showInspectorToast(handled ? "Compare queue updated" : "Open Compare from topbar");
  }

  function injectStyles() {
    if (document.getElementById("gsrRoleInspectorStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrRoleInspectorStyles";
    style.textContent = `
      body.gsr-inspector-enabled .leaflet-popup-content .gsr-popup-suit,
      body.gsr-inspector-enabled .leaflet-popup-content .gsr-pop-dossier-btn {
        display: none !important;
      }
      body.gsr-inspector-enabled .leaflet-popup-content {
        max-height: 220px !important;
      }
      .gsr-pop-inspect-btn {
        margin-top: 6px; width: 100%; padding: 5px 9px; border-radius: 7px;
        background: rgba(124, 58, 237, 0.24); border: 1px solid rgba(167, 139, 250, 0.55);
        color: #ede9fe; font-size: 11px; font-weight: 800; cursor: pointer;
      }
      .gsr-pop-inspect-btn:hover { background: #7c3aed; color: #fff; }

      @media (min-width: 901px) {
        body.gsr-inspector-open #gsrHealthPill,
        body.gsr-inspector-open .gsr-health-pill,
        body.gsr-inspector-open #coverageHealthBtn,
        body.gsr-inspector-open .coverage-health-pill,
        body.gsr-inspector-open [data-gsr-health-pill="1"] {
          transform: translateX(-406px) !important;
          transition: transform 0.22s ease !important;
        }
      }

      #gsrRoleInspector {
        position: fixed;
        top: 56px;
        right: 0;
        bottom: 0;
        width: 396px;
        max-width: 100vw;
        z-index: 1150;
        background: #0d0d14;
        border-left: 1px solid rgba(124, 58, 237, 0.48);
        box-shadow: -14px 0 38px rgba(0, 0, 0, 0.72);
        color: #e2e8f0;
        display: flex;
        flex-direction: column;
        transform: translateX(104%);
        transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
        font-family: system-ui, -apple-system, sans-serif;
      }
      #gsrRoleInspector.open {
        transform: translateX(0);
      }
      .gsr-ri-top {
        padding: 10px 13px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        background: rgba(124, 58, 237, 0.12);
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-shrink: 0;
      }
      .gsr-ri-nav { display: flex; align-items: center; gap: 5px; }
      .gsr-ri-icon-btn {
        background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.16);
        color: #f8fafc; border-radius: 7px; padding: 4px 8px; font-size: 11px;
        font-weight: 800; cursor: pointer; line-height: 1.2;
      }
      .gsr-ri-icon-btn:hover { border-color: #a78bfa; background: rgba(124,58,237,0.28); }
      .gsr-ri-pos { font-size: 10.5px; color: #94a3b8; font-weight: 700; min-width: 50px; text-align: center; }

      .gsr-ri-body {
        flex: 1;
        overflow-y: auto;
        -webkit-overflow-scrolling: touch;
        padding: 13px 14px 20px;
        display: flex;
        flex-direction: column;
        gap: 11px;
        font-size: 12px;
      }
      .gsr-ri-org { font-size: 11.5px; font-weight: 800; color: #a78bfa; text-transform: uppercase; letter-spacing: 0.04em; }
      .gsr-ri-title { margin: 2px 0 4px; font-size: 16px; font-weight: 800; color: #ffffff; line-height: 1.28; }
      .gsr-ri-sub { font-size: 11.5px; color: #94a3b8; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }

      .gsr-ri-actions {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 6px;
      }
      .gsr-ri-cta {
        padding: 8px 10px; border-radius: 8px; font-size: 11.5px; font-weight: 800;
        cursor: pointer; text-decoration: none; text-align: center;
        display: inline-flex; align-items: center; justify-content: center; gap: 5px;
      }
      .gsr-ri-cta.primary {
        background: linear-gradient(135deg, #7c3aed 0%, #5b21b6 100%);
        border: 1px solid rgba(196, 181, 253, 0.5); color: #ffffff;
      }
      .gsr-ri-cta.secondary {
        background: rgba(16, 185, 129, 0.16); border: 1px solid rgba(52, 211, 153, 0.45); color: #d1fae5;
      }
      .gsr-ri-cta:hover { filter: brightness(1.09); }

      .gsr-ri-crm-row {
        display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px;
      }
      .gsr-ri-stage-btn {
        padding: 6px 4px; border-radius: 7px; font-size: 10.5px; font-weight: 800;
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.14);
        color: #cbd5e1; cursor: pointer; text-align: center;
      }
      .gsr-ri-stage-btn:hover { border-color: #a78bfa; color: #fff; }
      .gsr-ri-stage-btn.active { background: rgba(16,185,129,0.22); border-color: #34d399; color: #a7f3d0; }

      .gsr-ri-sec {
        background: rgba(255, 255, 255, 0.032);
        border: 1px solid rgba(255, 255, 255, 0.085);
        border-radius: 10px;
        padding: 10px 11px;
        display: flex;
        flex-direction: column;
        gap: 7px;
      }
      .gsr-ri-sec h4 {
        margin: 0; font-size: 10px; font-weight: 800; text-transform: uppercase;
        letter-spacing: 0.05em; color: #c4b5fd; display: flex; justify-content: space-between; align-items: center;
      }
      .gsr-ri-chips { display: flex; flex-wrap: wrap; gap: 4px; }
      .gsr-ri-chip { padding: 2.5px 7px; border-radius: 6px; font-size: 10.5px; font-weight: 700; }
      .gsr-ri-chip.match { background: rgba(16,185,129,0.18); color: #a7f3d0; border: 1px solid rgba(52,211,153,0.45); }
      .gsr-ri-chip.gap   { background: rgba(245,158,11,0.16); color: #fde68a; border: 1px solid rgba(251,191,36,0.42); }
      .gsr-ri-chip.info  { background: rgba(56,189,248,0.14); color: #bae6fd; border: 1px solid rgba(56,189,248,0.34); }
      .gsr-ri-chip.warn  { background: rgba(248,113,113,0.16); color: #fecaca; border: 1px solid rgba(248,113,113,0.42); }
      .gsr-ri-chip.muted { background: rgba(148,163,184,0.14); color: #cbd5e1; border: 1px solid rgba(148,163,184,0.28); }

      .gsr-ri-summary {
        margin: 0; font-size: 11.5px; line-height: 1.5; color: #cbd5e1; white-space: pre-line;
      }
      .gsr-ri-toast {
        position: sticky; bottom: 0; margin-top: auto;
        padding: 6px 10px; border-radius: 7px; text-align: center;
        background: rgba(16, 185, 129, 0.22); border: 1px solid #34d399;
        color: #d1fae5; font-size: 11px; font-weight: 800;
        display: none;
      }
      .gsr-ri-toast.show { display: block; }

      [data-gsr-insp-selected="1"] {
        outline: 1.5px solid #a78bfa !important;
        background: rgba(124, 58, 237, 0.14) !important;
      }

      #gsrActionablePresetBtn {
        margin: 0;
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(52, 211, 153, 0.42);
        color: #a7f3d0;
        border-radius: 999px;
        padding: 2px 8px;
        font-size: 10px;
        font-weight: 800;
        cursor: pointer;
        white-space: nowrap;
      }
      #gsrActionablePresetBtn:hover { background: rgba(16, 185, 129, 0.28); color: #ffffff; }
      #gsrActionablePresetBtn.active {
        background: #10b981; border-color: #6ee7b7; color: #052e16;
      }

      @media (max-width: 900px) {
        #gsrRoleInspector {
          top: auto; left: 0; right: 0; bottom: 0;
          width: 100vw; height: 78vh;
          border-left: none; border-top: 1px solid rgba(124, 58, 237, 0.55);
          border-radius: 16px 16px 0 0;
          transform: translateY(105%);
          padding-bottom: env(safe-area-inset-bottom, 0px);
        }
        #gsrRoleInspector.open { transform: translateY(0); }
      }
    `;
    document.head.appendChild(style);
  }

  function ensureDrawer() {
    let drawer = document.getElementById("gsrRoleInspector");
    if (drawer) return drawer;
    drawer = document.createElement("aside");
    drawer.id = "gsrRoleInspector";
    drawer.setAttribute("aria-label", "Role Inspector");
    document.body.appendChild(drawer);
    return drawer;
  }

  function showInspectorToast(msg) {
    const el = document.getElementById("gsrRiToast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => el.classList.remove("show"), 2000);
  }

  function tagHealthPillForShift() {
    const candidates = document.querySelectorAll("button, div");
    for (const el of candidates) {
      if (el.children.length > 3) continue;
      if ((el.textContent || "").trim().startsWith("Coverage & Health")) {
        el.setAttribute("data-gsr-health-pill", "1");
        if (el.parentElement && el.parentElement !== document.body && getComputedStyle(el.parentElement).position === "fixed") {
          el.parentElement.setAttribute("data-gsr-health-pill", "1");
        }
      }
    }
  }

  function highlightSelectedCard(opp) {
    document.querySelectorAll('[data-gsr-insp-selected="1"]').forEach((el) => {
      el.removeAttribute("data-gsr-insp-selected");
    });
    if (!opp) return;
    const cards = getVisibleSidebarCards();
    for (const c of cards) {
      if (resolveOppFromElement(c) === opp) {
        c.setAttribute("data-gsr-insp-selected", "1");
        break;
      }
    }
  }

  function renderInspector(opp) {
    if (!opp) return;
    state.currentOpp = opp;
    const drawer = ensureDrawer();

    const jd = (window.GSRSuitability && window.GSRSuitability.getStructured)
      ? window.GSRSuitability.getStructured(opp)
      : (opp.jd_structured || {});
    const surplus = (window.GSRSuitability && window.GSRSuitability.computeNetSurplus)
      ? window.GSRSuitability.computeNetSurplus(opp)
      : null;
    const gate = (window.GSRSuitability && window.GSRSuitability.evaluateHardGates)
      ? window.GSRSuitability.evaluateHardGates(opp)
      : { pass: true, reasons: [], rtwMatch: true };

    const navList = getNavigableOpps();
    const curIdx = navList.indexOf(opp);
    const posTxt = curIdx >= 0 ? ((curIdx + 1) + " / " + navList.length) : ("1 / " + Math.max(1, navList.length));

    const org = String(opp.org || opp.club || "Organization").trim();
    const title = String(opp.title || "Role").trim();
    const loc = String(opp.location || opp.country || "Global").trim();
    const comp = String(opp.competition || opp.league || "").trim();
    const url = String(opp.url || opp.apply_url || "").trim();
    const mco = detectMco(org);
    const mySkills = loadProfileSet();

    const lat = Number(opp.lat), lon = Number(opp.lon != null ? opp.lon : opp.lng);
    let distTxt = "";
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
      const mi = Math.round(haversineMiles(HOME_LAT, HOME_LON, lat, lon));
      distTxt = mi <= 60 ? (mi + " mi (Commutable)") : (mi.toLocaleString() + " mi away");
    }

    const netTxt = surplus && surplus.monthlyNetGbp != null ? ("\u00a3" + surplus.monthlyNetGbp.toLocaleString()) : "Variable";
    const costTxt = surplus ? ("\u00a3" + surplus.monthlyCostGbp.toLocaleString()) : "--";
    const surpTxt = surplus
      ? (surplus.monthlySurplusGbp != null
        ? ((surplus.monthlySurplusGbp >= 0 ? "+" : "-") + "\u00a3" + Math.abs(surplus.monthlySurplusGbp).toLocaleString())
        : surplus.shortLabel)
      : "--";
    const surpCls = surplus ? surplus.status : "tight";

    const reqTools = Array.isArray(jd.tools_required) ? jd.tools_required : [];
    const niceTools = Array.isArray(jd.tools_nice_to_have) ? jd.tools_nice_to_have : [];
    const badges = Array.isArray(jd.badges_required) ? jd.badges_required : [];
    const degrees = Array.isArray(jd.degrees_mentioned) ? jd.degrees_mentioned : [];
    const reqLangs = Array.isArray(jd.languages_required) ? jd.languages_required : [];
    const prefLangs = Array.isArray(jd.languages_preferred) ? jd.languages_preferred : [];

    const renderSkillChip = (name, isBonus) => {
      const has = mySkills.has(String(name).toLowerCase());
      const cls = has ? "match" : (isBonus ? "muted" : "gap");
      const icon = has ? "\u2713 " : (isBonus ? "+ " : "\u25cb ");
      return '<span class="gsr-ri-chip ' + cls + '" title="' + (has ? "In your saved profile" : (isBonus ? "Nice-to-have" : "Required gap")) + '">' + icon + escHtml(name) + "</span>";
    };

    const stackChips = reqTools.map((t) => renderSkillChip(t, false)).concat(niceTools.map((t) => renderSkillChip(t, true)));
    const credChips = badges.concat(degrees).map((b) => renderSkillChip(b, false));
    const langChips = reqLangs.map((l) => '<span class="gsr-ri-chip info">' + escHtml(l) + "</span>")
      .concat(prefLangs.map((l) => '<span class="gsr-ri-chip muted">' + escHtml(l) + " (pref)</span>"));

    const gateChips = [];
    gateChips.push(
      gate.pass
        ? '<span class="gsr-ri-chip match">\u2713 Eligible</span>'
        : '<span class="gsr-ri-chip warn">Blocked: ' + escHtml(gate.reasons[0] || "Gate") + "</span>"
    );
    gateChips.push('<span class="gsr-ri-chip muted">' + escHtml(String(jd.jd_confidence || "low").toUpperCase()) + " JD</span>");
    if (jd.visa_friction && jd.visa_friction !== "unspecified") {
      gateChips.push('<span class="gsr-ri-chip ' + (jd.visa_friction === "sponsorship_available" ? "match" : (gate.rtwMatch ? "info" : "warn")) + '">' + escHtml(jd.visa_friction.replace(/_/g, " ")) + "</span>");
    } else if (gate.rtwMatch) {
      gateChips.push('<span class="gsr-ri-chip info">Domestic RTW</span>');
    }
    if (jd.driving_required) gateChips.push('<span class="gsr-ri-chip warn">Driving Licence</span>');
    if (jd.safeguarding_dbs_required) gateChips.push('<span class="gsr-ri-chip warn">Enhanced DBS</span>');

    const daysOpen = opp.days_open != null ? Number(opp.days_open) : null;
    const cad90 = Number(opp.club_hiring_cadence_90d || 0);
    const timingChips = [];
    if (opp.is_reposted || Number(opp.repost_count || 0) > 0) {
      timingChips.push('<span class="gsr-ri-chip warn">Reposted (' + Math.max(1, Number(opp.repost_count || 1)) + "x)</span>");
    } else if (daysOpen !== null && daysOpen < 1) {
      timingChips.push('<span class="gsr-ri-chip match">New Today</span>');
    } else if (daysOpen !== null) {
      timingChips.push('<span class="gsr-ri-chip muted">Open ' + daysOpen + "d</span>");
    }
    if (cad90 >= 2) timingChips.push('<span class="gsr-ri-chip info">Active Hirer (' + cad90 + "/90d)</span>");
    if (mco) timingChips.push('<span class="gsr-ri-chip info">MCO: ' + escHtml(mco.group) + "</span>");
    if (opp.source_type === "ecosystem_tier2") {
      timingChips.push('<span class="gsr-ri-chip info">Tier-2 ' + escHtml(String(opp.org_category || "Vendor").replace(/_/g, " ")) + "</span>");
    }

    const curStage = getCrmStage(opp).toLowerCase();
    const summaryTxt = String(opp.summary || "").trim();

    drawer.innerHTML =
      '<div class="gsr-ri-top">' +
        '<div class="gsr-ri-nav">' +
          '<button type="button" class="gsr-ri-icon-btn" id="gsrRiPrevBtn" title="Previous role (K)">\u2190 Prev</button>' +
          '<span class="gsr-ri-pos">' + escHtml(posTxt) + "</span>" +
          '<button type="button" class="gsr-ri-icon-btn" id="gsrRiNextBtn" title="Next role (J)">Next \u2192</button>' +
        "</div>" +
        '<button type="button" class="gsr-ri-icon-btn" id="gsrRiCloseBtn" title="Close Inspector (Esc)">\u00d7</button>' +
      "</div>" +
      '<div class="gsr-ri-tabs">' +
        '<button type="button" class="gsr-ri-tab-btn' + (state.activeTab === "fit" ? " active" : "") + '" id="gsrRiTabFit">Role Fit</button>' +
        '<button type="button" class="gsr-ri-tab-btn live-tab' + (state.activeTab === "live" ? " active" : "") + '" id="gsrRiTabLive">Live Here</button>' +
      "</div>" +
      '<div class="gsr-ri-body" id="gsrRiBody">' +
        '<div>' +
          '<div class="gsr-ri-org">' + escHtml(org) + (comp ? " \u00b7 " + escHtml(comp) : "") + "</div>" +
          '<h3 class="gsr-ri-title">' + escHtml(title) + "</h3>" +
          '<div class="gsr-ri-sub">' +
            '<span>' + escHtml(loc) + "</span>" +
            (distTxt ? '<span>\u00b7 ' + escHtml(distTxt) + "</span>" : "") +
          "</div>" +
        "</div>" +
        '<div class="gsr-ri-actions">' +
          '<button type="button" class="gsr-ri-cta primary" id="gsrRiDossierBtn">Prep Dossier (.md)</button>' +
          (url
            ? '<a class="gsr-ri-cta secondary" href="' + escHtml(url) + '" target="_blank" rel="noopener noreferrer">Open JD \u2197</a>'
            : '<button type="button" class="gsr-ri-cta secondary" disabled>No URL</button>') +
        "</div>" +
        '<div class="gsr-ri-crm-row">' +
          '<button type="button" class="gsr-ri-stage-btn' + (curStage.includes("short") ? " active" : "") + '" data-ri-crm="Shortlist" data-ri-key="shortlisted">Shortlist</button>' +
          '<button type="button" class="gsr-ri-stage-btn' + (curStage.includes("appl") ? " active" : "") + '" data-ri-crm="Applied" data-ri-key="applied">Applied</button>' +
          '<button type="button" class="gsr-ri-stage-btn' + (curStage.includes("inter") ? " active" : "") + '" data-ri-crm="Interview" data-ri-key="interviewing">Interview</button>' +
          '<button type="button" class="gsr-ri-stage-btn" id="gsrRiCompareBtn">+ Compare</button>' +
        "</div>" +
        '<div class="gsr-ri-sec">' +
          '<h4><span>Net Monthly Surplus</span><span style="color:#94a3b8;text-transform:none">' + escHtml(surplus ? surplus.basis : "Unlisted") + "</span></h4>" +
          '<div class="gsr-surplus-grid">' +
            '<div class="gsr-sg-cell"><span class="lbl">Est. Net / mo</span><span class="val">' + escHtml(netTxt) + "</span></div>" +
            '<div class="gsr-sg-cell"><span class="lbl">1-Bed + Living</span><span class="val">' + escHtml(costTxt) + "</span></div>" +
            '<div class="gsr-sg-cell gsr-sg-' + surpCls + '"><span class="lbl">Net Surplus</span><span class="val">' + escHtml(surpTxt) + "</span></div>" +
          "</div>" +
          (surplus && surplus.detailNote ? '<div style="font-size:10.5px;color:#94a3b8;line-height:1.35">' + escHtml(surplus.detailNote) + "</div>" : "") +
        "</div>" +
        '<div class="gsr-ri-sec">' +
          '<h4>Eligibility &amp; Timing</h4>' +
          '<div class="gsr-ri-chips">' + gateChips.join("") + timingChips.join("") + "</div>" +
        "</div>" +
        '<div class="gsr-ri-sec">' +
          '<h4><span>Stack, Badges &amp; Languages</span><span style="color:#94a3b8;text-transform:none">\u2713 Match \u00b7 \u25cb Gap</span></h4>' +
          (stackChips.length ? '<div class="gsr-ri-chips">' + stackChips.join("") + "</div>" : '<div style="font-size:11px;color:#94a3b8">No specific tech stack detected in JD text.</div>') +
          (credChips.length ? '<div class="gsr-ri-chips">' + credChips.join("") + "</div>" : "") +
          (langChips.length ? '<div class="gsr-ri-chips">' + langChips.join("") + "</div>" : "") +
        "</div>" +
        (summaryTxt
          ? '<div class="gsr-ri-sec"><h4>Extracted JD Summary</h4><p class="gsr-ri-summary">' + escHtml(summaryTxt) + "</p></div>"
          : "") +
        '<div class="gsr-ri-toast" id="gsrRiToast"></div>' +
      "</div>";

    document.getElementById("gsrRiCloseBtn").addEventListener("click", closeInspector);
    document.getElementById("gsrRiPrevBtn").addEventListener("click", () => stepRole(-1));
    document.getElementById("gsrRiNextBtn").addEventListener("click", () => stepRole(1));
    document.getElementById("gsrRiDossierBtn").addEventListener("click", () => {
      if (window.GSRPrepDossier && typeof window.GSRPrepDossier.openDossier === "function") {
        window.GSRPrepDossier.openDossier(opp);
      }
    });
    document.getElementById("gsrRiCompareBtn").addEventListener("click", () => triggerCompareToggle(opp));

    drawer.querySelectorAll("[data-ri-crm]").forEach((btn) => {
      btn.addEventListener("click", () => {
        triggerCrmStage(opp, btn.getAttribute("data-ri-crm"), btn.getAttribute("data-ri-key"));
      });
    });

    const tabFit = document.getElementById("gsrRiTabFit");
    const tabLive = document.getElementById("gsrRiTabLive");
    if (tabFit) {
      tabFit.addEventListener("click", () => {
        if (state.activeTab === "fit") return;
        state.activeTab = "fit";
        if (window.GSRRegionExplorer && window.GSRRegionExplorer.clearRings) {
          window.GSRRegionExplorer.clearRings();
        }
        renderInspector(opp);
      });
    }
    if (tabLive) {
      tabLive.addEventListener("click", () => {
        if (state.activeTab === "live") return;
        state.activeTab = "live";
        renderInspector(opp);
      });
    }

    if (state.activeTab === "live") {
      const bodyEl = document.getElementById("gsrRiBody");
      if (bodyEl && window.GSRRegionExplorer && typeof window.GSRRegionExplorer.renderInto === "function") {
        window.GSRRegionExplorer.renderInto(bodyEl, opp);
      }
    }

    tagHealthPillForShift();
    drawer.classList.add("open");
    state.isOpen = true;
    document.body.classList.add("gsr-inspector-open");
    highlightSelectedCard(opp);
  }

  function closeInspector() {
    const drawer = document.getElementById("gsrRoleInspector");
    if (drawer) drawer.classList.remove("open");
    state.isOpen = false;
    document.body.classList.remove("gsr-inspector-open");
    highlightSelectedCard(null);
    if (window.GSRRegionExplorer && typeof window.GSRRegionExplorer.onInspectorClose === "function") {
      window.GSRRegionExplorer.onInspectorClose();
    }
  }

  function stepRole(delta) {
    const list = getNavigableOpps();
    if (!list.length) return;
    let idx = state.currentOpp ? list.indexOf(state.currentOpp) : -1;
    idx = (idx + delta + list.length) % list.length;
    const nextOpp = list[idx];
    renderInspector(nextOpp);

    const map = window.GSR_MAP;
    const lat = Number(nextOpp.lat), lon = Number(nextOpp.lon != null ? nextOpp.lon : nextOpp.lng);
    if (map && typeof map.panTo === "function" && Number.isFinite(lat) && Number.isFinite(lon) && !map._animatingZoom) {
      try { map.panTo([lat, lon], { animate: true, duration: 0.35 }); } catch (_) {}
    }
  }

  function injectSlimPopupInspectButton() {
    document.querySelectorAll(".leaflet-popup-content").forEach((node) => {
      if (node.querySelector(".gsr-pop-inspect-btn")) return;
      const opp = resolveOppFromElement(node);
      if (!opp) return;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gsr-pop-inspect-btn";
      btn.textContent = "Inspect Role \u2192";
      btn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        renderInspector(opp);
      });
      node.appendChild(btn);
    });
  }

  function mountActionablePreset() {
    const head = document.getElementById("gsrHgRight") || document.getElementById("gsrHgHead") || document.getElementById("gsrHgToggle");
    if (!head || document.getElementById("gsrActionablePresetBtn")) return;

    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "gsrActionablePresetBtn";
    btn.title = "1-click filter: RTW Compatible + Exclude Unpaid + English OK";
    btn.textContent = "Actionable";

    const syncLabel = () => {
      if (!window.GSRSuitability || !window.GSRSuitability.getGates) return;
      const g = window.GSRSuitability.getGates();
      state.actionableActive = (
        g.visaGate === "rtw_compatible" &&
        g.paidGate === "exclude_unpaid" &&
        g.langGate === "english_ok"
      );
      btn.classList.toggle("active", state.actionableActive);
      btn.textContent = state.actionableActive ? "\u2713 Actionable" : "Actionable";
    };

    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      if (!window.GSRSuitability || !window.GSRSuitability.setGates) return;
      if (state.actionableActive) {
        window.GSRSuitability.setGates({ visaGate: "all", paidGate: "all", langGate: "all" });
      } else {
        window.GSRSuitability.setGates({ visaGate: "rtw_compatible", paidGate: "exclude_unpaid", langGate: "english_ok" });
        try { const sb = document.getElementById("sidebar"); const cb = sb && Array.from(sb.querySelectorAll('input[type="checkbox"]')).find(x => ((x.closest("label") && x.closest("label").textContent) || x.id || "").toLowerCase().includes("english")); if (cb && !cb.checked) { cb.checked = true; cb.dispatchEvent(new Event("change", { bubbles: true })); } } catch (_) {}
      }
      setTimeout(mountActionablePreset, 60);
    });

    const countEl = document.getElementById("gsrHgPassCount");
    if (countEl && countEl.parentNode === head) head.insertBefore(btn, countEl);
    else head.appendChild(btn);
    syncLabel();
  }

  function openFromOpenPopup(ev) {
    injectSlimPopupInspectButton();
    let opp = null;
    if (ev && ev.popup && ev.popup._source) {
      const src = ev.popup._source;
      opp = src.__gsrOpp || (src.options && src.options.opp) || null;
      if (!opp && src.options && src.options.id != null) opp = resolveOppById(src.options.id);
    }
    if (!opp) {
      const pop = document.querySelector(".leaflet-popup-content");
      if (pop) opp = resolveOppFromElement(pop);
    }
    if (!opp && window.GSR_STATE && window.GSR_STATE.selectedId) {
      opp = resolveOppById(window.GSR_STATE.selectedId);
    }
    if (opp) renderInspector(opp);
  }

  function hookMapAndSidebar() {
    if (window.GSR_MAP && typeof window.GSR_MAP.on === "function" && state.hookedMapInstance !== window.GSR_MAP) {
      state.hookedMapInstance = window.GSR_MAP;
      state.mapHooked = true;
      window.GSR_MAP.on("popupopen", (ev) => {
        setTimeout(() => openFromOpenPopup(ev), 45);
        setTimeout(() => openFromOpenPopup(ev), 220);
      });
    }

    const mapEl = document.getElementById("map") || document.querySelector(".leaflet-container");
    if (mapEl && !mapEl.__gsrNodeClickBound) {
      mapEl.__gsrNodeClickBound = true;
      mapEl.addEventListener("click", (ev) => {
        if (!ev.target || !ev.target.closest) return;
        const node = ev.target.closest(".leaflet-interactive, .leaflet-marker-icon");
        if (!node) return;
        setTimeout(() => openFromOpenPopup(null), 85);
        setTimeout(() => openFromOpenPopup(null), 280);
      }, true);
    }

    const pane = document.querySelector(".leaflet-popup-pane");
    if (pane && typeof MutationObserver !== "undefined" && !pane.__gsrInspectorObsV2) {
      pane.__gsrInspectorObsV2 = true;
      let lastPopSig = "";
      const pObs = new MutationObserver(() => {
        const pop = pane.querySelector(".leaflet-popup-content");
        if (!pop) {
          lastPopSig = "";
          return;
        }
        const sig = normText(pop.textContent).slice(0, 140);
        if (!sig || sig === lastPopSig) return;
        lastPopSig = sig;
        setTimeout(() => openFromOpenPopup(null), 50);
      });
      pObs.observe(pane, { childList: true, subtree: true, characterData: true });
    }

    const sb = document.getElementById("sidebar");
    if (sb && !state.sidebarHooked) {
      state.sidebarHooked = true;
      sb.addEventListener("click", (ev) => {
        if (!ev.target || !ev.target.closest) return;
        if (ev.target.closest("#gsrHardGatesPanel, a, input, select")) return;
        const clickedBtn = ev.target.closest("button");
        const card = ev.target.closest(".card[data-id], .opp-card, .role-card, .job-card, .list-item");
        if (!card || !sb.contains(card) || card.closest("#gsrHardGatesPanel")) return;
        if (clickedBtn && clickedBtn !== card) return;
        const opp = resolveOppFromElement(card);
        if (opp) renderInspector(opp);
      }, true);

      if (typeof MutationObserver !== "undefined" && !state.presetObserver) {
        state.presetObserver = new MutationObserver(() => {
          if ((document.getElementById("gsrHgRight") || document.getElementById("gsrHgToggle")) && !document.getElementById("gsrActionablePresetBtn")) {
            mountActionablePreset();
          }
        });
        state.presetObserver.observe(sb, { childList: true, subtree: true });
      }
    }
  }

  function init() {
    injectStyles();
    document.body.classList.add("gsr-inspector-enabled");
    ensureDrawer();
    hydrateFromGlobal();
    hookMapAndSidebar();
    mountActionablePreset();
    tagHealthPillForShift();

    document.addEventListener("keydown", (ev) => {
      if (!state.isOpen) return;
      const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : "";
      if (tag === "input" || tag === "textarea" || tag === "select") return;
      if (ev.key === "Escape") {
        const dosOpen = document.querySelector("#gsrDossierBackdrop.open, #gsrTelemetryBackdrop.open");
        if (!dosOpen) closeInspector();
      } else if (ev.key === "j" || ev.key === "J" || ev.key === "ArrowRight") {
        stepRole(1);
      } else if (ev.key === "k" || ev.key === "K" || ev.key === "ArrowLeft") {
        stepRole(-1);
      }
    });

    let ticks = 0;
    const boot = setInterval(() => {
      ticks++;
      if (!state.oppsList.length) hydrateFromGlobal();
      hookMapAndSidebar();
      mountActionablePreset();
      tagHealthPillForShift();
      if (state.oppsList.length > 0 && state.mapHooked && state.sidebarHooked && ticks >= 10) {
        clearInterval(boot);
      }
    }, 350);
  }

  interceptFetch();

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  // Desktop 1-Click Application Pack & Local CV Bank Strip (Full Map Role Inspector)
  (function initDesktopApplyPackStrip() {
    let cvState = { loaded: false, filename: "", skill_count: 0 };

    function getApi() {
      return (window.pywebview && window.pywebview.api) || null;
    }

    function refreshCvState() {
      const api = getApi();
      if (!api || typeof api.get_cv_status !== "function") return;
      Promise.resolve(api.get_cv_status()).then((st) => {
        if (st && typeof st === "object") {
          cvState = st;
          mountStrip();
        }
      }).catch(() => {});
    }

    function mountStrip() {
      const api = getApi();
      if (!api || typeof api.generate_application_pack !== "function") return;
      const body = document.getElementById("gsrRiBody");
      const tabFit = document.getElementById("gsrRiTabFit");
      if (!body || !tabFit || !tabFit.classList.contains("active")) return;
      const opp = window.GSRInspector && window.GSRInspector.getCurrent ? window.GSRInspector.getCurrent() : null;
      if (!opp) return;

      let bar = document.getElementById("gsrRiApplyPackBar");
      if (!bar) {
        bar = document.createElement("div");
        bar.id = "gsrRiApplyPackBar";
        bar.style.cssText =
          "display:flex;align-items:center;gap:6px;margin:0 0 10px 0;padding:7px 9px;" +
          "background:rgba(124,58,237,0.12);border:1px solid rgba(167,139,250,0.42);" +
          "border-radius:9px;font-size:11px;";
        body.insertBefore(bar, body.firstChild);
      }

      const vCtx = (window.__gsrRiVaultCtx = window.__gsrRiVaultCtx || {
        vault: null,
        compareCache: {},
        selectedByRole: {}
      });

      function roleCacheKey(o) {
        if (!o) return "";
        return String(o.id || ((o.org || o.club || "") + "|" + (o.title || "")));
      }

      function escP(s) {
        return String(s == null ? "" : s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;");
      }

      function ensurePackPreviewStyles() {
        if (document.getElementById("gsrPackPreviewStyles")) return;
        const st = document.createElement("style");
        st.id = "gsrPackPreviewStyles";
        st.textContent = `
          #gsrPackPreviewBackdrop {
            position: fixed; inset: 0; z-index: 10050;
            background: rgba(6, 6, 12, 0.78); backdrop-filter: blur(5px);
            display: none; align-items: center; justify-content: center; padding: 18px;
          }
          #gsrPackPreviewBackdrop.open { display: flex; }
          #gsrPackPreviewModal {
            width: min(940px, 96vw); max-height: 90vh; overflow: hidden;
            background: #0d0d12; color: #e2e8f0;
            border: 1px solid rgba(167, 139, 250, 0.45); border-radius: 14px;
            box-shadow: 0 24px 70px rgba(0, 0, 0, 0.7);
            display: flex; flex-direction: column;
          }
          .gsr-pp-hdr {
            padding: 13px 16px; border-bottom: 1px solid rgba(255,255,255,0.1);
            display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap;
            background: linear-gradient(135deg, rgba(124,58,237,0.18), rgba(13,13,18,0.92));
          }
          .gsr-pp-hdr.sim-mode {
            background: linear-gradient(135deg, rgba(245,158,11,0.22), rgba(13,13,18,0.95));
            border-bottom-color: rgba(251,191,36,0.4);
          }
          .gsr-pp-hdr h3 { margin: 0; font-size: 15px; font-weight: 800; color: #f8fafc; }
          .gsr-pp-hdr .sub { font-size: 11px; color: #cbd5e1; margin-top: 3px; }
          .gsr-pp-actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: flex-end; }
          .gsr-pp-btn {
            border-radius: 7px; padding: 6px 10px; font-size: 11px; font-weight: 800;
            cursor: pointer; border: 1px solid rgba(255,255,255,0.18);
            background: rgba(255,255,255,0.06); color: #f1f5f9; white-space: nowrap;
          }
          .gsr-pp-btn:hover:not(:disabled) { border-color: #a78bfa; background: rgba(124,58,237,0.22); }
          .gsr-pp-btn:disabled { opacity: 0.45; cursor: not-allowed; }
          .gsr-pp-btn.primary { background: linear-gradient(135deg,#7c3aed,#5b21b6); border-color: #c4b5fd; color: #fff; }
          .gsr-pp-btn.emerald { background: rgba(16,185,129,0.2); border-color: rgba(52,211,153,0.55); color: #a7f3d0; }
          .gsr-pp-btn.amber { background: rgba(245,158,11,0.22); border-color: rgba(251,191,36,0.6); color: #fef3c7; }
          .gsr-pp-modebar {
            display: inline-flex; border: 1px solid rgba(255,255,255,0.18); border-radius: 8px; overflow: hidden;
            background: rgba(0,0,0,0.35);
          }
          .gsr-pp-modebtn {
            border: none; background: transparent; color: #cbd5e1; padding: 5px 10px;
            font-size: 10.5px; font-weight: 800; cursor: pointer; white-space: nowrap;
          }
          .gsr-pp-modebtn.active.real { background: rgba(124,58,237,0.45); color: #fff; }
          .gsr-pp-modebtn.active.sim { background: rgba(245,158,11,0.38); color: #fef3c7; }
          .gsr-pp-body {
            padding: 14px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; font-size: 12px;
          }
          .gsr-pp-warn {
            padding: 9px 11px; border-radius: 8px; font-size: 11.5px; line-height: 1.45;
            background: rgba(245,158,11,0.14); border: 1px solid rgba(251,191,36,0.55); color: #fde68a;
          }
          .gsr-pp-simlock {
            padding: 10px 12px; border-radius: 9px; font-size: 11.5px; line-height: 1.5;
            background: rgba(245,158,11,0.18); border: 1px solid rgba(251,191,36,0.7); color: #fef3c7;
          }
          .gsr-pp-kpis {
            display: grid; grid-template-columns: repeat(auto-fit, minmax(145px, 1fr)); gap: 8px;
          }
          .gsr-pp-kpi {
            background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.1);
            border-radius: 9px; padding: 8px 10px;
          }
          .gsr-pp-kpi .k { font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; font-weight: 700; }
          .gsr-pp-kpi .v { font-size: 15px; font-weight: 800; color: #f8fafc; margin-top: 2px; }
          .gsr-pp-card {
            background: rgba(255,255,255,0.025); border: 1px solid rgba(255,255,255,0.1);
            border-radius: 10px; padding: 11px 13px;
          }
          .gsr-pp-card h4 {
            margin: 0 0 8px 0; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em;
            color: #c4b5fd; display: flex; align-items: center; justify-content: space-between;
          }
          .gsr-pp-table { width: 100%; border-collapse: collapse; font-size: 11px; }
          .gsr-pp-table th {
            text-align: left; padding: 6px 7px; color: #94a3b8; font-size: 10px;
            text-transform: uppercase; border-bottom: 1px solid rgba(255,255,255,0.12);
          }
          .gsr-pp-table td {
            padding: 6px 7px; vertical-align: top; border-bottom: 1px solid rgba(255,255,255,0.06);
            line-height: 1.4; color: #cbd5e1;
          }
          .gsr-pp-pill {
            display: inline-block; padding: 2px 7px; border-radius: 999px;
            font-size: 10px; font-weight: 800; white-space: nowrap;
          }
          .gsr-pp-pill.matched { background: rgba(16,185,129,0.2); color: #6ee7b7; border: 1px solid rgba(52,211,153,0.45); }
          .gsr-pp-pill.trans { background: rgba(245,158,11,0.18); color: #fde68a; border: 1px solid rgba(251,191,36,0.45); }
          .gsr-pp-pill.gap { background: rgba(244,63,94,0.18); color: #fda4af; border: 1px solid rgba(251,113,133,0.45); }
          .gsr-pp-pill.ess { background: rgba(124,58,237,0.22); color: #ddd6fe; border: 1px solid rgba(167,139,250,0.45); }
          .gsr-pp-pill.des { background: rgba(148,163,184,0.15); color: #cbd5e1; border: 1px solid rgba(148,163,184,0.3); }
          .gsr-pp-bullets { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; line-height: 1.45; }
          .gsr-pp-letter {
            white-space: pre-wrap; font-family: inherit; font-size: 12px; line-height: 1.55;
            background: rgba(10,10,16,0.85); border: 1px solid rgba(167,139,250,0.28);
            border-radius: 8px; padding: 12px; color: #f1f5f9; margin: 0;
          }
          .gsr-pp-prompt {
            white-space: pre-wrap; font-family: ui-monospace, Consolas, monospace; font-size: 10.5px;
            line-height: 1.45; background: rgba(0,0,0,0.45); border-radius: 7px; padding: 9px;
            color: #cbd5e1; margin-top: 7px; border: 1px solid rgba(255,255,255,0.08);
          }
          #gsrRiVaultCompareRow {
            display: flex; flex-wrap: wrap; gap: 5px; align-items: center; width: 100%;
          }
          .gsr-vc-chip {
            border-radius: 999px; padding: 3px 8px; font-size: 10px; font-weight: 800; cursor: pointer;
            border: 1px solid rgba(255,255,255,0.16); background: rgba(255,255,255,0.05); color: #cbd5e1;
            display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;
          }
          .gsr-vc-chip:hover { border-color: #a78bfa; color: #fff; }
          .gsr-vc-chip.active {
            background: rgba(124,58,237,0.34); border-color: #c4b5fd; color: #fff;
          }
          .gsr-vc-chip .best { color: #fde047; }
          .gsr-vc-chip .sim { color: #fbbf24; font-size: 9.5px; }
          .gsr-vc-surprise {
            width: 100%; font-size: 10px; color: #5eead4; background: rgba(20,184,166,0.12);
            border: 1px solid rgba(45,212,191,0.35); border-radius: 6px; padding: 4px 7px; line-height: 1.35;
          }
        `;
        document.head.appendChild(st);
      }

      function closePackPreviewModal() {
        const bd = document.getElementById("gsrPackPreviewBackdrop");
        if (bd) bd.classList.remove("open");
      }

      if (!window.__gsrPackEscHooked) {
        window.__gsrPackEscHooked = true;
        document.addEventListener("keydown", (ev) => {
          if (ev.key === "Escape") closePackPreviewModal();
        });
      }

      function copyTextToClipboard(str, btn, doneLbl) {
        const orig = btn.textContent;
        const finish = (ok) => {
          btn.textContent = ok ? doneLbl : "Copy Failed";
          setTimeout(() => { btn.textContent = orig; }, 1800);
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

      function openPackPreviewModal(pack, ctx) {
        ensurePackPreviewStyles();
        const opts = ctx || {};
        const activeSlotId = opts.slotId || pack.slot_id || "";
        const slotMeta = opts.slotMeta || null;
        const isProjected = !!(pack.is_projected || pack.submission_locked);
        const canSimulate = !!(slotMeta && slotMeta.projection_enabled && activeSlotId);

        let bd = document.getElementById("gsrPackPreviewBackdrop");
        if (!bd) {
          bd = document.createElement("div");
          bd.id = "gsrPackPreviewBackdrop";
          bd.innerHTML = '<div id="gsrPackPreviewModal"></div>';
          bd.addEventListener("click", (e) => { if (e.target === bd) closePackPreviewModal(); });
          document.body.appendChild(bd);
        }
        const modal = document.getElementById("gsrPackPreviewModal");
        const st = pack.stats || {};
        const fitTxt = st.fit_pct != null ? (st.fit_pct + "% Weighted Fit") : "Upload CV to Score";
        const fitColor = st.fit_pct == null ? "#94a3b8" : (st.fit_pct >= 75 ? "#34d399" : (st.fit_pct >= 55 ? "#fbbf24" : "#fb7185"));
        const otherClubs = Array.isArray(pack.other_clubs) ? pack.other_clubs : [];
        const scorecard = Array.isArray(pack.scorecard) ? pack.scorecard : [];
        const topBullets = Array.isArray(pack.top_bullets) ? pack.top_bullets : [];
        const attUrls = Array.isArray(pack.attachment_urls) ? pack.attachment_urls : [];
        const coverLetter = isProjected ? "" : String(pack.cover_letter || "").trim();
        const polishPrompt = isProjected ? "" : String(pack.polish_prompt || "").trim();
        const flippedList = (slotMeta && Array.isArray(slotMeta.flipped_criteria)) ? slotMeta.flipped_criteria : [];

        const scoreRowsHtml = scorecard.length
          ? '<table class="gsr-pp-table"><thead><tr><th>Priority</th><th>Requirement</th><th>Status</th><th>CV Evidence / Bridge</th></tr></thead><tbody>' +
            scorecard.map((r) => {
              const pCls = String(r.priority || "").toLowerCase().startsWith("ess") ? "ess" : "des";
              const sRaw = String(r.status || "Gap");
              const sCls = sRaw === "Matched" ? "matched" : (sRaw === "Transferable" ? "trans" : "gap");
              const reqTxt = String(r.requirement || "");
              const isFlipped = isProjected && sRaw === "Matched" && flippedList.some((fc) => reqTxt.toLowerCase().includes(String(fc).toLowerCase().slice(0, 32)));
              return (
                "<tr" + (isFlipped ? ' style="background:rgba(16,185,129,0.09)"' : "") + ">" +
                  '<td><span class="gsr-pp-pill ' + pCls + '">' + escP(r.priority || "Req") + "</span></td>" +
                  "<td>" + escP(reqTxt) + (isFlipped ? ' <span class="gsr-pp-pill matched" style="font-size:9px">NEWLY MATCHED</span>' : "") + "</td>" +
                  '<td><span class="gsr-pp-pill ' + sCls + '">' + escP(sRaw) + "</span></td>" +
                  "<td>" + escP(r.evidence || "") + "</td>" +
                "</tr>"
              );
            }).join("") +
            "</tbody></table>"
          : '<div style="color:#94a3b8;font-size:11.5px">Upload a CV into your CV Vault to compute a full rubric scorecard.</div>';

        const bulletsHtml = topBullets.length
          ? '<ol class="gsr-pp-bullets">' + topBullets.map((b) => {
              const sks = Array.isArray(b.matched_skills) && b.matched_skills.length
                ? ' <span style="color:#a78bfa;font-size:10.5px">[' + escP(b.matched_skills.join(", ")) + "]</span>"
                : "";
              const isProjBul = b.section === "projected_target";
              return "<li" + (isProjBul ? ' style="color:#fde68a"' : "") + ">" + (isProjBul ? "<b>[Simulated]</b> " : "") + escP(b.text || "") + sks + "</li>";
            }).join("") + "</ol>"
          : '<div style="color:#94a3b8;font-size:11.5px">No CV bullets ranked yet.</div>';

        const modeToggleHtml = canSimulate
          ? '<div class="gsr-pp-modebar">' +
              '<button type="button" class="gsr-pp-modebtn' + (!isProjected ? " active real" : "") + '" id="gsrPpModeRealBtn">Real CV (' + escP(slotMeta.fit_pct) + "%)</button>" +
              '<button type="button" class="gsr-pp-modebtn' + (isProjected ? " active sim" : "") + '" id="gsrPpModeSimBtn">Future Sim (' + escP(slotMeta.projected_fit_pct) + "%" + (slotMeta.delta_pct > 0 ? (" +" + slotMeta.delta_pct + "%") : "") + ")</button>" +
            "</div>"
          : "";

        const slotLabel = slotMeta ? (slotMeta.display_name + (isProjected ? " [SIMULATION]" : "")) : (pack.cv_source || "");

        modal.innerHTML =
          '<div class="gsr-pp-hdr' + (isProjected ? " sim-mode" : "") + '">' +
            "<div>" +
              "<h3>" + escP(pack.title || "Application Pack") + " \u2014 " + escP(pack.org || "Club") + "</h3>" +
              '<div class="sub">' + escP(pack.location || "") + " \u00b7 Spec: " + escP(pack.spec_source || "") + " \u00b7 CV: " + escP(slotLabel) + "</div>" +
            "</div>" +
            '<div class="gsr-pp-actions">' +
              modeToggleHtml +
              (!isProjected && coverLetter ? '<button type="button" class="gsr-pp-btn primary" id="gsrPpCopyLetterBtn">Copy Cover Letter</button>' : "") +
              '<button type="button" class="gsr-pp-btn" id="gsrPpCopyMdBtn">' + (isProjected ? "Copy Plan .md" : "Copy Full .md") + "</button>" +
              '<button type="button" class="gsr-pp-btn ' + (isProjected ? "amber" : "emerald") + '" id="gsrPpSaveMdBtn">' + (isProjected ? "Save Dev Plan (.md)" : "Save .md") + "</button>" +
              '<button type="button" class="gsr-pp-btn" id="gsrPpCloseBtn">\u00d7</button>' +
            "</div>" +
          "</div>" +
          '<div class="gsr-pp-body">' +
            (isProjected
              ? '<div class="gsr-pp-simlock"><b>SIMULATED PROJECTION \u2014 DO NOT SUBMIT:</b> ' + escP(pack.projection_warning || "Career planning simulation only.") +
                (flippedList.length ? ('<div style="margin-top:5px;color:#6ee7b7"><b>Newly Matched Criteria (' + flippedList.length + "):</b> " + escP(flippedList.slice(0, 4).join(" | ")) + "</div>") : "") +
                "</div>"
              : "") +
            (!isProjected && otherClubs.length
              ? '<div class="gsr-pp-warn"><b>Tailoring Warning:</b> This CV slot mentions <b>' + escP(otherClubs.join(", ")) + "</b>. Scrub club-specific references before submitting to <b>" + escP(pack.org || "this club") + "</b>.</div>"
              : "") +
            '<div class="gsr-pp-kpis">' +
              '<div class="gsr-pp-kpi"><div class="k">' + (isProjected ? "Simulated Fit" : "Rubric Fit") + '</div><div class="v" style="color:' + fitColor + '">' + escP(fitTxt) + "</div></div>" +
              '<div class="gsr-pp-kpi"><div class="k">Breakdown</div><div class="v" style="font-size:13px"><span style="color:#34d399">' + (st.matched || 0) + ' Match</span> \u00b7 <span style="color:#fbbf24">' + (st.transferable || 0) + ' Bridge</span> \u00b7 <span style="color:#fda4af">' + (st.gap || 0) + " Gap</span></div></div>" +
              '<div class="gsr-pp-kpi"><div class="k">Essential Covered</div><div class="v">' + (st.essential_covered || 0) + " / " + (st.essential_total || 0) + "</div></div>" +
              '<div class="gsr-pp-kpi"><div class="k">Spec Depth</div><div class="v" style="font-size:13px">' + (st.spec_archived ? ((st.spec_word_count || 0) + "w archived") : "Summary only") + (attUrls.length ? ' <a href="' + escP(attUrls[0]) + '" target="_blank" rel="noopener noreferrer" style="color:#6ee7b7;font-size:11px;margin-left:4px">PDF \u2197</a>' : "") + "</div></div>" +
            "</div>" +
            '<div class="gsr-pp-card"><h4><span>1. Rubric Coverage Scorecard</span><span style="color:#94a3b8;text-transform:none">' + scorecard.length + " criteria parsed</span></h4>" + scoreRowsHtml + "</div>" +
            '<div class="gsr-pp-card"><h4><span>2. Top CV Bullets to Lead With</span><span style="color:#94a3b8;text-transform:none">Ranked against spec</span></h4>' + bulletsHtml + "</div>" +
            (isProjected
              ? '<div class="gsr-pp-card"><h4><span>3. Cover Letter Locked (Simulation Mode)</span><button type="button" class="gsr-pp-btn amber" id="gsrPpEditSimBtn" style="padding:3px 8px;font-size:10px">Edit Simulation in Vault</button></h4><div style="color:#fde68a;font-size:11.5px;line-height:1.5">Cover letter generation and LLM polish prompts are locked while viewing a Future Projection so unattained skills cannot accidentally slip into a live club submission. Switch back to <b>Real CV</b> above when ready to draft a real cover letter.</div></div>'
              : (coverLetter
                ? '<div class="gsr-pp-card"><h4><span>3. Grounded Cover Letter Draft (Zero Hallucinations)</span><button type="button" class="gsr-pp-btn" id="gsrPpCopyLetterBtn2" style="padding:3px 8px;font-size:10px">Copy Draft</button></h4><div class="gsr-pp-letter">' + escP(coverLetter) + "</div>" +
                  (polishPrompt
                    ? '<details style="margin-top:8px"><summary style="cursor:pointer;font-size:11px;font-weight:800;color:#a78bfa">Show Constrained LLM Polish Prompt</summary><div class="gsr-pp-prompt">' + escP(polishPrompt) + '</div><button type="button" class="gsr-pp-btn" id="gsrPpCopyPromptBtn" style="margin-top:6px;padding:4px 9px;font-size:10.5px">Copy Polish Prompt</button></details>'
                    : "") +
                  "</div>"
                : "")) +
          "</div>";

        document.getElementById("gsrPpCloseBtn").onclick = closePackPreviewModal;
        document.getElementById("gsrPpCopyMdBtn").onclick = (ev) => copyTextToClipboard(String(pack.markdown || ""), ev.currentTarget, "Copied .md!");
        const clBtn1 = document.getElementById("gsrPpCopyLetterBtn");
        if (clBtn1) clBtn1.onclick = (ev) => copyTextToClipboard(coverLetter.replace(/\*\*/g, ""), ev.currentTarget, "Copied Letter!");
        const clBtn2 = document.getElementById("gsrPpCopyLetterBtn2");
        if (clBtn2) clBtn2.onclick = (ev) => copyTextToClipboard(coverLetter.replace(/\*\*/g, ""), ev.currentTarget, "Copied!");
        const prBtn = document.getElementById("gsrPpCopyPromptBtn");
        if (prBtn) prBtn.onclick = (ev) => copyTextToClipboard(polishPrompt, ev.currentTarget, "Copied Prompt!");
        const editSimBtn = document.getElementById("gsrPpEditSimBtn");
        if (editSimBtn) {
          editSimBtn.onclick = () => {
            closePackPreviewModal();
            if (window.GSRCVVault && typeof window.GSRCVVault.openVault === "function") {
              window.GSRCVVault.openVault(activeSlotId, true);
            }
          };
        }

        const switchMode = async (wantProj, btnEl) => {
          if (btnEl) btnEl.textContent = "Scoring...";
          try {
            const nextPack = await api.generate_application_pack(opp, false, activeSlotId || null, !!wantProj);
            if (nextPack && nextPack.ok) {
              openPackPreviewModal(nextPack, { slotId: activeSlotId, slotMeta: slotMeta });
            }
          } catch (_) {}
        };
        const mReal = document.getElementById("gsrPpModeRealBtn");
        const mSim = document.getElementById("gsrPpModeSimBtn");
        if (mReal && isProjected) mReal.onclick = () => switchMode(false, mReal);
        if (mSim && !isProjected) mSim.onclick = () => switchMode(true, mSim);

        document.getElementById("gsrPpSaveMdBtn").onclick = async (ev) => {
          const btn = ev.currentTarget;
          const origLbl = btn.textContent;
          btn.textContent = "Saving...";
          try {
            if (api && typeof api.save_text_file === "function") {
              const res = await api.save_text_file(pack.filename || "application-pack.md", pack.markdown || "");
              btn.textContent = res && res.saved ? "Saved!" : origLbl;
            }
          } catch (_) {
            btn.textContent = origLbl;
          }
          setTimeout(() => { if (btn) btn.textContent = origLbl; }, 2000);
        };

        bd.classList.add("open");
      }

      ensurePackPreviewStyles();
      bar.style.flexDirection = "column";
      bar.style.alignItems = "stretch";

      const rKey = roleCacheKey(opp);
      const cmpCached = vCtx.compareCache[rKey] || null;
      const cmpSlots = (cmpCached && Array.isArray(cmpCached.slots)) ? cmpCached.slots : [];
      if (cmpCached && cmpCached.best_slot_id && !vCtx.selectedByRole[rKey]) {
        vCtx.selectedByRole[rKey] = cmpCached.best_slot_id;
      }
      const activeSlotId = vCtx.selectedByRole[rKey] || (cmpCached ? cmpCached.best_slot_id : "") || "";
      const activeSlotMeta = cmpSlots.find((s) => s.slot_id === activeSlotId) || cmpSlots[0] || null;

      const vaultLoadedCnt = (vCtx.vault && typeof vCtx.vault.loaded_count === "number")
        ? vCtx.vault.loaded_count
        : (cmpSlots.length || (cvState.loaded ? 1 : 0));
      const cvLabel = vaultLoadedCnt > 0
        ? ("CV Vault (" + vaultLoadedCnt + "/5)")
        : "Open CV Vault";

      function renderVaultCompareStrip(cmpData) {
        const row = document.getElementById("gsrRiVaultCompareRow");
        if (!row) return;
        const sls = (cmpData && Array.isArray(cmpData.slots)) ? cmpData.slots : [];
        if (!sls.length) {
          row.innerHTML = "";
          return;
        }
        const curId = vCtx.selectedByRole[rKey] || cmpData.best_slot_id || sls[0].slot_id;
        vCtx.selectedByRole[rKey] = curId;

        const chips = sls.map((s) => {
          const isAct = s.slot_id === curId;
          const isBest = s.slot_id === cmpData.best_slot_id;
          const shortNm = String(s.display_name || s.slot_id).replace(/\s*CV$/i, "").slice(0, 15);
          const simTag = (s.projection_enabled && s.delta_pct > 0)
            ? (' <span class="sim">(+' + escP(s.delta_pct) + "% Sim)</span>")
            : "";
          return (
            '<button type="button" class="gsr-vc-chip' + (isAct ? " active" : "") + '" data-ri-slot="' + escP(s.slot_id) + '" title="' + escP(s.display_name) + ": " + escP(s.fit_pct) + "% fit (" + escP(s.essential_covered) + "/" + escP(s.essential_total) + ' Essential)">' +
              "S" + escP(s.order) + " " + escP(shortNm) + " <b>" + escP(s.fit_pct) + "%</b>" +
              (isBest ? '<span class="best">\u2605</span>' : "") +
              simTag +
            "</button>"
          );
        }).join("");

        const surpriseHtml = (cmpData.cross_track_surprise && cmpData.surprise_note)
          ? '<div class="gsr-vc-surprise">\u2605 ' + escP(cmpData.surprise_note) + "</div>"
          : "";

        row.innerHTML = chips + surpriseHtml;
        row.querySelectorAll("[data-ri-slot]").forEach((btn) => {
          btn.onclick = () => {
            vCtx.selectedByRole[rKey] = btn.getAttribute("data-ri-slot");
            renderVaultCompareStrip(cmpData);
            const pBtn = document.getElementById("gsrRiPreviewPackBtn");
            const sel = sls.find((x) => x.slot_id === vCtx.selectedByRole[rKey]);
            if (pBtn && sel) {
              pBtn.textContent = "Preview Pack (S" + sel.order + " \u00b7 " + sel.fit_pct + "%)";
            }
          };
        });
      }

      const previewLabel = activeSlotMeta
        ? ("Preview Pack (S" + activeSlotMeta.order + " \u00b7 " + activeSlotMeta.fit_pct + "%)")
        : "Preview Apply Pack";

      bar.innerHTML =
        '<div style="display:flex;align-items:center;gap:6px;width:100%">' +
          '<button type="button" id="gsrRiPreviewPackBtn" style="flex:1;background:linear-gradient(135deg,#7c3aed,#5b21b6);color:#fff;border:1px solid #c4b5fd;border-radius:7px;padding:6px 9px;font-size:11px;font-weight:800;cursor:pointer;">' + escP(previewLabel) + "</button>" +
          '<button type="button" id="gsrRiPackBtn" style="background:rgba(16,185,129,0.16);color:#a7f3d0;border:1px solid rgba(52,211,153,0.45);border-radius:7px;padding:6px 8px;font-size:10.5px;font-weight:800;cursor:pointer;white-space:nowrap;" title="Export Real CV Application Pack directly via Save-As">Save .md</button>' +
          '<button type="button" id="gsrRiCvBtn" style="background:rgba(20,184,166,0.14);color:#99f6e4;border:1px solid rgba(45,212,191,0.45);border-radius:7px;padding:6px 8px;font-size:10.5px;font-weight:800;cursor:pointer;white-space:nowrap;" title="Manage 5 specialized local CVs & Future Simulations">' + escP(cvLabel) + "</button>" +
          '<button type="button" id="gsrRiOutreachBtn" style="background:var(--gsr-pill-bg,rgba(255,255,255,0.06));color:var(--gsr-text-primary,#f8fafc);border:1px solid var(--gsr-pill-border,rgba(255,255,255,0.18));border-radius:7px;padding:6px 8px;font-size:10.5px;font-weight:800;cursor:pointer;white-space:nowrap;" title="Log or view Hiring-Manager Outreach & Follow-Up Dates for this club">' + escP((window.GSRCRM && typeof window.GSRCRM.getOutreachForRole === "function" && window.GSRCRM.getOutreachForRole(opp.id, opp.org || opp.club).length) ? ("Outreach (" + window.GSRCRM.getOutreachForRole(opp.id, opp.org || opp.club).length + ")") : "+ Outreach") + "</button>" +
        "</div>" +
        '<div id="gsrRiVaultCompareRow"></div>';

      if (cmpCached) {
        renderVaultCompareStrip(cmpCached);
      } else if (api && typeof api.compare_role_across_vault === "function") {
        Promise.resolve(api.compare_role_across_vault(opp)).then((cmpRes) => {
          if (cmpRes && cmpRes.ok) {
            vCtx.compareCache[rKey] = cmpRes;
            renderVaultCompareStrip(cmpRes);
            const pBtn = document.getElementById("gsrRiPreviewPackBtn");
            const selId = vCtx.selectedByRole[rKey] || cmpRes.best_slot_id;
            const sel = (cmpRes.slots || []).find((x) => x.slot_id === selId);
            if (pBtn && sel) {
              pBtn.textContent = "Preview Pack (S" + sel.order + " \u00b7 " + sel.fit_pct + "%)";
            }
            const cBtn = document.getElementById("gsrRiCvBtn");
            if (cBtn && cmpRes.slots && cmpRes.slots.length) {
              cBtn.textContent = "CV Vault (" + cmpRes.slots.length + "/5)";
            }
          }
        }).catch(() => {});
      }

      const previewBtn = document.getElementById("gsrRiPreviewPackBtn");
      const packBtn = document.getElementById("gsrRiPackBtn");
      const cvBtn = document.getElementById("gsrRiCvBtn");
      const outBtn = document.getElementById("gsrRiOutreachBtn");
      if (outBtn) {
        outBtn.onclick = () => {
          if (window.GSRCRM && typeof window.GSRCRM.openOutreachForRole === "function") {
            const curCmp = vCtx.compareCache[rKey] || null;
            const sid = vCtx.selectedByRole[rKey] || (curCmp ? curCmp.best_slot_id : "") || "";
            const sMeta = (curCmp && curCmp.slots) ? (curCmp.slots.find((x) => x.slot_id === sid) || null) : null;
            window.GSRCRM.openOutreachForRole(opp.id || "", {
              org: opp.org || opp.club || "",
              title: opp.title || "",
              cvSlotId: sid,
              cvFitPct: sMeta ? sMeta.fit_pct : null
            });
          }
        };
      }
      if (previewBtn) {
        previewBtn.onclick = async () => {
          const origLbl = previewBtn.textContent;
          previewBtn.textContent = "Scoring CV vs Spec...";
          const curCmp = vCtx.compareCache[rKey] || null;
          const sid = vCtx.selectedByRole[rKey] || (curCmp ? curCmp.best_slot_id : "") || null;
          const sMeta = (curCmp && curCmp.slots) ? (curCmp.slots.find((x) => x.slot_id === sid) || null) : null;
          try {
            const pack = await api.generate_application_pack(opp, false, sid, false);
            if (pack && pack.ok) {
              openPackPreviewModal(pack, { slotId: sid, slotMeta: sMeta });
              const st = pack.stats || {};
              previewBtn.textContent = st.fit_pct != null ? ("Preview (" + st.fit_pct + "% fit)") : origLbl;
            } else {
              previewBtn.textContent = origLbl;
            }
          } catch (_) {
            previewBtn.textContent = origLbl;
          }
          setTimeout(() => { if (previewBtn) previewBtn.textContent = origLbl; }, 2200);
        };
      }
      if (packBtn) {
        packBtn.onclick = async () => {
          packBtn.textContent = "Saving...";
          const curCmp = vCtx.compareCache[rKey] || null;
          const sid = vCtx.selectedByRole[rKey] || (curCmp ? curCmp.best_slot_id : "") || null;
          try {
            const res = await api.generate_application_pack(opp, true, sid, false);
            if (res && res.saved) {
              const st = res.stats || {};
              packBtn.textContent = st.fit_pct != null ? ("Saved " + st.fit_pct + "%") : "Saved!";
            } else {
              packBtn.textContent = "Save .md";
            }
          } catch (_) {
            packBtn.textContent = "Save .md";
          }
          setTimeout(() => { if (packBtn) packBtn.textContent = "Save .md"; }, 2200);
        };
      }
      if (cvBtn) {
        cvBtn.onclick = async () => {
          if (window.GSRCVVault && typeof window.GSRCVVault.openVault === "function") {
            window.GSRCVVault.openVault();
            return;
          }
          const res = await api.upload_cv_dialog();
          if (res && res.ok && res.status) {
            cvState = res.status;
            mountStrip();
          }
        };
      }
    }

    window.addEventListener("gsr-crm-updated", () => {
      mountStrip();
    });

    window.addEventListener("gsr-cv-updated", (ev) => {
      if (ev && ev.detail) {
        if (Array.isArray(ev.detail.slots) && window.__gsrRiVaultCtx) {
          window.__gsrRiVaultCtx.vault = ev.detail;
        } else {
          cvState = ev.detail;
        }
      }
      if (window.__gsrRiVaultCtx) {
        window.__gsrRiVaultCtx.compareCache = {};
        window.__gsrRiVaultCtx.selectedByRole = {};
      }
      mountStrip();
    });
    window.addEventListener("pywebviewready", refreshCvState, { once: true });
    setTimeout(refreshCvState, 800);

    document.addEventListener("click", (ev) => {
      if (ev.target && ev.target.closest && ev.target.closest("#gsrRoleInspector, #sidebar .card, .leaflet-marker-icon")) {
        setTimeout(mountStrip, 120);
      }
    }, true);

    const obsTarget = document.getElementById("gsrRiBody") || document.body;
    if (typeof MutationObserver !== "undefined" && obsTarget) {
      new MutationObserver(() => {
        if (!document.getElementById("gsrRiApplyPackBar")) setTimeout(mountStrip, 40);
      }).observe(obsTarget, { childList: true, subtree: true });
    }
  })();

  // Spec Intelligence Badges & Collapsible "What Changed" Diff Log (Role Fit Tab)
  (function initSpecIntelPanel() {
    const FLAG_LABELS = {
      years_lowered: "Exp Lowered",
      essential_to_desirable: "Ess -> Des",
      criteria_trimmed: "Criteria Trimmed",
      hybrid_or_remote_unlocked: "Hybrid/Remote Added",
      salary_disclosed_or_raised: "Salary Added/Up",
      immediate_start: "Immediate Start",
      rolling_interviews: "Rolling Interviews",
      urgent_hire: "Urgent Hire",
      closing_date_changed: "Deadline Shifted"
    };

    function esc(s) {
      return String(s == null ? "" : s)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function fmtFlag(k) {
      return FLAG_LABELS[k] || String(k || "").replace(/_/g, " ");
    }

    function injectSpecStyles() {
      if (document.getElementById("gsrSpecIntelStyles")) return;
      const st = document.createElement("style");
      st.id = "gsrSpecIntelStyles";
      st.textContent = `
        #gsrRiSpecIntelCard {
          margin: 0 0 10px 0; padding: 8px 10px; border-radius: 9px;
          background: rgba(255, 255, 255, 0.03);
          border: 1px solid rgba(167, 139, 250, 0.3);
          display: flex; flex-direction: column; gap: 6px;
        }
        .gsr-si-head {
          display: flex; align-items: center; justify-content: space-between;
          font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em;
          color: #a78bfa;
        }
        .gsr-si-pills { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
        .gsr-si-pill {
          display: inline-flex; align-items: center; gap: 4px;
          font-size: 10.5px; font-weight: 800; padding: 3px 8px; border-radius: 999px;
          border: 1px solid rgba(255,255,255,0.16); text-decoration: none;
          background: rgba(255,255,255,0.06); color: #cbd5e1;
        }
        .gsr-si-pill.pdf {
          background: rgba(16,185,129,0.18); border-color: rgba(52,211,153,0.55); color: #6ee7b7;
          cursor: pointer;
        }
        .gsr-si-pill.pdf:hover { background: rgba(16,185,129,0.34); color: #ffffff; }
        .gsr-si-pill.soft {
          background: rgba(20,184,166,0.22); border-color: rgba(45,212,191,0.55); color: #5eead4;
        }
        .gsr-si-pill.urg {
          background: rgba(244,63,94,0.2); border-color: rgba(251,113,133,0.55); color: #fda4af;
        }
        .gsr-si-diff {
          background: rgba(13, 13, 20, 0.65); border: 1px solid rgba(167,139,250,0.28);
          border-radius: 7px; padding: 5px 8px; font-size: 11px; color: #e2e8f0;
        }
        .gsr-si-diff summary {
          cursor: pointer; font-weight: 800; color: #ddd6fe; list-style: none;
          display: flex; align-items: center; justify-content: space-between;
        }
        .gsr-si-diff summary::-webkit-details-marker { display: none; }
        .gsr-si-diff-body {
          margin-top: 6px; padding-top: 6px; border-top: 1px solid rgba(255,255,255,0.08);
          display: flex; flex-direction: column; gap: 5px;
        }
        .gsr-si-line {
          font-family: ui-monospace, Consolas, monospace; font-size: 10px; line-height: 1.4;
          padding: 3px 6px; border-radius: 4px; word-break: break-word;
        }
        .gsr-si-line.add { background: rgba(16,185,129,0.15); color: #a7f3d0; border-left: 2px solid #34d399; }
        .gsr-si-line.rem { background: rgba(244,63,94,0.14); color: #fecdd3; border-left: 2px solid #fb7185; text-decoration: line-through; }
      `;
      document.head.appendChild(st);
    }

    let localSpecMap = null;
    let localSpecFetching = false;

    function normBaseKey(opp) {
      if (!opp) return "";
      const org = String(opp.club_id || opp.org || opp.club || "unknown").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "unknown";
      const title = String(opp.title || "role").toLowerCase().replace(/\([^)]*\)/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
      return org + "|" + title;
    }

    function fetchLocalSpecMap() {
      if (localSpecMap || localSpecFetching) return;
      localSpecFetching = true;
      fetch("/api/v1/spec-intel?t=" + Date.now(), { cache: "no-store" })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d && d.ok) {
            localSpecMap = d;
            setTimeout(mountSpecIntel, 40);
          }
        })
        .catch(() => {})
        .finally(() => { localSpecFetching = false; });
    }

    function resolveSpecIntel(opp) {
      if (!opp) return null;
      if (opp.jd_intel && opp.jd_intel.spec_intel) return opp.jd_intel.spec_intel;
      if (!localSpecMap) {
        fetchLocalSpecMap();
        return null;
      }
      const rid = String(opp.id || "");
      const url = String(opp.url || opp.applyUrl || "");
      const base = normBaseKey(opp);
      return (localSpecMap.by_id && localSpecMap.by_id[rid])
        || (localSpecMap.by_url && localSpecMap.by_url[url])
        || (localSpecMap.by_base && localSpecMap.by_base[base])
        || null;
    }

    fetchLocalSpecMap();

    function mountSpecIntel() {
      injectSpecStyles();
      const body = document.getElementById("gsrRiBody");
      const tabFit = document.getElementById("gsrRiTabFit");
      if (!body || !tabFit || !tabFit.classList.contains("active")) return;

      const opp = window.GSRInspector && window.GSRInspector.getCurrent ? window.GSRInspector.getCurrent() : null;
      const si = resolveSpecIntel(opp);
      const existing = document.getElementById("gsrRiSpecIntelCard");

      if (!si || typeof si !== "object") {
        if (existing) existing.remove();
        return;
      }

      const soft = Array.isArray(si.softening_flags) ? si.softening_flags : [];
      const urg = Array.isArray(si.urgency_flags) ? si.urgency_flags : [];
      const hasAttachment = Boolean(si.has_attachment && si.attachment_url);
      const hasDrift = Boolean(si.diff_summary) || Number(si.snapshot_count || 0) > 1 || soft.length > 0;
      const hasSignals = hasAttachment || soft.length > 0 || urg.length > 0 || hasDrift || Number(si.word_count || 0) > 0;
      if (!hasSignals) {
        if (existing) existing.remove();
        return;
      }

      const oppSig = String(opp.id || "") + "|" + String(si.snapshot_count || 1) + "|" + String(si.word_count || 0);
      if (existing && existing.getAttribute("data-spec-sig") === oppSig) return;

      const card = existing || document.createElement("div");
      card.id = "gsrRiSpecIntelCard";
      card.setAttribute("data-spec-sig", oppSig);

      const pills = [];
      if (hasAttachment) {
        const label = String(si.source_kind || "").includes("docx") ? "DOCX Spec Attached \u2197" : "PDF Spec Attached \u2197";
        pills.push(
          '<a class="gsr-si-pill pdf" id="gsrRiSpecPdfLink" href="' + esc(si.attachment_url) +
          '" target="_blank" rel="noopener noreferrer" title="1-click open club job pack">' + label + "</a>"
        );
      }
      if (soft.length) {
        pills.push('<span class="gsr-si-pill soft" title="' + esc(si.diff_summary || "") + '">Spec Softened \u00b7 ' + esc(soft.map(fmtFlag).join(", ")) + "</span>");
      }
      if (urg.length) {
        pills.push('<span class="gsr-si-pill urg">Urgency Creep \u00b7 ' + esc(urg.map(fmtFlag).join(", ")) + "</span>");
      }
      if (Number(si.essential_count || 0) > 0 || Number(si.desirable_count || 0) > 0) {
        pills.push('<span class="gsr-si-pill">Rubric: ' + Number(si.essential_count || 0) + " Ess / " + Number(si.desirable_count || 0) + " Des</span>");
      }

      const metaRight = (si.word_count ? (Number(si.word_count).toLocaleString() + "w") : "") +
        (Number(si.snapshot_count || 1) > 1 ? (" \u00b7 v" + Number(si.snapshot_count)) : "");

      let diffHtml = "";
      if (hasDrift) {
        diffHtml =
          '<details class="gsr-si-diff" id="gsrRiSpecDiffLog">' +
            '<summary><span>What Changed (Version Diff Log)</span><span style="color:#94a3b8;font-size:10px">v' + Number(si.snapshot_count || 1) + ' \u25be</span></summary>' +
            '<div class="gsr-si-diff-body">' +
              (si.diff_summary ? '<div style="font-weight:700;color:#fff;line-height:1.4">' + esc(si.diff_summary) + "</div>" : "") +
              '<div id="gsrRiSpecDiffLines" style="font-size:10.5px;color:#94a3b8">Open to inspect line-by-line additions &amp; removals...</div>' +
            "</div>" +
          "</details>";
      }

      card.innerHTML =
        '<div class="gsr-si-head"><span>Spec Intelligence</span><span style="color:#94a3b8;text-transform:none">' + esc(metaRight || si.source_kind || "Archived") + "</span></div>" +
        '<div class="gsr-si-pills">' + pills.join("") + "</div>" +
        diffHtml;

      if (!existing) {
        const packBar = document.getElementById("gsrRiApplyPackBar");
        if (packBar && packBar.parentNode === body) {
          packBar.insertAdjacentElement("afterend", card);
        } else {
          body.insertBefore(card, body.firstChild);
        }
      }

      const pdfLink = document.getElementById("gsrRiSpecPdfLink");
      if (pdfLink && window.pywebview && window.pywebview.api && typeof window.pywebview.api.open_external_url === "function") {
        pdfLink.addEventListener("click", (ev) => {
          ev.preventDefault();
          window.pywebview.api.open_external_url(si.attachment_url);
        });
      }

      const diffDet = document.getElementById("gsrRiSpecDiffLog");
      if (diffDet) {
        diffDet.addEventListener("toggle", async () => {
          if (!diffDet.open || diffDet.getAttribute("data-loaded") === "1") return;
          diffDet.setAttribute("data-loaded", "1");
          const linesHost = document.getElementById("gsrRiSpecDiffLines");
          if (!linesHost) return;
          const api = window.pywebview && window.pywebview.api;
          if (!api || typeof api.get_spec_diff_history !== "function") {
            linesHost.textContent = "Summary-only mode in browser (full private line-level diffs live in Desktop jd_archive.db).";
            return;
          }
          linesHost.textContent = "Loading local diff history...";
          try {
            const res = await api.get_spec_diff_history(opp);
            if (!res || !Array.isArray(res.diffs) || !res.diffs.length) {
              linesHost.textContent = "No line-level diff entries stored locally yet.";
              return;
            }
            linesHost.innerHTML = res.diffs.slice(0, 3).map((d, idx) => {
              const header =
                '<div style="font-size:10px;color:#c4b5fd;font-weight:800;margin-top:' + (idx ? "6px" : "0") + '">' +
                  esc((d.diff_utc || "").slice(0, 10)) +
                  (d.days_between ? (" \u00b7 +" + d.days_between.toFixed(0) + "d") : "") +
                  " \u00b7 " + Math.round((d.change_ratio || 0) * 100) + "% delta" +
                "</div>";
              const adds = (d.added_lines || []).slice(0, 5).map((ln) => '<div class="gsr-si-line add">+ ' + esc(ln) + "</div>").join("");
              const rems = (d.removed_lines || []).slice(0, 5).map((ln) => '<div class="gsr-si-line rem">- ' + esc(ln) + "</div>").join("");
              return header + adds + rems;
            }).join("");
          } catch (_) {
            linesHost.textContent = "Could not load local diff history.";
          }
        });
      }
    }

    document.addEventListener("click", (ev) => {
      if (ev.target && ev.target.closest && ev.target.closest("#gsrRoleInspector, #sidebar .card, .leaflet-marker-icon")) {
        setTimeout(mountSpecIntel, 130);
      }
    }, true);

    const obsTarget = document.getElementById("gsrRiBody") || document.body;
    if (typeof MutationObserver !== "undefined" && obsTarget) {
      new MutationObserver(() => {
        setTimeout(mountSpecIntel, 50);
      }).observe(obsTarget, { childList: true, subtree: true });
    }
    setTimeout(mountSpecIntel, 700);
  })();

  window.GSRInspector = {
    open: renderInspector,
    close: closeInspector,
    next: () => stepRole(1),
    prev: () => stepRole(-1),
    isOpen: () => state.isOpen,
    getCurrent: () => state.currentOpp
  };
})();
