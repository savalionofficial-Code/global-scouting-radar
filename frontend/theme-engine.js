(function initGsrThemeEngine() {
  "use strict";

  const STORAGE_KEY = "gsr_display_prefs_v1";

  const DEFAULT_PREFS = {
    schema_version: "1.0",
    theme: "plain",
    skin: "plain_purple",
    pattern_intensity: "balanced",
    sync_map_basemap: true,
    reduced_effects: false
  };

  function makeSkin(id, theme, name, polarity, redFamily, t) {
    return {
      id: id,
      theme: theme,
      name: name,
      polarity: polarity,
      map_polarity: polarity,
      red_family: !!redFamily,
      tokens: t
    };
  }

  const THEME_CATALOG = [
    {
      id: "plain",
      name: "Plain Theme",
      tagline: "Matte flat surfaces, crisp 1px borders, zero blur overhead",
      skins: [
        makeSkin("plain_light", "plain", "Light Skin", "light", false, {
          canvas: "#f4f6fa", surface: "#ffffff", elevated: "#eef2f7", modal: "#ffffff", input: "#f8fafc",
          textPrimary: "#0f172a", textSecondary: "#334155", textMuted: "#64748b",
          borderSubtle: "rgba(15,23,42,0.12)", borderStrong: "rgba(79,70,229,0.42)",
          accent: "#4f46e5", accent2: "#3730a3", accentSoft: "rgba(79,70,229,0.12)", accentBorder: "rgba(79,70,229,0.42)", accentOnFill: "#ffffff",
          swirlA: "rgba(79,70,229,0.12)", swirlB: "rgba(14,165,233,0.1)", swirlC: "rgba(99,102,241,0.1)", gridLine: "rgba(15,23,42,0.06)"
        }),
        makeSkin("plain_dark", "plain", "Dark Skin", "dark", false, {
          canvas: "#0b0d12", surface: "#141720", elevated: "#1c202c", modal: "#10131b", input: "#090b10",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.11)", borderStrong: "rgba(129,140,248,0.45)",
          accent: "#6366f1", accent2: "#4338ca", accentSoft: "rgba(99,102,241,0.18)", accentBorder: "rgba(129,140,248,0.5)", accentOnFill: "#ffffff",
          swirlA: "rgba(99,102,241,0.2)", swirlB: "rgba(56,189,248,0.14)", swirlC: "rgba(148,163,184,0.12)", gridLine: "rgba(255,255,255,0.05)"
        }),
        makeSkin("plain_blue", "plain", "Blue Skin", "dark", false, {
          canvas: "#071122", surface: "#0e1c36", elevated: "#142748", modal: "#0b172c", input: "#060e1c",
          textPrimary: "#f0f9ff", textSecondary: "#bae6fd", textMuted: "#7dd3fc",
          borderSubtle: "rgba(125,211,252,0.16)", borderStrong: "rgba(56,189,248,0.52)",
          accent: "#0284c7", accent2: "#0369a1", accentSoft: "rgba(56,189,248,0.18)", accentBorder: "rgba(56,189,248,0.55)", accentOnFill: "#ffffff",
          swirlA: "rgba(56,189,248,0.22)", swirlB: "rgba(37,99,235,0.2)", swirlC: "rgba(14,165,233,0.16)", gridLine: "rgba(125,211,252,0.08)"
        }),
        makeSkin("plain_purple", "plain", "Purple Skin", "dark", false, {
          canvas: "#0d0b16", surface: "#151226", elevated: "#1d1836", modal: "#110e1f", input: "#090712",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.11)", borderStrong: "rgba(167,139,250,0.48)",
          accent: "#7c3aed", accent2: "#5b21b6", accentSoft: "rgba(124,58,237,0.2)", accentBorder: "rgba(167,139,250,0.55)", accentOnFill: "#ffffff",
          swirlA: "rgba(139,92,246,0.24)", swirlB: "rgba(45,212,191,0.16)", swirlC: "rgba(99,102,241,0.18)", gridLine: "rgba(167,139,250,0.07)"
        }),
        makeSkin("plain_red", "plain", "Red Skin", "dark", true, {
          canvas: "#14090c", surface: "#221015", elevated: "#2e151d", modal: "#1a0c10", input: "#10070a",
          textPrimary: "#fff1f2", textSecondary: "#fecdd3", textMuted: "#fda4af",
          borderSubtle: "rgba(253,164,175,0.16)", borderStrong: "rgba(244,63,94,0.55)",
          accent: "#e11d48", accent2: "#9f1239", accentSoft: "rgba(225,29,72,0.22)", accentBorder: "rgba(251,113,133,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(225,29,72,0.24)", swirlB: "rgba(245,158,11,0.16)", swirlC: "rgba(159,18,57,0.22)", gridLine: "rgba(253,164,175,0.07)"
        })
      ]
    },
    {
      id: "gloss",
      name: "Gloss Theme",
      tagline: "Specular top-edge sheen, frosted glass bevels & studio polish",
      skins: [
        makeSkin("gloss_pearl", "gloss", "Pearl Frost", "light", false, {
          canvas: "#e9eff7", surface: "rgba(255,255,255,0.82)", elevated: "rgba(241,245,249,0.92)", modal: "rgba(248,250,252,0.94)", input: "#ffffff",
          textPrimary: "#0f172a", textSecondary: "#334155", textMuted: "#64748b",
          borderSubtle: "rgba(15,23,42,0.14)", borderStrong: "rgba(37,99,235,0.48)",
          accent: "#2563eb", accent2: "#1d4ed8", accentSoft: "rgba(37,99,235,0.14)", accentBorder: "rgba(59,130,246,0.5)", accentOnFill: "#ffffff",
          swirlA: "rgba(59,130,246,0.16)", swirlB: "rgba(14,165,233,0.14)", swirlC: "rgba(148,163,184,0.15)", gridLine: "rgba(15,23,42,0.06)"
        }),
        makeSkin("gloss_obsidian", "gloss", "Obsidian Glass", "dark", false, {
          canvas: "#06080c", surface: "rgba(18,22,31,0.82)", elevated: "rgba(28,34,48,0.88)", modal: "rgba(12,15,22,0.92)", input: "#07090e",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.16)", borderStrong: "rgba(103,232,249,0.5)",
          accent: "#0891b2", accent2: "#155e75", accentSoft: "rgba(34,211,238,0.18)", accentBorder: "rgba(103,232,249,0.55)", accentOnFill: "#ffffff",
          swirlA: "rgba(34,211,238,0.2)", swirlB: "rgba(148,163,184,0.16)", swirlC: "rgba(56,189,248,0.14)", gridLine: "rgba(255,255,255,0.07)"
        }),
        makeSkin("gloss_sapphire", "gloss", "Sapphire Chrome", "dark", false, {
          canvas: "#061026", surface: "rgba(13,29,62,0.82)", elevated: "rgba(20,42,88,0.88)", modal: "rgba(9,20,46,0.93)", input: "#050d1f",
          textPrimary: "#f0f9ff", textSecondary: "#bae6fd", textMuted: "#7dd3fc",
          borderSubtle: "rgba(125,211,252,0.22)", borderStrong: "rgba(56,189,248,0.6)",
          accent: "#0ea5e9", accent2: "#0369a1", accentSoft: "rgba(14,165,233,0.22)", accentBorder: "rgba(56,189,248,0.6)", accentOnFill: "#ffffff",
          swirlA: "rgba(14,165,233,0.25)", swirlB: "rgba(99,102,241,0.2)", swirlC: "rgba(56,189,248,0.18)", gridLine: "rgba(186,230,253,0.08)"
        }),
        makeSkin("gloss_emerald", "gloss", "Emerald Floodlight", "dark", false, {
          canvas: "#051410", surface: "rgba(10,33,26,0.82)", elevated: "rgba(15,48,38,0.88)", modal: "rgba(7,24,19,0.93)", input: "#040f0c",
          textPrimary: "#ecfdf5", textSecondary: "#a7f3d0", textMuted: "#6ee7b7",
          borderSubtle: "rgba(110,231,183,0.2)", borderStrong: "rgba(52,211,153,0.58)",
          accent: "#10b981", accent2: "#047857", accentSoft: "rgba(16,185,129,0.2)", accentBorder: "rgba(52,211,153,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(16,185,129,0.24)", swirlB: "rgba(45,212,191,0.18)", swirlC: "rgba(5,150,105,0.2)", gridLine: "rgba(110,231,183,0.08)"
        }),
        makeSkin("gloss_ruby", "gloss", "Ruby Lacquer", "dark", true, {
          canvas: "#16070d", surface: "rgba(38,13,24,0.82)", elevated: "rgba(54,18,34,0.88)", modal: "rgba(26,9,17,0.93)", input: "#11050a",
          textPrimary: "#fff1f2", textSecondary: "#fecdd3", textMuted: "#fda4af",
          borderSubtle: "rgba(253,164,175,0.22)", borderStrong: "rgba(244,63,94,0.6)",
          accent: "#f43f5e", accent2: "#be123c", accentSoft: "rgba(244,63,94,0.22)", accentBorder: "rgba(251,113,133,0.6)", accentOnFill: "#ffffff",
          swirlA: "rgba(244,63,94,0.26)", swirlB: "rgba(251,191,36,0.16)", swirlC: "rgba(190,18,60,0.22)", gridLine: "rgba(253,164,175,0.08)"
        })
      ]
    },
    {
      id: "swirl",
      name: "Swirl Theme",
      tagline: "Fluid SVG swirl ribbons & soft colour meshes behind frosted cards",
      skins: [
        makeSkin("swirl_aurora", "swirl", "Aurora Violet", "dark", false, {
          canvas: "#0a0a18", surface: "rgba(20,18,40,0.78)", elevated: "rgba(28,25,54,0.86)", modal: "#0e0c1e", input: "#080714",
          textPrimary: "#f8fafc", textSecondary: "#ddd6fe", textMuted: "#a5b4fc",
          borderSubtle: "rgba(167,139,250,0.2)", borderStrong: "rgba(45,212,191,0.52)",
          accent: "#8b5cf6", accent2: "#0d9488", accentSoft: "rgba(139,92,246,0.22)", accentBorder: "rgba(167,139,250,0.55)", accentOnFill: "#ffffff",
          swirlA: "rgba(139,92,246,0.34)", swirlB: "rgba(20,184,166,0.28)", swirlC: "rgba(59,130,246,0.24)", gridLine: "rgba(255,255,255,0.06)"
        }),
        makeSkin("swirl_ocean", "swirl", "Ocean Current", "dark", false, {
          canvas: "#04111d", surface: "rgba(10,28,46,0.78)", elevated: "rgba(14,39,64,0.86)", modal: "#071829", input: "#040e18",
          textPrimary: "#f0fdfa", textSecondary: "#bae6fd", textMuted: "#7dd3fc",
          borderSubtle: "rgba(56,189,248,0.2)", borderStrong: "rgba(45,212,191,0.55)",
          accent: "#06b6d4", accent2: "#0284c7", accentSoft: "rgba(6,182,212,0.22)", accentBorder: "rgba(34,211,238,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(6,182,212,0.34)", swirlB: "rgba(37,99,235,0.28)", swirlC: "rgba(16,185,129,0.22)", gridLine: "rgba(125,211,252,0.07)"
        }),
        makeSkin("swirl_solar", "swirl", "Solar Ember", "dark", true, {
          canvas: "#140b09", surface: "rgba(35,19,15,0.8)", elevated: "rgba(48,26,20,0.88)", modal: "#1b0f0c", input: "#100807",
          textPrimary: "#fff7ed", textSecondary: "#fed7aa", textMuted: "#fdba74",
          borderSubtle: "rgba(251,146,60,0.22)", borderStrong: "rgba(249,115,22,0.58)",
          accent: "#ea580c", accent2: "#b91c1c", accentSoft: "rgba(234,88,12,0.24)", accentBorder: "rgba(251,146,60,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(249,115,22,0.34)", swirlB: "rgba(225,29,72,0.26)", swirlC: "rgba(245,158,11,0.24)", gridLine: "rgba(253,186,116,0.07)"
        }),
        makeSkin("swirl_botanical", "swirl", "Botanical Mist", "light", false, {
          canvas: "#f2f7f4", surface: "rgba(255,255,255,0.84)", elevated: "rgba(236,247,241,0.92)", modal: "#f7fbf9", input: "#ffffff",
          textPrimary: "#0f2419", textSecondary: "#2c4c3b", textMuted: "#557a66",
          borderSubtle: "rgba(15,36,25,0.12)", borderStrong: "rgba(5,150,105,0.45)",
          accent: "#059669", accent2: "#047857", accentSoft: "rgba(5,150,105,0.14)", accentBorder: "rgba(16,185,129,0.46)", accentOnFill: "#ffffff",
          swirlA: "rgba(16,185,129,0.18)", swirlB: "rgba(20,184,166,0.15)", swirlC: "rgba(132,204,22,0.14)", gridLine: "rgba(15,36,25,0.05)"
        }),
        makeSkin("swirl_nebula", "swirl", "Nebula Rose", "dark", false, {
          canvas: "#12091c", surface: "rgba(31,16,48,0.8)", elevated: "rgba(44,22,68,0.88)", modal: "#170c24", input: "#0d0615",
          textPrimary: "#fdf4ff", textSecondary: "#f5d0fe", textMuted: "#e879f9",
          borderSubtle: "rgba(232,121,249,0.2)", borderStrong: "rgba(217,70,239,0.55)",
          accent: "#c026d3", accent2: "#7e22ce", accentSoft: "rgba(192,38,211,0.22)", accentBorder: "rgba(232,121,249,0.55)", accentOnFill: "#ffffff",
          swirlA: "rgba(217,70,239,0.34)", swirlB: "rgba(99,102,241,0.26)", swirlC: "rgba(244,63,94,0.22)", gridLine: "rgba(245,208,254,0.07)"
        })
      ]
    },
    {
      id: "tactical",
      name: "Tactical Theme",
      tagline: "Football-native pitch grids, scouting blueprints & control-room lines",
      skins: [
        makeSkin("tactical_turf", "tactical", "Pitch Turf", "dark", false, {
          canvas: "#071710", surface: "#0d241a", elevated: "#123224", modal: "#0a1d15", input: "#05120c",
          textPrimary: "#ecfdf5", textSecondary: "#bbf7d0", textMuted: "#86efac",
          borderSubtle: "rgba(187,247,208,0.16)", borderStrong: "rgba(52,211,153,0.54)",
          accent: "#16a34a", accent2: "#15803d", accentSoft: "rgba(34,197,94,0.2)", accentBorder: "rgba(74,222,128,0.52)", accentOnFill: "#ffffff",
          swirlA: "rgba(34,197,94,0.2)", swirlB: "rgba(16,185,129,0.14)", swirlC: "rgba(255,255,255,0.08)", gridLine: "rgba(255,255,255,0.06)"
        }),
        makeSkin("tactical_chalk", "tactical", "Chalkboard Slate", "dark", false, {
          canvas: "#14191f", surface: "#1d242d", elevated: "#26303c", modal: "#181e26", input: "#101419",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.14)", borderStrong: "rgba(250,204,21,0.5)",
          accent: "#eab308", accent2: "#ca8a04", accentSoft: "rgba(234,179,8,0.18)", accentBorder: "rgba(250,204,21,0.52)", accentOnFill: "#0f172a",
          swirlA: "rgba(234,179,8,0.18)", swirlB: "rgba(56,189,248,0.14)", swirlC: "rgba(148,163,184,0.12)", gridLine: "rgba(255,255,255,0.06)"
        }),
        makeSkin("tactical_blueprint", "tactical", "Scouting Blueprint", "dark", false, {
          canvas: "#091833", surface: "#0f244a", elevated: "#153161", modal: "#0c1e3e", input: "#071329",
          textPrimary: "#f0f9ff", textSecondary: "#bae6fd", textMuted: "#7dd3fc",
          borderSubtle: "rgba(125,211,252,0.22)", borderStrong: "rgba(34,211,238,0.62)",
          accent: "#06b6d4", accent2: "#0369a1", accentSoft: "rgba(6,182,212,0.22)", accentBorder: "rgba(34,211,238,0.6)", accentOnFill: "#ffffff",
          swirlA: "rgba(6,182,212,0.22)", swirlB: "rgba(59,130,246,0.2)", swirlC: "rgba(125,211,252,0.16)", gridLine: "rgba(125,211,252,0.11)"
        }),
        makeSkin("tactical_parchment", "tactical", "Dossier Parchment", "light", false, {
          canvas: "#f5f1e6", surface: "#fcfaf4", elevated: "#ece5d5", modal: "#faf7ef", input: "#ffffff",
          textPrimary: "#1f2937", textSecondary: "#4b5563", textMuted: "#6b7280",
          borderSubtle: "rgba(31,41,55,0.14)", borderStrong: "rgba(21,128,61,0.45)",
          accent: "#15803d", accent2: "#166534", accentSoft: "rgba(21,128,61,0.13)", accentBorder: "rgba(22,163,74,0.45)", accentOnFill: "#ffffff",
          swirlA: "rgba(21,128,61,0.12)", swirlB: "rgba(180,83,9,0.1)", swirlC: "rgba(107,114,128,0.1)", gridLine: "rgba(31,41,55,0.06)"
        }),
        makeSkin("tactical_var", "tactical", "VAR Control Room", "dark", false, {
          canvas: "#101216", surface: "#181b22", elevated: "#21252f", modal: "#14171d", input: "#0b0d10",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.12)", borderStrong: "rgba(245,158,11,0.55)",
          accent: "#f59e0b", accent2: "#d97706", accentSoft: "rgba(245,158,11,0.2)", accentBorder: "rgba(251,191,36,0.55)", accentOnFill: "#0f172a",
          swirlA: "rgba(245,158,11,0.2)", swirlB: "rgba(20,184,166,0.16)", swirlC: "rgba(148,163,184,0.12)", gridLine: "rgba(255,255,255,0.05)"
        })
      ]
    },
    {
      id: "carbon",
      name: "Carbon Theme",
      tagline: "Precision diagonal micro-weave, tighter radii & telemetry contrast",
      skins: [
        makeSkin("carbon_stealth", "carbon", "Stealth Carbon", "dark", false, {
          canvas: "#0b0d11", surface: "#13161d", elevated: "#1b2029", modal: "#0f1218", input: "#080a0d",
          textPrimary: "#f8fafc", textSecondary: "#cbd5e1", textMuted: "#94a3b8",
          borderSubtle: "rgba(255,255,255,0.12)", borderStrong: "rgba(6,182,212,0.56)",
          accent: "#06b6d4", accent2: "#0e7490", accentSoft: "rgba(6,182,212,0.2)", accentBorder: "rgba(34,211,238,0.55)", accentOnFill: "#042f2e",
          swirlA: "rgba(6,182,212,0.18)", swirlB: "rgba(148,163,184,0.14)", swirlC: "rgba(56,189,248,0.12)", gridLine: "rgba(255,255,255,0.04)"
        }),
        makeSkin("carbon_titanium", "carbon", "Titanium Day", "light", false, {
          canvas: "#e9edf2", surface: "#f8fafc", elevated: "#dfe5ee", modal: "#f1f5f9", input: "#ffffff",
          textPrimary: "#0f172a", textSecondary: "#334155", textMuted: "#64748b",
          borderSubtle: "rgba(15,23,42,0.15)", borderStrong: "rgba(37,99,235,0.48)",
          accent: "#2563eb", accent2: "#1e40af", accentSoft: "rgba(37,99,235,0.13)", accentBorder: "rgba(37,99,235,0.48)", accentOnFill: "#ffffff",
          swirlA: "rgba(37,99,235,0.12)", swirlB: "rgba(100,116,139,0.12)", swirlC: "rgba(148,163,184,0.12)", gridLine: "rgba(15,23,42,0.05)"
        }),
        makeSkin("carbon_volt", "carbon", "Volt Analytics", "dark", false, {
          canvas: "#0d0f12", surface: "#16191f", elevated: "#1f242c", modal: "#12151a", input: "#090b0d",
          textPrimary: "#f7fee7", textSecondary: "#d9f99d", textMuted: "#a3e635",
          borderSubtle: "rgba(163,230,53,0.18)", borderStrong: "rgba(132,204,22,0.58)",
          accent: "#84cc16", accent2: "#4d7c0f", accentSoft: "rgba(132,204,22,0.2)", accentBorder: "rgba(163,230,53,0.58)", accentOnFill: "#0f172a",
          swirlA: "rgba(132,204,22,0.22)", swirlB: "rgba(16,185,129,0.16)", swirlC: "rgba(163,230,53,0.14)", gridLine: "rgba(163,230,53,0.05)"
        }),
        makeSkin("carbon_cobalt", "carbon", "Cobalt Forge", "dark", false, {
          canvas: "#0a101d", surface: "#121b2e", elevated: "#1a2742", modal: "#0e1526", input: "#070c16",
          textPrimary: "#eff6ff", textSecondary: "#bfdbfe", textMuted: "#93c5fd",
          borderSubtle: "rgba(147,197,253,0.18)", borderStrong: "rgba(59,130,246,0.58)",
          accent: "#3b82f6", accent2: "#1d4ed8", accentSoft: "rgba(59,130,246,0.22)", accentBorder: "rgba(96,165,250,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(59,130,246,0.24)", swirlB: "rgba(37,99,235,0.2)", swirlC: "rgba(14,165,233,0.16)", gridLine: "rgba(147,197,253,0.05)"
        }),
        makeSkin("carbon_crimson", "carbon", "Crimson Apex", "dark", true, {
          canvas: "#0e0b0c", surface: "#1a1316", elevated: "#261c20", modal: "#140f11", input: "#0a0809",
          textPrimary: "#fef2f2", textSecondary: "#fecaca", textMuted: "#fca5a5",
          borderSubtle: "rgba(252,165,165,0.18)", borderStrong: "rgba(239,68,68,0.58)",
          accent: "#ef4444", accent2: "#b91c1c", accentSoft: "rgba(239,68,68,0.22)", accentBorder: "rgba(248,113,113,0.58)", accentOnFill: "#ffffff",
          swirlA: "rgba(239,68,68,0.24)", swirlB: "rgba(245,158,11,0.16)", swirlC: "rgba(185,28,28,0.2)", gridLine: "rgba(252,165,165,0.05)"
        })
      ]
    }
  ];

  const SKIN_INDEX = {};
  const THEME_INDEX = {};
  THEME_CATALOG.forEach((th) => {
    THEME_INDEX[th.id] = th;
    (th.skins || []).forEach((sk) => {
      SKIN_INDEX[sk.id] = sk;
    });
  });

  function normalizePrefs(raw) {
    const src = (raw && typeof raw === "object") ? raw : {};
    let skinId = String(src.skin || DEFAULT_PREFS.skin).trim().toLowerCase();
    let skinObj = SKIN_INDEX[skinId];
    if (!skinObj) {
      const thId = String(src.theme || DEFAULT_PREFS.theme).trim().toLowerCase();
      const thObj = THEME_INDEX[thId] || THEME_INDEX[DEFAULT_PREFS.theme];
      skinObj = thObj.skins[0];
      skinId = skinObj.id;
    }
    const pat = String(src.pattern_intensity || DEFAULT_PREFS.pattern_intensity).trim().toLowerCase();
    const patternIntensity = (pat === "subtle" || pat === "balanced" || pat === "vivid") ? pat : "balanced";
    return {
      schema_version: "1.0",
      theme: skinObj.theme,
      skin: skinObj.id,
      pattern_intensity: patternIntensity,
      sync_map_basemap: src.sync_map_basemap !== false,
      reduced_effects: !!src.reduced_effects
    };
  }

  let savedPrefs = normalizePrefs(DEFAULT_PREFS);
  let activePrefs = normalizePrefs(DEFAULT_PREFS);

  function readLocalMirror() {
    try {
      const raw = window.localStorage && window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      return normalizePrefs(JSON.parse(raw));
    } catch (_) {
      return null;
    }
  }

  function writeLocalMirror(prefs) {
    try {
      if (window.localStorage) {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
      }
    } catch (_) {}
  }

  function syncLeafletBasemap(prefs, skin) {
    if (!prefs || !prefs.sync_map_basemap || !skin) return;
    try {
      let savedBm = null;
      if (window.GSRStore && typeof window.GSRStore.get === "function") savedBm = window.GSRStore.get("gsr_basemap_v1", null);
      if (!savedBm) savedBm = JSON.parse(localStorage.getItem("gsr_basemap_v1") || "null");
      if (savedBm && savedBm.userChosen && savedBm.mode) return;
    } catch (_) {}
    const grp = document.getElementById("basemapGroup");
    if (!grp) return;
    const target = skin.map_polarity === "light" ? "light" : "dark";
    const btns = Array.from(grp.querySelectorAll(".seg-btn, button"));
    const match = btns.find((b) => {
      const dm = String(b.getAttribute("data-basemap") || b.getAttribute("data-mode") || b.getAttribute("data-val") || "").toLowerCase();
      if (dm === target) return true;
      return String(b.textContent || "").trim().toLowerCase() === target;
    });
    if (match && !match.classList.contains("active")) {
      try { match.click(); } catch (_) {}
    }
  }

  function scaleRgbaAlpha(colorStr, mult, maxAlpha) {
    const s = String(colorStr || "");
    const m = s.match(/^rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)$/i);
    if (!m) return s;
    const nextA = Math.max(0.015, Math.min(maxAlpha || 0.8, parseFloat(m[4]) * mult));
    return "rgba(" + m[1] + "," + m[2] + "," + m[3] + "," + nextA.toFixed(3) + ")";
  }

  function applyPrefs(prefs, opts) {
    const norm = normalizePrefs(prefs);
    const skin = SKIN_INDEX[norm.skin] || SKIN_INDEX[DEFAULT_PREFS.skin];
    const t = skin.tokens;
    const root = document.documentElement;
    if (!root) return norm;

    root.setAttribute("data-gsr-theme", norm.theme);
    root.setAttribute("data-gsr-skin", norm.skin);
    root.setAttribute("data-gsr-polarity", skin.polarity);
    root.setAttribute("data-gsr-map-polarity", skin.map_polarity);
    root.setAttribute("data-gsr-red-family", skin.red_family ? "1" : "0");
    root.setAttribute("data-gsr-pattern", norm.pattern_intensity);
    root.setAttribute("data-gsr-reduced-effects", norm.reduced_effects ? "1" : "0");
    root.style.colorScheme = skin.polarity;

    const patMult = norm.pattern_intensity === "subtle" ? 0.35 : (norm.pattern_intensity === "vivid" ? 2.15 : 1.0);
    const gridMult = norm.pattern_intensity === "subtle" ? 0.4 : (norm.pattern_intensity === "vivid" ? 2.6 : 1.0);
    const varMap = {
      "--gsr-bg-canvas": t.canvas,
      "--gsr-bg-surface": t.surface,
      "--gsr-bg-elevated": t.elevated,
      "--gsr-bg-modal": t.modal,
      "--gsr-bg-input": t.input,
      "--gsr-text-primary": t.textPrimary,
      "--gsr-text-secondary": t.textSecondary,
      "--gsr-text-muted": t.textMuted,
      "--gsr-border-subtle": t.borderSubtle,
      "--gsr-border-strong": t.borderStrong,
      "--gsr-accent": t.accent,
      "--gsr-accent-2": t.accent2,
      "--gsr-accent-soft": t.accentSoft,
      "--gsr-accent-border": t.accentBorder,
      "--gsr-accent-on-fill": t.accentOnFill,
      "--gsr-swirl-a": scaleRgbaAlpha(t.swirlA, patMult, 0.78),
      "--gsr-swirl-b": scaleRgbaAlpha(t.swirlB, patMult, 0.72),
      "--gsr-swirl-c": scaleRgbaAlpha(t.swirlC, patMult, 0.68),
      "--gsr-grid-line": scaleRgbaAlpha(t.gridLine, gridMult, 0.34)
    };
    Object.keys(varMap).forEach((k) => {
      root.style.setProperty(k, varMap[k]);
    });

    if (document.body) document.body.classList.add("gsr-themed");
    activePrefs = norm;

    const isPreview = !!(opts && opts.preview);
    if (!isPreview) {
      savedPrefs = norm;
      writeLocalMirror(norm);
    }

    syncLeafletBasemap(norm, skin);

    if (!(opts && opts.silent)) {
      try {
        window.dispatchEvent(new CustomEvent("gsr-theme-applied", {
          detail: { prefs: norm, skin: skin, preview: isPreview }
        }));
      } catch (_) {}
    }
    return norm;
  }

  async function syncFromBackend() {
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api.get_ui_prefs === "function") {
      try {
        const res = await api.get_ui_prefs();
        if (res && res.ok && res.prefs) {
          return applyPrefs(res.prefs, { preview: false });
        }
      } catch (_) {}
    }
    if (window.location && /^https?:$/i.test(window.location.protocol)) {
      try {
        const r = await fetch("/api/v1/ui-prefs", { cache: "no-store" });
        if (r.ok) {
          const j = await r.json();
          if (j && j.ok && j.prefs) {
            return applyPrefs(j.prefs, { preview: false });
          }
        }
      } catch (_) {}
    }
    return activePrefs;
  }

  async function savePrefs(nextPrefs) {
    const norm = applyPrefs(nextPrefs || activePrefs, { preview: false });
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api.save_ui_prefs === "function") {
      try {
        const res = await api.save_ui_prefs(norm);
        if (res && res.ok && res.prefs) {
          return { ok: true, persisted: "desktop", prefs: applyPrefs(res.prefs, { preview: false }) };
        }
      } catch (err) {
        return { ok: false, error: String(err), prefs: norm };
      }
    }
    return { ok: true, persisted: "localStorage", prefs: norm };
  }

  function _forwardWidgetPreview(prefs) {
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api.preview_ui_prefs === "function") {
      try { api.preview_ui_prefs(prefs); } catch (_) {}
    }
  }

  function previewPrefs(nextPrefs) {
    const norm = applyPrefs(nextPrefs, { preview: true });
    _forwardWidgetPreview(norm);
    return norm;
  }

  function revertPreview() {
    const norm = applyPrefs(savedPrefs, { preview: false });
    _forwardWidgetPreview(norm);
    return norm;
  }

  async function resetToDefault() {
    const api = window.pywebview && window.pywebview.api;
    if (api && typeof api.reset_ui_prefs === "function") {
      try {
        const res = await api.reset_ui_prefs();
        if (res && res.ok && res.prefs) {
          return { ok: true, persisted: "desktop", prefs: applyPrefs(res.prefs, { preview: false }) };
        }
      } catch (_) {}
    }
    return savePrefs(DEFAULT_PREFS);
  }

  const mirrored = readLocalMirror();
  applyPrefs(mirrored || DEFAULT_PREFS, { preview: false, silent: true });

  window.addEventListener("pywebviewready", () => {
    syncFromBackend();
  }, { once: true });

  window.addEventListener("gsr-theme-updated", (ev) => {
    if (ev && ev.detail) {
      applyPrefs(ev.detail, { preview: false });
    }
  });

  window.addEventListener("gsr-theme-preview", (ev) => {
    if (ev && ev.detail) {
      applyPrefs(ev.detail, { preview: true });
    }
  });

  window.addEventListener("storage", (ev) => {
    if (ev && ev.key === STORAGE_KEY && ev.newValue) {
      try { applyPrefs(JSON.parse(ev.newValue), { preview: false }); } catch (_) {}
    }
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => {
      if (document.body) document.body.classList.add("gsr-themed");
      setTimeout(() => syncLeafletBasemap(activePrefs, SKIN_INDEX[activePrefs.skin]), 260);
      syncFromBackend();
    });
  } else {
    syncFromBackend();
  }

  window.GSRThemeEngine = {
    STORAGE_KEY,
    DEFAULT_PREFS,
    THEME_CATALOG,
    SKIN_INDEX,
    THEME_INDEX,
    normalizePrefs,
    getSavedPrefs: () => Object.assign({}, savedPrefs),
    getActivePrefs: () => Object.assign({}, activePrefs),
    getSkinMeta: (skinId) => SKIN_INDEX[String(skinId || activePrefs.skin)] || SKIN_INDEX[DEFAULT_PREFS.skin],
    previewPrefs,
    revertPreview,
    savePrefs,
    resetToDefault,
    syncFromBackend
  };
})();
