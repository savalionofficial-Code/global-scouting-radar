# Global Scouting Radar -- Engineering Design Document

**Feature:** Display Settings, `5 x N` Theme & Skin Engine & Cross-Window Widget Sync
**Status:** Phase 1 Implementation (Core Token Engine, Persistence & Widget Broadcast)
**Storage Boundary:** 100% Local (`%APPDATA%\GlobalScoutingRadar\ui_prefs.json` + `localStorage` mirror; never synced to Git)

---

## 1. Structural Architecture: Orthogonal `Theme x Skin` Token Engine

Rather than authoring 25+ separate monolithic stylesheets, the visual system separates styling into two orthogonal attributes applied to `document.documentElement` (`<html>`):

1. **Theme Attribute (`data-gsr-theme="plain | gloss | swirl | tactical | carbon"`):** Controls surface material, geometry, specular sheen, SVG fluid swirls, pitch grid overlays, carbon micro-weave, and blur depth.
2. **Skin Attribute (`data-gsr-skin="<skin_id>"`):** Populates the 4-tier semantic CSS variable contract (`--gsr-*`) for canvases, typography, borders, primary accents, map polarity (`dark` vs `light`), and polarity-calibrated signal pills.

### 1.1 Four-Tier CSS Variable Contract (`frontend/theme-tokens.css`)

| Tier | Variables | Controlled By | Purpose |
| :--- | :--- | :--- | :--- |
| **1. Canvas & Surfaces** | `--gsr-bg-canvas`, `--gsr-bg-surface`, `--gsr-bg-elevated`, `--gsr-bg-modal`, `--gsr-bg-input`, `--gsr-backdrop` | Skin | Shell, panels, docked inspector, modals, form inputs |
| **2. Typography & Borders** | `--gsr-text-primary`, `--gsr-text-secondary`, `--gsr-text-muted`, `--gsr-border-subtle`, `--gsr-border-strong` | Skin | WCAG AA contrast across both Dark and Light skins |
| **3. Brand Accent & Interactive** | `--gsr-accent`, `--gsr-accent-2`, `--gsr-accent-soft`, `--gsr-accent-border`, `--gsr-accent-on-fill` | Skin | Active tabs, primary CTAs, selected CV chips, focus rings |
| **4. Surface Material & Finish** | `--gsr-surface-overlay`, `--gsr-card-highlight`, `--gsr-shadow-modal`, `--gsr-blur`, `--gsr-radius-card`, `--gsr-pattern-opacity` | Theme | Plain matte, Gloss bevel sheen, Swirl ribbons, Tactical grid, Carbon weave |

### 1.2 Zero-FOUC Startup & Persistence Lifecycle

- **Desktop Source of Truth:** `%APPDATA%\GlobalScoutingRadar\ui_prefs.json` stores `{schema_version, theme, skin, pattern_intensity, sync_map_basemap, reduced_effects}`.
- **Web / PWA / Android Mirror:** `localStorage["gsr_display_prefs_v1"]` mirrors the JSON object for instant pre-paint hydration.
- **Synchronous `<head>` Bootloader (`frontend/theme-engine.js`):** Hydrates from `localStorage` before first paint, then reconciles with `pywebview.api.get_ui_prefs()` or `GET /api/v1/ui-prefs`.

---

## 2. Pill & Tab Colour Co-ordination (4-Role Hierarchy)

1. **Structural Tabs & Active Selectors:** Driven by `--gsr-accent` / `--gsr-accent-soft` / `--gsr-accent-on-fill`, finished by the active Theme material.
2. **Neutral Metadata Pills:** Quiet `--gsr-pill-bg` / `--gsr-pill-border` / `--gsr-text-secondary` so they never compete with active controls.
3. **Discipline Slot Identity Pills (`S1..S5`):** Preserve 5 distinct hue anchors (Violet, Emerald, Sky, Rose, Amber) with polarity-calibrated lightness on Light vs Dark skins.
4. **Semantic Signal Pills (Status-Locked):** `Matched` (Green), `Adaptable / Bridge` (Amber), `Gap` (Rose/Crimson), `Tailoring Leak` (Teal), and `Future Sim Lock` (Amber-Gold) remain status-locked across all skins, with Red-skin disambiguation so Gap alerts never blend into red buttons.

---

## 3. Cross-Window Companion Widget Transfer

- Saving preferences in Display Settings calls `pywebview.api.save_ui_prefs(prefs)`.
- `desktop/desktop_app.py` writes `%APPDATA%\GlobalScoutingRadar\ui_prefs.json` and calls `_broadcast_ui_prefs(prefs)`, dispatching `gsr-theme-updated` via `evaluate_js()` to **both** `full_window` and `widget_window`.
- Companion Widget `<html>` carries `data-gsr-density="widget"`, transferring the full Skin palette and a refined, low-clutter version of the Theme finish so KPI telemetry stays crisp.

---

## 4. `5 x 5` Theme & Skin Catalog (25 Launch Styles)

- **Plain Theme (`plain`):** `plain_light` (Light Skin), `plain_dark` (Dark Skin), `plain_blue` (Blue Skin), `plain_purple` (Purple Skin), `plain_red` (Red Skin)
- **Gloss Theme (`gloss`):** `gloss_pearl` (Pearl Frost), `gloss_obsidian` (Obsidian Glass), `gloss_sapphire` (Sapphire Chrome), `gloss_emerald` (Emerald Floodlight), `gloss_ruby` (Ruby Lacquer)
- **Swirl Theme (`swirl`):** `swirl_aurora` (Aurora Violet), `swirl_ocean` (Ocean Current), `swirl_solar` (Solar Ember), `swirl_botanical` (Botanical Mist), `swirl_nebula` (Nebula Rose)
- **Tactical Theme (`tactical`):** `tactical_turf` (Pitch Turf), `tactical_chalk` (Chalkboard Slate), `tactical_blueprint` (Scouting Blueprint), `tactical_parchment` (Dossier Parchment), `tactical_var` (VAR Control Room)
- **Carbon Theme (`carbon`):** `carbon_stealth` (Stealth Carbon), `carbon_titanium` (Titanium Day), `carbon_volt` (Volt Analytics), `carbon_cobalt` (Cobalt Forge), `carbon_crimson` (Crimson Apex)

---

## 5. Phased Implementation Plan

- **Phase 1 (Core Token Engine, Persistence & Widget Sync):** `docs/THEME_AND_DISPLAY_SETTINGS_DESIGN.md`, `frontend/theme-tokens.css`, `frontend/theme-engine.js`, `desktop/desktop_app.py`, `tests/test_radar_integrity.py`.
- **Phase 2 (`5 x N` Display Settings Modal):** `frontend/display-settings.js` with `5 x 5` live swatch preview boxes, instant preview, Save as Default / Revert / Reset, and refinement toggles.
- **Phase 3 (Cross-Module & Widget Harmonization + `.exe` Release):** Harmonize inline colors across `cv-vault.js`, `role-inspector.js`, `prep-dossier.js`, `application-crm.js`, `widget-cockpit.js`, Leaflet basemap polarity sync, and rebuild `GlobalScoutingRadar.exe`.
