# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2026-12-27T17:23:16Z` | **Clubs Audited:** `391` | **Verified Working:** `285/391 (72.9%)` (`285/391 = 72.9%` of mapped clubs) | **Roles Found:** `23` | **Playwright Recovered:** `19`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 20 | 5.1% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 265 | 67.8% | Verified healthy board with 0 scouting roles today (includes 0 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 8 | 2.0% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 98 | 25.1% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 0 | 0.0% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Belgian Pro League | 18 | 4 | 8 | 0 | 6 | 0 | **66.7%** |
| Brasileirão Série A | 20 | 1 | 18 | 0 | 1 | 0 | **95.0%** |
| Danish Superliga | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| EFL Championship | 24 | 2 | 18 | 4 | 0 | 0 | **83.3%** |
| EFL League One | 24 | 3 | 21 | 0 | 0 | 0 | **100.0%** |
| Premier League | 20 | 2 | 15 | 2 | 1 | 0 | **85.0%** |
| La Liga | 20 | 0 | 18 | 0 | 2 | 0 | **90.0%** |
| Ligue 1 | 18 | 0 | 17 | 0 | 1 | 0 | **94.4%** |
| Bundesliga | 18 | 1 | 14 | 1 | 2 | 0 | **83.3%** |
| 2. Bundesliga | 18 | 0 | 17 | 0 | 1 | 0 | **94.4%** |
| Serie A | 20 | 0 | 19 | 0 | 1 | 0 | **95.0%** |
| J1 League | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| Eredivisie | 18 | 4 | 11 | 1 | 2 | 0 | **83.3%** |
| Liga Portugal | 18 | 0 | 11 | 0 | 7 | 0 | **61.1%** |
| Scottish Premiership | 12 | 1 | 9 | 0 | 2 | 0 | **83.3%** |
| Swiss Super League | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| Allsvenskan | 16 | 2 | 12 | 0 | 2 | 0 | **87.5%** |
| Major League Soccer | 30 | 0 | 3 | 0 | 27 | 0 | **10.0%** |
| NWSL | 16 | 0 | 0 | 0 | 16 | 0 | **0.0%** |
| USL Championship | 25 | 0 | 0 | 0 | 25 | 0 | **0.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 128 | 108 | 4 | 5 | 15 | 14 |
| `club_news_feed` | 106 | 93 | 9 | 0 | 13 | 2 |
| `teamwork_online` | 67 | 0 | 0 | 0 | 67 | 0 |
| `efl_irecruit` | 33 | 33 | 0 | 0 | 0 | 4 |
| `custom_portal_unverified_ats` | 13 | 12 | 1 | 1 | 0 | 1 |
| `solides` | 7 | 7 | 0 | 0 | 0 | 0 |
| `teamtailor` | 6 | 6 | 1 | 0 | 0 | 0 |
| `workday` | 4 | 3 | 0 | 0 | 1 | 0 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 3 | 2 | 0 | 0 | 1 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 0 | 0 |
| `redbull_jobs` | 2 | 0 | 0 | 1 | 1 | 0 |
| `people_first` | 2 | 2 | 2 | 0 | 0 | 0 |
| `emply` | 1 | 1 | 0 | 0 | 0 | 0 |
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

## 4. Extracted Scouting & Analysis Roles (23 total across 20 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): een Scout/Screener (voltijds)
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Royale Union Saint-Gilloise** (`bel_pro`, `custom_club_page`): It & Data Engineer
* **Remo** (`bra_s1`, `club_news_feed`): Remo inicia reestruturação do departamento de análise de mercado e desempenho para 2027
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Burton Albion** (`eng_l1`, `efl_irecruit`): Burton Albion FC - Academy Volunteer Scout
* **Leyton Orient** (`eng_l1`, `efl_irecruit`): Head of Recruitment
* **Wycombe Wanderers** (`eng_l1`, `efl_irecruit`): Academy Analysis Placement
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Casual Academy Scout (Midlands); Introduction to Talent Identification
* **Leeds United** (`eng_pl`, `custom_club_page`): Performance Analysts
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **Go Ahead Eagles** (`ned_ere`, `custom_club_page`): Meiden Scout Voetbalacademie; Scout Voetbalacademie
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer; Videoanalist
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **Heart of Midlothian** (`sco_prem`, `custom_club_page`): Head of Academy Analysis
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **IK Sirius** (`swe_all`, `club_news_feed`): Tobias Myhrberg blir scout på heltid

## 5. Actionable Triage Queue (106 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | K.A.A. Gent | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.kaagent.be', port=443): Max retries exceeded with url: /nl/o): inspect endpoint or timeout. |
| Belgian Pro League | K.V. Kortrijk | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Belgian Pro League | KV Mechelen | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='kvmechelen.be', port=443): Max retries exceeded with url: /vacat): inspect endpoint or timeout. |
| Belgian Pro League | K.V.C. Westerlo | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Belgian Pro League | Oud-Heverlee Leuven | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer'))): inspect endpoint or timeout. |
| Belgian Pro League | Royal Charleroi SC | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.sporting-charleroi.be', port=443): Max retries exceeded with): inspect endpoint or timeout. |
| Brasileirão Série A | Red Bull Bragantino | `redbull_jobs` | `FAIL_BLOCKED_OR_HTTP` | 400 | - | Error (HTTP 400): inspect endpoint or timeout. |
| Danish Superliga | Sønderjyske | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 454 | JS_SPA_SHELL, PLAYWRIGHT_ATTEMPTED | Error (HTTP 454): inspect endpoint or timeout. |
| EFL Championship | Birmingham City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| EFL Championship | Stoke City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| EFL Championship | Watford | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0). |
| EFL Championship | West Ham United | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=4). |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Ipswich Town | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Tottenham Hotspur | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 401 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 401): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | Athletic Bilbao | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| La Liga | FC Barcelona | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 401 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 401): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | Stade Rennais | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='offres-stade-emploi.staderennais.com', port=443): Max retries ex): inspect endpoint or timeout. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| Bundesliga | RB Leipzig | `redbull_jobs` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0). |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| 2. Bundesliga | Karlsruher SC | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer'))): inspect endpoint or timeout. |
| Serie A | U.S. Lecce | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | - | Error (HTTPSConnectionPool(host='uslecce.it', port=443): Max retries exceeded with url: /feed/ (C): inspect endpoint or timeout. |
| Eredivisie | ADO Den Haag | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Eredivisie | FC Twente | `custom_portal_unverified_ats` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0). |
| Eredivisie | SC Telstar | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='sctelstar.nl', port=443): Max retries exceeded with url: /sollic): inspect endpoint or timeout. |
| Liga Portugal | C.F. Estrela da Amadora | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | F.C. Alverca | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | F.C. Arouca | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | G.D. Estoril Praia | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Gil Vicente F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_FAILED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Moreirense F.C. | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Liga Portugal | Vitória S.C. | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Scottish Premiership | Motherwell | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.motherwellfc.co.uk', port=443): Max retries exceeded with ur): inspect endpoint or timeout. |
| Swiss Super League | FC Thun | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (HTTPSConnectionPool(host='www.fcthun.ch', port=443): Max retries exceeded with url: /de/cl): inspect endpoint or timeout. |
| Allsvenskan | IF Elfsborg | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Allsvenskan | Örgryte IS | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Atlanta United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Austin FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Charlotte FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Chicago Fire FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Colorado Rapids | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Columbus Crew | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | D.C. United | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | FC Cincinnati | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | FC Dallas | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Houston Dynamo FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | LA Galaxy | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Los Angeles FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Minnesota United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Nashville SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New England Revolution | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New York City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New York Red Bulls | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Orlando City SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Philadelphia Union | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Portland Timbers | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Real Salt Lake | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | San Diego FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | San Jose Earthquakes | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Seattle Sounders FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Sporting Kansas City | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | St. Louis City SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Toronto FC | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | PLAYWRIGHT_ATTEMPTED | Blocked (HTTP 429): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Angel City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Bay FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Boston Legacy FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Chicago Stars FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Denver Summit FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Gotham FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Houston Dash | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Kansas City Current | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | North Carolina Courage | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Orlando Pride | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Portland Thorns FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Racing Louisville FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | San Diego Wave FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Seattle Reign FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Utah Royals | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Washington Spirit | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Birmingham Legion FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Brooklyn FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Charleston Battery | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Colorado Springs Switchbacks FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Detroit City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | El Paso Locomotive FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | FC Tulsa | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Hartford Athletic | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Indy Eleven | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Las Vegas Lights FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Lexington SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Loudoun United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Louisville City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Miami FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Monterey Bay FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | New Mexico United | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Oakland Roots SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Orange County SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Phoenix Rising FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Pittsburgh Riverhounds SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Rhode Island FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Sacramento Republic FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | San Antonio FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Sporting Club Jacksonville | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Tampa Bay Rowdies | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
