# Direct Club Feed Confidence Audit (Single-Pass v2.1)
**Generated:** `2027-01-02T17:49:53Z` | **Clubs Audited:** `391` | **Verified Working:** `283/391 (72.4%)` (`283/391 = 72.4%` of mapped clubs) | **Roles Found:** `18` | **Playwright Recovered:** `32`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 16 | 4.1% | HTTP/Browser 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 267 | 68.3% | Verified healthy board with 0 scouting roles today (includes 0 verified shared-board 0-posting clubs) |
| `WARN_SILENT_EMPTY_OR_JS` | 4 | 1.0% | HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board) |
| `FAIL_BLOCKED_OR_HTTP` | 104 | 26.6% | HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 0 | 0.0% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A-League Men | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Belgian Pro League | 18 | 4 | 14 | 0 | 0 | 0 | **100.0%** |
| Brasileirão Série A | 20 | 1 | 19 | 0 | 0 | 0 | **100.0%** |
| Danish Superliga | 12 | 0 | 11 | 0 | 1 | 0 | **91.7%** |
| EFL Championship | 24 | 1 | 13 | 2 | 8 | 0 | **58.3%** |
| EFL League One | 24 | 0 | 2 | 0 | 22 | 0 | **8.3%** |
| Premier League | 20 | 2 | 15 | 2 | 1 | 0 | **85.0%** |
| La Liga | 20 | 0 | 19 | 0 | 1 | 0 | **95.0%** |
| Ligue 1 | 18 | 0 | 17 | 0 | 1 | 0 | **94.4%** |
| Bundesliga | 18 | 1 | 16 | 0 | 1 | 0 | **94.4%** |
| 2. Bundesliga | 18 | 0 | 18 | 0 | 0 | 0 | **100.0%** |
| Serie A | 20 | 0 | 20 | 0 | 0 | 0 | **100.0%** |
| J1 League | 20 | 0 | 19 | 0 | 1 | 0 | **95.0%** |
| Eredivisie | 18 | 4 | 14 | 0 | 0 | 0 | **100.0%** |
| Liga Portugal | 18 | 0 | 18 | 0 | 0 | 0 | **100.0%** |
| Scottish Premiership | 12 | 1 | 10 | 0 | 1 | 0 | **91.7%** |
| Swiss Super League | 12 | 0 | 12 | 0 | 0 | 0 | **100.0%** |
| Allsvenskan | 16 | 2 | 14 | 0 | 0 | 0 | **100.0%** |
| Major League Soccer | 30 | 0 | 4 | 0 | 26 | 0 | **13.3%** |
| NWSL | 16 | 0 | 0 | 0 | 16 | 0 | **0.0%** |
| USL Championship | 25 | 0 | 0 | 0 | 25 | 0 | **0.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 128 | 124 | 11 | 3 | 1 | 14 |
| `club_news_feed` | 106 | 102 | 7 | 0 | 4 | 2 |
| `teamwork_online` | 67 | 0 | 0 | 0 | 67 | 0 |
| `efl_irecruit` | 33 | 2 | 2 | 0 | 31 | 0 |
| `custom_portal_unverified_ats` | 13 | 13 | 2 | 0 | 0 | 1 |
| `solides` | 7 | 7 | 0 | 0 | 0 | 0 |
| `teamtailor` | 6 | 6 | 1 | 0 | 0 | 0 |
| `workday` | 4 | 4 | 3 | 0 | 0 | 0 |
| `gupy` | 3 | 3 | 0 | 0 | 0 | 0 |
| `sap_successfactors` | 3 | 2 | 0 | 0 | 1 | 0 |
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
| `paylocity` | 1 | 1 | 0 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (18 total across 16 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): een Scout/Screener (voltijds)
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`) `[PW]`: Stage Data Engineer
* **Royale Union Saint-Gilloise** (`bel_pro`, `custom_club_page`): It & Data Engineer
* **Remo** (`bra_s1`, `club_news_feed`): Remo inicia reestruturação do departamento de análise de mercado e desempenho para 2027
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Fulham** (`eng_pl`, `hibob`) `[PW]`: Introduction to Talent Identification
* **Leeds United** (`eng_pl`, `custom_club_page`): Performance Analysts
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **Go Ahead Eagles** (`ned_ere`, `custom_club_page`): Meiden Scout Voetbalacademie; Scout Voetbalacademie
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer; Videoanalist
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **Heart of Midlothian** (`sco_prem`, `custom_club_page`): Head of Academy Analysis
* **AIK** (`swe_all`, `custom_club_page`): AIK Fotboll is seeking a Head of Performance Services
* **IK Sirius** (`swe_all`, `club_news_feed`): Tobias Myhrberg blir scout på heltid

## 5. Actionable Triage Queue (108 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Danish Superliga | Sønderjyske | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 454 | JS_SPA_SHELL, PLAYWRIGHT_ATTEMPTED | Error (HTTP 454): inspect endpoint or timeout. |
| EFL Championship | Birmingham City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| EFL Championship | Blackburn Rovers | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Lincoln City | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Middlesbrough | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Millwall | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Portsmouth | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Preston North End | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | PLAYWRIGHT_ATTEMPTED | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Queens Park Rangers | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Sheffield United | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL Championship | Stoke City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| EFL League One | AFC Wimbledon | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Barnsley | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Blackpool | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Bradford City | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Bromley | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Burton Albion | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Cambridge United | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Doncaster Rovers | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Leicester City | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Leyton Orient | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Mansfield Town | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Milton Keynes Dons | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Notts County | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Oxford United | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Peterborough United | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Plymouth Argyle | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Reading | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Sheffield Wednesday | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Stevenage | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Stockport County | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Wigan Athletic | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| EFL League One | Wycombe Wanderers | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| Premier League | Hull City | `efl_irecruit` | `FAIL_BLOCKED_OR_HTTP` | 530 | - | Error (HTTP 530): inspect endpoint or timeout. |
| Premier League | Ipswich Town | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | PLAYWRIGHT_ATTEMPTED | 0 non-boilerplate listings parsed (raw=0). |
| La Liga | Athletic Bilbao | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Ligue 1 | Stade Rennais | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='offres-stade-emploi.staderennais.com', port=443): Max retries ex): inspect endpoint or timeout. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_ATTEMPTED | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect endpoint or timeout. |
| J1 League | V-Varen Nagasaki | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, VERY_SHORT_BODY | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Scottish Premiership | Falkirk | `club_news_feed` | `FAIL_BLOCKED_OR_HTTP` | ERR | PLAYWRIGHT_FAILED | Error (('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'): inspect endpoint or timeout. |
| Major League Soccer | Atlanta United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Austin FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_ATTEMPTED, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Charlotte FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Chicago Fire FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Colorado Rapids | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Columbus Crew | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | D.C. United | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | FC Cincinnati | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | FC Dallas | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Houston Dynamo FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | LA Galaxy | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Los Angeles FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Minnesota United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Nashville SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New England Revolution | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New York City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | New York Red Bulls | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Orlando City SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Philadelphia Union | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Portland Timbers | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Real Salt Lake | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | San Diego FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | San Jose Earthquakes | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Seattle Sounders FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | Sporting Kansas City | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| Major League Soccer | St. Louis City SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Angel City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Bay FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Boston Legacy FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Chicago Stars FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Denver Summit FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Gotham FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Houston Dash | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Kansas City Current | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | North Carolina Courage | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Orlando Pride | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Portland Thorns FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Racing Louisville FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | San Diego Wave FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Seattle Reign FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Utah Royals | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| NWSL | Washington Spirit | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Birmingham Legion FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Brooklyn FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Charleston Battery | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Colorado Springs Switchbacks FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Detroit City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | El Paso Locomotive FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | FC Tulsa | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Hartford Athletic | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Indy Eleven | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Las Vegas Lights FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Lexington SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Loudoun United FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Louisville City FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Miami FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Monterey Bay FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | New Mexico United | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Oakland Roots SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Orange County SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Phoenix Rising FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Pittsburgh Riverhounds SC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Rhode Island FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Sacramento Republic FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | San Antonio FC | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Sporting Club Jacksonville | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
| USL Championship | Tampa Bay Rowdies | `teamwork_online` | `FAIL_BLOCKED_OR_HTTP` | 403 | PLAYWRIGHT_CIRCUIT_OPEN, WAF_OR_CLOUDFLARE | Blocked (HTTP 403): enable --playwright-fallback or inspect ATS JSON XHR. |
