# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-21T00:43:06Z` | **Clubs Audited:** `391` | **Verified Working:** `367/391 (93.9%)` (`367/391 = 93.9%` of mapped clubs) | **Roles Found:** `29` | **Playwright Recovered:** `24`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 24 | 6.1% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 343 | 87.7% | Verified healthy board with 0 scouting roles today (includes 34 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 4 | 1.0% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 20 | 5.1% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 0 | 0.0% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Belgian Pro League | 18 | 4 | 11 | 0 | 3 | 0 | **83.3%** |
| Brasileirão Série A | 20 | 1 | 18 | 0 | 1 | 0 | **95.0%** |
| Danish Superliga | 12 | 0 | 10 | 0 | 2 | 0 | **83.3%** |
| EFL Championship | 24 | 2 | 19 | 2 | 1 | 0 | **87.5%** |
| EFL League One | 24 | 1 | 23 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 2 | 16 | 2 | 0 | 0 | **90.0%** |
| La Liga | 20 | 0 | 19 | 0 | 1 | 0 | **95.0%** |
| Ligue 1 | 18 | 0 | 15 | 0 | 3 | 0 | **83.3%** |
| Bundesliga | 18 | 1 | 15 | 0 | 2 | 0 | **88.9%** |
| 2. Bundesliga | 18 | 0 | 18 | 0 | 0 | 0 | **100.0%** |
| Serie A | 20 | 0 | 19 | 0 | 1 | 0 | **95.0%** |
| J1 League | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| Eredivisie | 18 | 4 | 12 | 0 | 2 | 0 | **88.9%** |
| Liga Portugal | 18 | 0 | 18 | 0 | 0 | 0 | **100.0%** |
| Scottish Premiership | 12 | 1 | 9 | 0 | 2 | 0 | **83.3%** |
| Swiss Super League | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| Allsvenskan | 16 | 1 | 14 | 0 | 1 | 0 | **93.8%** |
| Major League Soccer | 30 | 3 | 27 | 0 | 0 | 0 | **100.0%** |
| NWSL | 16 | 3 | 13 | 0 | 0 | 0 | **100.0%** |
| USL Championship | 25 | 1 | 24 | 0 | 0 | 0 | **100.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 128 | 117 | 7 | 3 | 8 | 15 |
| `club_news_feed` | 106 | 100 | 8 | 0 | 6 | 1 |
| `teamwork_online` | 67 | 67 | 0 | 0 | 0 | 8 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 2 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `solides` | 7 | 7 | 0 | 0 | 0 | 0 |
| `teamtailor` | 6 | 6 | 0 | 0 | 0 | 0 |
| `workday` | 4 | 2 | 1 | 0 | 2 | 0 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 3 | 0 | 0 | 0 | 3 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 0 |
| `redbull_jobs` | 2 | 2 | 2 | 0 | 0 | 0 |
| `people_first` | 2 | 2 | 2 | 0 | 0 | 0 |
| `emply` | 1 | 0 | 0 | 0 | 1 | 0 |
| `hr_on` | 1 | 1 | 1 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 1 | 1 | 0 | 0 | 2 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 | 0 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 | 0 |
| `personio` | 1 | 1 | 0 | 0 | 0 | 0 |
| `successfactors` | 1 | 1 | 0 | 0 | 0 | 0 |
| `hailey_hr` | 1 | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (29 total across 24 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): een Scout/Screener (voltijds)
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Royale Union Saint-Gilloise** (`bel_pro`, `custom_club_page`): It & Data Engineer
* **Remo** (`bra_s1`, `club_news_feed`): Remo inicia reestruturação do departamento de análise de mercado e desempenho para 2027
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands); Introduction to Talent Identification
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 6 Scout (Huddersfield) - Leeds United; Performance Analysts
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **Go Ahead Eagles** (`ned_ere`, `custom_club_page`): Meiden Scout Voetbalacademie; Scout Voetbalacademie
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer; Videoanalist
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **Heart of Midlothian** (`sco_prem`, `custom_club_page`): Head of Academy Analysis
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern
* **Nashville SC** (`usa_mls`, `teamwork_online`): First Team Analyst
* **Seattle Sounders FC** (`usa_mls`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC; 2027 Performance Internship (Educational) - Sounders FC
* **Gotham FC** (`usa_nwsl`, `teamwork_online`): Performance Scientist
* **Kansas City Current** (`usa_nwsl`, `teamwork_online`): Lead Performance Scientist
* **Seattle Reign FC** (`usa_nwsl`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC
* **Hartford Athletic** (`usa_uslc`, `teamwork_online`): Data Analyst Intern

## 5. Actionable Triage Queue (24 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | K.A.A. Gent | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.kaagent.be', port=443): Max retries exceeded with url: /nl/o): inspect endpoint or timeout. |
| Belgian Pro League | K.V. Kortrijk | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Belgian Pro League | K.V.C. Westerlo | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Brasileirão Série A | Bahia | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='careers.cityfootballgroup.com', port=443): Max retries exceeded ): inspect endpoint or timeout. |
| Danish Superliga | Brøndby IF | `emply` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='bif.career.emply.com', port=443): Max retries exceeded with url:): inspect endpoint or timeout. |
| Danish Superliga | Sønderjyske | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 454 | JS_SPA_SHELL, PLAYWRIGHT_ATTEMPTED | Error (HTTP 454): inspect endpoint or timeout. |
| EFL Championship | Birmingham City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| EFL Championship | Southampton | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| EFL Championship | Stoke City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Ipswich Town | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| La Liga | Athletic Bilbao | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | ES Troyes AC | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='careers.cityfootballgroup.com', port=443): Max retries exceeded ): inspect endpoint or timeout. |
| Ligue 1 | Paris Saint-Germain | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | Stade Rennais | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='offres-stade-emploi.staderennais.com', port=443): Max retries ex): inspect endpoint or timeout. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Serie A | U.S. Lecce | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='uslecce.it', port=443): Max retries exceeded with url: /feed/ (C): inspect endpoint or timeout. |
| Eredivisie | ADO Den Haag | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Eredivisie | SC Telstar | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='sctelstar.nl', port=443): Max retries exceeded with url: /sollic): inspect endpoint or timeout. |
| Scottish Premiership | Dundee United | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 202 | HTTP_202_WAF_CHALLENGE, PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 202 AWS WAF challenge): enable --playwright-fallback or inspect ATS JSON XHR. |
| Swiss Super League | FC Thun | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.fcthun.ch', port=443): Max retries exceeded with url: /de/cl): inspect endpoint or timeout. |
| Allsvenskan | IF Brommapojkarna | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='bpfotboll.se', port=443): Max retries exceeded with url: /feed/ ): inspect endpoint or timeout. |
