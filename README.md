# Global Football Scouting & Analysis Radar

Consolidated project bundle containing the interactive 5-continent scouting map, Windows desktop app & floating widget, FastAPI PII-redacting CV semantic matcher, and the 128-club direct career page registry across 6 Wave 1 & Wave 2 leagues.

## Directory Structure

```text
global-scouting-radar/
├── README.md
├── frontend/
│   └── global-scouting-map.html        # Mobile & desktop Esri map + CV Match drawer + Widget mode
├── desktop/
│   ├── desktop_app.py                  # Windows pywebview + pystray launcher & Winotify toasts
│   └── requirements-desktop.txt
├── backend/
│   ├── main.py                         # FastAPI service (/cv/parse, /cv/match, /profile/match)
│   ├── pipeline.py                     # PDF/DOCX parser, PII stripper, 3-facet BGE-M3 + BM25 RRF
│   ├── schemas.py                      # Pydantic v2 contracts
│   └── requirements-backend.txt
├── data/
│   ├── clubs_registry.json             # 128 clubs across 6 leagues (124/128 = 96.9% direct mapped)
│   ├── coverage_summary.json           # Generated coverage & ATS leverage audit
│   └── opportunities.json              # 36-role baseline feed (auto-loaded by FastAPI)
├── registry_tools/
│   └── coverage_report.py              # Zero-dependency coverage calculator & live HTTP prober
└── .github/
    └── workflows/
        └── update_feed.yml             # Scheduled 12-hour coverage probe & scraper automation hook
```

## Quick Start

### 1. Interactive Web Map (Instant, Zero Setup)
Open `frontend/global-scouting-map.html` in any modern desktop or mobile browser.
- Uses **zero-API-key Esri basemaps** (`Dark Canvas`, `Light Canvas`, `Street`, `World Topo` fallback).
- Click **CV Match -> Run Offline Demo Match** to test fit-score pin highlighting immediately without starting Python.

### 2. FastAPI CV Semantic Matcher
```bash
cd backend
pip install -r requirements-backend.txt
# Optional fast CPU model for quick testing:
# set EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
uvicorn main:app --reload --port 8000
```
- Swagger UI: `http://127.0.0.1:8000/docs`
- Automatically indexes `../data/opportunities.json` on startup.
- In `global-scouting-map.html`, open **CV Match** and upload a `.pdf` or `.docx` CV to run live hybrid BM25 + 3-facet vector matching.

### 3. Windows Desktop App & Floating Widget
```bash
cd desktop
pip install -r requirements-desktop.txt
python desktop_app.py
```
- Launches a frameless bottom-right desktop widget (`?mode=widget`) and docks to the Windows system tray.
- Right-click the tray icon to open the full 1360x860 map, toggle *Always on Top*, change alert filters (*All / Paid / Volunteer / Internships*), or trigger a manual feed sync.

### 4. Direct Club Coverage Audit & Live Probe
```bash
python registry_tools/coverage_report.py          # Offline audit
python registry_tools/coverage_report.py --probe  # Live HTTP probe + updates clubs_registry.json
```

## Current Registry Coverage (Wave 1 + Wave 2)

| League | Clubs | Direct Mapped | Structured ATS | Gaps |
| :--- | :---: | :---: | :---: | :--- |
| Premier League | 20 | 20/20 (100.0%) | 13/20 (65.0%) | 0 |
| Bundesliga | 18 | 18/18 (100.0%) | 3/18 (16.7%) | 0 |
| Major League Soccer | 30 | 30/30 (100.0%) | 28/30 (93.3%) | 0 |
| Eredivisie | 18 | 17/18 (94.4%) | 0/18 (0.0%) | 1 (Go Ahead Eagles) |
| Belgian Pro League | 18 | 17/18 (94.4%) | 0/18 (0.0%) | 1 (STVV) |
| EFL Championship | 24 | 22/24 (91.7%) | 12/24 (50.0%) | 2 (Stoke City, Watford) |
| **TOTAL** | **128** | **124/128 (96.9%)** | **56/128 (43.8%)** | **4** |

## Recommended Next Milestones
1. Build `registry_tools/direct_scraper.py` (reusable adapters for TeamWork Online, EFL iRecruit, Teamtailor RSS, Workday CXS, Talos ATS, Paylocity, Softgarden, HRworks + EN/DE/NL/FR club HTML extractor).
2. Add longitudinal SQLite/Parquet archive tracking (`first_seen_utc`, `closed_utc`, `days_open`, `scraper_runs`) for regional seasonality modeling.
3. Migrate profiles, CVs, and vector embeddings to Supabase (`PostgreSQL + pgvector + RLS`) and introduce the blind practical scouting assessment for the invite-only Elite Scout Pool.
