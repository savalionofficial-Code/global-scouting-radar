# Direct Club Feed Confidence Audit (Single-Pass v2.0)
**Generated:** `2026-11-28T22:40:54Z` | **Clubs Audited:** `128` | **Verified Working:** `118/128 (92.2%)` (`118/124 = 95.2%` of mapped clubs) | **Roles Found:** `33` | **Playwright Recovered:** `11`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 23 | 18.0% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 95 | 74.2% | Verified healthy board with 0 scouting roles today (includes 6 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 1 | 0.8% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 5 | 3.9% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 4 | 3.1% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Belgian Pro League | 18 | 5 | 11 | 0 | 1 | 1 | **88.9%** |
| EFL Championship | 24 | 7 | 14 | 0 | 1 | 2 | **87.5%** |
| Premier League | 20 | 4 | 15 | 1 | 0 | 0 | **95.0%** |
| Bundesliga | 18 | 2 | 14 | 0 | 2 | 0 | **88.9%** |
| Eredivisie | 18 | 3 | 14 | 0 | 0 | 1 | **94.4%** |
| Major League Soccer | 30 | 2 | 27 | 0 | 1 | 0 | **96.7%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 51 | 49 | 6 | 0 | 2 | 16 |
| `teamwork_online` | 26 | 26 | 0 | 0 | 0 | 3 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `efl_irecruit` | 11 | 11 | 0 | 0 | 0 | 6 |
| `club_news_feed` | 4 | 2 | 1 | 0 | 0 | 1 |
| `teamtailor` | 4 | 4 | 0 | 0 | 0 | 2 |
| `workday` | 3 | 1 | 0 | 0 | 2 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 3 |
| `unknown` | 1 | 0 | 0 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 1 | 1 | 0 | 0 | 1 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 1 | 0 | 0 | 0 | 1 | 0 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 | 0 |
| `redbull_jobs` | 1 | 1 | 1 | 0 | 0 | 0 |
| `external_board_only` | 1 | 0 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (33 total across 23 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **RAAL La Louvière** (`bel_pro`, `club_news_feed`) `[PW]`: Presse, Scouting & Médias
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`) `[PW]`: Stage Data Engineer
* **Birmingham City** (`eng_champ`, `custom_club_page`) `[PW]`: Local Academy Scout; Lead Local Academy Scout (Pre-Academy); Assistant Local Academy Scout
* **Blackburn Rovers** (`eng_champ`, `efl_irecruit`): Senior 1st Team Performance Analyst; Head of Academy Performance Analysis; Recruitment Data Scientist
* **Bristol City** (`eng_champ`, `efl_irecruit`): Head of Player Pipeline Recruitment
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Wrexham** (`eng_champ`, `talos_ats`): Head of UK Scouting; Men's Southern European Scout Consultant; Men's Northern European Scout Consultant
* **Crystal Palace** (`eng_pl`, `teamtailor`): Academy Scout (London)
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands)
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Nottingham Forest** (`eng_pl`, `teamtailor`): Academy Head of Performance Analysis
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Data Analyst (m/w/d); Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern
* **Portland Timbers** (`usa_mls`, `teamwork_online`): Associate Data Analyst (Soccer)

## 5. Actionable Triage Queue (6 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | K.V.C. Westerlo | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='kvcwesterlo.be', port=443): Read timed out. (read timeout=20)): inspect endpoint or timeout. |
| EFL Championship | Southampton | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Toronto FC | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
