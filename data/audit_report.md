# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-05T13:31:29Z` | **Clubs Audited:** `281` | **Verified Working:** `211/281 (75.1%)` (`211/215 = 98.1%` of mapped clubs) | **Roles Found:** `36` | **Playwright Recovered:** `10`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 27 | 9.6% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 184 | 65.5% | Verified healthy board with 0 scouting roles today (includes 33 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 1 | 0.4% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 3 | 1.1% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 66 | 23.5% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Belgian Pro League | 18 | 4 | 12 | 0 | 1 | 1 | **88.9%** |
| EFL Championship | 24 | 6 | 16 | 0 | 0 | 2 | **91.7%** |
| EFL League One | 24 | 1 | 23 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 3 | 15 | 1 | 1 | 0 | **90.0%** |
| La Liga | 20 | 0 | 5 | 0 | 0 | 15 | **25.0%** |
| Ligue 1 | 18 | 1 | 2 | 0 | 0 | 15 | **16.7%** |
| Bundesliga | 18 | 2 | 16 | 0 | 0 | 0 | **100.0%** |
| Serie A | 20 | 0 | 4 | 0 | 0 | 16 | **20.0%** |
| Eredivisie | 18 | 3 | 14 | 0 | 0 | 1 | **94.4%** |
| Liga Portugal | 18 | 0 | 2 | 0 | 0 | 16 | **11.1%** |
| Scottish Premiership | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| Major League Soccer | 30 | 3 | 27 | 0 | 0 | 0 | **100.0%** |
| NWSL | 16 | 4 | 12 | 0 | 0 | 0 | **100.0%** |
| USL Championship | 25 | 0 | 25 | 0 | 0 | 0 | **100.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 69 | 68 | 4 | 0 | 1 | 16 |
| `teamwork_online` | 67 | 67 | 0 | 0 | 0 | 9 |
| `unverified` | 62 | 0 | 0 | 0 | 0 | 0 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 4 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `club_news_feed` | 8 | 5 | 1 | 0 | 1 | 0 |
| `teamtailor` | 6 | 6 | 0 | 0 | 0 | 2 |
| `workday` | 4 | 4 | 0 | 0 | 0 | 1 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 3 |
| `people_first` | 2 | 2 | 2 | 0 | 0 | 0 |
| `unknown` | 1 | 0 | 0 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 0 | 0 | 0 | 1 | 0 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 1 | 1 | 0 | 0 | 0 | 0 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 | 0 |
| `redbull_jobs` | 1 | 1 | 1 | 0 | 0 | 0 |
| `external_board_only` | 1 | 0 | 0 | 0 | 0 | 0 |
| `successfactors` | 1 | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (36 total across 27 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Birmingham City** (`eng_champ`, `custom_club_page`) `[PW]`: Local Academy Scout; Lead Local Academy Scout (Pre-Academy); Assistant Local Academy Scout
* **Blackburn Rovers** (`eng_champ`, `efl_irecruit`): Senior 1st Team Performance Analyst
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Wrexham** (`eng_champ`, `talos_ats`): Head of UK Scouting; Men's Southern European Scout Consultant; Men's Northern European Scout Consultant
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Crystal Palace** (`eng_pl`, `teamtailor`): Assistant First Team Analyst - Men's First Team
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Nottingham Forest** (`eng_pl`, `teamtailor`): Academy Head of Performance Analysis
* **Paris Saint-Germain** (`fra_l1`, `workday`): STAGIAIRE SPORTS SCIENTIST F/H - JANVIER 2027
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Data Analyst (m/w/d); Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **Chicago Fire FC** (`usa_mls`, `teamwork_online`): Data Scientist Intern
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern- Soccer Analytics
* **Seattle Sounders FC** (`usa_mls`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC; 2027 Performance Internship (Educational) - Sounders FC
* **Denver Summit FC** (`usa_nwsl`, `teamwork_online`): Assistant Video Analyst
* **Gotham FC** (`usa_nwsl`, `teamwork_online`): Performance Analyst
* **San Diego Wave FC** (`usa_nwsl`, `teamwork_online`): Performance Analyst
* **Seattle Reign FC** (`usa_nwsl`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC

## 5. Actionable Triage Queue (4 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | K.A.A. Gent | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.kaagent.be', port=443): Max retries exceeded with url: /nl/o): inspect endpoint or timeout. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Fulham | `hibob` | `FAIL_BLOCKED_OR_HTTP` | 429 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
