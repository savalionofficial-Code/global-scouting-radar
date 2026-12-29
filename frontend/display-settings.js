(function initGsrDisplaySettings() {
  "use strict";

  const state = {
    open: false,
    draft: null,
    dirty: false,
    toastMsg: "",
    toastKind: "info"
  };

  function engine() {
    return window.GSRThemeEngine || null;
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
    const el = document.getElementById("gsrDsToast");
    if (el) {
      el.textContent = state.toastMsg;
      el.className = "gsr-ds-toast" + (state.toastMsg ? (" show " + state.toastKind) : "");
    }
    if (state.toastMsg) {
      setTimeout(() => {
        if (state.toastMsg === msg) {
          state.toastMsg = "";
          const cur = document.getElementById("gsrDsToast");
          if (cur) cur.className = "gsr-ds-toast";
        }
      }, 3600);
    }
  }

  function injectStyles() {
    if (document.getElementById("gsrDisplaySettingsStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrDisplaySettingsStyles";
    st.textContent = `
      #gsrDisplaySettingsBackdrop {
        position: fixed; inset: 0; z-index: 10045;
        background: var(--gsr-backdrop, rgba(6, 5, 14, 0.8));
        backdrop-filter: blur(var(--gsr-blur, 5px));
        display: none; align-items: center; justify-content: center; padding: 16px;
      }
      #gsrDisplaySettingsBackdrop.open { display: flex; }

      #gsrDisplaySettingsModal {
        width: min(1120px, 96vw); max-height: 92vh; overflow: hidden;
        background: var(--gsr-bg-modal, #110e1f);
        color: var(--gsr-text-primary, #f8fafc);
        border: 1px solid var(--gsr-border-strong, rgba(167, 139, 250, 0.45));
        border-radius: var(--gsr-radius-modal, 14px);
        box-shadow: var(--gsr-shadow-modal, 0 24px 70px rgba(0, 0, 0, 0.72));
        display: flex; flex-direction: column;
      }
      .gsr-ds-hdr {
        padding: 13px 16px;
        border-bottom: 1px solid var(--gsr-border-subtle, rgba(255,255,255,0.11));
        display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      }
      .gsr-ds-hdr h3 { margin: 0; font-size: 15px; font-weight: 800; color: var(--gsr-text-primary); }
      .gsr-ds-hdr .sub { font-size: 11px; color: var(--gsr-text-secondary); margin-top: 3px; }

      .gsr-ds-body {
        padding: 14px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px;
      }
      .gsr-ds-toast {
        display: none; padding: 8px 12px; border-radius: 8px; font-size: 11.5px; font-weight: 700;
      }
      .gsr-ds-toast.show { display: block; }
      .gsr-ds-toast.info { background: var(--gsr-accent-soft); border: 1px solid var(--gsr-accent-border); color: var(--gsr-text-primary); }
      .gsr-ds-toast.ok { background: var(--gsr-ok-bg); border: 1px solid var(--gsr-ok-border); color: var(--gsr-ok-text); }
      .gsr-ds-toast.warn { background: var(--gsr-warn-bg); border: 1px solid var(--gsr-warn-border); color: var(--gsr-warn-text); }
      .gsr-ds-toast.err { background: var(--gsr-gap-bg); border: 1px solid var(--gsr-gap-border); color: var(--gsr-gap-text); }

      .gsr-ds-controls {
        display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
        padding: 10px 12px; border-radius: var(--gsr-radius-card, 10px);
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-border-subtle);
      }
      .gsr-ds-ctrl-group {
        display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11px; font-weight: 700;
        color: var(--gsr-text-secondary);
      }
      .gsr-ds-seg {
        display: inline-flex; border-radius: 7px; overflow: hidden;
        border: 1px solid var(--gsr-pill-border); background: var(--gsr-bg-input);
      }
      .gsr-ds-seg button {
        border: none; background: transparent; color: var(--gsr-text-secondary);
        padding: 4px 9px; font-size: 10.5px; font-weight: 800; cursor: pointer;
      }
      .gsr-ds-seg button.active {
        background: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        color: var(--gsr-accent-on-fill);
      }
      .gsr-ds-toggle {
        display: inline-flex; align-items: center; gap: 6px; cursor: pointer;
        padding: 4px 9px; border-radius: 7px; font-size: 11px; font-weight: 700;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border);
        color: var(--gsr-text-primary);
      }
      .gsr-ds-toggle input { accent-color: var(--gsr-accent); cursor: pointer; }

      .gsr-ds-row {
        display: flex; flex-direction: column; gap: 8px;
        padding: 11px 12px; border-radius: var(--gsr-radius-card, 11px);
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-border-subtle);
      }
      .gsr-ds-row-head {
        display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap;
      }
      .gsr-ds-row-title { font-size: 12.5px; font-weight: 800; color: var(--gsr-text-primary); }
      .gsr-ds-row-sub { font-size: 10.5px; color: var(--gsr-text-muted); }

      .gsr-ds-grid5 {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 10px;
      }
      @media (max-width: 860px) {
        .gsr-ds-grid5 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }

      .gsr-ds-item {
        display: flex; flex-direction: column; gap: 5px; cursor: pointer;
        background: transparent; border: none; padding: 0; text-align: left; color: inherit;
      }
      .gsr-ds-item-name {
        display: flex; align-items: center; justify-content: space-between; gap: 4px;
        font-size: 11px; font-weight: 800; color: var(--gsr-text-primary);
        padding: 0 2px;
      }
      .gsr-ds-item-badge {
        font-size: 9px; font-weight: 800; padding: 1px 5px; border-radius: 999px;
        text-transform: uppercase; letter-spacing: 0.03em; white-space: nowrap;
      }
      .gsr-ds-item-badge.saved {
        background: var(--gsr-ok-bg); border: 1px solid var(--gsr-ok-border); color: var(--gsr-ok-text);
      }
      .gsr-ds-item-badge.preview {
        background: var(--gsr-accent-soft); border: 1px solid var(--gsr-accent-border); color: var(--gsr-text-primary);
      }

      .gsr-ds-swatch {
        position: relative; height: 92px; overflow: hidden;
        border-radius: 10px; border: 2px solid transparent;
        display: flex; flex-direction: column; justify-content: space-between;
        padding: 7px; box-sizing: border-box;
        transition: transform 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
      }
      .gsr-ds-item:hover .gsr-ds-swatch { transform: translateY(-2px); }
      .gsr-ds-item.selected .gsr-ds-swatch {
        border-color: var(--gsr-accent, #8b5cf6);
        box-shadow: 0 0 0 2px var(--gsr-accent-soft, rgba(139,92,246,0.35)), 0 8px 20px rgba(0,0,0,0.32);
      }

      .gsr-ds-sw-hdr {
        display: flex; align-items: center; justify-content: space-between; gap: 4px;
        padding: 3px 5px; border-radius: 5px; font-size: 8.5px; font-weight: 800;
      }
      .gsr-ds-sw-dots { display: inline-flex; gap: 3px; }
      .gsr-ds-sw-dot { width: 5px; height: 5px; border-radius: 50%; display: inline-block; }

      .gsr-ds-sw-card {
        padding: 5px 6px; border-radius: 6px; display: flex; flex-direction: column; gap: 4px;
      }
      .gsr-ds-sw-tabs { display: flex; gap: 4px; align-items: center; }
      .gsr-ds-sw-tab {
        height: 11px; border-radius: 4px; padding: 0 5px;
        font-size: 7.5px; font-weight: 800; display: inline-flex; align-items: center;
      }
      .gsr-ds-sw-pills { display: flex; gap: 3px; align-items: center; flex-wrap: nowrap; }
      .gsr-ds-sw-pill {
        height: 9px; border-radius: 999px; padding: 0 5px;
        font-size: 7px; font-weight: 800; display: inline-flex; align-items: center;
      }

      .gsr-ds-ftr {
        padding: 11px 16px;
        border-top: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-elevated);
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
      }
      .gsr-ds-status {
        font-size: 11.5px; color: var(--gsr-text-secondary); line-height: 1.4;
      }
      .gsr-ds-status b { color: var(--gsr-text-primary); }
      .gsr-ds-ftr-acts { display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }

      .gsr-ds-btn {
        border-radius: var(--gsr-radius-btn, 7px); padding: 6px 11px;
        font-size: 11.5px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-pill-border); background: var(--gsr-pill-bg);
        color: var(--gsr-text-primary); white-space: nowrap;
      }
      .gsr-ds-btn:hover:not(:disabled) { border-color: var(--gsr-accent-border); }
      .gsr-ds-btn:disabled { opacity: 0.45; cursor: not-allowed; }
      .gsr-ds-btn.primary {
        background: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }

      .gsr-ds-topbtn {
        background: var(--gsr-pill-bg, rgba(255,255,255,0.06));
        color: var(--gsr-text-primary, #f8fafc);
        border: 1px solid var(--gsr-pill-border, rgba(255,255,255,0.18));
        border-radius: var(--gsr-radius-btn, 8px);
        padding: 5px 10px; font-size: 11.5px; font-weight: 800; cursor: pointer;
        display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
      }
      .gsr-ds-topbtn:hover {
        border-color: var(--gsr-accent-border, rgba(167,139,250,0.6));
        background: var(--gsr-accent-soft, rgba(124,58,237,0.22));
      }
      .gsr-ds-topbtn.floating {
        position: fixed; top: 12px; right: 138px; z-index: 9500;
        box-shadow: 0 8px 24px rgba(0,0,0,0.45);
      }
    `;
    document.head.appendChild(st);
  }

  function swatchBackgroundStyle(themeId, skin) {
    const t = skin.tokens;
    const isLight = skin.polarity === "light";
    if (themeId === "gloss") {
      const sheen = isLight
        ? "linear-gradient(165deg, rgba(255,255,255,0.92) 0%, rgba(255,255,255,0.25) 38%, rgba(255,255,255,0) 60%)"
        : "linear-gradient(165deg, rgba(255,255,255,0.26) 0%, rgba(255,255,255,0.05) 36%, rgba(255,255,255,0) 58%)";
      return "background-color:" + t.canvas + ";background-image:" + sheen + ", radial-gradient(circle at 85% 10%, " + t.swirlA + ", transparent 55%);";
    }
    if (themeId === "swirl") {
      const stroke = isLight ? "rgba(15,23,42,0.12)" : "rgba(255,255,255,0.22)";
      const svg = "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 220 110' preserveAspectRatio='none'%3E%3Cpath d='M-15,92 C40,48 85,105 140,52 C175,20 198,35 235,10' fill='none' stroke='" + encodeURIComponent(stroke) + "' stroke-width='16' stroke-linecap='round'/%3E%3Cpath d='M-10,28 C55,68 105,8 165,48 C192,66 208,58 232,82' fill='none' stroke='" + encodeURIComponent(stroke) + "' stroke-width='10' stroke-linecap='round'/%3E%3C/svg%3E\")";
      return (
        "background-color:" + t.canvas + ";" +
        "background-image:radial-gradient(ellipse 72% 58% at 15% 18%, " + t.swirlA + ", transparent 68%)," +
        "radial-gradient(ellipse 68% 58% at 88% 24%, " + t.swirlB + ", transparent 70%)," +
        "radial-gradient(ellipse 72% 55% at 50% 95%, " + t.swirlC + ", transparent 72%)," + svg + ";" +
        "background-size:100% 100%;"
      );
    }
    if (themeId === "tactical") {
      return (
        "background-color:" + t.canvas + ";" +
        "background-image:linear-gradient(" + t.gridLine + " 1px, transparent 1px)," +
        "linear-gradient(90deg, " + t.gridLine + " 1px, transparent 1px)," +
        "radial-gradient(circle at 50% 52%, transparent 0 24px, " + t.gridLine + " 25px 26px, transparent 27px);" +
        "background-size:16px 16px, 16px 16px, 100% 100%;"
      );
    }
    if (themeId === "carbon") {
      return (
        "background-color:" + t.canvas + ";" +
        "background-image:repeating-linear-gradient(45deg, " + t.gridLine + " 0 2px, transparent 2px 6px)," +
        "repeating-linear-gradient(-45deg, " + t.gridLine + " 0 2px, transparent 2px 6px);"
      );
    }
    return "background-color:" + t.canvas + ";";
  }

  function renderSkinSwatch(themeObj, skin, savedSkinId, draftSkinId) {
    const t = skin.tokens;
    const isLight = skin.polarity === "light";
    const isSaved = skin.id === savedSkinId;
    const isSelected = skin.id === draftSkinId;
    const radius = themeObj.id === "carbon" ? "6px" : (themeObj.id === "tactical" ? "7px" : "10px");

    const okBg = isLight ? "rgba(5,150,105,0.14)" : "rgba(16,185,129,0.22)";
    const okTxt = isLight ? "#047857" : "#6ee7b7";
    const neuBg = isLight ? "rgba(15,23,42,0.08)" : "rgba(255,255,255,0.1)";
    const neuTxt = isLight ? "#334155" : "#cbd5e1";

    const badge = isSaved
      ? '<span class="gsr-ds-item-badge saved">Default</span>'
      : (isSelected ? '<span class="gsr-ds-item-badge preview">Preview</span>' : "");

    const cardBorder = "1px solid " + t.borderSubtle;
    const cardGloss = themeObj.id === "gloss"
      ? (isLight ? "box-shadow:inset 0 1px 0 rgba(255,255,255,0.95);" : "box-shadow:inset 0 1px 0 rgba(255,255,255,0.28);")
      : "";

    return (
      '<button type="button" class="gsr-ds-item' + (isSelected ? " selected" : "") + '" data-ds-skin="' + esc(skin.id) + '" title="Preview ' + esc(themeObj.name) + " - " + esc(skin.name) + '">' +
        '<div class="gsr-ds-item-name"><span>' + esc(skin.name) + "</span>" + badge + "</div>" +
        '<div class="gsr-ds-swatch" style="border-radius:' + radius + ";" + swatchBackgroundStyle(themeObj.id, skin) + "border-color:" + (isSelected ? t.accent : t.borderSubtle) + ';">' +
          '<div class="gsr-ds-sw-hdr" style="background:' + t.elevated + ";color:" + t.textPrimary + ";border:" + cardBorder + ';">' +
            "<span>RADAR</span>" +
            '<span class="gsr-ds-sw-dots">' +
              '<span class="gsr-ds-sw-dot" style="background:' + t.accent + '"></span>' +
              '<span class="gsr-ds-sw-dot" style="background:' + okTxt + '"></span>' +
            "</span>" +
          "</div>" +
          '<div class="gsr-ds-sw-card" style="background:' + t.surface + ";border:" + cardBorder + ";" + cardGloss + ';">' +
            '<div class="gsr-ds-sw-tabs">' +
              '<span class="gsr-ds-sw-tab" style="background:linear-gradient(135deg,' + t.accent + "," + t.accent2 + ");color:" + t.accentOnFill + '">Active</span>' +
              '<span class="gsr-ds-sw-tab" style="background:' + neuBg + ";color:" + neuTxt + '">Tab</span>' +
            "</div>" +
            '<div class="gsr-ds-sw-pills">' +
              '<span class="gsr-ds-sw-pill" style="background:' + t.accentSoft + ";color:" + t.textPrimary + ";border:1px solid " + t.accentBorder + '">Fit</span>' +
              '<span class="gsr-ds-sw-pill" style="background:' + okBg + ";color:" + okTxt + '">Match</span>' +
              '<span class="gsr-ds-sw-pill" style="background:' + neuBg + ";color:" + neuTxt + '">PDF</span>' +
            "</div>" +
          "</div>" +
        "</div>" +
      "</button>"
    );
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsrDisplaySettingsBackdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gsrDisplaySettingsBackdrop";
      bd.innerHTML = '<div id="gsrDisplaySettingsModal"></div>';
      bd.addEventListener("click", (ev) => {
        if (ev.target === bd) closeModal(true);
      });
      document.body.appendChild(bd);
    }
    return bd;
  }

  function prefsEqual(a, b) {
    if (!a || !b) return false;
    return (
      a.theme === b.theme &&
      a.skin === b.skin &&
      a.pattern_intensity === b.pattern_intensity &&
      !!a.sync_map_basemap === !!b.sync_map_basemap &&
      !!a.reduced_effects === !!b.reduced_effects
    );
  }

  function renderModal() {
    const eng = engine();
    const bd = ensureModal();
    const modal = document.getElementById("gsrDisplaySettingsModal");
    if (!eng) {
      modal.innerHTML = '<div class="gsr-ds-hdr"><h3>Display Settings</h3><button type="button" class="gsr-ds-btn" id="gsrDsCloseBtn">\u00d7</button></div><div class="gsr-ds-body">Theme engine unavailable.</div>';
      document.getElementById("gsrDsCloseBtn").onclick = () => closeModal(false);
      bd.classList.add("open");
      return;
    }

    const prevBody = modal.querySelector(".gsr-ds-body");
    const prevScrollTop = prevBody ? prevBody.scrollTop : 0;

    const saved = eng.getSavedPrefs();
    const draft = state.draft || eng.getActivePrefs();
    state.draft = eng.normalizePrefs(draft);
    state.dirty = !prefsEqual(saved, state.draft);

    const savedSkin = eng.getSkinMeta(saved.skin);
    const savedTheme = eng.THEME_INDEX[saved.theme];
    const draftSkin = eng.getSkinMeta(state.draft.skin);
    const draftTheme = eng.THEME_INDEX[state.draft.theme];

    const rowsHtml = (eng.THEME_CATALOG || []).map((th) => {
      const cells = (th.skins || []).map((sk) => renderSkinSwatch(th, sk, saved.skin, state.draft.skin)).join("");
      return (
        '<div class="gsr-ds-row">' +
          '<div class="gsr-ds-row-head">' +
            '<span class="gsr-ds-row-title">' + esc(th.name) + "</span>" +
            '<span class="gsr-ds-row-sub">' + esc(th.tagline || "") + "</span>" +
          "</div>" +
          '<div class="gsr-ds-grid5">' + cells + "</div>" +
        "</div>"
      );
    }).join("");

    const patBtn = (val, lbl) =>
      '<button type="button" class="' + (state.draft.pattern_intensity === val ? "active" : "") + '" data-ds-pat="' + val + '">' + lbl + "</button>";

    const statusLine = state.dirty
      ? ("Saved Default: <b>" + esc(savedTheme.name) + " \u00b7 " + esc(savedSkin.name) + "</b> \u2192 Previewing: <b>" + esc(draftTheme.name) + " \u00b7 " + esc(draftSkin.name) + "</b>")
      : ("Active Default: <b>" + esc(savedTheme.name) + " \u00b7 " + esc(savedSkin.name) + "</b> (memorized for next launch &amp; synced to Companion Widget)");

    modal.innerHTML =
      '<div class="gsr-ds-hdr">' +
        "<div>" +
          "<h3>Settings \u2014 Display &amp; Visual Defaults</h3>" +
          '<div class="sub">Click any of the 25 styles (5 themes \u00d7 5 skins) to preview live, then Save as Default to memorize across launches &amp; Companion Widget</div>' +
        "</div>" +
        '<button type="button" class="gsr-ds-btn" id="gsrDsCloseBtn">\u00d7</button>' +
      "</div>" +
      '<div class="gsr-ds-body">' +
        '<div id="gsrDsToast" class="gsr-ds-toast' + (state.toastMsg ? (" show " + state.toastKind) : "") + '">' + esc(state.toastMsg) + "</div>" +
        '<div class="gsr-ds-controls">' +
          '<div class="gsr-ds-ctrl-group">' +
            "<span>Pattern Intensity:</span>" +
            '<div class="gsr-ds-seg">' +
              patBtn("subtle", "Subtle") +
              patBtn("balanced", "Balanced") +
              patBtn("vivid", "Vivid") +
            "</div>" +
          "</div>" +
          '<div class="gsr-ds-ctrl-group">' +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrDsSyncMapCb"' + (state.draft.sync_map_basemap ? " checked" : "") + " /> Sync Map Basemap (Light/Dark)</label>" +
            '<label class="gsr-ds-toggle"><input type="checkbox" id="gsrDsReducedCb"' + (state.draft.reduced_effects ? " checked" : "") + " /> Reduced Blur (Low-GPU)</label>" +
          "</div>" +
        "</div>" +
        rowsHtml +
      "</div>" +
      '<div class="gsr-ds-ftr">' +
        '<div class="gsr-ds-status">' + statusLine + "</div>" +
        '<div class="gsr-ds-ftr-acts">' +
          '<button type="button" class="gsr-ds-btn" id="gsrDsResetBtn">Reset Default</button>' +
          '<button type="button" class="gsr-ds-btn" id="gsrDsRevertBtn"' + (state.dirty ? "" : " disabled") + ">Revert</button>" +
          '<button type="button" class="gsr-ds-btn primary" id="gsrDsSaveBtn">' + (state.dirty ? "Save as Default" : "Saved \u2713") + "</button>" +
        "</div>" +
      "</div>";

    const nextBody = modal.querySelector(".gsr-ds-body");
    if (nextBody && prevScrollTop > 0) nextBody.scrollTop = prevScrollTop;

    bindModalEvents(modal);
    bd.classList.add("open");
    state.open = true;
  }

  function bindModalEvents(modal) {
    const eng = engine();
    if (!eng) return;

    document.getElementById("gsrDsCloseBtn").onclick = () => closeModal(true);

    modal.querySelectorAll("[data-ds-skin]").forEach((btn) => {
      btn.onclick = () => {
        const sid = btn.getAttribute("data-ds-skin");
        const sk = eng.SKIN_INDEX[sid];
        if (!sk) return;
        state.draft = Object.assign({}, state.draft, { theme: sk.theme, skin: sk.id });
        eng.previewPrefs(state.draft);
        renderModal();
      };
    });

    modal.querySelectorAll("[data-ds-pat]").forEach((btn) => {
      btn.onclick = () => {
        const pat = btn.getAttribute("data-ds-pat") || "balanced";
        state.draft = Object.assign({}, state.draft, { pattern_intensity: pat });
        eng.previewPrefs(state.draft);
        renderModal();
      };
    });

    const mapCb = document.getElementById("gsrDsSyncMapCb");
    if (mapCb) {
      mapCb.onchange = () => {
        state.draft = Object.assign({}, state.draft, { sync_map_basemap: !!mapCb.checked });
        eng.previewPrefs(state.draft);
        renderModal();
      };
    }

    const redCb = document.getElementById("gsrDsReducedCb");
    if (redCb) {
      redCb.onchange = () => {
        state.draft = Object.assign({}, state.draft, { reduced_effects: !!redCb.checked });
        eng.previewPrefs(state.draft);
        renderModal();
      };
    }

    const revBtn = document.getElementById("gsrDsRevertBtn");
    if (revBtn) {
      revBtn.onclick = () => {
        state.draft = eng.revertPreview();
        setToast("Reverted to saved default style.", "warn");
        renderModal();
      };
    }

    const resetBtn = document.getElementById("gsrDsResetBtn");
    if (resetBtn) {
      resetBtn.onclick = async () => {
        const res = await eng.resetToDefault();
        state.draft = (res && res.prefs) ? res.prefs : eng.getSavedPrefs();
        setToast("Restored factory default (Plain Theme \u00b7 Purple Skin).", "ok");
        renderModal();
      };
    }

    const saveBtn = document.getElementById("gsrDsSaveBtn");
    if (saveBtn) {
      saveBtn.onclick = async () => {
        saveBtn.textContent = "Saving...";
        const res = await eng.savePrefs(state.draft);
        if (res && res.ok) {
          state.draft = res.prefs || eng.getSavedPrefs();
          const sk = eng.getSkinMeta(state.draft.skin);
          const th = eng.THEME_INDEX[state.draft.theme];
          setToast("Memorized '" + th.name + " \u00b7 " + sk.name + "' as your new default!", "ok");
          renderModal();
        } else {
          setToast("Save failed: " + String((res && res.error) || "Unknown error"), "err");
          renderModal();
        }
      };
    }
  }

  function openModal() {
    const eng = engine();
    if (eng) {
      state.draft = eng.getSavedPrefs();
    }
    state.toastMsg = "";
    renderModal();
  }

  function closeModal(revertUnsaved) {
    const eng = engine();
    if (revertUnsaved && state.dirty && eng) {
      eng.revertPreview();
      state.draft = eng.getSavedPrefs();
      state.dirty = false;
    }
    const bd = document.getElementById("gsrDisplaySettingsBackdrop");
    if (bd) bd.classList.remove("open");
    state.open = false;
  }

  function mountTopBarButton() {
    injectStyles();
    if (document.getElementById("gsrDisplaySettingsBtn")) return true;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "gsrDisplaySettingsBtn";
    btn.className = "gsr-ds-topbtn";
    btn.title = "Open Display Settings (5x5 Themes & Skins)";
    btn.textContent = "\u2699 Settings";
    btn.addEventListener("click", openModal);

    const anchor =
      document.getElementById("gsrCvVaultBtn") ||
      document.getElementById("gsrMarketIntelBtn") ||
      document.getElementById("gsrTelemetryBtn") ||
      Array.from(document.querySelectorAll("header button, .topbar button, .top-actions button, .toolbar button, button")).find((b) =>
        /cv\s+vault|market\s+intel|crm|tracker/i.test(String(b.textContent || ""))
      );

    if (anchor && anchor.parentElement) {
      anchor.insertAdjacentElement("afterend", btn);
      return true;
    }

    const header = document.querySelector(".top-actions, .header-actions, #topBar, header");
    if (header) {
      header.appendChild(btn);
      return true;
    }

    btn.classList.add("floating");
    document.body.appendChild(btn);
    return false;
  }

  function init() {
    injectStyles();
    mountTopBarButton();

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && state.open) {
        closeModal(true);
      }
    });

    window.addEventListener("gsr-open-display-settings", () => {
      openModal();
    });

    let ticks = 0;
    const tmr = setInterval(() => {
      ticks++;
      const existing = document.getElementById("gsrDisplaySettingsBtn");
      if (existing && existing.classList.contains("floating")) {
        const anchor = document.getElementById("gsrCvVaultBtn") ||
          Array.from(document.querySelectorAll("button")).find((b) =>
            b.id !== "gsrDisplaySettingsBtn" && /cv\s+vault|market\s+intel/i.test(String(b.textContent || ""))
          );
        if (anchor && anchor.parentElement) {
          existing.classList.remove("floating");
          anchor.insertAdjacentElement("afterend", existing);
        }
      }
      if (ticks >= 20) clearInterval(tmr);
    }, 450);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  window.GSRDisplaySettings = {
    open: openModal,
    close: () => closeModal(true)
  };
})();
