# Global Scouting Radar -- Engineering Design Document

**Feature:** Multi-CV Vault, Cross-Discipline Gap Engine & Per-Slot Projection Layer
**Status:** Phase 1 Implementation (Post-`bee98de` / 53-Test CI Gate Baseline)
**Privacy Boundary:** 100% Local (`%APPDATA%\GlobalScoutingRadar\cv_vault\`, never synced to Git or GitHub Pages)

---

## 1. Current System Baseline

| Subsystem | Baseline State | Multi-CV Integration Point |
| :--- | :--- | :--- |
| **Live Ingestion & Enrichment** | Autonomous 12h CI (`50` live roles, `42` `spec_intel` via `pypdf`, HiBob API, Playwright JS fallback); `53/53` `pytest` gate | Supplies canonical `jd_structured`, `spec_intel`, and local `jd_archive.db` specs |
| **CV Matching Engine** | `registry_tools/cv_matcher.py` v2.1 (PDF line reflow, adaptable-skill guard, cross-club warning, transferable bridges, Skill-Gap Roadmap) | Upgraded from single `candidate_cv.json` to 5-slot `cv_vault` + per-slot Projection extension |
| **Desktop Bridge** | `desktop/desktop_app.py` (`pywebview` JS API + local `DualRootHTTPHandler`) | Adds Vault CRUD, inline PDF streaming, native viewer launch, role matrix & projection APIs |
| **Conversion UI** | `role-inspector.js` (Preview Apply Pack), `prep-dossier.js` (Market Intel + CV Skill-Gap), `widget-cockpit.js` | Upgraded in Phases 2-3 with CV Vault Manager, multi-CV role strip, and Union/Leak/Impact views |
| **Outreach & Alerts** | `notify_ntfy.py` (Priority-4 spec-drift & repost pings); `application-crm.js` | Ready for future submission attribution (`submitted_slot_id` + `fit_pct`) |

---

## 2. Core Architectural Model: Orthogonal Discipline x Reality

Rather than reserving Slot 5 exclusively for a single hypothetical CV, the system separates **Football Discipline** from **Real vs. Projected Simulation**:

### 2.1 Extensible Discipline Slot Registry (`MAX_CV_SLOTS = 5`)

| Slot | `slot_id` | Default `discipline_id` | Default Display Name | Default Bound Track(s) |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `slot_1` | `general` | General / Hybrid CV | All tracks (fallback) |
| 2 | `slot_2` | `scouting` | Scouting / Talent ID CV | `Scouting / Talent ID` |
| 3 | `slot_3` | `video` | Video Analysis CV | `Video Analysis` |
| 4 | `slot_4` | `data` | Data / Quantitative CV | `Data / Quantitative` |
| 5 | `slot_5` | `custom` | Custom / Emerging Track CV | User-selectable track(s) |

- Fixed `slot_id` keys keep routing and analytics stable while `display_name` is freely renameable.
- Expanding to additional disciplines later (e.g., Sports Science, Set-Piece Analysis, Football AI Research) only requires adding entries to `DISCIPLINE_CATALOG` and raising `MAX_CV_SLOTS`.

### 2.2 Concurrent Projection Layer (Attached to Every Slot)

Every populated discipline slot supports a clickable **Simulate Future CV** extension with two modes:
1. **Interactive Delta Overlay (`delta_overlay`):** Clones the slot's real evidence bank in memory, adds toggled target skills/badges, promotes adaptable tools to direct experience, and optionally attaches hypothetical target bullets.
2. **Draft Future File Upload (`uploaded_draft`):** Parses an uploaded drafted future PDF/DOCX/MD inside that slot's projection layer.

### 2.3 Hard Non-Hallucination Guardrail

Every projected profile carries `is_projected: true`:
- `build_application_pack(..., use_projection=True)` enforces `submission_locked: true`, suppresses the submittable `"Dear ... Recruitment Team"` cover letter (`cover_letter = ""`), and outputs a **Career Development & Simulation Brief** instead.
- Projected skills are strictly excluded from **Real Portfolio Union** scores and real club-matching alerts.

---

## 3. Private Storage Layout (`%APPDATA%\GlobalScoutingRadar\cv_vault\`)

- `vault_index.json` -- metadata registry for all 5 slots (names, discipline bindings, file metadata, projections, migration flag).
- `banks/<slot_id>_real.json` -- parsed CV evidence bank per real slot.
- `banks/<slot_id>_proj.json` -- optional parsed bank for uploaded future draft files.
- `files/<slot_id>_real.<ext>` -- verbatim local copy of each uploaded PDF/DOCX/MD so moving files out of Downloads never breaks viewing.
- `files/<slot_id>_proj.<ext>` -- optional local copy of an uploaded future draft file.
- Automatic migration: if legacy `candidate_cv.json` exists on first load, it is seamlessly copied into `slot_1` without data loss.

---

## 4. Cross-Referencing & Gap Intelligence Engine

1. **Multi-CV Role Comparison (`compare_vault_against_role`):** Scores all populated real slots against a role's archived spec, picks `best_slot_id` (tie-breaking on bound role track), flags cross-track surprises, and computes per-slot projection `delta_pct` + `flipped_criteria`.
2. **Three-Tier Skill-Gap Taxonomy (`build_skill_gap_roadmap`):**
   - `portfolio_union`: Union across all populated real slots to reveal **True Career Gaps**.
   - `slot_1`..`slot_5`: Single-discipline audit with **`covered_in_slots` Tailoring Leak** badges when a missing skill already exists on another real CV.
   - `include_projection=True`: Before/After **Hiring Manager Impact Simulation** reporting `avg_fit_delta` and exact `newly_unlocked_roles`.

---

## 5. Phased Rollout

- **Phase 1 (Backend Vault Engine, Desktop Bridge & Tests):** `registry_tools/cv_matcher.py`, `desktop/desktop_app.py`, `tests/test_radar_integrity.py`.
- **Phase 2 (CV Vault Manager & In-App PDF Viewer):** `frontend/cv-vault.js`, `frontend/global-scouting-map.html`, `frontend/sw.js`.
- **Phase 3 (Cross-CV Role Inspector, Skill-Gap Switcher & `.exe` Release):** `frontend/role-inspector.js`, `frontend/prep-dossier.js`, `frontend/widget-cockpit.js`, `GlobalScoutingRadar.exe`.
