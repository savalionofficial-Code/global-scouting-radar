# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-15T13:19:38Z` | **Clubs Audited:** `391` | **Verified Working:** `362/391 (92.6%)` (`362/391 = 92.6%` of mapped clubs) | **Roles Found:** `36` | **Playwright Recovered:** `22`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 30 | 7.7% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 332 | 84.9% | Verified healthy board with 0 scouting roles today (includes 36 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 6 | 1.5% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 23 | 5.9% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 0 | 0.0% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Belgian Pro League | 18 | 4 | 11 | 0 | 3 | 0 | **83.3%** |
| Brasileirão Série A | 20 | 1 | 18 | 1 | 0 | 0 | **95.0%** |
| Danish Superliga | 12 | 1 | 10 | 0 | 1 | 0 | **91.7%** |
| EFL Championship | 24 | 3 | 20 | 1 | 0 | 0 | **95.8%** |
| EFL League One | 24 | 2 | 22 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 2 | 16 | 2 | 0 | 0 | **90.0%** |
| La Liga | 20 | 0 | 15 | 0 | 5 | 0 | **75.0%** |
| Ligue 1 | 18 | 1 | 15 | 1 | 1 | 0 | **88.9%** |
| Bundesliga | 18 | 1 | 15 | 0 | 2 | 0 | **88.9%** |
| 2. Bundesliga | 18 | 1 | 17 | 0 | 0 | 0 | **100.0%** |
| Serie A | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| J1 League | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| Eredivisie | 18 | 4 | 14 | 0 | 0 | 0 | **100.0%** |
| Liga Portugal | 18 | 0 | 11 | 1 | 6 | 0 | **61.1%** |
| Scottish Premiership | 12 | 1 | 10 | 0 | 1 | 0 | **91.7%** |
| Swiss Super League | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Allsvenskan | 16 | 1 | 12 | 0 | 3 | 0 | **81.2%** |
| Major League Soccer | 30 | 6 | 23 | 0 | 1 | 0 | **96.7%** |
| NWSL | 16 | 2 | 14 | 0 | 0 | 0 | **100.0%** |
| USL Championship | 25 | 0 | 25 | 0 | 0 | 0 | **100.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 128 | 121 | 7 | 2 | 5 | 18 |
| `club_news_feed` | 106 | 90 | 7 | 1 | 15 | 1 |
| `teamwork_online` | 67 | 67 | 0 | 0 | 0 | 10 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 3 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `solides` | 7 | 7 | 0 | 0 | 0 | 0 |
| `teamtailor` | 6 | 6 | 0 | 0 | 0 | 0 |
| `workday` | 4 | 3 | 0 | 0 | 1 | 1 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 3 | 0 | 0 | 2 | 1 | 0 |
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

## 4. Extracted Scouting & Analysis Roles (36 total across 30 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): een Scout/Screener (voltijds)
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Royale Union Saint-Gilloise** (`bel_pro`, `custom_club_page`): It & Data Engineer
* **Remo** (`bra_s1`, `club_news_feed`): Remo inicia reestruturação do departamento de análise de mercado e desempenho para 2027
* **FC Nordsjælland** (`den_sl`, `custom_club_page`): FCN Women's First Team Analyst
* **Birmingham City** (`eng_champ`, `custom_club_page`) `[PW]`: Local Academy Scout; Lead Local Academy Scout (Pre-Academy); Assistant Local Academy Scout
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Wycombe Wanderers** (`eng_l1`, `efl_irecruit`): First Team Performance Analyst
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands); Introduction to Talent Identification
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 6 Scout (Huddersfield) - Leeds United
* **Paris Saint-Germain** (`fra_l1`, `workday`): STAGIAIRE SPORTS SCIENTIST F/H - JANVIER 2027
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **Holstein Kiel** (`ger_bl2`, `custom_club_page`): Nachwuchsscout U14–U16
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **Go Ahead Eagles** (`ned_ere`, `custom_club_page`): Meiden Scout Voetbalacademie; Scout Voetbalacademie
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **Heart of Midlothian** (`sco_prem`, `custom_club_page`): Head of Academy Analysis
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **Chicago Fire FC** (`usa_mls`, `teamwork_online`): First Team Video Analyst; Data Analyst Intern
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern
* **Houston Dynamo FC** (`usa_mls`, `teamwork_online`): Dash Video Analyst
* **Nashville SC** (`usa_mls`, `teamwork_online`): First Team Analyst
* **Portland Timbers** (`usa_mls`, `teamwork_online`): Head of Video Analysis
* **Seattle Sounders FC** (`usa_mls`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC; 2027 Performance Internship (Educational) - Sounders FC
* **Kansas City Current** (`usa_nwsl`, `teamwork_online`): Lead Performance Scientist
* **Seattle Reign FC** (`usa_nwsl`, `teamwork_online`): 2027 Performance Internship (Educational) - Reign FC

## 5. Actionable Triage Queue (29 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | KV Mechelen | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='kvmechelen.be', port=443): Max retries exceeded with url: /vacat): inspect endpoint or timeout. |
| Belgian Pro League | RAAL La Louvière | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Belgian Pro League | Royal Charleroi SC | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.sporting-charleroi.be', port=443): Max retries exceeded with): inspect endpoint or timeout. |
| Brasileirão Série A | Bahia | `sap_successfactors` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Board had 16 items, 0 matched 'Bahia'. |
| Danish Superliga | Brøndby IF | `emply` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='bif.career.emply.com', port=443): Max retries exceeded with url:): inspect endpoint or timeout. |
| EFL Championship | Stoke City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Ipswich Town | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| La Liga | Athletic Bilbao | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Getafe CF | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Levante UD | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Málaga CF | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Rayo Vallecano | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | ES Troyes AC | `sap_successfactors` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Board had 16 items, 0 matched 'Troyes'. |
| Ligue 1 | Stade Rennais | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='offres-stade-emploi.staderennais.com', port=443): Max retries ex): inspect endpoint or timeout. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | C.F. Estrela da Amadora | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | F.C. Alverca | `club_news_feed` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | 0 non-boilerplate listings parsed (raw=0). |
| Liga Portugal | F.C. Arouca | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | G.D. Estoril Praia | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Gil Vicente F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Moreirense F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Vitória S.C. | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 202 | HTTP_202_WAF_CHALLENGE, PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 202 AWS WAF challenge): enable --playwright-fallback or inspect ATS JSON XHR. |
| Allsvenskan | IF Elfsborg | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Allsvenskan | Malmö FF | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Allsvenskan | Örgryte IS | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Toronto FC | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
