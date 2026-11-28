# Direct Club Feed Confidence Audit
**Generated:** `2026-11-28T21:24:42Z` | **Clubs Audited:** `128` | **Verified Working:** `110/128 (85.9%)` | **Relevant Scouting/Analysis Roles Found:** `29`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 21 | 16.4% | HTTP 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 89 | 69.5% | HTTP 2xx + real non-boilerplate listings parsed (0 scouting roles open today) |
| `WARN_SILENT_EMPTY_OR_JS` | 12 | 9.4% | HTTP 2xx, but 0 valid listings parsed (JS SPA, empty board, or filter mismatch) |
| `FAIL_BLOCKED_OR_HTTP` | 2 | 1.6% | HTTP 4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 4 | 3.1% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Belgian Pro League | 18 | 4 | 11 | 1 | 1 | 1 | **83.3%** |
| EFL Championship | 24 | 6 | 12 | 4 | 0 | 2 | **75.0%** |
| Premier League | 20 | 3 | 15 | 1 | 1 | 0 | **90.0%** |
| Bundesliga | 18 | 3 | 13 | 2 | 0 | 0 | **88.9%** |
| Eredivisie | 18 | 3 | 13 | 1 | 0 | 1 | **88.9%** |
| Major League Soccer | 30 | 2 | 25 | 3 | 0 | 0 | **90.0%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Warn (Silent/JS) | Fail (HTTP/WAF) | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 51 | 49 | 1 | 1 | 13 |
| `teamwork_online` | 26 | 23 | 3 | 0 | 3 |
| `custom_portal_unverified_ats` | 13 | 11 | 2 | 0 | 1 |
| `efl_irecruit` | 11 | 8 | 3 | 0 | 6 |
| `club_news_feed` | 4 | 1 | 1 | 0 | 0 |
| `teamtailor` | 4 | 4 | 0 | 0 | 2 |
| `workday` | 3 | 3 | 0 | 0 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 3 |
| `unknown` | 1 | 0 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 0 | 0 | 1 | 0 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 |
| `sap_successfactors` | 1 | 1 | 0 | 0 | 1 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 |
| `redbull_jobs` | 1 | 0 | 1 | 0 | 0 |
| `external_board_only` | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (29 total across 21 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **R.S.C. Anderlecht** (`bel_pro`, `custom_club_page`): Stage Data Engineer
* **Blackburn Rovers** (`eng_champ`, `efl_irecruit`): Senior 1st Team Performance Analyst; Head of Academy Performance Analysis; Recruitment Data Scientist
* **Bristol City** (`eng_champ`, `efl_irecruit`): Head of Player Pipeline Recruitment
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Wrexham** (`eng_champ`, `talos_ats`): Head of UK Scouting; Men's Southern European Scout Consultant; Men's Northern European Scout Consultant
* **Crystal Palace** (`eng_pl`, `teamtailor`): Academy Scout (London)
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Nottingham Forest** (`eng_pl`, `teamtailor`): Academy Head of Performance Analysis
* **FC Bayern Munich** (`ger_bl1`, `sap_successfactors`): Werkstudent Spielanalyse (m|w|d)
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Data Analyst (m/w/d); Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern
* **Portland Timbers** (`usa_mls`, `teamwork_online`): Associate Data Analyst (Soccer)

## 5. Actionable Triage Queue (14 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | K.A.A. Gent | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | ERR | - | Error (HTTPSConnectionPool(host='www.kaagent.be', port=443): Max retries exceeded with url: /nl/o): inspect with --inspect kaa_gent. |
| Belgian Pro League | RAAL La Louvière | `club_news_feed` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect raal_la_louviere. |
| EFL Championship | Birmingham City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect birmingham_city. |
| EFL Championship | Millwall | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Millwall' (board had 109 items, 0 matched filter). |
| EFL Championship | Portsmouth | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Portsmouth' (board had 109 items, 0 matched filter). |
| EFL Championship | Sheffield United | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Sheffield United' (board had 109 items, 0 matched filter). |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect chelsea. |
| Premier League | Fulham | `hibob` | `FAIL_BLOCKED_OR_HTTP` | 429 | WAF_OR_CLOUDFLARE | Blocked (HTTP 429): inspect hidden ATS JSON XHR or route to Playwright. |
| Bundesliga | RB Leipzig | `redbull_jobs` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect rb_leipzig. |
| Bundesliga | SV 07 Elversberg | `custom_portal_unverified_ats` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=1): run --inspect sv_elversberg. |
| Eredivisie | FC Twente | `custom_portal_unverified_ats` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect fc_twente. |
| Major League Soccer | Charlotte FC | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Charlotte FC' (board had 48 items, 0 matched filter). |
| Major League Soccer | Colorado Rapids | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Colorado Rapids' (board had 48 items, 0 matched filter). |
| Major League Soccer | LA Galaxy | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'LA Galaxy' (board had 48 items, 0 matched filter). |
