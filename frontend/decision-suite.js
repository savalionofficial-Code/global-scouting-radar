/* ============================================================================
 * Global Scouting Radar -- Decision Suite:
 *   1. Multi-Club Ownership (MCO) Network Intelligence (Verified Late 2026)
 *   2. 2026 Football Role-Tier Salary Bands (PFSA 2026 / PSSA 2026) wired
 *      live into window.GSRPPP after-tax & regional COL engine
 *   3. Side-by-Side 3-Role Comparator Drawer with Custom Offer Overrides
 * ============================================================================ */
(function () {
  "use strict";

  const COMPARE_STORAGE_KEY = "gsr_compare_ids_v1";
  const CUSTOM_OFFERS_KEY = "gsr_compare_offers_v1";
  const MAX_COMPARE = 3;

  const MCO_GROUPS = [
    {
      id: "cfg",
      name: "City Football Group",
      short: "CFG",
      color: "#38bdf8",
      flagship: "Manchester City",
      pathway: "Global centralized scouting & data hub; strong internal mobility across 10 clubs.",
      clubs: [
        "manchester city", "new york city", "nycfc", "melbourne city", "girona",
        "palermo", "bahia", "ec bahia", "esporte clube bahia", "troyes", "es troyes",
        "estac troyes", "lommel", "montevideo city", "shenzhen peng"
      ],
      roster: ["Man City", "NYCFC", "Girona", "Bahia", "Melbourne City", "Troyes", "Palermo", "Lommel"]
    },
    {
      id: "redbull",
      name: "Red Bull Global Football",
      short: "Red Bull",
      color: "#f43f5e",
      flagship: "RB Leipzig",
      pathway: "Unified tactical identity & shared scouting pipeline; minority links to Leeds & Paris FC.",
      clubs: [
        "rb leipzig", "red bull leipzig", "new york red bulls", "ny red bulls",
        "red bull bragantino", "rb bragantino", "red bull salzburg", "fc salzburg",
        "rb omiya ardija", "omiya ardija", "leeds united", "paris fc"
      ],
      roster: ["RB Leipzig", "RB Salzburg", "NY Red Bulls", "RB Bragantino", "RB Omiya", "Leeds (min.)", "Paris FC (min.)"]
    },
    {
      id: "blueco",
      name: "BlueCo",
      short: "BlueCo",
      color: "#3b82f6",
      flagship: "Chelsea",
      pathway: "Direct recruitment & coaching bridge between RC Strasbourg and Chelsea.",
      clubs: ["chelsea", "rc strasbourg", "strasbourg"],
      roster: ["Chelsea", "RC Strasbourg Alsace"]
    },
    {
      id: "ineos",
      name: "INEOS Football",
      short: "INEOS",
      color: "#ef4444",
      flagship: "Manchester United",
      pathway: "Shared performance & recruitment methodology across England, France & Switzerland.",
      clubs: ["manchester united", "ogc nice", "nice", "fc lausanne-sport", "lausanne-sport", "lausanne"],
      roster: ["Man United", "OGC Nice", "FC Lausanne-Sport"]
    },
    {
      id: "qsi",
      name: "Qatar Sports Investments",
      short: "QSI",
      color: "#a855f7",
      flagship: "Paris Saint-Germain",
      pathway: "PSG flagship backed by SC Braga (minority) & KAS Eupen (added Dec 2025).",
      clubs: ["paris saint-germain", "psg", "sc braga", "s.c. braga", "braga", "kas eupen", "eupen"],
      roster: ["PSG", "SC Braga (min.)", "KAS Eupen"]
    },
    {
      id: "black_knight",
      name: "Black Knight Football Club",
      short: "Black Knight",
      color: "#f59e0b",
      flagship: "AFC Bournemouth",
      pathway: "Bill Foley network linking Premier League, A-League, Liga Portugal, France & Scotland.",
      clubs: ["bournemouth", "afc bournemouth", "auckland fc", "moreirense", "fc lorient", "lorient", "hibernian"],
      roster: ["AFC Bournemouth", "Auckland FC", "Moreirense", "FC Lorient", "Hibernian (min.)"]
    },
    {
      id: "v_sports",
      name: "V Sports",
      short: "V Sports",
      color: "#ec4899",
      flagship: "Aston Villa",
      pathway: "Expanding Villa-led network with Vit\u00f3ria SC, Real Uni\u00f3n & FC Annecy (added 2026).",
      clubs: ["aston villa", "vitoria sc", "vitoria de guimaraes", "vitoria guimaraes", "real union", "fc annecy"],
      roster: ["Aston Villa", "Vit\u00f3ria SC", "Real Uni\u00f3n", "FC Annecy"]
    },
    {
      id: "blitzer_gfh",
      name: "Global Football Holdings (Blitzer)",
      short: "Blitzer GFH",
      color: "#14b8a6",
      flagship: "Crystal Palace (stake)",
      pathway: "Broad European & MLS network with strong data-scouting & loan exchange routes.",
      clubs: [
        "crystal palace", "brondby", "estoril", "gd estoril",
        "fc augsburg", "augsburg", "real salt lake", "beveren", "ado den haag", "alcorcon"
      ],
      roster: ["Crystal Palace", "Br\u00f8ndby IF", "GD Estoril", "FC Augsburg", "Real Salt Lake"]
    },
    {
      id: "bloom",
      name: "Tony Bloom / Starlizard Network",
      short: "Bloom / Starlizard",
      color: "#10b981",
      flagship: "Brighton & Hove Albion",
      pathway: "Elite quantitative scouting ecosystem; direct exposure to Starlizard analytics standards.",
      clubs: [
        "brighton", "union saint-gilloise", "union sg", "royale union saint-gilloise",
        "hearts", "heart of midlothian", "melbourne victory"
      ],
      roster: ["Brighton", "Union Saint-Gilloise", "Hearts", "Melbourne Victory"]
    },
    {
      id: "marinakis",
      name: "Marinakis Football Group",
      short: "Marinakis",
      color: "#f97316",
      flagship: "Nottingham Forest",
      pathway: "Three-club network spanning Premier League, Greek Super League & Liga Portugal.",
      clubs: ["nottingham forest", "olympiacos", "rio ave"],
      roster: ["Nottingham Forest", "Olympiacos", "Rio Ave FC"]
    },
    {
      id: "friedkin",
      name: "The Friedkin Group",
      short: "Friedkin",
      color: "#6366f1",
      flagship: "Everton / AS Roma",
      pathway: "Dual flagship Premier League + Serie A group with shared executive recruitment.",
      clubs: ["everton", "as roma", "roma"],
      roster: ["Everton", "AS Roma"]
    },
    {
      id: "redbird",
      name: "RedBird Capital Partners",
      short: "RedBird",
      color: "#dc2626",
      flagship: "AC Milan",
      pathway: "Data-driven ownership across AC Milan & Toulouse FC (plus Fenway Sports stake).",
      clubs: ["ac milan", "toulouse", "toulouse fc"],
      roster: ["AC Milan", "Toulouse FC"]
    },
    {
      id: "kynisca",
      name: "Kynisca / YMK (Michele Kang)",
      short: "Kynisca",
      color: "#c084fc",
      flagship: "Olympique Lyonnais",
      pathway: "Global performance & innovation network spanning Ligue 1 (2026) & NWSL.",
      clubs: ["olympique lyonnais", "lyon", "washington spirit", "london city lionesses"],
      roster: ["Olympique Lyonnais", "Washington Spirit", "London City Lionesses"]
    },
    {
      id: "pozzo",
      name: "Pozzo Family Network",
      short: "Pozzo",
      color: "#eab308",
      flagship: "Udinese Calcio",
      pathway: "Established international scouting & player-trading pipeline between Italy & England.",
      clubs: ["watford", "udinese"],
      roster: ["Udinese Calcio", "Watford"]
    },
    {
      id: "king_power",
      name: "King Power Group",
      short: "King Power",
      color: "#2563eb",
      flagship: "Leicester City",
      pathway: "Shared recruitment & academy pathways between England and Belgian Pro League.",
      clubs: ["leicester city", "oh leuven", "oud-heverlee leuven"],
      roster: ["Leicester City", "OH Leuven"]
    },
    {
      id: "sport_republic",
      name: "Sport Republic",
      short: "Sport Republic",
      color: "#fb7185",
      flagship: "Southampton",
      pathway: "Data-oriented multi-club group spanning EFL, Turkey & France.",
      clubs: ["southampton", "goztepe", "valenciennes"],
      roster: ["Southampton", "G\u00f6ztepe", "Valenciennes"]
    }
  ];

  function normStr(s) {
    return String(s || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/\u00f8/gi, "o")
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function findMCO(orgName) {
    const n = normStr(orgName);
    if (!n) return null;
    for (let i = 0; i < MCO_GROUPS.length; i++) {
      const g = MCO_GROUPS[i];
      for (let k = 0; k < g.clubs.length; k++) {
        const alias = normStr(g.clubs[k]);
        if (alias.length >= 4 && n.includes(alias)) {
          const rx = new RegExp(`(?:^|\\s|-)${alias.replace(/[-/\\^$*+?.()|[\]{}]/g, "\\$&")}(?:$|\\s|-)`);
          if (rx.test(n)) return g;
        }
      }
    }
    return null;
  }

  const LEAGUE_BANDS = {
    eng_pl:    { currency: "GBP", label: "Premier League",       intern: [16500, 23000], scout_entry: [22000, 32000], scout_mid: [32000, 52000], analyst_entry: [25000, 36000], analyst_mid: [38000, 68000], data_mid: [45000, 82000], head: [75000, 125000] },
    eng_champ: { currency: "GBP", label: "EFL Championship",     intern: [15500, 21000], scout_entry: [20000, 28000], scout_mid: [28000, 42000], analyst_entry: [22000, 28000], analyst_mid: [28000, 44000], data_mid: [38000, 56000], head: [48000, 82000] },
    eng_l1:    { currency: "GBP", label: "EFL League One",       intern: [14000, 18500], scout_entry: [18000, 25000], scout_mid: [24000, 34000], analyst_entry: [22000, 26500], analyst_mid: [26000, 36000], data_mid: [30000, 44000], head: [36000, 56000] },
    sco_prem:  { currency: "GBP", label: "Scottish Premiership", intern: [14500, 19500], scout_entry: [20000, 27000], scout_mid: [26000, 38000], analyst_entry: [22000, 28000], analyst_mid: [28000, 42000], data_mid: [34000, 52000], head: [45000, 72000] },
    ger_bl1:   { currency: "EUR", label: "Bundesliga",           intern: [18000, 26000], scout_entry: [34000, 46000], scout_mid: [48000, 72000], analyst_entry: [36000, 48000], analyst_mid: [50000, 78000], data_mid: [58000, 92000], head: [85000, 140000] },
    ger_bl2:   { currency: "EUR", label: "2. Bundesliga",        intern: [16000, 22000], scout_entry: [28000, 38000], scout_mid: [38000, 54000], analyst_entry: [30000, 40000], analyst_mid: [40000, 56000], data_mid: [45000, 66000], head: [60000, 90000] },
    esp_ll:    { currency: "EUR", label: "La Liga",              intern: [14000, 20000], scout_entry: [24000, 34000], scout_mid: [36000, 58000], analyst_entry: [26000, 38000], analyst_mid: [40000, 65000], data_mid: [44000, 74000], head: [68000, 115000] },
    ita_sa:    { currency: "EUR", label: "Serie A",              intern: [13000, 19000], scout_entry: [24000, 34000], scout_mid: [36000, 56000], analyst_entry: [26000, 38000], analyst_mid: [38000, 64000], data_mid: [42000, 72000], head: [65000, 110000] },
    fra_l1:    { currency: "EUR", label: "Ligue 1",              intern: [15000, 22000], scout_entry: [28000, 40000], scout_mid: [42000, 64000], analyst_entry: [30000, 42000], analyst_mid: [42000, 68000], data_mid: [48000, 78000], head: [72000, 120000] },
    ned_ere:   { currency: "EUR", label: "Eredivisie",           intern: [14000, 21000], scout_entry: [28000, 38000], scout_mid: [38000, 56000], analyst_entry: [30000, 42000], analyst_mid: [42000, 60000], data_mid: [46000, 68000], head: [62000, 95000] },
    bel_pro:   { currency: "EUR", label: "Belgian Pro League",   intern: [14000, 20000], scout_entry: [28000, 38000], scout_mid: [38000, 54000], analyst_entry: [30000, 40000], analyst_mid: [40000, 58000], data_mid: [44000, 66000], head: [60000, 92000] },
    por_lp:    { currency: "EUR", label: "Liga Portugal",        intern: [11000, 16000], scout_entry: [18000, 26000], scout_mid: [26000, 40000], analyst_entry: [19000, 28000], analyst_mid: [28000, 44000], data_mid: [32000, 50000], head: [48000, 78000] },
    den_sl:    { currency: "DKK", label: "Danish Superliga",     intern: [210000, 290000], scout_entry: [340000, 440000], scout_mid: [450000, 620000], analyst_entry: [360000, 460000], analyst_mid: [460000, 640000], data_mid: [500000, 700000], head: [660000, 950000] },
    swe_all:   { currency: "SEK", label: "Allsvenskan",          intern: [210000, 280000], scout_entry: [330000, 430000], scout_mid: [430000, 580000], analyst_entry: [350000, 450000], analyst_mid: [450000, 600000], data_mid: [480000, 660000], head: [620000, 880000] },
    sui_sl:    { currency: "CHF", label: "Swiss Super League",   intern: [34000, 48000], scout_entry: [62000, 80000], scout_mid: [80000, 108000], analyst_entry: [66000, 84000], analyst_mid: [84000, 114000], data_mid: [92000, 128000], head: [120000, 165000] },
    usa_mls:   { currency: "USD", label: "MLS",                  intern: [36000, 48000], scout_entry: [45000, 65000], scout_mid: [68000, 105000], analyst_entry: [48000, 68000], analyst_mid: [70000, 110000], data_mid: [80000, 130000], head: [120000, 185000] },
    usa_nwsl:  { currency: "USD", label: "NWSL",                 intern: [32000, 44000], scout_entry: [42000, 58000], scout_mid: [58000, 85000], analyst_entry: [45000, 62000], analyst_mid: [65000, 95000], data_mid: [72000, 112000], head: [98000, 145000] },
    usa_uslc:  { currency: "USD", label: "USL Championship",     intern: [26000, 36000], scout_entry: [34000, 48000], scout_mid: [48000, 68000], analyst_entry: [35000, 55000], analyst_mid: [55000, 80000], data_mid: [60000, 88000], head: [78000, 115000] },
    aus_alm:   { currency: "AUD", label: "A-League Men",         intern: [48000, 62000], scout_entry: [65000, 85000], scout_mid: [85000, 110000], analyst_entry: [68000, 88000], analyst_mid: [90000, 118000], data_mid: [95000, 125000], head: [120000, 160000] },
    jpn_j1:    { currency: "JPY", label: "J1 League",            intern: [2400000, 3200000], scout_entry: [3800000, 5000000], scout_mid: [5000000, 7200000], analyst_entry: [4000000, 5400000], analyst_mid: [5400000, 7600000], data_mid: [5800000, 8500000], head: [8000000, 12000000] },
    bra_s1:    { currency: "BRL", label: "Brasileir\u00e3o S\u00e9rie A", intern: [22000, 34000], scout_entry: [42000, 68000], scout_mid: [72000, 125000], analyst_entry: [48000, 76000], analyst_mid: [78000, 138000], data_mid: [90000, 165000], head: [150000, 260000] }
  };

  const CURRENCY_SYM = {
    GBP: "\u00a3", EUR: "\u20ac", USD: "$", CHF: "CHF ", DKK: "kr ",
    SEK: "kr ", CAD: "C$", AUD: "A$", NZD: "NZ$", JPY: "\u00a5", BRL: "R$"
  };
  const FX_TO_GBP = {
    GBP: 1.0, EUR: 0.845, CHF: 0.895, DKK: 0.1133, SEK: 0.075,
    USD: 0.785, CAD: 0.565, AUD: 0.51, NZD: 0.465, JPY: 0.0052, BRL: 0.138
  };

  function fmtCompact(val, cur) {
    const sym = CURRENCY_SYM[cur] || `${cur} `;
    if (cur === "JPY") return `${sym}${(val / 1000000).toFixed(1)}M`;
    if (val >= 1000) return `${sym}${Math.round(val / 1000)}k`;
    return `${sym}${Math.round(val)}`;
  }

  function fmtFull(val, cur) {
    const sym = CURRENCY_SYM[cur] || `${cur} `;
    if (cur === "JPY" && Math.abs(val) >= 1000000) return `${sym}${(val / 1000000).toFixed(2)}M`;
    return `${sym}${Math.round(val || 0).toLocaleString("en-GB")}`;
  }

  function inferLeagueKey(o) {
    const comp = normStr(o.competition || o.league || "");
    if (comp.includes("premier league") && !comp.includes("scottish")) return "eng_pl";
    if (comp.includes("championship") && !comp.includes("usl")) return "eng_champ";
    if (comp.includes("league one")) return "eng_l1";
    if (comp.includes("scottish")) return "sco_prem";
    if (comp.includes("2 bundesliga") || comp.includes("2. bundesliga")) return "ger_bl2";
    if (comp.includes("bundesliga")) return "ger_bl1";
    if (comp.includes("la liga")) return "esp_ll";
    if (comp.includes("serie a") && !comp.includes("brasil")) return "ita_sa";
    if (comp.includes("ligue 1")) return "fra_l1";
    if (comp.includes("eredivisie")) return "ned_ere";
    if (comp.includes("belgian") || comp.includes("pro league") || comp.includes("jupiler")) return "bel_pro";
    if (comp.includes("portugal") || comp.includes("primeira")) return "por_lp";
    if (comp.includes("superliga")) return "den_sl";
    if (comp.includes("allsvenskan")) return "swe_all";
    if (comp.includes("swiss")) return "sui_sl";
    if (comp.includes("nwsl")) return "usa_nwsl";
    if (comp.includes("usl")) return "usa_uslc";
    if (comp.includes("mls") || comp.includes("major league")) return "usa_mls";
    if (comp.includes("a-league") || comp.includes("a league")) return "aus_alm";
    if (comp.includes("j1")) return "jpn_j1";
    if (comp.includes("brasil")) return "bra_s1";
    return "eng_champ";
  }

  function parsePostedSalary(o) {
    const text = `${o.title || ""} ${o.summary || ""}`;
    const m = text.match(/([\u00a3\u20ac$])\s*([1-9]\d{1,2}(?:,\d{3})+|[1-9]\d{1,2}(?:\.\d)?\s*[kK])\b/);
    if (!m) return null;
    const cur = m[1] === "\u00a3" ? "GBP" : m[1] === "\u20ac" ? "EUR" : "USD";
    const raw = m[2].replace(/,/g, "").trim();
    const val = /[kK]$/.test(raw) ? parseFloat(raw.slice(0, -1)) * 1000 : parseFloat(raw);
    if (!val || val < 12000 || val > 500000) return null;
    return { amount: val, currency: cur };
  }

  function estimateSalaryBand(o) {
    const track = normStr(o.roleTrack || o.role_track || "paid");
    const title = normStr(o.title || "");
    const disc = normStr(o.discipline || "");
    if (track.includes("vol")) {
      return { isVolunteer: true, tierLabel: "Volunteer / Expenses", low: 0, high: 0, mid: 0, currency: "GBP", source: "track" };
    }
    const posted = parsePostedSalary(o);
    const league = LEAGUE_BANDS[inferLeagueKey(o)] || LEAGUE_BANDS.eng_champ;

    let tierKey = "analyst_mid", tierLabel = "Performance / Recruitment Analyst";
    if (track.includes("intern") || /\b(intern|stagiaire|stage|werkstudent|placement|student)\b/.test(title)) {
      tierKey = "intern"; tierLabel = "Intern / Placement";
    } else if (/\b(head of|director|chief|principal|lead performance scientist)\b/.test(title)) {
      tierKey = "head"; tierLabel = "Head / Leadership";
    } else if (disc.includes("data") || /\b(data scientist|data engineer|machine learning|quantitative|sports scientist|performance scientist)\b/.test(title)) {
      tierKey = "data_mid"; tierLabel = "Data / Sports Science";
    } else if (/\b(scout|screener|talent id|jeugdscout|nachwuchsscout)\b/.test(title)) {
      const isEntry = /\b(local|academy|youth|jeugd|nachwuchs|assistant|regional|sector|casual|part-time)\b/.test(title);
      tierKey = isEntry ? "scout_entry" : "scout_mid";
      tierLabel = isEntry ? "Academy / Regional Scout" : "First-Team / Pro Scout";
    } else {
      const isEntry = /\b(assistant|junior|academy|u18|u21|opleiding|entry)\b/.test(title);
      tierKey = isEntry ? "analyst_entry" : "analyst_mid";
      tierLabel = isEntry ? "Academy / Assistant Analyst" : "First-Team Analyst";
    }

    const [low, high] = league[tierKey] || league.analyst_mid;
    const mid = Math.round((low + high) / 2);
    if (posted) {
      return { isVolunteer: false, tierLabel, leagueLabel: league.label, low: posted.amount, high: posted.amount, mid: posted.amount, currency: posted.currency, source: "posted" };
    }
    return { isVolunteer: false, tierLabel, leagueLabel: league.label, low, high, mid, currency: league.currency, source: "benchmark_2026" };
  }

  function getUnifiedStack(o) {
    if (window.GSRStack && typeof window.GSRStack.getLabels === "function") {
      return window.GSRStack.getLabels(o);
    }
    const fallback = detectStackTags(o);
    const hasLocal = fallback.includes("Local Lang");
    return {
      tools: fallback.filter((t) => t !== "Local Lang"),
      langs: hasLocal ? ["Local Lang"] : [],
      isEnglish: !hasLocal,
      langDisplay: hasLocal ? "Local Lang" : "English"
    };
  }

  function detectStackTags(o) {
    const blob = `${o.title || ""} ${o.summary || ""} ${(o.requirements || []).join(" ")}`;
    const checks = [
      ["Python", /\bpython\b/i], ["SQL", /\bsql\b/i],
      ["R", /\br\s+studio\b|\b(?:python|sql)\s*(?:,|\/|or|and)\s*r\b/i],
      ["Power BI", /\bpower\s*bi\b/i], ["Tableau", /\btableau\b/i],
      ["Wyscout", /\bwyscout\b/i], ["Hudl / Sportscode", /\bhudl\b|\bsportscode\b/i],
      ["StatsBomb", /\bstatsbomb\b/i], ["Opta", /\bopta\b/i], ["SkillCorner", /\bskillcorner\b/i],
      ["PFSA / FA Talent ID", /\bpfsa\b|\bfa\s+talent\s+id\b/i],
      ["Local Lang", /\b(dutch|nederlands|german|deutsch|french|fran\u00e7ais|francais|spanish|espa\u00f1ol|italian|italiano|swedish|svenska|danish|dansk|japanese)\b/i]
    ];
    const tags = [];
    for (let i = 0; i < checks.length; i++) if (checks[i][1].test(blob)) tags.push(checks[i][0]);
    return tags;
  }

  function evaluateJobEconomics(o, customOfferGross) {
    const band = estimateSalaryBand(o);
    const region = window.GSRPPP && typeof window.GSRPPP.findRegionAt === "function" && typeof o.lat === "number" && typeof o.lon === "number"
      ? window.GSRPPP.findRegionAt(o.lat, o.lon) : null;
    if (band.isVolunteer) {
      return { band, region, grossLocal: 0, netMonthlyLocal: 0, netMonthlyGbp: 0, realNetGbp: 0, effPct: 0, vsLocalMultiple: 0 };
    }
    const targetCur = region ? region.currency : band.currency;
    const fxTarget = (region && region.fx_to_gbp) || FX_TO_GBP[targetCur] || 1.0;
    const fxBand = FX_TO_GBP[band.currency] || 1.0;
    let grossLocal, isCustom = false;
    if (typeof customOfferGross === "number" && customOfferGross > 0) {
      grossLocal = customOfferGross; isCustom = true;
    } else if (band.currency === targetCur) {
      grossLocal = band.mid;
    } else {
      grossLocal = (band.mid * fxBand) / fxTarget;
    }

    let netAnnual = grossLocal * 0.74, effPct = 26.0;
    if (region && window.GSRPPP && typeof window.GSRPPP.computeAfterTaxLocal === "function") {
      const res = window.GSRPPP.computeAfterTaxLocal(region.country_code, grossLocal, region.sub_tax);
      netAnnual = res.net; effPct = res.effPct;
    }
    const netMonthlyLocal = netAnnual / 12;
    const netAnnualGbp = netAnnual * fxTarget;
    const netMonthlyGbp = netAnnualGbp / 12;
    const col = region ? region.col_index || 100 : 100;
    const realNetGbp = netAnnualGbp / (col / 100);
    const vsLocalMultiple = region && region.median_net_local > 0 ? netAnnual / region.median_net_local : null;

    return { band, region, isCustom, currency: targetCur, grossLocal, netAnnual, netMonthlyLocal, netAnnualGbp, netMonthlyGbp, realNetGbp, effPct, vsLocalMultiple };
  }

  const cmpState = { ids: [], customOffers: {}, open: false };
  try {
    const sIds = JSON.parse(localStorage.getItem(COMPARE_STORAGE_KEY) || "[]");
    if (Array.isArray(sIds)) cmpState.ids = sIds.slice(0, MAX_COMPARE);
    const sOff = JSON.parse(localStorage.getItem(CUSTOM_OFFERS_KEY) || "{}");
    if (sOff && typeof sOff === "object") cmpState.customOffers = sOff;
  } catch (_) {}

  function persistCompare() {
    try {
      localStorage.setItem(COMPARE_STORAGE_KEY, JSON.stringify(cmpState.ids));
      localStorage.setItem(CUSTOM_OFFERS_KEY, JSON.stringify(cmpState.customOffers));
    } catch (_) {}
  }

  function getAllOpportunities() { return window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) ? window.GSR_STATE.opportunities : []; }
  function getMatchFor(id) { return window.GSR_STATE && window.GSR_STATE.matchesById instanceof Map ? (window.GSR_STATE.matchesById.get(id) || null) : null; }
  function getOppById(id) { return getAllOpportunities().find((x) => x.id === id) || null; }
  function isCompared(id) { return cmpState.ids.includes(id); }

  function toggleCompare(id, openDrawerIfFull) {
    const idx = cmpState.ids.indexOf(id);
    if (idx !== -1) cmpState.ids.splice(idx, 1);
    else {
      if (cmpState.ids.length >= MAX_COMPARE) cmpState.ids.shift();
      cmpState.ids.push(id);
    }
    persistCompare();
    updateCompareButtonCount();
    syncPopupCompareButtons();
    if (cmpState.open || (openDrawerIfFull && cmpState.ids.length >= 2)) renderComparatorDrawer();
  }

  function removeCompare(id) {
    cmpState.ids = cmpState.ids.filter((x) => x !== id);
    persistCompare(); updateCompareButtonCount(); syncPopupCompareButtons(); renderComparatorDrawer();
  }

  function clearCompare() {
    cmpState.ids = []; cmpState.customOffers = {};
    persistCompare(); updateCompareButtonCount(); syncPopupCompareButtons(); renderComparatorDrawer();
  }

  function syncPopupCompareButtons() {
    document.querySelectorAll("[data-gsr-cmp-id]").forEach((btn) => {
      const active = isCompared(btn.getAttribute("data-gsr-cmp-id"));
      btn.textContent = active ? "\u2713 In Compare" : "+ Compare";
      btn.classList.toggle("active", active);
    });
  }

  function renderPopupExtras(o) {
    if (!o) return "";
    const mco = findMCO(o.org);
    const econ = evaluateJobEconomics(o, cmpState.customOffers[o.id]);
    const band = econ.band;

    let mcoHTML = "";
    if (mco) {
      const sisters = mco.roster.filter((c) => !normStr(o.org).includes(normStr(c.replace(/\s*\(.*?\)/, "")))).slice(0, 4);
      mcoHTML = `
        <div style="background:rgba(124,58,237,0.12);border:1px solid ${mco.color}66;border-radius:7px;padding:5px 8px;margin:6px 0;font-size:10.5px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <span style="font-weight:800;color:${mco.color}">MCO \u00b7 ${mco.name}</span>
            <span style="color:#cbd5e1;font-size:9.5px">Flagship: ${mco.flagship}</span>
          </div>
          ${sisters.length ? `<div style="color:#94a3b8;margin-top:2px;font-size:10px">Network: ${sisters.join(" \u00b7 ")}</div>` : ""}
        </div>`;
    }

    let bandHTML = "";
    if (!band.isVolunteer) {
      const rangeStr = band.source === "posted"
        ? `Posted ${fmtFull(band.mid, band.currency)}`
        : `${fmtCompact(band.low, band.currency)}\u2013${fmtCompact(band.high, band.currency)} gross`;
      const netStr = econ.netMonthlyLocal > 0 ? `~${fmtFull(econ.netMonthlyLocal, econ.currency)}/mo net` : "";
      const multBadge = econ.vsLocalMultiple
        ? `<span style="font-weight:800;color:${econ.vsLocalMultiple >= 1.15 ? "#34d399" : econ.vsLocalMultiple >= 0.92 ? "#22d3ee" : "#fbbf24"}">${econ.vsLocalMultiple.toFixed(2)}\u00d7 local</span>`
        : "";
      bandHTML = `
        <div style="background:rgba(16,185,129,0.08);border:1px solid rgba(52,211,153,0.32);border-radius:7px;padding:5px 8px;margin:6px 0;font-size:10.5px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <span style="color:#34d399;font-weight:700">${band.tierLabel} \u00b7 2026 Band</span>
            ${multBadge}
          </div>
          <div style="color:#cbd5e1;margin-top:2px;display:flex;justify-content:space-between;gap:8px;">
            <span><b>${rangeStr}</b></span>
            <span>${netStr}</span>
          </div>
        </div>`;
    }
    return mcoHTML + bandHTML;
  }

  function renderPopupCompareButton(o) {
    if (!o || !o.id) return "";
    const active = isCompared(o.id);
    const safeId = String(o.id).replace(/"/g, "&quot;");
    const jsId = String(o.id).replace(/\\/g, "\\\\").replace(/'/g, "\\'");
    return `<button type="button" class="gsr-cmp-inline-btn${active ? " active" : ""}" data-gsr-cmp-id="${safeId}" onclick="window.GSRDecision && window.GSRDecision.toggleCompare('${jsId}', false)">${active ? "\u2713 In Compare" : "+ Compare"}</button>`;
  }

  function injectStyles() {
    if (document.getElementById("gsrDecisionStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrDecisionStyles";
    style.textContent = `
      #gsrCompareTopBtn.has-items { background: rgba(124,58,237,0.25); border-color: #7c3aed; color: #fff; box-shadow: 0 0 12px rgba(124,58,237,0.38); }
      .gsr-cmp-inline-btn {
        display: inline-flex; align-items: center; justify-content: center;
        margin-top: 6px; margin-left: 6px; padding: 5px 9px; border-radius: 7px;
        border: 1px solid rgba(124,58,237,0.55); background: rgba(124,58,237,0.16);
        color: #e9d5ff; font-size: 11px; font-weight: 700; cursor: pointer;
      }
      .gsr-cmp-inline-btn:hover { background: rgba(124,58,237,0.32); color: #fff; }
      .gsr-cmp-inline-btn.active { border-color: #34d399; background: rgba(16,185,129,0.22); color: #ecfdf5; }
      #gsrCompareBackdrop {
        position: fixed; inset: 0; z-index: 1200; background: rgba(5,6,10,0.74);
        backdrop-filter: blur(6px); display: none; align-items: center; justify-content: center; padding: 18px;
      }
      #gsrCompareBackdrop.open { display: flex; }
      #gsrCompareModal {
        width: min(1140px, 96vw); max-height: 88vh; overflow: hidden; display: flex; flex-direction: column;
        background: #0d0d14; border: 1px solid rgba(124,58,237,0.5); border-radius: 14px; color: #e2e8f0;
        box-shadow: 0 24px 64px rgba(0,0,0,0.75);
      }
      .gsr-cmp-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 16px; border-bottom: 1px solid rgba(255,255,255,0.1); background: rgba(124,58,237,0.08); }
      .gsr-cmp-title { font-size: 14px; font-weight: 800; color: #fff; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      .gsr-cmp-toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
      .gsr-cmp-add-sel { background: #14141f; border: 1px solid rgba(255,255,255,0.18); color: #f8fafc; border-radius: 7px; padding: 5px 8px; font-size: 11.5px; max-width: 280px; }
      .gsr-cmp-body { overflow: auto; padding: 14px 16px; }
      .gsr-cmp-empty { text-align: center; padding: 40px 20px; color: #94a3b8; font-size: 13px; }
      .gsr-cmp-table { width: 100%; border-collapse: separate; border-spacing: 8px 0; table-layout: fixed; }
      .gsr-cmp-table th, .gsr-cmp-table td { vertical-align: top; padding: 8px 10px; font-size: 11.5px; border-bottom: 1px solid rgba(255,255,255,0.08); }
      .gsr-cmp-row-lbl { width: 148px; color: #94a3b8; font-weight: 700; font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em; }
      .gsr-cmp-col-head { background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1); border-radius: 10px 10px 0 0; }
      .gsr-cmp-winner { display: inline-block; padding: 2px 6px; border-radius: 999px; font-size: 9.5px; font-weight: 800; margin-top: 3px; background: rgba(16,185,129,0.2); color: #34d399; border: 1px solid rgba(52,211,153,0.45); }
      .gsr-cmp-tag { display: inline-block; padding: 2px 6px; margin: 2px 3px 0 0; border-radius: 5px; font-size: 10px; background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.12); color: #cbd5e1; }
      .gsr-cmp-offer-inp { width: 122px; background: #161624; border: 1px solid rgba(124,58,237,0.45); color: #fff; border-radius: 6px; padding: 3px 6px; font-size: 11px; margin-top: 4px; }
      body.widget-mode #gsrCompareTopBtn, body.widget-mode #gsrCompareBackdrop { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function updateCompareButtonCount() {
    const btn = document.getElementById("gsrCompareTopBtn");
    if (!btn) return;
    btn.textContent = `Compare (${cmpState.ids.length}/${MAX_COMPARE})`;
    btn.classList.toggle("has-items", cmpState.ids.length > 0);
  }

  function exportComparisonMarkdown(items) {
    const lines = [
      "# Global Scouting Radar - Role Comparison", "",
      "| Metric | " + items.map((x) => `${x.o.org}: ${x.o.title}`).join(" | ") + " |",
      "| --- | " + items.map(() => "---").join(" | ") + " |",
      "| League & Location | " + items.map((x) => `${x.o.competition} (${x.o.location})`).join(" | ") + " |",
      "| Apply Priority | " + items.map((x) => {
        if (!x.pri) return "N/A";
        const bd = x.pri.factors.map((f) => `${f.label}: ${f.res.available ? f.res.score : "N/A"}`).join(", ");
        return `${x.pri.total}/100 (${bd})`;
      }).join(" | ") + " |",
      "| CV Fit | " + items.map((x) => (x.match ? `${Math.round(x.match.fit_score)}% (#${x.match.rank})` : "N/A")).join(" | ") + " |",
      "| 2026 Gross Band / Offer | " + items.map((x) => x.econ.band.isVolunteer ? "Volunteer" : `${fmtFull(x.econ.grossLocal, x.econ.currency)} (${x.econ.isCustom ? "Custom" : x.econ.band.source === "posted" ? "Posted" : "Est. Mid"})`).join(" | ") + " |",
      "| Est. Monthly Net Take-Home | " + items.map((x) => x.econ.band.isVolunteer ? "GBP 0" : `${fmtFull(x.econ.netMonthlyLocal, x.econ.currency)}/mo (~${fmtFull(x.econ.netMonthlyGbp, "GBP")}/mo)`).join(" | ") + " |",
      "| Real Spending Power (vs Local) | " + items.map((x) => x.econ.vsLocalMultiple ? `${x.econ.vsLocalMultiple.toFixed(2)}x local median` : "N/A").join(" | ") + " |",
      "| MCO Network | " + items.map((x) => (x.mco ? `${x.mco.name} (Flagship: ${x.mco.flagship})` : "Independent")).join(" | ") + " |",
      "| Hiring Urgency & Cadence | " + items.map((x) => {
        if (!x.urg) return "N/A";
        const t = x.urg.isReposted ? `Reposted (${x.urg.repostCount}x) - Urgent` : `${x.urg.tier} (${x.urg.daysOpen ?? "?"}d)`;
        return x.urg.cadence90d ? `${t} | ${x.urg.cadence90d} roles/90d` : t;
      }).join(" | ") + " |",
      "| Distance from Home | " + items.map((x) => (x.dist ? `${x.dist.formatted} (${x.dist.zone.label})` : "N/A")).join(" | ") + " |",
      "| Detected Tools | " + items.map((x) => (x.stack && x.stack.tools.length ? x.stack.tools.join(", ") : "Not specified")).join(" | ") + " |",
      "| JD Language | " + items.map((x) => (x.stack ? x.stack.langDisplay : "English")).join(" | ") + " |",
      "| Apply Link | " + items.map((x) => x.o.url || "N/A").join(" | ") + " |"
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "scouting-role-comparison.md"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function renderComparatorDrawer() {
    const body = document.getElementById("gsrCompareBody");
    const addSel = document.getElementById("gsrCompareAddSel");
    if (!body) return;

    const all = getAllOpportunities();
    if (addSel) {
      const available = all.filter((o) => !isCompared(o.id)).slice().sort((a, b) => {
        const ma = getMatchFor(a.id), mb = getMatchFor(b.id);
        if (ma && mb) return mb.fit_score - ma.fit_score;
        if (ma) return -1; if (mb) return 1;
        return (a.days_open ?? 999) - (b.days_open ?? 999);
      });
      addSel.innerHTML = `<option value="">+ Add role to compare (${cmpState.ids.length}/${MAX_COMPARE})...</option>` +
        available.map((o) => {
          const m = getMatchFor(o.id);
          const fitTxt = m ? `[${Math.round(m.fit_score)}%] ` : "";
          return `<option value="${String(o.id).replace(/"/g, "&quot;")}">${fitTxt}${o.org} - ${o.title} (${o.competition})</option>`;
        }).join("");
    }

    const items = cmpState.ids.map((id) => getOppById(id)).filter(Boolean).map((o) => ({
      o, match: getMatchFor(o.id), mco: findMCO(o.org),
      econ: evaluateJobEconomics(o, cmpState.customOffers[o.id]), stack: getUnifiedStack(o),
      urg: window.GSRUrgency ? window.GSRUrgency.getUrgencyInfo(o) : null,
      dist: window.GSRCommute && typeof window.GSRCommute.getDistanceInfo === "function" ? window.GSRCommute.getDistanceInfo(o) : null,
      pri: window.GSRPriority && typeof window.GSRPriority.evaluatePriority === "function" ? window.GSRPriority.evaluatePriority(o) : null
    }));

    if (!items.length) {
      body.innerHTML = `
        <div class="gsr-cmp-empty">
          <div style="font-size:15px;font-weight:800;color:#fff;margin-bottom:6px">Pin up to 3 roles to compare side-by-side</div>
          <div>Click <b>+ Compare</b> inside any map pin popup, or pick roles from the dropdown above to benchmark CV fit, 2026 after-tax take-home pay, regional spending power, and MCO pathways.</div>
        </div>`;
      return;
    }

    const bestRealGbp = items.length >= 2 ? Math.max(...items.map((x) => x.econ.realNetGbp || 0)) : -1;
    const bestMult = items.length >= 2 ? Math.max(...items.map((x) => x.econ.vsLocalMultiple || 0)) : -1;
    const bestFit = items.length >= 2 ? Math.max(...items.map((x) => (x.match ? x.match.fit_score : -1))) : -1;
    const validDists = items.map((x) => (x.dist ? x.dist.miles : Infinity)).filter((d) => isFinite(d));
    const bestDistMi = items.length >= 2 && validDists.length >= 2 ? Math.min(...validDists) : -1;
    const validPris = items.map((x) => (x.pri ? x.pri.total : -1)).filter((v) => v >= 0);
    const bestPri = items.length >= 2 && validPris.length >= 2 ? Math.max(...validPris) : -1;

    const colHeaders = items.map(({ o }) => {
      const sid = String(o.id).replace(/\\/g, "\\\\").replace(/'/g, "\\'");
      const ageTxt = typeof o.days_open === "number" ? (o.days_open < 1 ? "New today" : `${Math.floor(o.days_open)}d open`) : "";
      return `
        <th class="gsr-cmp-col-head">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px">
            <div style="font-weight:800;color:#fff;font-size:12.5px;line-height:1.3">${o.title}</div>
            <button type="button" class="btn" style="padding:1px 6px;font-size:11px" onclick="window.GSRDecision.removeCompare('${sid}')">\u00d7</button>
          </div>
          <div style="color:#c4b5fd;font-weight:700;margin-top:3px">${o.org}</div>
          <div style="color:#94a3b8;font-size:10.5px;margin-top:2px">${o.competition} \u00b7 ${o.location}${ageTxt ? ` \u00b7 ${ageTxt}` : ""}</div>
          ${o.url ? `<div style="margin-top:6px"><a href="${o.url}" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;font-weight:700;text-decoration:none;font-size:11px">Open Official Listing \u2197</a></div>` : ""}
        </th>`;
    }).join("");

    const rowPriority = items.map(({ pri }) => {
      if (!pri) return `<td><span style="color:#64748b">N/A</span></td>`;
      const isTop = bestPri >= 0 && pri.total === bestPri;
      const col = pri.total >= 80 ? "#34d399" : pri.total >= 65 ? "#67e8f9" : pri.total >= 48 ? "#ddd6fe" : "#fcd34d";
      const bars = pri.factors.map((f) => {
        const val = f.res.available && f.res.score !== null ? f.res.score : 0;
        const valTxt = f.res.available ? `${val}` : "N/A";
        const tip = String(`${f.label}: ${f.res.detail || valTxt}`).replace(/"/g, "&quot;");
        return `
          <div title="${tip}" style="display:grid;grid-template-columns:56px 1fr 24px;align-items:center;gap:5px;font-size:9.8px;margin:2px 0;color:#94a3b8;">
            <span>${f.label}</span>
            <div style="height:4px;border-radius:999px;background:rgba(255,255,255,0.1);overflow:hidden"><div style="height:100%;width:${Math.max(4, val)}%;background:${f.color};opacity:${f.res.available ? 1 : 0.25}"></div></div>
            <span style="text-align:right;font-weight:700;color:#e2e8f0">${valTxt}</span>
          </div>`;
      }).join("");
      return `
        <td>
          <div style="font-size:15px;font-weight:900;color:${col}">${pri.total} <span style="font-size:10.5px;color:#94a3b8">/ 100</span></div>
          <div style="margin-top:4px">${bars}</div>
          ${isTop ? `<div class="gsr-cmp-winner">Top Overall Priority</div>` : ""}
        </td>`;
    }).join("");

    const rowCV = items.map(({ match }) => {
      if (!match) return `<td><span style="color:#64748b">Upload CV to score fit</span></td>`;
      const isBest = bestFit > 0 && match.fit_score === bestFit;
      return `
        <td>
          <div style="font-size:15px;font-weight:800;color:#fde68a">${Math.round(match.fit_score)}% <span style="font-size:11px;color:#94a3b8">(#${match.rank})</span></div>
          <div style="font-size:10px;color:#cbd5e1;margin-top:2px">Tac ${Math.round(match.scores.tactical_cosine * 100)}% \u00b7 Tech ${Math.round(match.scores.technical_cosine * 100)}% \u00b7 Env ${Math.round(match.scores.environment_cosine * 100)}%</div>
          ${match.missing_signals && match.missing_signals.length ? `<div style="font-size:10px;color:#fca5a5;margin-top:3px">Gaps: ${match.missing_signals.slice(0, 3).join(", ")}</div>` : ""}
          ${isBest ? `<div class="gsr-cmp-winner">Best CV Fit</div>` : ""}
        </td>`;
    }).join("");

    const rowGross = items.map(({ o, econ }) => {
      if (econ.band.isVolunteer) return `<td><b style="color:#34d399">Volunteer / Expenses</b><div style="font-size:10px;color:#94a3b8">Unpaid pathway role</div></td>`;
      const b = econ.band;
      const rangeTxt = b.source === "posted" ? `Posted: <b>${fmtFull(b.mid, b.currency)}</b>` : `2026 Est: <b>${fmtCompact(b.low, b.currency)}\u2013${fmtCompact(b.high, b.currency)}</b>`;
      const sid = String(o.id).replace(/"/g, "&quot;");
      const curVal = cmpState.customOffers[o.id] || "";
      return `
        <td>
          <div>${rangeTxt}</div>
          <div style="font-size:10px;color:#94a3b8">${b.tierLabel}</div>
          <input class="gsr-cmp-offer-inp" type="number" min="5000" step="1000" placeholder="Custom (${econ.currency})" value="${curVal}" data-offer-job="${sid}" />
        </td>`;
    }).join("");

    const rowNet = items.map(({ econ }) => {
      if (econ.band.isVolunteer) return `<td><span style="color:#64748b">\u2014</span></td>`;
      const gbpSub = econ.currency !== "GBP" ? `<div style="font-size:10.5px;color:#94a3b8">\u2248 ${fmtFull(econ.netMonthlyGbp, "GBP")}/mo GBP</div>` : "";
      return `
        <td>
          <div style="font-size:14px;font-weight:800;color:#fff">${fmtFull(econ.netMonthlyLocal, econ.currency)}<span style="font-size:10.5px;color:#94a3b8">/mo</span></div>
          ${gbpSub}
          <div style="font-size:10px;color:#94a3b8">Est. ${econ.effPct.toFixed(1)}% tax + social (${econ.isCustom ? "custom" : econ.band.source === "posted" ? "posted" : "band mid"})</div>
        </td>`;
    }).join("");

    const rowArbitrage = items.map(({ econ }) => {
      if (econ.band.isVolunteer || !econ.region) return `<td><span style="color:#64748b">${econ.band.isVolunteer ? "Volunteer" : "Loading regional data..."}</span></td>`;
      const m = econ.vsLocalMultiple;
      const col = m >= 1.15 ? "#34d399" : m >= 0.95 ? "#22d3ee" : "#fbbf24";
      const isBestReal = bestRealGbp > 0 && Math.abs(econ.realNetGbp - bestRealGbp) < 1;
      const isBestArb = bestMult > 0 && Math.abs((m || 0) - bestMult) < 0.005;
      return `
        <td>
          <div style="font-size:14px;font-weight:800;color:${col}">${m ? m.toFixed(2) + "\u00d7" : "N/A"} <span style="font-size:10.5px;color:#94a3b8">local median net</span></div>
          <div style="font-size:10.5px;color:#cbd5e1;margin-top:2px">Real Spend Equiv: <b>${fmtFull(econ.realNetGbp / 12, "GBP")}/mo</b> (UK-COL adj.)</div>
          ${isBestReal ? `<div class="gsr-cmp-winner">Highest Real Take-Home</div>` : isBestArb ? `<div class="gsr-cmp-winner">Best Local Arbitrage</div>` : ""}
        </td>`;
    }).join("");

    const rowRegion = items.map(({ econ }) => {
      const r = econ.region;
      if (!r) return `<td><span style="color:#64748b">Toggle After-Tax PPP once to index</span></td>`;
      return `
        <td>
          <div style="font-weight:700;color:#e2e8f0">${r.region_name} (${r.country_code})</div>
          <div style="font-size:10.5px;color:#94a3b8">Med. Net: ${fmtFull(r.median_net_monthly_local, r.currency)}/mo</div>
          <div style="font-size:10.5px;color:#94a3b8">COL: <b>${r.col_index}</b> \u00b7 Net PPP: <b>${r.net_ppp_index}</b></div>
        </td>`;
    }).join("");

    const rowMCO = items.map(({ mco }) => {
      if (!mco) return `<td><span style="color:#64748b">Independent Club</span></td>`;
      return `
        <td>
          <div style="font-weight:800;color:${mco.color}">${mco.name}</div>
          <div style="font-size:10px;color:#cbd5e1;margin-top:2px">Flagship: <b>${mco.flagship}</b></div>
          <div style="font-size:10px;color:#94a3b8;margin-top:2px">${mco.pathway}</div>
          <div style="margin-top:3px">${mco.roster.slice(0, 4).map((c) => `<span class="gsr-cmp-tag">${c}</span>`).join("")}</div>
        </td>`;
    }).join("");

    const rowUrgency = items.map(({ urg }) => {
      if (!urg) return `<td><span style="color:#64748b">N/A</span></td>`;
      const tierMap = {
        reposted:  [`Reposted${urg.repostCount > 1 ? ` \u00d7${urg.repostCount}` : ""} \u00b7 Urgent`, "#fda4af", "rgba(244,63,94,0.18)"],
        new_today: ["New Today (<24h)", "#34d399", "rgba(16,185,129,0.18)"],
        fresh:     [`Fresh (${urg.daysOpen}d open)`, "#67e8f9", "rgba(34,211,238,0.15)"],
        evergreen: [`Evergreen (${urg.daysOpen}d)`, "#fcd34d", "rgba(245,158,11,0.14)"],
        active:    [`Open ${urg.daysOpen ?? "?"}d`, "#cbd5e1", "rgba(148,163,184,0.12)"]
      };
      const [lbl, col, bg] = tierMap[urg.tier] || tierMap.active;
      const cadHtml = urg.cadence90d >= 2
        ? `<div style="font-size:10.5px;color:#ddd6fe;margin-top:4px">Club Cadence: <b>${urg.cadence90d} roles / 90d</b>${urg.totalSeen > urg.cadence90d ? ` (${urg.totalSeen} all-time)` : ""}</div>`
        : `<div style="font-size:10px;color:#94a3b8;margin-top:4px">Club Cadence: ${urg.cadence90d || 1} role / 90d</div>`;
      return `<td><span style="display:inline-block;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:800;color:${col};background:${bg}">${lbl}</span>${cadHtml}</td>`;
    }).join("");

    const rowDistance = items.map(({ dist }) => {
      if (!dist) return `<td><span style="color:#64748b">N/A</span></td>`;
      const isClosest = bestDistMi >= 0 && Math.abs(dist.miles - bestDistMi) < 0.05;
      const z = dist.zone;
      const safeHome = String(dist.homeLabel || "Home").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      return `
        <td>
          <div style="font-size:13px;font-weight:800;color:#fff">${dist.formatted}</div>
          <div style="font-size:10px;color:#94a3b8;margin-top:2px">From ${safeHome}</div>
          <div style="margin-top:4px"><span style="display:inline-block;padding:1px 6px;border-radius:999px;font-size:9.8px;font-weight:800;color:${z.color};background:${z.bg};border:1px solid ${z.color}55">${z.label}</span></div>
          ${isClosest ? `<div class="gsr-cmp-winner">Closest to Home</div>` : ""}
        </td>`;
    }).join("");

    const rowStack = items.map(({ o, stack }) => {
      const tools = stack && Array.isArray(stack.tools) ? stack.tools : [];
      const langLbl = stack ? stack.langDisplay : "English";
      const isEn = !stack || stack.isEnglish;
      const langStyle = isEn
        ? "color:#34d399;border-color:rgba(16,185,129,0.42);background:rgba(16,185,129,0.14)"
        : "color:#fdba74;border-color:rgba(251,146,60,0.45);background:rgba(251,146,60,0.16)";
      return `
      <td>
        <div style="margin-bottom:4px">
          <span class="gsr-cmp-tag" style="color:#38bdf8;border-color:rgba(56,189,248,0.35)">${o.workMode || "On-Site"}</span>
          <span class="gsr-cmp-tag">${o.discipline || "Scouting"}</span>
          <span class="gsr-cmp-tag" style="${langStyle}">${isEn ? "English JD" : langLbl + " JD"}</span>
        </div>
        <div>${tools.length ? tools.map((t) => `<span class="gsr-cmp-tag" style="color:#7dd3fc;border-color:rgba(56,189,248,0.38);background:rgba(56,189,248,0.12)">${t}</span>`).join("") : `<span style="color:#64748b;font-size:10.5px">No specific software listed</span>`}</div>
      </td>`;
    }).join("");

    body.innerHTML = `
      <table class="gsr-cmp-table">
        <thead><tr><th class="gsr-cmp-row-lbl" style="border-bottom:none"></th>${colHeaders}</tr></thead>
        <tbody>
          <tr><td class="gsr-cmp-row-lbl">Apply Priority Score</td>${rowPriority}</tr>
          <tr><td class="gsr-cmp-row-lbl">CV Semantic Fit</td>${rowCV}</tr>
          <tr><td class="gsr-cmp-row-lbl">2026 Gross Band &amp; Custom Offer</td>${rowGross}</tr>
          <tr><td class="gsr-cmp-row-lbl">Est. Monthly Net Take-Home</td>${rowNet}</tr>
          <tr><td class="gsr-cmp-row-lbl">Real Spending Power &amp; Arbitrage</td>${rowArbitrage}</tr>
          <tr><td class="gsr-cmp-row-lbl">Regional Baseline (UK=100)</td>${rowRegion}</tr>
          <tr><td class="gsr-cmp-row-lbl">MCO Network &amp; Mobility</td>${rowMCO}</tr>
          <tr><td class="gsr-cmp-row-lbl">Hiring Urgency &amp; Cadence</td>${rowUrgency}</tr>
          <tr><td class="gsr-cmp-row-lbl">Distance from Home</td>${rowDistance}</tr>
          <tr><td class="gsr-cmp-row-lbl">Work Mode, Stack &amp; Language</td>${rowStack}</tr>
        </tbody>
      </table>`;

    body.querySelectorAll("[data-offer-job]").forEach((inp) => {
      inp.addEventListener("change", (e) => {
        const jid = e.target.getAttribute("data-offer-job");
        const val = parseFloat(e.target.value);
        if (val > 0) cmpState.customOffers[jid] = val;
        else delete cmpState.customOffers[jid];
        persistCompare();
        renderComparatorDrawer();
      });
    });

    const expBtn = document.getElementById("gsrCompareExportBtn");
    if (expBtn) expBtn.onclick = () => exportComparisonMarkdown(items);
  }

  function openComparator() {
    cmpState.open = true;
    const bd = document.getElementById("gsrCompareBackdrop");
    if (bd) bd.classList.add("open");
    renderComparatorDrawer();
  }

  function closeComparator() {
    cmpState.open = false;
    const bd = document.getElementById("gsrCompareBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function mountUI() {
    injectStyles();
    if (!document.getElementById("gsrCompareTopBtn")) {
      const btn = document.createElement("button");
      btn.id = "gsrCompareTopBtn";
      btn.className = "btn hide-widget";
      btn.type = "button";
      btn.title = "Open Side-by-Side 3-Role Comparator (After-Tax Net + MCO + CV Fit)";
      btn.addEventListener("click", () => (cmpState.open ? closeComparator() : openComparator()));
      const anchor = document.getElementById("gsrPppBtn") || document.getElementById("gsrHealthBtn") || document.getElementById("coverageHealthBtn");
      if (anchor && anchor.parentElement) anchor.parentElement.insertBefore(btn, anchor);
      else {
        const topbar = document.querySelector(".topbar");
        if (topbar) topbar.appendChild(btn);
      }
      updateCompareButtonCount();
    }

    if (!document.getElementById("gsrCompareBackdrop")) {
      const bd = document.createElement("div");
      bd.id = "gsrCompareBackdrop";
      bd.innerHTML = `
        <div id="gsrCompareModal">
          <div class="gsr-cmp-header">
            <div class="gsr-cmp-title">Side-by-Side Role Comparator <span style="font-size:11px;font-weight:600;color:#94a3b8">(After-Tax Net \u00b7 MCO \u00b7 2026 Salary Bands)</span></div>
            <div class="gsr-cmp-toolbar">
              <select id="gsrCompareAddSel" class="gsr-cmp-add-sel"></select>
              <button type="button" class="btn" id="gsrCompareExportBtn">Export MD</button>
              <button type="button" class="btn" id="gsrCompareClearBtn">Clear</button>
              <button type="button" class="btn" id="gsrCompareCloseBtn">\u00d7</button>
            </div>
          </div>
          <div class="gsr-cmp-body" id="gsrCompareBody"></div>
        </div>`;
      document.body.appendChild(bd);

      bd.addEventListener("click", (e) => { if (e.target === bd) closeComparator(); });
      document.getElementById("gsrCompareCloseBtn").addEventListener("click", closeComparator);
      document.getElementById("gsrCompareClearBtn").addEventListener("click", clearCompare);
      document.getElementById("gsrCompareAddSel").addEventListener("change", (e) => {
        if (e.target.value) { toggleCompare(e.target.value, false); renderComparatorDrawer(); e.target.value = ""; }
      });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape" && cmpState.open) closeComparator(); });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountUI);
  else mountUI();

  window.GSRDecision = {
    findMCO, estimateSalaryBand, evaluateJobEconomics,
    renderPopupExtras, renderPopupCompareButton,
    toggleCompare, removeCompare, clearCompare, openComparator, closeComparator, MCO_GROUPS
  };
})();