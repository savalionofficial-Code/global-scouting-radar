/* ============================================================================
 * Global Scouting Radar -- JD Software Stack & Language Parser + Filter Chips
 * ============================================================================ */
(function () {
  "use strict";

  const STORAGE_KEY = "gsr_stack_lang_filter_v1";

  const TOOL_DEFS = [
    { id: "python",        label: "Python",        rx: /\bpython\b|\bpandas\b|\bpytorch\b|\bscikit[\s-]*learn\b/i },
    { id: "sql",           label: "SQL",           rx: /\bsql\b|\bpostgres(?:ql)?\b|\bbigquery\b|\bsnowflake\b|\bmysql\b/i },
    { id: "powerbi",       label: "Power BI",      rx: /\bpower\s*bi\b|\bdax\b/i },
    { id: "tableau",       label: "Tableau",       rx: /\btableau\b/i },
    { id: "r",             label: "R",             rx: /\br\s*studio\b|\brstats\b|\b(?:python|sql)\s*(?:,|\/|or|and|&)\s*r\b|\bprogramming\s+in\s+r\b/i },
    { id: "excel",         label: "Excel",         rx: /\bexcel\b|\bvba\b/i },
    { id: "wyscout",       label: "Wyscout",       rx: /\bwyscout\b/i },
    { id: "hudl",          label: "Hudl",          rx: /\bhudl\b|\bsportscode\b|\binstat\b/i },
    { id: "statsbomb",     label: "StatsBomb",     rx: /\bstatsbomb\b/i },
    { id: "opta",          label: "Opta",          rx: /\bopta\b|\bstats\s*perform\b/i },
    { id: "skillcorner",   label: "SkillCorner",   rx: /\bskillcorner\b|\bsecond\s*spectrum\b|\btracab\b/i },
    { id: "scouting_cert", label: "PFSA / FA ID",  rx: /\bpfsa\b|\bfa\s+(?:level\s+\d\s+)?talent\s+id\b|\bfa\s+scouting\b/i }
  ];

  const LANG_DEFS = [
    { id: "de",     label: "German",     rx: /\b(german|deutsch(?:e|en|kenntnisse)?|m\/w\/d|nachwuchsscout|nachwuchsleistungszentrum|werkstudent|koordinator\*?in|stellenausschreibung|bewerbung|spielanalyse|fu\u00dfball)\b/i },
    { id: "nl",     label: "Dutch",      rx: /\b(dutch|nederlands(?:e)?|vacature|jeugdscout|voetbalacademie|videoanalist|opleiding|meisjesvoetbal|dames-|relatiebeheerder|omgeving|scouting\s+rafc\s+zoekt)\b/i },
    { id: "fr",     label: "French",     rx: /\b(french|fran\u00e7ais|francais|stagiaire|stage\s+data|recrutement|actualit\u00e9s|f\/h|h\/f|analyse\s+vid\u00e9o|cellule\s+de\s+recrutement|entra\u00eeneur)\b/i },
    { id: "es",     label: "Spanish",    rx: /\b(spanish|espa\u00f1ol|espanol|ojeador|analista\s+t\u00e1ctico|cantera|f\u00fatbol\s+base)\b/i },
    { id: "it",     label: "Italian",    rx: /\b(italian|italiano|osservatore|settore\s+giovanile|calcio\s+giovanile)\b/i },
    { id: "pt",     label: "Portuguese", rx: /\b(portuguese|portugu\u00eas|portugues|prospe\u00e7\u00e3o|observa\u00e7\u00e3o|futebol\s+de\s+forma\u00e7\u00e3o|trabalhe\s+conosco)\b/i },
    { id: "nordic", label: "Nordic",     rx: /\b(swedish|svenska|danish|dansk|spelarutveckling|rekruttering|fodbold|fotbollsanalytiker)\b/i },
    { id: "ja",     label: "Japanese",   rx: /[\u3040-\u30ff\u4e00-\u9faf]|\bjapanese\b/i }
  ];

  const TOOL_BY_ID = {};
  TOOL_DEFS.forEach((t) => { TOOL_BY_ID[t.id] = t; });
  const LANG_BY_ID = {};
  LANG_DEFS.forEach((l) => { LANG_BY_ID[l.id] = l; });

  const sState = {
    expanded: false,
    englishOnly: false,
    matchMode: "any",
    toolStates: {},
    langStates: {}
  };

  function loadPrefs() {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && typeof saved === "object") {
        if (typeof saved.expanded === "boolean") sState.expanded = saved.expanded;
        if (typeof saved.englishOnly === "boolean") sState.englishOnly = saved.englishOnly;
        if (saved.matchMode === "any" || saved.matchMode === "all") sState.matchMode = saved.matchMode;
        if (saved.toolStates && typeof saved.toolStates === "object") sState.toolStates = saved.toolStates;
        if (saved.langStates && typeof saved.langStates === "object") sState.langStates = saved.langStates;
      }
    } catch (_) {}
  }

  function savePrefs() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(sState)); } catch (_) {}
  }

  loadPrefs();

  const parseCache = new Map();

  function parseRole(o) {
    if (!o) return { tools: [], langs: [], isEnglish: true };
    const key = `${o.id || ""}|${(o.title || "").length}|${(o.summary || "").length}`;
    if (parseCache.has(key)) return parseCache.get(key);

    const reqs = Array.isArray(o.requirements) ? o.requirements.join(" ") : "";
    const blob = `${o.title || ""} ${o.summary || ""} ${reqs}`;

    const tools = [];
    for (let i = 0; i < TOOL_DEFS.length; i++) {
      if (TOOL_DEFS[i].rx.test(blob)) tools.push(TOOL_DEFS[i].id);
    }

    const langs = [];
    for (let i = 0; i < LANG_DEFS.length; i++) {
      if (LANG_DEFS[i].rx.test(blob)) langs.push(LANG_DEFS[i].id);
    }

    const res = { tools, langs, isEnglish: langs.length === 0 };
    if (parseCache.size > 600) parseCache.clear();
    parseCache.set(key, res);
    return res;
  }

  function activeFilterCount() {
    let n = sState.englishOnly ? 1 : 0;
    Object.keys(sState.toolStates).forEach((k) => { if (sState.toolStates[k]) n++; });
    Object.keys(sState.langStates).forEach((k) => { if (sState.langStates[k]) n++; });
    return n;
  }

  function matchesFilter(o) {
    const parsed = parseRole(o);
    if (sState.englishOnly && !parsed.isEnglish) return false;

    const reqTools = [], excTools = [];
    Object.keys(sState.toolStates).forEach((k) => {
      if (sState.toolStates[k] === "include") reqTools.push(k);
      else if (sState.toolStates[k] === "exclude") excTools.push(k);
    });

    for (let i = 0; i < excTools.length; i++) {
      if (parsed.tools.includes(excTools[i])) return false;
    }
    if (reqTools.length > 0) {
      if (sState.matchMode === "all") {
        for (let i = 0; i < reqTools.length; i++) {
          if (!parsed.tools.includes(reqTools[i])) return false;
        }
      } else {
        let hit = false;
        for (let i = 0; i < reqTools.length; i++) {
          if (parsed.tools.includes(reqTools[i])) { hit = true; break; }
        }
        if (!hit) return false;
      }
    }

    const reqLangs = [], excLangs = [];
    Object.keys(sState.langStates).forEach((k) => {
      if (sState.langStates[k] === "include") reqLangs.push(k);
      else if (sState.langStates[k] === "exclude") excLangs.push(k);
    });

    for (let i = 0; i < excLangs.length; i++) {
      const l = excLangs[i];
      if (l === "en" && parsed.isEnglish) return false;
      if (l !== "en" && parsed.langs.includes(l)) return false;
    }
    if (reqLangs.length > 0) {
      let hit = false;
      for (let i = 0; i < reqLangs.length; i++) {
        const l = reqLangs[i];
        if ((l === "en" && parsed.isEnglish) || (l !== "en" && parsed.langs.includes(l))) { hit = true; break; }
      }
      if (!hit) return false;
    }

    return true;
  }

  function triggerRerender() {
    if (typeof window.GSR_RENDER_ALL === "function") {
      try { window.GSR_RENDER_ALL(); } catch (_) {}
    }
  }

  function cycleState(mapObj, id) {
    const cur = mapObj[id] || "";
    if (!cur) mapObj[id] = "include";
    else if (cur === "include") mapObj[id] = "exclude";
    else delete mapObj[id];
    savePrefs();
    renderChips();
    triggerRerender();
  }

  function clearFilters() {
    sState.englishOnly = false;
    sState.toolStates = {};
    sState.langStates = {};
    savePrefs();
    renderChips();
    triggerRerender();
  }

  function computeCounts() {
    const all = window.GSR_STATE && Array.isArray(window.GSR_STATE.opportunities) ? window.GSR_STATE.opportunities : [];
    const toolCounts = {};
    const langCounts = { en: 0 };
    TOOL_DEFS.forEach((t) => { toolCounts[t.id] = 0; });
    LANG_DEFS.forEach((l) => { langCounts[l.id] = 0; });

    for (let i = 0; i < all.length; i++) {
      const o = all[i];
      if (window.GSRCRM && typeof window.GSRCRM.isHidden === "function" && window.GSRCRM.isHidden(o)) continue;
      const p = parseRole(o);
      p.tools.forEach((tid) => { toolCounts[tid] = (toolCounts[tid] || 0) + 1; });
      if (p.isEnglish) langCounts.en++;
      p.langs.forEach((lid) => { langCounts[lid] = (langCounts[lid] || 0) + 1; });
    }
    return { toolCounts, langCounts };
  }

  function renderCardTags(o) {
    const p = parseRole(o);
    const out = [];
    p.tools.slice(0, 3).forEach((tid) => {
      const t = TOOL_BY_ID[tid];
      if (t) out.push(`<span class="badge gsr-stk-tool" title="Detected tool requirement in JD">${t.label}</span>`);
    });
    if (p.tools.length > 3) out.push(`<span class="badge gsr-stk-tool">+${p.tools.length - 3}</span>`);
    p.langs.slice(0, 2).forEach((lid) => {
      const l = LANG_BY_ID[lid];
      if (l) out.push(`<span class="badge gsr-stk-lang" title="Non-English JD or local language detected">${l.label}</span>`);
    });
    return out.join("");
  }

  function renderPopupTags(o) {
    const p = parseRole(o);
    if (!p.tools.length && !p.langs.length) return "";
    const chips = [];
    p.tools.forEach((tid) => {
      const t = TOOL_BY_ID[tid];
      if (t) chips.push(`<span class="gsr-stk-pchip gsr-stk-tool">${t.label}</span>`);
    });
    if (p.langs.length) {
      p.langs.forEach((lid) => {
        const l = LANG_BY_ID[lid];
        if (l) chips.push(`<span class="gsr-stk-pchip gsr-stk-lang">${l.label} JD / Lang</span>`);
      });
    } else {
      chips.push(`<span class="gsr-stk-pchip gsr-stk-en">English JD</span>`);
    }
    return `<div class="gsr-stk-popup-strip">${chips.join("")}</div>`;
  }

  function injectStyles() {
    if (document.getElementById("gsrStackStyles")) return;
    const style = document.createElement("style");
    style.id = "gsrStackStyles";
    style.textContent = `
      #gsrStackFilterBox { border-bottom: 1px solid rgba(255,255,255,0.08); background: rgba(15,23,42,0.38); }
      .gsr-stk-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 6px 10px; }
      .gsr-stk-title-btn {
        background: none; border: none; color: #e2e8f0; font-size: 10.5px; font-weight: 800;
        text-transform: uppercase; letter-spacing: 0.05em; cursor: pointer;
        display: inline-flex; align-items: center; gap: 5px; padding: 0;
      }
      .gsr-stk-title-btn:hover { color: #fff; }
      .gsr-stk-active-dot {
        font-size: 9.5px; font-weight: 800; padding: 1px 5px; border-radius: 999px;
        background: rgba(34,211,238,0.22); color: #67e8f9; border: 1px solid rgba(34,211,238,0.45);
      }
      .gsr-stk-en-toggle { display: inline-flex; align-items: center; gap: 4px; font-size: 10.2px; font-weight: 700; color: #34d399; cursor: pointer; white-space: nowrap; }
      #gsrStackBody { padding: 2px 10px 8px; }
      .gsr-stk-sec-head { display: flex; align-items: center; justify-content: space-between; margin: 5px 0 4px; font-size: 9.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: #94a3b8; }
      .gsr-stk-mini-btn { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14); color: #cbd5e1; border-radius: 5px; padding: 1px 6px; font-size: 9.5px; font-weight: 700; cursor: pointer; }
      .gsr-stk-mini-btn:hover { color: #fff; border-color: rgba(255,255,255,0.34); }
      .gsr-stk-chips { display: flex; flex-wrap: wrap; gap: 4px; }
      .gsr-stk-chip {
        display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px; border-radius: 999px;
        border: 1px solid rgba(255,255,255,0.14); background: rgba(255,255,255,0.04); color: #cbd5e1;
        font-size: 10.2px; font-weight: 700; cursor: pointer; transition: all 0.14s ease;
      }
      .gsr-stk-chip:hover { border-color: rgba(255,255,255,0.35); color: #fff; }
      .gsr-stk-chip .cnt { font-size: 9.2px; padding: 0 4px; border-radius: 999px; background: rgba(255,255,255,0.08); color: #94a3b8; }
      .gsr-stk-chip.zero { opacity: 0.45; }
      .gsr-stk-chip.st-include { background: rgba(34,211,238,0.22); border-color: #22d3ee; color: #ecfeff; }
      .gsr-stk-chip.st-include .cnt { background: rgba(34,211,238,0.28); color: #fff; }
      .gsr-stk-chip.st-exclude { background: rgba(244,63,94,0.22); border-color: #fb7185; color: #ffe4e6; text-decoration: line-through; }
      .gsr-stk-chip.st-exclude .cnt { background: rgba(244,63,94,0.3); color: #fff; text-decoration: none; }
      .gsr-stk-hint { font-size: 9.5px; color: #64748b; margin-top: 5px; }
      .gsr-stk-tool { background: rgba(56,189,248,0.14) !important; color: #7dd3fc !important; border-color: rgba(56,189,248,0.38) !important; }
      .gsr-stk-lang { background: rgba(251,146,60,0.16) !important; color: #fdba74 !important; border-color: rgba(251,146,60,0.42) !important; }
      .gsr-stk-en { background: rgba(16,185,129,0.14); color: #34d399; border: 1px solid rgba(16,185,129,0.38); }
      .gsr-stk-popup-strip { display: flex; flex-wrap: wrap; gap: 4px; margin: 5px 0 4px; }
      .gsr-stk-pchip { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 5px; font-size: 9.8px; font-weight: 700; border: 1px solid; }
      body.widget-mode #gsrStackFilterBox { display: none !important; }
    `;
    document.head.appendChild(style);
  }

  function renderChips() {
    const body = document.getElementById("gsrStackBody");
    const chev = document.getElementById("gsrStackChev");
    const badge = document.getElementById("gsrStackActiveBadge");
    const enChk = document.getElementById("gsrStackEnChk");
    const toolsEl = document.getElementById("gsrStackToolChips");
    const langsEl = document.getElementById("gsrStackLangChips");
    const modeBtn = document.getElementById("gsrStackModeBtn");
    const clrBtn = document.getElementById("gsrStackClearBtn");
    if (!body || !toolsEl || !langsEl) return;

    body.style.display = sState.expanded ? "block" : "none";
    if (chev) chev.textContent = sState.expanded ? "\u25b4" : "\u25be";
    if (enChk) enChk.checked = sState.englishOnly;

    const activeN = activeFilterCount();
    if (badge) { badge.textContent = `${activeN} active`; badge.style.display = activeN > 0 ? "inline-block" : "none"; }
    if (clrBtn) clrBtn.style.display = activeN > 0 ? "inline-block" : "none";
    if (modeBtn) modeBtn.textContent = sState.matchMode === "all" ? "Match: ALL" : "Match: ANY";

    const { toolCounts, langCounts } = computeCounts();
    const coreTools = new Set(["python", "sql", "powerbi", "wyscout", "hudl", "statsbomb", "opta", "tableau"]);
    const visibleTools = TOOL_DEFS.filter((t) => coreTools.has(t.id) || (toolCounts[t.id] || 0) > 0 || sState.toolStates[t.id]);

    toolsEl.innerHTML = visibleTools.map((t) => {
      const st = sState.toolStates[t.id] || "";
      const cnt = toolCounts[t.id] || 0;
      const prefix = st === "include" ? "+ " : st === "exclude" ? "\u2715 " : "";
      const cls = `gsr-stk-chip${st ? ` st-${st}` : ""}${cnt === 0 && !st ? " zero" : ""}`;
      return `<button type="button" class="${cls}" data-stk-tool="${t.id}" title="Click: Require ${t.label} | 2nd click: Exclude ${t.label} | 3rd click: Clear">${prefix}${t.label} <span class="cnt">${cnt}</span></button>`;
    }).join("");

    toolsEl.querySelectorAll("[data-stk-tool]").forEach((btn) => {
      btn.addEventListener("click", () => cycleState(sState.toolStates, btn.getAttribute("data-stk-tool")));
    });

    const langItems = [{ id: "en", label: "English JD" }].concat(
      LANG_DEFS.filter((l) => (langCounts[l.id] || 0) > 0 || sState.langStates[l.id])
    );

    langsEl.innerHTML = langItems.map((l) => {
      const st = sState.langStates[l.id] || "";
      const cnt = langCounts[l.id] || 0;
      const prefix = st === "include" ? "+ " : st === "exclude" ? "\u2715 " : "";
      const cls = `gsr-stk-chip${st ? ` st-${st}` : ""}`;
      return `<button type="button" class="${cls}" data-stk-lang="${l.id}" title="Click: Require ${l.label} | 2nd click: Exclude ${l.label} | 3rd click: Clear">${prefix}${l.label} <span class="cnt">${cnt}</span></button>`;
    }).join("");

    langsEl.querySelectorAll("[data-stk-lang]").forEach((btn) => {
      btn.addEventListener("click", () => cycleState(sState.langStates, btn.getAttribute("data-stk-lang")));
    });
  }

  function mountBox() {
    injectStyles();
    if (document.getElementById("gsrStackFilterBox")) return;
    const cardsList = document.getElementById("cardsList");
    if (!cardsList || !cardsList.parentElement) return;

    const box = document.createElement("div");
    box.id = "gsrStackFilterBox";
    box.innerHTML = `
      <div class="gsr-stk-head">
        <button type="button" class="gsr-stk-title-btn" id="gsrStackExpandBtn" title="Filter by parsed JD software stack & language">
          <span>Stack &amp; Lang</span>
          <span id="gsrStackChev">\u25be</span>
          <span id="gsrStackActiveBadge" class="gsr-stk-active-dot" style="display:none">0 active</span>
        </button>
        <label class="gsr-stk-en-toggle" title="Hide non-English / local-language-required postings">
          <input type="checkbox" id="gsrStackEnChk" />
          <span>English Only</span>
        </label>
      </div>
      <div id="gsrStackBody">
        <div class="gsr-stk-sec-head">
          <span>Software &amp; Certs</span>
          <div style="display:flex;gap:4px">
            <button type="button" class="gsr-stk-mini-btn" id="gsrStackModeBtn" title="Toggle whether multiple required tools match ANY or ALL">Match: ANY</button>
            <button type="button" class="gsr-stk-mini-btn" id="gsrStackClearBtn" style="display:none">Clear</button>
          </div>
        </div>
        <div class="gsr-stk-chips" id="gsrStackToolChips"></div>
        <div class="gsr-stk-sec-head" style="margin-top:7px"><span>JD Language</span></div>
        <div class="gsr-stk-chips" id="gsrStackLangChips"></div>
        <div class="gsr-stk-hint">1st click: require (+) \u00b7 2nd click: exclude (\u2715) \u00b7 3rd click: clear</div>
      </div>`;

    cardsList.parentElement.insertBefore(box, cardsList);

    document.getElementById("gsrStackExpandBtn").addEventListener("click", () => {
      sState.expanded = !sState.expanded; savePrefs(); renderChips();
    });
    document.getElementById("gsrStackEnChk").addEventListener("change", (e) => {
      sState.englishOnly = !!e.target.checked; savePrefs(); renderChips(); triggerRerender();
    });
    document.getElementById("gsrStackModeBtn").addEventListener("click", () => {
      sState.matchMode = sState.matchMode === "all" ? "any" : "all"; savePrefs(); renderChips(); triggerRerender();
    });
    document.getElementById("gsrStackClearBtn").addEventListener("click", clearFilters);

    renderChips();
    if (activeFilterCount() > 0) triggerRerender();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mountBox);
  else mountBox();

  function getLabels(o) {
    const p = parseRole(o);
    const tools = p.tools.map((id) => (TOOL_BY_ID[id] ? TOOL_BY_ID[id].label : id));
    const langs = p.langs.map((id) => (LANG_BY_ID[id] ? LANG_BY_ID[id].label : id));
    return {
      tools,
      langs,
      isEnglish: p.isEnglish,
      langDisplay: langs.length ? langs.join(", ") : "English"
    };
  }

  window.GSRStack = {
    parseRole, getLabels, matchesFilter, clearFilters,
    refreshCounts: renderChips, renderCardTags, renderPopupTags,
    TOOL_DEFS, LANG_DEFS
  };
})();