/* ============================================================================
 * Global Scouting Radar -- Structured JD, Hard-Gate Eligibility & Net Surplus
 * ============================================================================
 * Reads `jd_structured` & top-level structured fields from `data/opportunities.json`:
 *   1. Hard-Gate Eligibility Filters in #sidebar (Visa Friction, Paid Tier,
 *      Languages, Driving/DBS Logistics, and JD Data Confidence floor) with
 *      Candidate Right-to-Work selector persisted in localStorage.
 *   2. Auditable Net Monthly Surplus Estimator (Posted JD Salary or League Band
 *      Estimate -> Country Effective Tax -> City 1-Bed Rent & Living Cost).
 *   3. Data Confidence Badges (HIGH / MED / LOW JD) + Visa/Paid/Surplus chips
 *      injected into sidebar role cards and rich Suitability Cards injected
 *      into Leaflet map popups.
 *   4. Marker filtering on `window.GSR_MAP` synced cleanly with active gates.
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_suitability_gates_v2";

  const DEFAULT_GATES = {
    rtwRegion: "UK",
    visaGate: "all",
    paidGate: "all",
    langGate: "all",
    logisticsGate: "all",
    minConfidence: "all",
    panelCollapsed: true
  };

  const state = {
    gates: loadGates(),
    oppsList: [],
    oppsById: new Map(),
    oppsByUrl: new Map(),
    oppsByKey: new Map(),
    cardIndex: new WeakMap(),
    observer: null,
    refreshTimer: null,
    mapHooked: false
  };

  const FX_TO_GBP = {
    GBP: 1.0, EUR: 0.85, USD: 0.78, CHF: 0.89,
    CAD: 0.56, AUD: 0.51, SEK: 0.075, DKK: 0.114, NOK: 0.072
  };

  const COUNTRY_META = {
    "united kingdom": { rtw: "UK", effTax: 0.24, defaultCostGbp: 1450, currency: "GBP", bandGbp: 34000 },
    "england":        { rtw: "UK", effTax: 0.24, defaultCostGbp: 1450, currency: "GBP", bandGbp: 34000 },
    "scotland":       { rtw: "UK", effTax: 0.25, defaultCostGbp: 1320, currency: "GBP", bandGbp: 31000 },
    "wales":          { rtw: "UK", effTax: 0.24, defaultCostGbp: 1280, currency: "GBP", bandGbp: 31000 },
    "germany":        { rtw: "EU", effTax: 0.36, defaultCostGbp: 1500, currency: "EUR", bandGbp: 41000 },
    "france":         { rtw: "EU", effTax: 0.31, defaultCostGbp: 1480, currency: "EUR", bandGbp: 36000 },
    "spain":          { rtw: "EU", effTax: 0.27, defaultCostGbp: 1300, currency: "EUR", bandGbp: 30000 },
    "italy":          { rtw: "EU", effTax: 0.32, defaultCostGbp: 1350, currency: "EUR", bandGbp: 31000 },
    "netherlands":    { rtw: "EU", effTax: 0.33, defaultCostGbp: 1680, currency: "EUR", bandGbp: 39000 },
    "belgium":        { rtw: "EU", effTax: 0.38, defaultCostGbp: 1420, currency: "EUR", bandGbp: 36000 },
    "portugal":       { rtw: "EU", effTax: 0.28, defaultCostGbp: 1220, currency: "EUR", bandGbp: 24000 },
    "sweden":         { rtw: "EU", effTax: 0.32, defaultCostGbp: 1450, currency: "SEK", bandGbp: 35000 },
    "denmark":        { rtw: "EU", effTax: 0.37, defaultCostGbp: 1680, currency: "DKK", bandGbp: 42000 },
    "norway":         { rtw: "EU", effTax: 0.32, defaultCostGbp: 1650, currency: "NOK", bandGbp: 42000 },
    "switzerland":    { rtw: "EU", effTax: 0.22, defaultCostGbp: 2550, currency: "CHF", bandGbp: 68000 },
    "united states":  { rtw: "US_CA", effTax: 0.25, defaultCostGbp: 2050, currency: "USD", bandGbp: 52000 },
    "usa":            { rtw: "US_CA", effTax: 0.25, defaultCostGbp: 2050, currency: "USD", bandGbp: 52000 },
    "canada":         { rtw: "US_CA", effTax: 0.26, defaultCostGbp: 1650, currency: "CAD", bandGbp: 42000 },
    "brazil":         { rtw: "OTHER", effTax: 0.24, defaultCostGbp: 760,  currency: "USD", bandGbp: 17000 },
    "japan":          { rtw: "OTHER", effTax: 0.26, defaultCostGbp: 1120, currency: "USD", bandGbp: 28000 },
    "australia":      { rtw: "OTHER", effTax: 0.27, defaultCostGbp: 1680, currency: "AUD", bandGbp: 42000 }
  };

  const CITY_LIVING_GBP = {
    "london": 2250, "fulham": 2250, "chelsea": 2300, "west ham": 2150, "watford": 1900,
    "queens park": 2250, "charlton": 2100, "manchester": 1520, "liverpool": 1320,
    "leeds": 1350, "bradford": 1150, "huddersfield": 1160, "birmingham": 1380,
    "wolverhampton": 1220, "newcastle": 1240, "sunderland": 1120, "south shields": 1120,
    "burton": 1180, "lincoln": 1180, "stoke": 1140, "cardiff": 1280, "swansea": 1180,
    "ipswich": 1320, "southampton": 1420, "glasgow": 1300, "edinburgh": 1480,
    "paris": 1950, "lyon": 1420, "rennes": 1280, "marseille": 1320,
    "munich": 1920, "frankfurt": 1680, "berlin": 1620, "cologne": 1520, "leipzig": 1280,
    "augsburg": 1420, "kiel": 1280, "hoffenheim": 1340,
    "amsterdam": 2150, "rotterdam": 1720, "groningen": 1380, "heerenveen": 1260,
    "cambuur": 1260, "twente": 1320, "deventer": 1320,
    "brussels": 1520, "antwerp": 1440, "brugge": 1360, "mechelen": 1380,
    "madrid": 1580, "barcelona": 1680, "sevilla": 1200, "bilbao": 1360,
    "milan": 1760, "genoa": 1260, "sassuolo": 1280,
    "lisbon": 1460, "braga": 1060, "zurich": 2850, "st. gallen": 2350, "luzern": 2480,
    "stockholm": 1680, "copenhagen": 1820, "odense": 1420, "farum": 1720,
    "new york": 2850, "los angeles": 2450, "seattle": 2250, "chicago": 1980,
    "boston": 2520, "portland": 1880, "cincinnati": 1560, "kansas city": 1520,
    "austin": 1880, "toronto": 1850
  };

  function loadGates() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && typeof saved === "object") return Object.assign({}, DEFAULT_GATES, saved);
    } catch (_) {}
    return Object.assign({}, DEFAULT_GATES);
  }

  function saveGates() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state.gates)); } catch (_) {}
  }

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function normKey(org, title) {
    return (String(org || "") + "|" + String(title || "")).toLowerCase().replace(/[^a-z0-9|]+/g, " ").trim();
  }

  function getStructured(opp) {
    if (!opp || typeof opp !== "object") return {};
    const s = (opp.jd_structured && typeof opp.jd_structured === "object") ? opp.jd_structured : {};
    const title = String(opp.title || "");
    const summary = String(opp.summary || opp.description || "");
    const low = (title + " " + summary).toLowerCase();

    let compSignal = s.comp_signal || "";
    if (!compSignal) {
      if (opp.salary_extracted && opp.salary_extracted.min != null) compSignal = "explicit_salary";
      else if (/\b(volunteer|unpaid|expenses only|vrijwillig)\b/.test(low) || String(opp.comp || "").toLowerCase().includes("volunteer")) compSignal = "volunteer_unpaid";
      else if (/\b(intern|internship|werkstudent|stage|placement)\b/.test(low) || String(opp.comp || "").toLowerCase().includes("intern")) compSignal = "intern_or_stipend";
      else if (/\b(casual|part[\s-]?time|per match|match fee)\b/.test(low)) compSignal = "casual_part_time";
      else compSignal = "unlisted";
    }

    const visaFriction = s.visa_friction || opp.visa_friction || (
      (compSignal === "volunteer_unpaid" || compSignal === "casual_part_time") ? "local_only_likely" : "unspecified"
    );

    const confidence = String(s.jd_confidence || opp.jd_confidence || (summary.length >= 600 ? "medium" : "low")).toLowerCase();

    return {
      tools_required: Array.isArray(s.tools_required) ? s.tools_required : (Array.isArray(opp.tools_required) ? opp.tools_required : []),
      tools_nice_to_have: Array.isArray(s.tools_nice_to_have) ? s.tools_nice_to_have : [],
      tools_all: Array.isArray(s.tools_all) ? s.tools_all : (Array.isArray(opp.tools_all) ? opp.tools_all : []),
      languages_required: Array.isArray(s.languages_required) ? s.languages_required : (Array.isArray(opp.languages_required) ? opp.languages_required : []),
      languages_preferred: Array.isArray(s.languages_preferred) ? s.languages_preferred : [],
      badges_required: Array.isArray(s.badges_required) ? s.badges_required : (Array.isArray(opp.badges_required) ? opp.badges_required : []),
      degrees_mentioned: Array.isArray(s.degrees_mentioned) ? s.degrees_mentioned : [],
      driving_required: Boolean(s.driving_required != null ? s.driving_required : opp.driving_required),
      safeguarding_dbs_required: Boolean(s.safeguarding_dbs_required != null ? s.safeguarding_dbs_required : opp.safeguarding_dbs_required),
      visa_friction: visaFriction,
      visa_sponsorship_stated: Boolean(s.visa_sponsorship_stated),
      visa_signals: Array.isArray(s.visa_signals) ? s.visa_signals : [],
      comp_signal: compSignal,
      salary_min: s.salary_min != null ? s.salary_min : (opp.salary_extracted ? opp.salary_extracted.min : null),
      salary_max: s.salary_max != null ? s.salary_max : (opp.salary_extracted ? opp.salary_extracted.max : null),
      salary_currency: s.salary_currency || (opp.salary_extracted ? opp.salary_extracted.currency : null),
      salary_period: s.salary_period || (opp.salary_extracted ? opp.salary_extracted.period : null),
      salary_annual_min: s.salary_annual_min != null ? s.salary_annual_min : (opp.salary_extracted ? opp.salary_extracted.annual_min : null),
      salary_annual_max: s.salary_annual_max != null ? s.salary_annual_max : (opp.salary_extracted ? opp.salary_extracted.annual_max : null),
      salary_raw: s.salary_raw || (opp.salary_extracted ? opp.salary_extracted.raw : null),
      jd_confidence: confidence,
      jd_char_count: Number(s.jd_char_count || summary.length || 0),
      jd_signal_families: Number(s.jd_signal_families || 0),
      jd_source: s.jd_source || "inline_summary"
    };
  }

  function inferCountryMeta(opp) {
    const cRaw = String(opp.country || "").toLowerCase().trim();
    if (COUNTRY_META[cRaw]) return { key: cRaw, meta: COUNTRY_META[cRaw] };

    const loc = (String(opp.location || "") + " " + String(opp.org || "") + " " + String(opp.league || "") + " " + String(opp.competition || "")).toLowerCase();
    if (/\b(leeds|london|manchester|liverpool|birmingham|newcastle|sunderland|wolverhampton|bolton|burton|lincoln|wycombe|leyton|stoke|ipswich|fulham|chelsea|hearts|midlothian|glasgow|edinburgh|cardiff|swansea|southampton|brighton|watford|norwich|coventry|sheffield|nottingham|bristol|preston|burnley|blackburn|hull|derby|middlesbrough)\b/.test(loc)) {
      return { key: "united kingdom", meta: COUNTRY_META["united kingdom"] };
    }
    if (/\b(eng_|uk\b|england|britain|scotland|wales|premier league|championship|league one|efl)\b/.test(loc)) {
      return { key: "united kingdom", meta: COUNTRY_META["united kingdom"] };
    }
    if (/\b(ger_|germany|bundesliga|deutschland)\b/.test(loc)) return { key: "germany", meta: COUNTRY_META["germany"] };
    if (/\b(fra_|france|ligue\s*1)\b/.test(loc)) return { key: "france", meta: COUNTRY_META["france"] };
    if (/\b(ned_|netherlands|eredivisie|holland)\b/.test(loc)) return { key: "netherlands", meta: COUNTRY_META["netherlands"] };
    if (/\b(bel_|belgium|pro league)\b/.test(loc)) return { key: "belgium", meta: COUNTRY_META["belgium"] };
    if (/\b(esp_|spain|la liga)\b/.test(loc)) return { key: "spain", meta: COUNTRY_META["spain"] };
    if (/\b(ita_|italy|serie a)\b/.test(loc)) return { key: "italy", meta: COUNTRY_META["italy"] };
    if (/\b(usa_|mls|nwsl|united states|us\b)\b/.test(loc)) return { key: "united states", meta: COUNTRY_META["united states"] };
    if (/\b(swe_|sweden|allsvenskan)\b/.test(loc)) return { key: "sweden", meta: COUNTRY_META["sweden"] };
    if (/\b(den_|denmark|superliga)\b/.test(loc)) return { key: "denmark", meta: COUNTRY_META["denmark"] };
    if (/\b(sui_|switzerland)\b/.test(loc)) return { key: "switzerland", meta: COUNTRY_META["switzerland"] };
    if (/\b(por_|portugal)\b/.test(loc)) return { key: "portugal", meta: COUNTRY_META["portugal"] };
    if (/\b(bra_|brazil)\b/.test(loc)) return { key: "brazil", meta: COUNTRY_META["brazil"] };
    if (/\b(jpn_|japan)\b/.test(loc)) return { key: "japan", meta: COUNTRY_META["japan"] };
    const latN = Number(opp.lat), lonN = Number(opp.lon != null ? opp.lon : opp.lng);
    if (Number.isFinite(latN) && Number.isFinite(lonN) && latN >= 49.8 && latN <= 60.9 && lonN >= -8.2 && lonN <= 1.8 && !(latN < 51.2 && lonN > 1.4)) {
      return { key: "united kingdom", meta: COUNTRY_META["united kingdom"] };
    }
    return { key: "other", meta: { rtw: "OTHER", effTax: 0.27, defaultCostGbp: 1400, currency: "GBP", bandGbp: 32000 } };
  }

  function inferMonthlyLivingGbp(opp, countryMeta) {
    const hay = (String(opp.location || "") + " " + String(opp.org || "") + " " + String(opp.title || "")).toLowerCase();
    for (const city in CITY_LIVING_GBP) {
      if (hay.includes(city)) return { cost: CITY_LIVING_GBP[city], matchedCity: city };
    }
    return { cost: countryMeta.defaultCostGbp, matchedCity: "" };
  }

  function computeNetSurplus(opp) {
    const jd = getStructured(opp);
    const { meta: cMeta } = inferCountryMeta(opp);
    const living = inferMonthlyLivingGbp(opp, cMeta);
    const livingGbp = living.cost;

    if (jd.comp_signal === "volunteer_unpaid") {
      return {
        monthlyNetGbp: 0,
        monthlyCostGbp: livingGbp,
        monthlySurplusGbp: -livingGbp,
        annualGrossGbp: 0,
        basis: "Unpaid / Volunteer",
        isPosted: false,
        status: "negative",
        shortLabel: "Unpaid",
        detailNote: "Volunteer / expenses-only role -- requires external income or local proximity."
      };
    }

    if (jd.comp_signal === "match_fee" || jd.comp_signal === "casual_part_time") {
      return {
        monthlyNetGbp: null,
        monthlyCostGbp: livingGbp,
        monthlySurplusGbp: null,
        annualGrossGbp: null,
        basis: jd.salary_raw ? ("Casual (" + jd.salary_raw + ")") : "Casual / Part-Time",
        isPosted: Boolean(jd.salary_raw),
        status: "tight",
        shortLabel: jd.salary_raw ? ("Casual " + jd.salary_raw) : "Casual / P-T",
        detailNote: "Part-time or per-match fee -- best suited within local commute radius rather than full relocation."
      };
    }

    let annualGrossGbp = null;
    let basis = "League Band Est.";
    let isPosted = false;

    if (jd.salary_annual_min != null && jd.salary_currency) {
      const fx = FX_TO_GBP[String(jd.salary_currency).toUpperCase()] || 0.85;
      const midNative = jd.salary_annual_max != null
        ? (Number(jd.salary_annual_min) + Number(jd.salary_annual_max)) / 2
        : Number(jd.salary_annual_min);
      annualGrossGbp = Math.round(midNative * fx);
      basis = "Posted JD (" + (jd.salary_raw || (jd.salary_currency + " " + jd.salary_min)) + ")";
      isPosted = true;
    } else {
      let base = cMeta.bandGbp;
      const tLow = String(opp.title || "").toLowerCase();
      const cat = String(opp.org_category || "").toLowerCase();
      if (cat === "data_vendor" || cat === "agency") base *= 1.18;
      if (/\b(head of|director|lead|principal|senior)\b/.test(tLow)) base *= 1.48;
      else if (/\b(data scientist|data engineer|machine learning|computer vision)\b/.test(tLow)) base *= 1.32;
      else if (jd.comp_signal === "intern_or_stipend" || /\b(intern|werkstudent|placement|stage)\b/.test(tLow)) base *= 0.56;
      else if (/\b(academy|youth|u14|u16|u18|junior|assistant)\b/.test(tLow)) base *= 0.78;
      annualGrossGbp = Math.round(base);
      basis = jd.comp_signal === "intern_or_stipend" ? "Intern Band Est." : "League Band Est.";
    }

    let effTax = cMeta.effTax;
    if (annualGrossGbp < 24000) effTax = Math.max(0.11, effTax - 0.09);
    else if (annualGrossGbp > 65000) effTax = Math.min(0.45, effTax + 0.06);

    const monthlyNetGbp = Math.round((annualGrossGbp * (1 - effTax)) / 12);
    const monthlySurplusGbp = monthlyNetGbp - livingGbp;

    let status = "tight";
    if (monthlySurplusGbp >= 750) status = "strong";
    else if (monthlySurplusGbp >= 150) status = "viable";
    else if (monthlySurplusGbp < -150) status = "negative";

    const sign = monthlySurplusGbp >= 0 ? "+" : "-";
    const shortLabel = sign + "\u00a3" + Math.abs(monthlySurplusGbp).toLocaleString() + "/mo" + (isPosted ? " \u00b7 JD" : " \u00b7 Est");

    return {
      monthlyNetGbp,
      monthlyCostGbp: livingGbp,
      monthlySurplusGbp,
      annualGrossGbp,
      basis,
      isPosted,
      status,
      shortLabel,
      detailNote:
        "Est. \u00a3" + monthlyNetGbp.toLocaleString() + "/mo net (" + Math.round(effTax * 100) + "% eff. tax) minus \u00a3" +
        livingGbp.toLocaleString() + "/mo 1-bed living" + (living.matchedCity ? " (" + living.matchedCity + ")" : "") + "."
    };
  }

  function evaluateHardGates(opp, gatesOverride) {
    const g = gatesOverride || state.gates;
    const jd = getStructured(opp);
    const { meta: cMeta } = inferCountryMeta(opp);
    const reasons = [];

    const rtwMatch = (g.rtwRegion === "GLOBAL") || (cMeta.rtw === g.rtwRegion);
    if (g.visaGate === "exclude_no_sponsor" && jd.visa_friction === "no_sponsorship" && !rtwMatch) {
      reasons.push("No visa sponsorship outside " + g.rtwRegion);
    } else if (g.visaGate === "sponsor_only") {
      if (!rtwMatch && jd.visa_friction !== "sponsorship_available") {
        reasons.push("Sponsorship not stated for non-" + g.rtwRegion + " role");
      }
    } else if (g.visaGate === "rtw_compatible") {
      if (!rtwMatch && (jd.visa_friction === "no_sponsorship" || jd.visa_friction === "right_to_work_required" || jd.visa_friction === "local_only_likely")) {
        reasons.push("Requires local right-to-work (" + cMeta.rtw + ")");
      }
    }

    if (g.paidGate === "exclude_unpaid" && jd.comp_signal === "volunteer_unpaid") {
      reasons.push("Unpaid / volunteer role");
    } else if (g.paidGate === "paid_ft_only") {
      if (jd.comp_signal === "volunteer_unpaid" || jd.comp_signal === "casual_part_time" || jd.comp_signal === "match_fee" || jd.comp_signal === "intern_or_stipend") {
        reasons.push("Not a paid full-time role (" + jd.comp_signal + ")");
      }
    } else if (g.paidGate === "intern_only" && jd.comp_signal !== "intern_or_stipend") {
      reasons.push("Not an internship/placement");
    } else if (g.paidGate === "casual_only" && jd.comp_signal !== "casual_part_time" && jd.comp_signal !== "match_fee") {
      reasons.push("Not casual/part-time");
    }

    const reqLangs = jd.languages_required || [];
    const nonEnReq = reqLangs.filter((l) => String(l).toLowerCase() !== "english");
    if (g.langGate === "no_non_en_req" && nonEnReq.length > 0) {
      reasons.push("Requires " + nonEnReq.join(", "));
    } else if (g.langGate === "english_ok") {
      const mentionsEn = reqLangs.some((l) => String(l).toLowerCase() === "english");
      if (nonEnReq.length > 0 && !mentionsEn) {
        reasons.push("Non-English only (" + nonEnReq.join(", ") + ")");
      }
    } else if (String(g.langGate || "").startsWith("lang:")) {
      const targetLang = String(g.langGate).slice(5).toLowerCase();
      const allMentioned = reqLangs.concat(jd.languages_preferred || []).map((x) => String(x).toLowerCase());
      if (!allMentioned.includes(targetLang)) {
        reasons.push("Does not mention " + String(g.langGate).slice(5));
      }
    }

    if (g.logisticsGate === "no_driving" && jd.driving_required) {
      reasons.push("Driving licence/car required");
    } else if (g.logisticsGate === "no_dbs" && jd.safeguarding_dbs_required) {
      reasons.push("DBS/Safeguarding check required");
    } else if (g.logisticsGate === "neither" && (jd.driving_required || jd.safeguarding_dbs_required)) {
      reasons.push("Driving or DBS required");
    }

    const confRank = { low: 1, medium: 2, high: 3 };
    const roleRank = confRank[jd.jd_confidence] || 1;
    if (g.minConfidence === "medium" && roleRank < 2) {
      reasons.push("JD confidence below Medium");
    } else if (g.minConfidence === "high" && roleRank < 3) {
      reasons.push("JD confidence below High");
    }

    return { pass: reasons.length === 0, reasons, rtwMatch };
  }

  function hasActiveGates() {
    const g = state.gates;
    return (
      g.visaGate !== "all" ||
      g.paidGate !== "all" ||
      g.langGate !== "all" ||
      g.logisticsGate !== "all" ||
      g.minConfidence !== "all"
    );
  }

  function indexOpportunities(items) {
    if (!Array.isArray(items) || !items.length) return;
    state.oppsList = items;
    state.oppsById.clear();
    state.oppsByUrl.clear();
    state.oppsByKey.clear();

    for (const o of items) {
      if (!o || typeof o !== "object") continue;
      if (o.id != null) state.oppsById.set(String(o.id), o);
      const u = String(o.url || o.apply_url || "").trim();
      if (u) state.oppsByUrl.set(u, o);
      const k = normKey(o.org || o.club, o.title);
      if (k) state.oppsByKey.set(k, o);
    }
    scheduleRefresh(40);
  }

  function interceptFetch() {
    if (!window.fetch || window.fetch.__gsrSuitWrapped) return;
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
    wrapped.__gsrSuitWrapped = true;
    window.fetch = wrapped;
  }

  function resolveOppFromElement(el) {
    if (!el) return null;
    const cached = state.cardIndex.get(el);
    if (cached) return cached;

    const idAttr = el.getAttribute("data-id") || el.getAttribute("data-opp-id") || el.getAttribute("data-opportunity-id");
    if (idAttr && state.oppsById.has(idAttr)) {
      const hit = state.oppsById.get(idAttr);
      state.cardIndex.set(el, hit);
      return hit;
    }

    const links = el.querySelectorAll("a[href]");
    for (const a of links) {
      const href = String(a.getAttribute("href") || "").trim();
      if (href && state.oppsByUrl.has(href)) {
        const hit = state.oppsByUrl.get(href);
        state.cardIndex.set(el, hit);
        return hit;
      }
    }

    const text = (el.textContent || "").toLowerCase();
    if (text.length >= 6) {
      for (const o of state.oppsList) {
        const title = String(o.title || "").trim().toLowerCase();
        const org = String(o.org || o.club || "").trim().toLowerCase();
        if (title.length >= 5 && text.includes(title) && (!org || text.includes(org))) {
          state.cardIndex.set(el, o);
          return o;
        }
      }
    }
    return null;
  }

  function confidenceBadgeMeta(conf) {
    if (conf === "high") return { cls: "high", label: "HIGH JD" };
    if (conf === "medium") return { cls: "med", label: "MED JD" };
    return { cls: "low", label: "LOW JD" };
  }

  function visaBadgeMeta(vf, rtwMatch) {
    if (vf === "sponsorship_available") return { cls: "ok", label: "Sponsor OK" };
    if (vf === "no_sponsorship") return { cls: rtwMatch ? "neutral" : "warn", label: rtwMatch ? "Domestic OK (No Spon.)" : "No Sponsorship" };
    if (vf === "right_to_work_required") return { cls: rtwMatch ? "neutral" : "warn", label: rtwMatch ? "RTW Match" : "RTW Required" };
    if (vf === "local_only_likely") return { cls: rtwMatch ? "neutral" : "warn", label: "Local Only" };
    return { cls: "muted", label: "Visa Unspecified" };
  }

  function buildCardStripHtml(opp) {
    const jd = getStructured(opp);
    const surplus = computeNetSurplus(opp);
    const gate = evaluateHardGates(opp);
    const conf = confidenceBadgeMeta(jd.jd_confidence);
    const visa = visaBadgeMeta(jd.visa_friction, gate.rtwMatch);

    const pills = [];
    pills.push(
      '<span class="gsr-sb-pill gsr-conf-' + conf.cls + '" title="JD Extraction Confidence: ' +
      escHtml(jd.jd_confidence.toUpperCase()) + " (" + jd.jd_char_count + " chars, " + jd.jd_signal_families +
      ' signal families)">' + conf.label + "</span>"
    );
    pills.push(
      '<span class="gsr-sb-pill gsr-surplus-' + surplus.status + '" title="' + escHtml(surplus.detailNote) + '">' +
      escHtml(surplus.shortLabel) + "</span>"
    );
    if (jd.visa_friction !== "unspecified") {
      pills.push('<span class="gsr-sb-pill gsr-visa-' + visa.cls + '">' + escHtml(visa.label) + "</span>");
    }
    if (opp.source_type === "ecosystem_tier2") {
      const catLbl = opp.org_category === "agency" ? "Agency" : (opp.org_category === "federation" ? "Federation" : "Data Vendor");
      pills.push('<span class="gsr-sb-pill gsr-tier2">' + escHtml(catLbl) + "</span>");
    }
    if (jd.driving_required) pills.push('<span class="gsr-sb-pill gsr-log">Driving</span>');
    if (jd.safeguarding_dbs_required) pills.push('<span class="gsr-sb-pill gsr-log">DBS</span>');
    if (jd.badges_required.length) {
      pills.push('<span class="gsr-sb-pill gsr-badge">' + escHtml(jd.badges_required[0]) + "</span>");
    }

    return '<div class="gsr-suit-strip">' + pills.slice(0, 3).join("") + "</div>";
  }

  function buildPopupSuitabilityHtml(opp) {
    const jd = getStructured(opp);
    const surplus = computeNetSurplus(opp);
    const gate = evaluateHardGates(opp);
    const conf = confidenceBadgeMeta(jd.jd_confidence);
    const visa = visaBadgeMeta(jd.visa_friction, gate.rtwMatch);

    const netTxt = surplus.monthlyNetGbp != null ? ("\u00a3" + surplus.monthlyNetGbp.toLocaleString()) : "Variable";
    const costTxt = "\u00a3" + surplus.monthlyCostGbp.toLocaleString();
    const surpTxt = surplus.monthlySurplusGbp != null
      ? ((surplus.monthlySurplusGbp >= 0 ? "+" : "-") + "\u00a3" + Math.abs(surplus.monthlySurplusGbp).toLocaleString())
      : surplus.shortLabel;

    const rows = [];
    if (jd.tools_required.length || jd.tools_nice_to_have.length) {
      const reqChips = jd.tools_required.slice(0, 7).map((t) => '<span class="gsr-pop-chip req">' + escHtml(t) + "</span>").join("");
      const niceChips = jd.tools_nice_to_have.slice(0, 4).map((t) => '<span class="gsr-pop-chip nice">+' + escHtml(t) + "</span>").join("");
      rows.push('<div class="gsr-pop-row"><span class="k">Stack</span><div class="v">' + reqChips + niceChips + "</div></div>");
    }
    if (jd.languages_required.length || jd.languages_preferred.length) {
      const lReq = jd.languages_required.map((l) => '<span class="gsr-pop-chip lang">' + escHtml(l) + "</span>").join("");
      const lPref = jd.languages_preferred.map((l) => '<span class="gsr-pop-chip nice">' + escHtml(l) + " (pref)</span>").join("");
      rows.push('<div class="gsr-pop-row"><span class="k">Languages</span><div class="v">' + lReq + lPref + "</div></div>");
    }
    if (jd.badges_required.length || jd.degrees_mentioned.length) {
      const bChips = jd.badges_required.concat(jd.degrees_mentioned)
        .map((b) => '<span class="gsr-pop-chip badge">' + escHtml(b) + "</span>").join("");
      rows.push('<div class="gsr-pop-row"><span class="k">Credentials</span><div class="v">' + bChips + "</div></div>");
    }
    if (jd.driving_required || jd.safeguarding_dbs_required || jd.visa_signals.length) {
      const logItems = [];
      if (jd.driving_required) logItems.push('<span class="gsr-pop-chip warn">Driving Licence / Car</span>');
      if (jd.safeguarding_dbs_required) logItems.push('<span class="gsr-pop-chip warn">Enhanced DBS / Safeguarding</span>');
      if (jd.visa_signals.length) logItems.push('<span class="gsr-pop-chip muted">' + escHtml(jd.visa_signals[0]) + "</span>");
      rows.push('<div class="gsr-pop-row"><span class="k">Hard Gates</span><div class="v">' + logItems.join("") + "</div></div>");
    }

    const gateAlert = !gate.pass
      ? '<div class="gsr-pop-gate-fail">Blocked by active gate: ' + escHtml(gate.reasons.join(" \u00b7 ")) + "</div>"
      : "";

    return (
      '<div class="gsr-popup-suit">' +
        '<div class="gsr-pop-head">' +
          '<span class="gsr-pop-title">JD Suitability &amp; Net Surplus</span>' +
          '<div class="gsr-pop-badges">' +
            '<span class="gsr-sb-pill gsr-conf-' + conf.cls + '" title="Source: ' + escHtml(jd.jd_source) + " (" + jd.jd_char_count + ' chars)">' + conf.label + "</span>" +
            '<span class="gsr-sb-pill gsr-visa-' + visa.cls + '">' + escHtml(visa.label) + "</span>" +
          "</div>" +
        "</div>" +
        gateAlert +
        '<div class="gsr-surplus-grid">' +
          '<div class="gsr-sg-cell"><span class="lbl">Est. Net / mo</span><span class="val">' + escHtml(netTxt) + "</span></div>" +
          '<div class="gsr-sg-cell"><span class="lbl">1-Bed + Living</span><span class="val">' + escHtml(costTxt) + "</span></div>" +
          '<div class="gsr-sg-cell gsr-sg-' + surplus.status + '"><span class="lbl">Net Surplus</span><span class="val">' + escHtml(surpTxt) + "</span></div>" +
        "</div>" +
        '<div class="gsr-surplus-basis">' + escHtml(surplus.basis) + " \u00b7 " + escHtml(surplus.detailNote) + "</div>" +
        (rows.length ? '<div class="gsr-pop-meta">' + rows.join("") + "</div>" : "") +
      "</div>"
    );
  }

  function injectStyles() {
    if (document.getElementById("gsrSuitabilityStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrSuitabilityStyles";
    style.textContent = `
      /* GSR_POPUP_POLISH_V2 */
      .leaflet-popup-content-wrapper {
        background: var(--gsr-bg-modal, #0d0d14) !important;
        color: var(--gsr-text-primary, #e2e8f0) !important;
        border: 1px solid var(--gsr-border-strong, rgba(124, 58, 237, 0.55)) !important;
        border-radius: 12px !important;
        box-shadow: 0 18px 44px rgba(0, 0, 0, 0.78) !important;
      }
      .leaflet-popup-tip {
        background: var(--gsr-bg-modal, #0d0d14) !important;
        border: 1px solid var(--gsr-border-strong, rgba(124, 58, 237, 0.45)) !important;
      }
      .leaflet-popup-close-button { color: var(--gsr-text-muted, #94a3b8) !important; }
      .leaflet-popup-close-button:hover { color: var(--gsr-text-primary, #ffffff) !important; }
      .leaflet-popup-content {
        color: var(--gsr-text-primary, #e2e8f0) !important;
        max-height: min(62vh, 430px) !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
        margin: 11px 13px !important;
        padding-right: 4px !important;
        scrollbar-width: thin;
      }
      .leaflet-popup-content a { color: var(--gsr-accent, #c4b5fd); }
      #gsrHardGatesPanel {
        width: calc(100% - 20px); box-sizing: border-box; flex: 0 0 auto;
        margin: 8px 10px; padding: 9px 10px; border-radius: 10px;
        background: rgba(124, 58, 237, 0.08); border: 1px solid rgba(124, 58, 237, 0.34);
        color: #e2e8f0; font-size: 11px;
      }
      .gsr-hg-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; cursor: pointer; user-select: none; }
      .gsr-hg-title { font-weight: 800; font-size: 11.5px; color: #f8fafc; display: flex; align-items: center; gap: 6px; }
      .gsr-hg-count {
        font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 999px;
        background: rgba(52, 211, 153, 0.16); color: #34d399; border: 1px solid rgba(52, 211, 153, 0.35);
      }
      .gsr-hg-count.filtered { background: rgba(124, 58, 237, 0.28); color: #ddd6fe; border-color: #7c3aed; }
      .gsr-hg-body { margin-top: 8px; display: flex; flex-direction: column; gap: 7px; }
      #gsrHardGatesPanel.collapsed .gsr-hg-body { display: none; }
      .gsr-hg-row { display: flex; flex-direction: column; gap: 4px; }
      .gsr-hg-lbl { font-size: 10px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.04em; display: flex; justify-content: space-between; }
      .gsr-hg-chips { display: flex; flex-wrap: wrap; gap: 4px; }
      .gsr-gate-btn {
        background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.14);
        color: #cbd5e1; border-radius: 999px; padding: 3px 8px; font-size: 10.5px;
        font-weight: 700; cursor: pointer; line-height: 1.25;
      }
      .gsr-gate-btn:hover { border-color: rgba(167, 139, 250, 0.65); color: #fff; }
      .gsr-gate-btn.active { background: #7c3aed; border-color: #a78bfa; color: #fff; }
      .gsr-hg-select {
        background: #0d0d14; color: #f8fafc; border: 1px solid rgba(255,255,255,0.18);
        border-radius: 6px; padding: 3px 6px; font-size: 10.5px; font-weight: 700;
      }
      .gsr-hg-foot { display: flex; align-items: center; justify-content: space-between; padding-top: 4px; border-top: 1px solid rgba(255,255,255,0.08); }
      .gsr-hg-reset {
        background: transparent; border: 1px solid rgba(248,113,113,0.45); color: #fca5a5;
        border-radius: 6px; padding: 2px 7px; font-size: 10px; font-weight: 700; cursor: pointer;
      }

      .gsr-suit-strip { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; padding-top: 5px; border-top: 1px dashed rgba(255,255,255,0.09); }
      .gsr-sb-pill {
        display: inline-flex; align-items: center; padding: 1.5px 6px; border-radius: 999px;
        font-size: 9.5px; font-weight: 800; letter-spacing: 0.02em; line-height: 1.35;
      }
      .gsr-conf-high { background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid rgba(52,211,153,0.45); }
      .gsr-conf-med  { background: rgba(245,158,11,0.16); color: #fbbf24; border: 1px solid rgba(251,191,36,0.4); }
      .gsr-conf-low  { background: rgba(148,163,184,0.14); color: #94a3b8; border: 1px solid rgba(148,163,184,0.3); }

      .gsr-surplus-strong   { background: rgba(16,185,129,0.2); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.45); }
      .gsr-surplus-viable   { background: rgba(34,211,238,0.16); color: #67e8f9; border: 1px solid rgba(34,211,238,0.4); }
      .gsr-surplus-tight    { background: rgba(245,158,11,0.16); color: #fcd34d; border: 1px solid rgba(245,158,11,0.4); }
      .gsr-surplus-negative { background: rgba(248,113,113,0.18); color: #fca5a5; border: 1px solid rgba(248,113,113,0.42); }

      .gsr-visa-ok      { background: rgba(16,185,129,0.18); color: #34d399; border: 1px solid rgba(16,185,129,0.4); }
      .gsr-visa-warn    { background: rgba(248,113,113,0.16); color: #fca5a5; border: 1px solid rgba(248,113,113,0.4); }
      .gsr-visa-neutral { background: rgba(56,189,248,0.14); color: #7dd3fc; border: 1px solid rgba(56,189,248,0.32); }
      .gsr-visa-muted   { background: rgba(148,163,184,0.12); color: #94a3b8; border: 1px solid rgba(148,163,184,0.25); }
      .gsr-tier2        { background: rgba(124,58,237,0.24); color: #ddd6fe; border: 1px solid rgba(167,139,250,0.45); }
      .gsr-log          { background: rgba(251,146,60,0.15); color: #fdba74; border: 1px solid rgba(251,146,60,0.35); }
      .gsr-badge        { background: rgba(192,132,252,0.16); color: #e9d5ff; border: 1px solid rgba(192,132,252,0.38); }

      [data-gsr-gate-hidden="1"] { display: none !important; }

      .gsr-popup-suit {
        margin-top: 9px; padding: 8px 9px; border-radius: 9px;
        background: rgba(13, 13, 22, 0.92); border: 1px solid rgba(124, 58, 237, 0.42);
        color: #e2e8f0; font-size: 11px;
      }
      .gsr-pop-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
      .gsr-pop-title { font-weight: 800; font-size: 11px; color: #f8fafc; }
      .gsr-pop-badges { display: flex; gap: 4px; flex-wrap: wrap; }
      .gsr-pop-gate-fail {
        margin-bottom: 6px; padding: 4px 7px; border-radius: 6px;
        background: rgba(248,113,113,0.16); border: 1px solid rgba(248,113,113,0.45);
        color: #fecaca; font-size: 10px; font-weight: 700;
      }
      .gsr-surplus-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-bottom: 5px; }
      .gsr-sg-cell {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 7px; padding: 4px 6px; display: flex; flex-direction: column;
      }
      .gsr-sg-cell .lbl { font-size: 9px; color: #94a3b8; font-weight: 700; }
      .gsr-sg-cell .val { font-size: 11.5px; font-weight: 800; color: #f8fafc; }
      .gsr-sg-strong .val   { color: #34d399; }
      .gsr-sg-viable .val   { color: #22d3ee; }
      .gsr-sg-tight .val    { color: #fbbf24; }
      .gsr-sg-negative .val { color: #f87171; }
      .gsr-surplus-basis { font-size: 9.5px; color: #94a3b8; line-height: 1.3; margin-bottom: 6px; }
      .gsr-pop-meta { display: flex; flex-direction: column; gap: 4px; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 6px; }
      .gsr-pop-row { display: flex; align-items: flex-start; gap: 6px; }
      .gsr-pop-row .k { min-width: 64px; font-size: 9.5px; font-weight: 700; color: #94a3b8; padding-top: 2px; }
      .gsr-pop-row .v { display: flex; flex-wrap: wrap; gap: 3px; flex: 1; }
      .gsr-pop-chip { padding: 1.5px 6px; border-radius: 5px; font-size: 9.5px; font-weight: 700; }
      .gsr-pop-chip.req   { background: rgba(124,58,237,0.25); color: #e9d5ff; border: 1px solid rgba(167,139,250,0.4); }
      .gsr-pop-chip.nice  { background: rgba(255,255,255,0.06); color: #cbd5e1; border: 1px solid rgba(255,255,255,0.14); }
      .gsr-pop-chip.lang  { background: rgba(34,211,238,0.16); color: #a5f3fc; border: 1px solid rgba(34,211,238,0.35); }
      .gsr-pop-chip.badge { background: rgba(16,185,129,0.16); color: #a7f3d0; border: 1px solid rgba(16,185,129,0.38); }
      .gsr-pop-chip.warn  { background: rgba(251,146,60,0.16); color: #fed7aa; border: 1px solid rgba(251,146,60,0.38); }
      .gsr-pop-chip.muted { background: rgba(148,163,184,0.14); color: #cbd5e1; }

      @media (max-width: 900px) {
        .gsr-gate-btn { min-height: 28px; padding: 4px 9px; font-size: 11px; }
      }
    `;
    document.head.appendChild(style);
  }

  function renderHardGatesPanel() {
    const sb = document.getElementById("sidebar");
    if (!sb) return;

    let panel = document.getElementById("gsrHardGatesPanel");
    if (!panel) {
      panel = document.createElement("section");
      panel.id = "gsrHardGatesPanel";
      panel.setAttribute("aria-label", "Hard-Gate Eligibility Filters");

      const rc = document.getElementById("resultCount");
      let anchor = rc;
      while (anchor && anchor.parentNode && anchor.parentNode !== sb) {
        anchor = anchor.parentNode;
      }
      if (anchor && anchor.parentNode === sb) sb.insertBefore(panel, anchor);
      else sb.insertBefore(panel, sb.firstChild);
    }

    const g = state.gates;
    panel.classList.toggle("collapsed", Boolean(g.panelCollapsed));

    const chip = (group, val, label) => {
      const act = g[group] === val ? " active" : "";
      return '<button type="button" class="gsr-gate-btn' + act + '" data-gate-group="' + group + '" data-gate-val="' + escHtml(val) + '">' + escHtml(label) + "</button>";
    };

    panel.innerHTML =
      '<div class="gsr-hg-head" id="gsrHgHead">' +
        '<button type="button" class="gsr-hg-title" id="gsrHgToggle" style="background:none;border:0;padding:0;cursor:pointer;text-align:left">Hard-Gate Eligibility <span style="color:#a78bfa;font-size:10px">' + (g.panelCollapsed ? "\u25b8" : "\u25be") + "</span></button>" +
        '<div class="gsr-hg-right" id="gsrHgRight" style="display:flex;align-items:center;gap:5px;flex-shrink:0">' +
          '<span class="gsr-hg-count' + (hasActiveGates() ? " filtered" : "") + '" id="gsrHgPassCount">Checking...</span>' +
        "</div>" +
      "</div>" +
      '<div class="gsr-hg-body">' +
        '<div class="gsr-hg-row">' +
          '<div class="gsr-hg-lbl"><span>Visa &amp; Work Auth</span>' +
            '<select class="gsr-hg-select" id="gsrRtwSelect" title="Your Right-to-Work Region">' +
              '<option value="UK"' + (g.rtwRegion === "UK" ? " selected" : "") + ">RTW: UK</option>" +
              '<option value="EU"' + (g.rtwRegion === "EU" ? " selected" : "") + ">RTW: EU/EEA</option>" +
              '<option value="US_CA"' + (g.rtwRegion === "US_CA" ? " selected" : "") + ">RTW: US/CA</option>" +
              '<option value="GLOBAL"' + (g.rtwRegion === "GLOBAL" ? " selected" : "") + ">RTW: Any</option>" +
            "</select>" +
          "</div>" +
          '<div class="gsr-hg-chips">' +
            chip("visaGate", "all", "All") +
            chip("visaGate", "rtw_compatible", "RTW / Viable") +
            chip("visaGate", "exclude_no_sponsor", "Hide No-Sponsor") +
            chip("visaGate", "sponsor_only", "Sponsor / Domestic") +
          "</div>" +
        "</div>" +
        '<div class="gsr-hg-row">' +
          '<div class="gsr-hg-lbl"><span>Driving / DBS &amp; Confidence</span></div>' +
          '<div class="gsr-hg-chips">' +
            chip("logisticsGate", "all", "Any Logistics") +
            chip("logisticsGate", "no_driving", "No Driving Req") +
            chip("logisticsGate", "no_dbs", "No DBS Req") +
            chip("logisticsGate", "neither", "Neither") +
          "</div>" +
          '<div class="gsr-hg-chips" style="margin-top:2px">' +
            chip("minConfidence", "all", "All Confidence") +
            chip("minConfidence", "medium", "Med+ JD") +
            chip("minConfidence", "high", "High JD Only") +
          "</div>" +
        "</div>" +
        '<div class="gsr-hg-foot">' +
          '<span style="font-size:10px;color:#94a3b8" id="gsrHgNote">Synced with Paid/Vol/Int & English Only</span>' +
          '<button type="button" class="gsr-hg-reset" id="gsrHgResetBtn">Reset Gates</button>' +
        "</div>" +
      "</div>";

    const toggleEl = document.getElementById("gsrHgToggle");
    if (toggleEl) {
      toggleEl.addEventListener("click", () => {
        state.gates.panelCollapsed = !state.gates.panelCollapsed;
        saveGates();
        bindCoreControlsSync();
    renderHardGatesPanel();
        updatePassCounter();
      });
    }

    const rtwSel = document.getElementById("gsrRtwSelect");
    if (rtwSel) {
      rtwSel.addEventListener("change", (ev) => {
        state.gates.rtwRegion = ev.target.value;
        saveGates();
        applyAll();
      });
    }

    panel.querySelectorAll(".gsr-gate-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const grp = btn.getAttribute("data-gate-group");
        const val = btn.getAttribute("data-gate-val");
        if (grp && val != null) {
          state.gates[grp] = val;
          saveGates();
          renderHardGatesPanel();
          applyAll();
        }
      });
    });

    const resetBtn = document.getElementById("gsrHgResetBtn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        const keepRtw = state.gates.rtwRegion;
        state.gates = Object.assign({}, DEFAULT_GATES, { rtwRegion: keepRtw });
        saveGates();
        renderHardGatesPanel();
        applyAll();
      });
    }
  }

  function findSidebarCards() {
    const sb = document.getElementById("sidebar");
    if (!sb) return [];
    const selectors = [
      ".opp-card", ".role-card", ".job-card", ".card[data-id]", ".list-item",
      "#oppList > div", "#roleList > div", "#resultsList > div", "#list > div"
    ];
    for (const sel of selectors) {
      const found = sb.querySelectorAll(sel);
      if (found && found.length > 0) return Array.from(found);
    }
    return [];
  }

  function applyToSidebarCards() {
    const cards = findSidebarCards();
    let passedVisible = 0;
    let totalMatched = 0;

    for (const card of cards) {
      if (card.closest("#gsrHardGatesPanel")) continue;
      const opp = resolveOppFromElement(card);
      if (!opp) continue;
      totalMatched++;

      const gate = evaluateHardGates(opp);
      card.setAttribute("data-gsr-gate-hidden", gate.pass ? "0" : "1");
      if (gate.pass) passedVisible++;

      const existingStrip = card.querySelector(".gsr-suit-strip");
      const newHtml = buildCardStripHtml(opp);
      if (!existingStrip) {
        card.insertAdjacentHTML("beforeend", newHtml);
      } else if (existingStrip.outerHTML !== newHtml) {
        existingStrip.outerHTML = newHtml;
      }
    }

    updatePassCounter(passedVisible, totalMatched);
  }

  function updatePassCounter(passedCards, totalCards) {
    const el = document.getElementById("gsrHgPassCount");
    if (!el) return;
    if (state.oppsList.length > 0) {
      let passN = 0;
      for (const o of state.oppsList) {
        if (evaluateHardGates(o).pass) passN++;
      }
      el.textContent = passN + " / " + state.oppsList.length + " eligible";
      el.classList.toggle("filtered", hasActiveGates());
      const rc = document.getElementById("resultCount");
      if (rc && totalCards > 0) {
        if (!rc.dataset.gsrCoreText || !String(rc.textContent || "").includes("gated")) {
          rc.dataset.gsrCoreText = String(rc.textContent || "").trim();
        }
        if (hasActiveGates()) {
          const hiddenN = Math.max(0, totalCards - passedCards);
          rc.textContent = "Showing " + passedCards + " of " + totalCards + " roles (" + hiddenN + " gated)";
        } else if (rc.dataset.gsrCoreText) {
          rc.textContent = rc.dataset.gsrCoreText;
        }
      }
    } else if (totalCards > 0) {
      el.textContent = passedCards + " / " + totalCards + " eligible";
    } else {
      el.textContent = "Ready";
    }
  }

  function applyToMapMarkers() {
    const map = window.GSR_MAP;
    if (!map || typeof map.eachLayer !== "function") return;

    map.eachLayer((layer) => {
      if (!layer || typeof layer.getLatLng !== "function") return;
      if (typeof layer.setRadius === "function" && layer.options && layer.options.fillOpacity < 0.25 && !layer.getPopup) return;

      let opp = layer.__gsrOpp || (layer.options && layer.options.opp) || null;
      if (!opp && typeof layer.getPopup === "function") {
        const pop = layer.getPopup();
        const content = pop && typeof pop.getContent === "function" ? pop.getContent() : "";
        const txt = typeof content === "string" ? content : (content && content.textContent ? content.textContent : "");
        if (txt) {
          for (const o of state.oppsList) {
            const u = String(o.url || o.apply_url || "").trim();
            if (u && txt.includes(u)) { opp = o; break; }
          }
          if (!opp) {
            const low = txt.toLowerCase();
            for (const o of state.oppsList) {
              const t = String(o.title || "").trim().toLowerCase();
              const org = String(o.org || "").trim().toLowerCase();
              if (t.length >= 5 && low.includes(t) && (!org || low.includes(org))) { opp = o; break; }
            }
          }
          if (opp) layer.__gsrOpp = opp;
        }
      }
      if (!opp) return;

      const pass = evaluateHardGates(opp).pass;
      if (typeof layer.setStyle === "function") {
        if (layer.__gsrOrigOp == null) {
          layer.__gsrOrigOp = {
            opacity: layer.options.opacity != null ? layer.options.opacity : 1,
            fillOpacity: layer.options.fillOpacity != null ? layer.options.fillOpacity : 0.85
          };
        }
        layer.setStyle(pass ? layer.__gsrOrigOp : { opacity: 0.08, fillOpacity: 0.06 });
      } else if (typeof layer.setOpacity === "function") {
        layer.setOpacity(pass ? 1 : 0.12);
      }
      const el = typeof layer.getElement === "function" ? layer.getElement() : null;
      if (el) el.style.pointerEvents = pass ? "" : "none";
    });
  }

  function decorateOpenPopups() {
    document.querySelectorAll(".leaflet-popup-content").forEach((node) => {
      if (node.querySelector(".gsr-popup-suit")) return;
      const opp = resolveOppFromElement(node);
      if (!opp) return;
      const html = buildPopupSuitabilityHtml(opp);
      const wrap = document.createElement("div");
      wrap.innerHTML = html;
      if (wrap.firstElementChild) {
        node.appendChild(wrap.firstElementChild);
      }
    });
  }

  function hookMapEvents() {
    if (state.mapHooked || !window.GSR_MAP || typeof window.GSR_MAP.on !== "function") return;
    state.mapHooked = true;
    window.GSR_MAP.on("popupopen", () => {
      setTimeout(decorateOpenPopups, 60);
    });
  }

  function applyAll() {
    hookMapEvents();
    applyToSidebarCards();
    applyToMapMarkers();
    decorateOpenPopups();
  }

  function scheduleRefresh(delayMs) {
    if (state.refreshTimer) clearTimeout(state.refreshTimer);
    state.refreshTimer = setTimeout(applyAll, delayMs || 80);
  }

  function hydrateFromGlobalState() {
    const st = window.GSR_STATE;
    if (!st || typeof st !== "object") return false;
    const list = st.opportunities || st.allOpportunities || st.rawOpportunities || st.items;
    if (Array.isArray(list) && list.length) {
      indexOpportunities(list);
      return true;
    }
    return false;
  }

  function mount() {
    injectStyles();
    renderHardGatesPanel();
    hydrateFromGlobalState();
    hookMapEvents();

    const sb = document.getElementById("sidebar");
    if (sb && !state.observer && typeof MutationObserver !== "undefined") {
      state.observer = new MutationObserver((mutations) => {
        for (const m of mutations) {
          if (m.target && m.target.closest && m.target.closest("#gsrHardGatesPanel")) continue;
          if (m.target && m.target.classList && m.target.classList.contains("gsr-suit-strip")) continue;
          scheduleRefresh(60);
          break;
        }
      });
      state.observer.observe(sb, { childList: true, subtree: true });
    }

    let polls = 0;
    const bootTimer = setInterval(() => {
      polls++;
      if (!state.oppsList.length) hydrateFromGlobalState();
      hookMapEvents();
      applyAll();
      if ((state.oppsList.length > 0 && state.mapHooked) || polls >= 25) {
        clearInterval(bootTimer);
      }
    }, 350);
  }

  interceptFetch();

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }


  function readCorePaidGate() {
    const sb = document.getElementById("sidebar");
    if (!sb) return null;
    const btns = Array.from(sb.querySelectorAll("button, a")).filter((el) => !el.closest("#gsrHardGatesPanel"));
    for (const b of btns) {
      const cls = (b.className || "").toLowerCase();
      const aria = String(b.getAttribute("aria-pressed") || "").toLowerCase();
      const active = cls.includes("active") || cls.includes("selected") || aria === "true";
      if (!active) continue;
      const t = String(b.textContent || "").trim().toLowerCase();
      if (t.startsWith("vol")) return "exclude_unpaid";
      if (t.startsWith("int")) return "intern_only";
      if (t.startsWith("paid")) return "paid_ft_only";
      if (t.startsWith("all")) return "all";
    }
    return null;
  }

  function readCoreEnglishOnly() {
    const sb = document.getElementById("sidebar");
    if (!sb) return null;
    const cbs = Array.from(sb.querySelectorAll('input[type="checkbox"]')).filter((el) => !el.closest("#gsrHardGatesPanel"));
    for (const cb of cbs) {
      const lbl = ((cb.closest("label") && cb.closest("label").textContent) || cb.getAttribute("aria-label") || cb.id || "").toLowerCase();
      if (lbl.includes("english")) return Boolean(cb.checked);
    }
    return null;
  }

  function bindCoreControlsSync() {
    const sb = document.getElementById("sidebar");
    if (!sb || sb.__gsrCoreSyncBound) return;
    sb.__gsrCoreSyncBound = true;

    sb.addEventListener("click", (ev) => {
      if (ev.target && ev.target.closest && ev.target.closest("#gsrHardGatesPanel")) return;
      const btn = ev.target && ev.target.closest ? ev.target.closest("button, a") : null;
      if (!btn) return;
      const t = String(btn.textContent || "").trim().toLowerCase();
      let mapped = null;
      if (t.startsWith("all")) mapped = "all";
      else if (t.startsWith("paid")) mapped = "paid_ft_only";
      else if (t.startsWith("vol")) mapped = "exclude_unpaid";
      else if (t.startsWith("int")) mapped = "intern_only";
      if (mapped !== null) {
        setTimeout(() => {
          state.gates.paidGate = mapped;
          saveGates();
          applyAll();
        }, 40);
      }
    }, true);

    sb.addEventListener("change", (ev) => {
      const cb = ev.target;
      if (!cb || cb.tagName !== "INPUT" || cb.type !== "checkbox") return;
      if (cb.closest && cb.closest("#gsrHardGatesPanel")) return;
      const lbl = ((cb.closest("label") && cb.closest("label").textContent) || cb.getAttribute("aria-label") || cb.id || "").toLowerCase();
      if (lbl.includes("english")) {
        state.gates.langGate = cb.checked ? "english_ok" : "all";
        saveGates();
        applyAll();
      }
    }, true);

    const corePaid = readCorePaidGate();
    if (corePaid) state.gates.paidGate = corePaid;
    const coreEn = readCoreEnglishOnly();
    if (coreEn !== null) state.gates.langGate = coreEn ? "english_ok" : "all";
  }

  window.GSRSuitability = {
    getGates: () => Object.assign({}, state.gates),
    setGates: (partial) => {
      state.gates = Object.assign({}, state.gates, partial || {});
      saveGates();
      renderHardGatesPanel();
      applyAll();
    },
    evaluateHardGates,
    computeNetSurplus,
    getStructured,
    refresh: applyAll
  };
})();
