# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-05T15:01:16Z` | **Clubs Audited:** `391` | **Verified Working:** `271/391 (69.3%)` (`271/280 = 96.8%` of mapped clubs) | **Roles Found:** `40` | **Playwright Recovered:** `20`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 31 | 7.9% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 240 | 61.4% | Verified healthy board with 0 scouting roles today (includes 33 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 1 | 0.3% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 8 | 2.0% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 111 | 28.4% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 6 | 0 | 0 | 6 | **50.0%** |
| Belgian Pro League | 18 | 4 | 13 | 0 | 0 | 1 | **94.4%** |
| Brasileirão Série A | 20 | 0 | 10 | 0 | 0 | 10 | **50.0%** |
| Danish Superliga | 12 | 1 | 6 | 0 | 1 | 4 | **58.3%** |
| EFL Championship | 24 | 6 | 15 | 0 | 1 | 2 | **87.5%** |
| EFL League One | 24 | 1 | 23 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 4 | 14 | 1 | 1 | 0 | **90.0%** |
| La Liga | 20 | 0 | 7 | 0 | 0 | 13 | **35.0%** |
| Ligue 1 | 18 | 0 | 4 | 0 | 1 | 13 | **22.2%** |
| Bundesliga | 18 | 2 | 14 | 0 | 2 | 0 | **88.9%** |
| 2. Bundesliga | 18 | 1 | 15 | 0 | 0 | 2 | **88.9%** |
| Serie A | 20 | 0 | 6 | 0 | 0 | 14 | **30.0%** |
| J1 League | 20 | 0 | 7 | 0 | 0 | 13 | **35.0%** |
| Eredivisie | 18 | 3 | 14 | 0 | 0 | 1 | **94.4%** |
| Liga Portugal | 18 | 0 | 2 | 0 | 0 | 16 | **11.1%** |
| Scottish Premiership | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| Swiss Super League | 12 | 0 | 9 | 0 | 0 | 3 | **75.0%** |
| Allsvenskan | 16 | 1 | 2 | 0 | 0 | 13 | **18.8%** |
| Major League Soccer | 30 | 3 | 26 | 0 | 1 | 0 | **96.7%** |
| NWSL | 16 | 5 | 11 | 0 | 0 | 0 | **100.0%** |
| USL Championship | 25 | 0 | 25 | 0 | 0 | 0 | **100.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 118 | 117 | 11 | 0 | 1 | 19 |
| `unverified` | 107 | 0 | 0 | 0 | 0 | 0 |
| `teamwork_online` | 67 | 67 | 0 | 0 | 0 | 10 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 4 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `club_news_feed` | 11 | 7 | 1 | 0 | 2 | 0 |
| `teamtailor` | 6 | 6 | 0 | 0 | 0 | 2 |
| `solides` | 5 | 5 | 0 | 0 | 0 | 0 |
| `workday` | 4 | 0 | 0 | 0 | 4 | 0 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 3 |
| `redbull_jobs` | 2 | 2 | 2 | 0 | 0 | 0 |
| `people_first` | 2 | 2 | 2 | 0 | 0 | 0 |
| `emply` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hr_on` | 1 | 1 | 1 | 0 | 0 | 0 |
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
| `personio` | 1 | 1 | 0 | 0 | 0 | 0 |
| `external_board_only` | 1 | 0 | 0 | 0 | 0 | 0 |
| `successfactors` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hailey_hr` | 1 | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (40 total across 31 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`) `[PW]`: Stage Data Engineer
* **FC Nordsjælland** (`den_sl`, `custom_club_page`): FCN Women's First Team Analyst
* **Birmingham City** (`eng_champ`, `custom_club_page`) `[PW]`: Local Academy Scout; Lead Local Academy Scout (Pre-Academy); Assistant Local Academy Scout
* **Blackburn Rovers** (`eng_champ`, `efl_irecruit`): Senior 1st Team Performance Analyst
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Wrexham** (`eng_champ`, `talos_ats`): Head of UK Scouting; Men's Southern European Scout Consultant; Men's Northern European Scout Consultant
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Crystal Palace** (`eng_pl`, `teamtailor`): Assistant First Team Analyst - Men's First Team
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands)
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Nottingham Forest** (`eng_pl`, `teamtailor`): Academy Head of Performance Analysis
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Data Analyst (m/w/d); Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **Holstein Kiel** (`ger_bl2`, `custom_club_page`): Nachwuchsscout U14–U16
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **Chicago Fire FC** (`usa_mls`, `teamwork_online`): Data Scientist Intern
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern- Soccer Analytics
* **Seattle Sounders FC** (`usa_mls`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC; 2027 Performance Internship (Educational) - Sounders FC
* **Denver Summit FC** (`usa_nwsl`, `teamwork_online`): Assistant Video Analyst
* **Gotham FC** (`usa_nwsl`, `teamwork_online`): Performance Analyst
* **Kansas City Current** (`usa_nwsl`, `teamwork_online`): Lead Performance Scientist
* **San Diego Wave FC** (`usa_nwsl`, `teamwork_online`): Performance Analyst
* **Seattle Reign FC** (`usa_nwsl`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC

## 5. Actionable Triage Queue (9 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Danish Superliga | Lyngby Boldklub | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='lyngby-boldklub.dk', port=443): Read timed out. (read timeout=20): inspect endpoint or timeout. |
| EFL Championship | Southampton | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Premier League | Aston Villa | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Ligue 1 | Paris Saint-Germain | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Major League Soccer | Toronto FC | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
