# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-09T13:17:54Z` | **Clubs Audited:** `391` | **Verified Working:** `377/391 (96.4%)` (`377/391 = 96.4%` of mapped clubs) | **Roles Found:** `36` | **Playwright Recovered:** `34`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 29 | 7.4% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 348 | 89.0% | Verified healthy board with 0 scouting roles today (includes 35 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 3 | 0.8% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 11 | 2.8% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 0 | 0.0% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Belgian Pro League | 18 | 5 | 12 | 0 | 1 | 0 | **94.4%** |
| Brasileirão Série A | 20 | 0 | 19 | 1 | 0 | 0 | **95.0%** |
| Danish Superliga | 12 | 1 | 11 | 0 | 0 | 0 | **100.0%** |
| EFL Championship | 24 | 4 | 20 | 0 | 0 | 0 | **100.0%** |
| EFL League One | 24 | 2 | 22 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 2 | 17 | 1 | 0 | 0 | **95.0%** |
| La Liga | 20 | 0 | 18 | 0 | 2 | 0 | **90.0%** |
| Ligue 1 | 18 | 1 | 15 | 1 | 1 | 0 | **88.9%** |
| Bundesliga | 18 | 2 | 14 | 0 | 2 | 0 | **88.9%** |
| 2. Bundesliga | 18 | 1 | 17 | 0 | 0 | 0 | **100.0%** |
| Serie A | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| J1 League | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| Eredivisie | 18 | 4 | 14 | 0 | 0 | 0 | **100.0%** |
| Liga Portugal | 18 | 0 | 15 | 0 | 3 | 0 | **83.3%** |
| Scottish Premiership | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| Swiss Super League | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Allsvenskan | 16 | 1 | 14 | 0 | 1 | 0 | **93.8%** |
| Major League Soccer | 30 | 4 | 26 | 0 | 0 | 0 | **100.0%** |
| NWSL | 16 | 2 | 14 | 0 | 0 | 0 | **100.0%** |
| USL Championship | 25 | 0 | 25 | 0 | 0 | 0 | **100.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 128 | 123 | 9 | 0 | 5 | 21 |
| `club_news_feed` | 106 | 101 | 13 | 0 | 5 | 0 |
| `teamwork_online` | 67 | 67 | 0 | 0 | 0 | 8 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 4 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `solides` | 7 | 7 | 0 | 0 | 0 | 0 |
| `teamtailor` | 6 | 6 | 0 | 0 | 0 | 0 |
| `workday` | 4 | 4 | 3 | 0 | 0 | 1 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 3 | 0 | 0 | 2 | 1 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 0 |
| `redbull_jobs` | 2 | 2 | 2 | 0 | 0 | 0 |
| `people_first` | 2 | 2 | 2 | 0 | 0 | 0 |
| `emply` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hr_on` | 1 | 1 | 1 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 1 | 1 | 0 | 0 | 1 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 | 0 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 | 0 |
| `personio` | 1 | 1 | 0 | 0 | 0 | 0 |
| `successfactors` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hailey_hr` | 1 | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 1 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (36 total across 29 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Royale Union Saint-Gilloise** (`bel_pro`, `custom_club_page`): It & Data Engineer
* **FC Nordsjælland** (`den_sl`, `custom_club_page`): FCN Women's First Team Analyst
* **Birmingham City** (`eng_champ`, `custom_club_page`) `[PW]`: Local Academy Scout; Lead Local Academy Scout (Pre-Academy); Assistant Local Academy Scout
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Wycombe Wanderers** (`eng_l1`, `efl_irecruit`): First Team Performance Analyst
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands)
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Paris Saint-Germain** (`fra_l1`, `workday`) `[PW]`: STAGIAIRE SPORTS SCIENTIST F/H - JANVIER 2027
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **Holstein Kiel** (`ger_bl2`, `custom_club_page`): Nachwuchsscout U14–U16
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **Go Ahead Eagles** (`ned_ere`, `custom_club_page`): Meiden Scout Voetbalacademie; Scout Voetbalacademie
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **Chicago Fire FC** (`usa_mls`, `teamwork_online`): Data Analyst Intern
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern- Soccer Analytics
* **Portland Timbers** (`usa_mls`, `teamwork_online`): Head of Video Analysis
* **Seattle Sounders FC** (`usa_mls`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC; 2027 Performance Internship (Educational) - Sounders FC
* **Kansas City Current** (`usa_nwsl`, `teamwork_online`): Lead Performance Scientist
* **Seattle Reign FC** (`usa_nwsl`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC

## 5. Actionable Triage Queue (14 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | RAAL La Louvière | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Brasileirão Série A | Bahia | `sap_successfactors` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Board had 17 items, 0 matched 'Bahia'. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| La Liga | Athletic Bilbao | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Atlético Madrid | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | ES Troyes AC | `sap_successfactors` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Board had 17 items, 0 matched 'Troyes'. |
| Ligue 1 | Stade Rennais | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='offres-stade-emploi.staderennais.com', port=443): Max retries ex): inspect endpoint or timeout. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Gil Vicente F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Moreirense F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Vitória S.C. | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 202 | HTTP_202_WAF_CHALLENGE, PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 202 AWS WAF challenge): enable --playwright-fallback or inspect ATS JSON XHR. |
| Allsvenskan | IF Elfsborg | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
