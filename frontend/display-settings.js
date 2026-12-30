(function initGsrDisplaySettings() {
  "use strict";

  const state = {
    open: false,
    activeTab: "appearance",
    draft: null,
    dirty: false,
    toastMsg: "",
    toastKind: "info",
    pos: null,
    dragging: false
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
    const el = document.getElementById("gsrDsToastInline");
    if (el) {
      el.textContent = state.toastMsg;
      el.className = "gsr-ds-toast-inline" + (state.toastMsg ? (" show " + state.toastKind) : "");
    }
    if (state.toastMsg) {
      setTimeout(() => {
        if (state.toastMsg === msg) {
          state.toastMsg = "";
          const cur = document.getElementById("gsrDsToastInline");
          if (cur) cur.className = "gsr-ds-toast-inline";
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
        background: transparent !important;
        backdrop-filter: none !important;
        pointer-events: none;
        display: none;
      }
      #gsrDisplaySettingsBackdrop.open { display: block; }

      #gsrDisplaySettingsModal {
        position: fixed;
        pointer-events: auto;
        width: min(980px, 92vw); max-height: 86vh; overflow: hidden;
        background: var(--gsr-bg-modal, #110e1f);
        color: var(--gsr-text-primary, #f8fafc);
        border: 1.5px solid var(--gsr-border-strong, rgba(167, 139, 250, 0.55));
        border-radius: var(--gsr-radius-modal, 14px);
        box-shadow: 0 24px 68px rgba(0, 0, 0, 0.55), 0 0 0 1px var(--gsr-border-subtle);
        display: flex; flex-direction: column;
      }
      #gsrDisplaySettingsModal.dragging {
        user-select: none;
        box-shadow: 0 32px 84px rgba(0, 0, 0, 0.68), 0 0 0 2px var(--gsr-accent);
      }

      .gsr-ds-hdr {
        padding: 12px 15px;
        border-bottom: 1px solid var(--gsr-border-subtle, rgba(255,255,255,0.11));
        display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
        cursor: grab; user-select: none;
      }
      .gsr-ds-hdr:active { cursor: grabbing; }
      .gsr-ds-hdr-left { display: flex; align-items: center; gap: 9px; min-width: 0; }
      .gsr-ds-grip {
        font-size: 15px; letter-spacing: -2px; color: var(--gsr-text-muted);
        padding: 2px 5px; border-radius: 5px; background: var(--gsr-pill-bg);
        border: 1px solid var(--gsr-pill-border); line-height: 1; flex-shrink: 0;
      }
      .gsr-ds-hdr h3 { margin: 0; font-size: 14.5px; font-weight: 800; color: var(--gsr-text-primary); }
      .gsr-ds-hdr .sub { font-size: 10.5px; color: var(--gsr-text-secondary); margin-top: 2px; }
      .gsr-ds-hdr-right { display: flex; align-items: center; gap: 6px; }

      .gsr-ds-body {
        padding: 13px 15px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
      }

      .gsr-ds-controls {
        display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
        padding: 9px 11px; border-radius: var(--gsr-radius-card, 10px);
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
        display: flex; flex-direction: column; gap: 7px;
        padding: 10px 11px; border-radius: var(--gsr-radius-card, 11px);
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
        gap: 9px;
      }
      @media (max-width: 820px) {
        .gsr-ds-grid5 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }

      .gsr-ds-item {
        display: flex; flex-direction: column; gap: 4px; cursor: pointer;
        background: transparent; border: none; padding: 0; text-align: left; color: inherit;
      }
      .gsr-ds-item-name {
        display: flex; align-items: center; justify-content: space-between; gap: 4px;
        font-size: 10.5px; font-weight: 800; color: var(--gsr-text-primary);
        padding: 0 2px;
      }
      .gsr-ds-item-badge {
        font-size: 8.5px; font-weight: 800; padding: 1px 5px; border-radius: 999px;
        text-transform: uppercase; letter-spacing: 0.03em; white-space: nowrap;
      }
      .gsr-ds-item-badge.saved {
        background: var(--gsr-ok-bg); border: 1px solid var(--gsr-ok-border); color: var(--gsr-ok-text);
      }
      .gsr-ds-item-badge.preview {
        background: var(--gsr-accent-soft); border: 1px solid var(--gsr-accent-border); color: var(--gsr-text-primary);
      }

      .gsr-ds-swatch {
        position: relative; height: 86px; overflow: hidden;
        border-radius: 10px; border: 2px solid transparent;
        display: flex; flex-direction: column; justify-content: space-between;
        padding: 6px; box-sizing: border-box;
        transition: transform 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
      }
      .gsr-ds-item:hover .gsr-ds-swatch { transform: translateY(-2px); }
      .gsr-ds-item.selected .gsr-ds-swatch {
        border-color: var(--gsr-accent, #8b5cf6);
        box-shadow: 0 0 0 2px var(--gsr-accent-soft, rgba(139,92,246,0.35)), 0 8px 20px rgba(0,0,0,0.28);
      }

      .gsr-ds-sw-hdr {
        display: flex; align-items: center; justify-content: space-between; gap: 4px;
        padding: 3px 5px; border-radius: 5px; font-size: 8px; font-weight: 800;
      }
      .gsr-ds-sw-dots { display: inline-flex; gap: 3px; }
      .gsr-ds-sw-dot { width: 5px; height: 5px; border-radius: 50%; display: inline-block; }

      .gsr-ds-sw-card {
        padding: 4px 6px; border-radius: 6px; display: flex; flex-direction: column; gap: 4px;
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
        padding: 10px 15px;
        border-top: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-elevated);
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
      }
      .gsr-ds-status {
        font-size: 11px; color: var(--gsr-text-secondary); line-height: 1.4;
        display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
      }
      .gsr-ds-status b { color: var(--gsr-text-primary); }
      .gsr-ds-toast-inline {
        display: none; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 800;
      }
      .gsr-ds-toast-inline.show { display: inline-block; }
      .gsr-ds-toast-inline.ok { background: var(--gsr-ok-bg); border: 1px solid var(--gsr-ok-border); color: var(--gsr-ok-text); }
      .gsr-ds-toast-inline.warn { background: var(--gsr-warn-bg); border: 1px solid var(--gsr-warn-border); color: var(--gsr-warn-text); }
      .gsr-ds-toast-inline.err { background: var(--gsr-gap-bg); border: 1px solid var(--gsr-gap-border); color: var(--gsr-gap-text); }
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

  function clampPosition(left, top, modalEl) {
    const vw = window.innerWidth || 1280;
    const vh = window.innerHeight || 800;
    const rect = modalEl ? modalEl.getBoundingClientRect() : { width: 920, height: 640 };
    const w = rect.width || 920;
    const minLeft = Math.min(8, -(w - 140));
    const maxLeft = Math.max(8, vw - 140);
    const minTop = 8;
    const maxTop = Math.max(8, vh - 58);
    return {
      left: Math.round(Math.max(minLeft, Math.min(maxLeft, left))),
      top: Math.round(Math.max(minTop, Math.min(maxTop, top)))
    };
  }

  function applyModalPosition(modalEl) {
    if (!modalEl) return;
    if (!state.pos) {
      const vw = window.innerWidth || 1280;
      const vh = window.innerHeight || 800;
      const w = Math.min(980, Math.round(vw * 0.92));
      const h = Math.min(680, Math.round(vh * 0.86));
      state.pos = {
        left: Math.max(12, Math.round((vw - w) / 2)),
        top: Math.max(16, Math.round((vh - h) / 2))
      };
    } else {
      state.pos = clampPosition(state.pos.left, state.pos.top, modalEl);
    }
    modalEl.style.left = state.pos.left + "px";
    modalEl.style.top = state.pos.top + "px";
  }

  function centerModal() {
    state.pos = null;
    applyModalPosition(document.getElementById("gsrDisplaySettingsModal"));
  }

  function bindHeaderDrag(modalEl) {
    const hdr = modalEl.querySelector(".gsr-ds-hdr");
    if (!hdr) return;

    hdr.ondblclick = (ev) => {
      if (ev.target && ev.target.closest("button")) return;
      centerModal();
    };

    hdr.onpointerdown = (ev) => {
      if (ev.button !== 0) return;
      if (ev.target && ev.target.closest("button")) return;
      const rect = modalEl.getBoundingClientRect();
      const startX = ev.clientX;
      const startY = ev.clientY;
      const origLeft = rect.left;
      const origTop = rect.top;
      state.dragging = true;
      modalEl.classList.add("dragging");

      const onMove = (mv) => {
        if (!state.dragging) return;
        const clamped = clampPosition(origLeft + (mv.clientX - startX), origTop + (mv.clientY - startY), modalEl);
        state.pos = clamped;
        modalEl.style.left = clamped.left + "px";
        modalEl.style.top = clamped.top + "px";
      };

      const onUp = () => {
        state.dragging = false;
        modalEl.classList.remove("dragging");
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
      };

      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onUp);
    };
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
      applyModalPosition(modal);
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
      ? ("Default: <b>" + esc(savedTheme.name) + " \u00b7 " + esc(savedSkin.name) + "</b> \u2192 Live Preview (Map + Widget): <b>" + esc(draftTheme.name) + " \u00b7 " + esc(draftSkin.name) + "</b>")
      : ("Active Default: <b>" + esc(savedTheme.name) + " \u00b7 " + esc(savedSkin.name) + "</b> (memorized for launch &amp; Companion Widget)");

    modal.innerHTML =
      '<div class="gsr-ds-hdr" title="Drag to move Display Settings anywhere on screen (double-click to center)">' +
        '<div class="gsr-ds-hdr-left">' +
          '<span class="gsr-ds-grip" aria-hidden="true">\u22ee\u22ee</span>' +
          "<div>" +
            "<h3>Settings \u2014 Display &amp; Visual Defaults</h3>" +
            '<div class="sub">Drag header to move aside while previewing live on Map &amp; Companion Widget \u00b7 Double-click header to re-center</div>' +
          "</div>" +
        "</div>" +
        '<div class="gsr-ds-hdr-right">' +
          '<button type="button" class="gsr-ds-btn" id="gsrDsCenterBtn" style="padding:4px 8px;font-size:10.5px" title="Re-center window">Center</button>' +
          '<button type="button" class="gsr-ds-btn" id="gsrDsCloseBtn">\u00d7</button>' +
        "</div>" +
      "</div>" +
      '<div class="gsr-ds-tabs">' +
        '<button type="button" class="gsr-ds-tab' + (state.activeTab === "appearance" ? " active" : "") + '" id="gsrDsTabAppearance">Appearance (5\u00d75)</button>' +
        '<button type="button" class="gsr-ds-tab' + (state.activeTab === "workspace" ? " active" : "") + '" id="gsrDsTabWorkspace">Workspace &amp; Tools</button>' +
        '<button type="button" class="gsr-ds-tab' + (state.activeTab === "motion" ? " active" : "") + '" id="gsrDsTabMotion">Motion &amp; Transitions</button>' +
      "</div>" +
      '<div class="gsr-ds-body">' +
        (state.activeTab === "workspace" && window.GSRWorkspace && typeof window.GSRWorkspace.renderSettingsTabHtml === "function"
          ? window.GSRWorkspace.renderSettingsTabHtml()
          : (state.activeTab === "motion" && window.GSRMotion && typeof window.GSRMotion.renderSettingsTabHtml === "function"
            ? window.GSRMotion.renderSettingsTabHtml()
            : ('<div class="gsr-ds-controls">' +
          '<div class="gsr-ds-ctrl-group">' +
            "<span>Pattern Intensity:</span>" + (state.draft.theme === "plain" ? '<span style="font-size:10px;color:var(--gsr-text-muted);font-weight:600">(Textured themes)</span>' : "") +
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
        rowsHtml))) +
      "</div>" +
      '<div class="gsr-ds-ftr">' +
        '<div class="gsr-ds-status">' +
          "<span>" + (state.activeTab === "workspace" ? "Workspace layout &amp; pinned modules auto-save to <b>user_store.json</b>" : (state.activeTab === "motion" ? "Motion styles &amp; boot splash auto-save to <b>user_store.json</b>" : statusLine)) + "</span>" +
          '<span id="gsrDsToastInline" class="gsr-ds-toast-inline' + (state.toastMsg ? (" show " + state.toastKind) : "") + '">' + esc(state.toastMsg) + "</span>" +
        "</div>" +
        '<div class="gsr-ds-ftr-acts">' +
          '<button type="button" class="gsr-ds-btn' + (state.activeTab !== "appearance" ? " gsr-ws-hidden" : "") + '" id="gsrDsResetBtn">Reset Default</button>' +
          '<button type="button" class="gsr-ds-btn' + (state.activeTab !== "appearance" ? " gsr-ws-hidden" : "") + '" id="gsrDsRevertBtn"' + (state.dirty ? "" : " disabled") + ">Revert</button>" +
          '<button type="button" class="gsr-ds-btn primary' + (state.activeTab !== "appearance" ? " gsr-ws-hidden" : "") + '" id="gsrDsSaveBtn">' + (state.dirty ? "Save as Default" : "Saved \u2713") + "</button>" +
          '<button type="button" class="gsr-ds-btn' + (state.activeTab === "workspace" ? "" : " gsr-ws-hidden") + '" id="gsrDsWsResetBtn">Reset to Focused</button>' +
          '<button type="button" class="gsr-ds-btn' + (state.activeTab === "motion" ? "" : " gsr-ws-hidden") + '" id="gsrDsMoResetBtn">Reset Motion</button>' +
          '<button type="button" class="gsr-ds-btn primary' + (state.activeTab !== "appearance" ? "" : " gsr-ws-hidden") + '" id="gsrDsWsDoneBtn">Done</button>' +
        "</div>" +
      "</div>";

    const nextBody = modal.querySelector(".gsr-ds-body");
    if (nextBody && prevScrollTop > 0) nextBody.scrollTop = prevScrollTop;

    bd.classList.add("open");
    applyModalPosition(modal);
    bindHeaderDrag(modal);
    bindModalEvents(modal);
    state.open = true;
  }

  function bindModalEvents(modal) {
    const eng = engine();
    if (!eng) return;

    document.getElementById("gsrDsCloseBtn").onclick = () => closeModal(true);
    const ctrBtn = document.getElementById("gsrDsCenterBtn");
    if (ctrBtn) ctrBtn.onclick = centerModal;
    const tabApp = document.getElementById("gsrDsTabAppearance");
    const tabWs = document.getElementById("gsrDsTabWorkspace");
    if (tabApp) tabApp.onclick = () => { state.activeTab = "appearance"; renderModal(); };
    if (tabWs) tabWs.onclick = () => { state.activeTab = "workspace"; renderModal(); };
    const tabMo = document.getElementById("gsrDsTabMotion");
    if (tabMo) tabMo.onclick = () => { state.activeTab = "motion"; renderModal(); };
    if (state.activeTab === "motion" && window.GSRMotion && typeof window.GSRMotion.bindSettingsTabEvents === "function") {
      window.GSRMotion.bindSettingsTabEvents(modal.querySelector(".gsr-ds-body"), renderModal);
    }
    const moResetBtn = document.getElementById("gsrDsMoResetBtn");
    if (moResetBtn) moResetBtn.onclick = () => { if (window.GSRMotion) { window.GSRMotion.resetPrefs(); renderModal(); } };
    if (state.activeTab === "workspace" && window.GSRWorkspace && typeof window.GSRWorkspace.bindSettingsTabEvents === "function") {
      window.GSRWorkspace.bindSettingsTabEvents(modal.querySelector(".gsr-ds-body"), renderModal);
    }
    const wsResetBtn = document.getElementById("gsrDsWsResetBtn");
    if (wsResetBtn) wsResetBtn.onclick = () => { if (window.GSRWorkspace) { window.GSRWorkspace.applyPreset("focused"); renderModal(); } };
    const wsDoneBtn = document.getElementById("gsrDsWsDoneBtn");
    if (wsDoneBtn) wsDoneBtn.onclick = () => closeModal(false);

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
        setToast("Reverted to saved default.", "warn");
        renderModal();
      };
    }

    const resetBtn = document.getElementById("gsrDsResetBtn");
    if (resetBtn) {
      resetBtn.onclick = async () => {
        const res = await eng.resetToDefault();
        state.draft = (res && res.prefs) ? res.prefs : eng.getSavedPrefs();
        setToast("Restored Plain \u00b7 Purple Skin.", "ok");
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
          setToast("Memorized " + th.name + " \u00b7 " + sk.name + "!", "ok");
          renderModal();
        } else {
          setToast("Save failed: " + String((res && res.error) || "Unknown error"), "err");
          renderModal();
        }
      };
    }
  }

  function openWorkspaceTab() {
    state.activeTab = "workspace";
    openModal(true);
  }

  function openMotionTab() {
    state.activeTab = "motion";
    openModal(true);
  }

  function openModal(preserveTab) {
    if (!preserveTab) state.activeTab = "appearance";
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
    btn.textContent = "\u2699";
    btn.setAttribute("aria-label", "Settings");
    btn.addEventListener("click", () => {
      if (state.open) closeModal(true);
      else openModal();
    });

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

    const winGrp = document.getElementById("gsrWinControls");
    if (winGrp) { winGrp.insertBefore(btn, winGrp.firstChild); return true; }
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

    window.addEventListener("resize", () => {
      if (state.open) applyModalPosition(document.getElementById("gsrDisplaySettingsModal"));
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
    openWorkspaceTab: openWorkspaceTab,
    openMotionTab: openMotionTab,
    open: openModal,
    close: () => closeModal(true),
    center: centerModal
  };
})();
