# Direct Club Feed Confidence Audit
**Generated:** `2026-11-28T21:59:49Z` | **Clubs Audited:** `128` | **Verified Working:** `102/128 (79.7%)` | **Relevant Scouting/Analysis Roles Found:** `27`

## 1. Confidence Tier Breakdown
| Confidence Tier | Clubs | Share | Meaning |
| :--- | :---: | :---: | :--- |
| `PASS_ROLES_FOUND` | 19 | 14.8% | HTTP 2xx + live scouting/analysis roles extracted |
| `PASS_BOARD_VERIFIED` | 83 | 64.8% | HTTP 2xx + real non-boilerplate listings parsed (0 scouting roles open today) |
| `WARN_SILENT_EMPTY_OR_JS` | 17 | 13.3% | HTTP 2xx, but 0 valid listings parsed (JS SPA, empty board, or filter mismatch) |
| `FAIL_BLOCKED_OR_HTTP` | 5 | 3.9% | HTTP 4xx/5xx, WAF/Cloudflare challenge, or timeout |
| `SKIP_UNVERIFIED_GAP` | 4 | 3.1% | Marked `needs_verification` in `clubs_registry.json` |

## 2. League Reliability Scorecard
| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Belgian Pro League | 18 | 3 | 12 | 2 | 0 | 1 | **83.3%** |
| EFL Championship | 24 | 6 | 7 | 8 | 1 | 2 | **54.2%** |
| Premier League | 20 | 3 | 15 | 1 | 1 | 0 | **90.0%** |
| Bundesliga | 18 | 2 | 12 | 2 | 2 | 0 | **77.8%** |
| Eredivisie | 18 | 3 | 13 | 1 | 0 | 1 | **88.9%** |
| Major League Soccer | 30 | 2 | 24 | 3 | 1 | 0 | **86.7%** |

## 3. Adapter Performance (By ATS Provider)
| ATS Provider | Clubs | Verified Working | Warn (Silent/JS) | Fail (HTTP/WAF) | Roles Found |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `custom_club_page` | 51 | 44 | 6 | 1 | 12 |
| `teamwork_online` | 26 | 23 | 3 | 0 | 3 |
| `custom_portal_unverified_ats` | 13 | 11 | 2 | 0 | 1 |
| `efl_irecruit` | 11 | 8 | 3 | 0 | 6 |
| `club_news_feed` | 4 | 1 | 1 | 0 | 0 |
| `teamtailor` | 4 | 4 | 0 | 0 | 2 |
| `workday` | 3 | 1 | 0 | 2 | 0 |
| `talos_ats` | 3 | 3 | 0 | 0 | 3 |
| `unknown` | 1 | 0 | 0 | 0 | 0 |
| `pinpoint` | 1 | 1 | 0 | 0 | 0 |
| `cloud_online_recruitment` | 1 | 1 | 0 | 0 | 0 |
| `corehr` | 1 | 0 | 1 | 0 | 0 |
| `hibob` | 1 | 0 | 0 | 1 | 0 |
| `tribepad` | 1 | 1 | 0 | 0 | 0 |
| `cfg_group_portal` | 1 | 1 | 0 | 0 | 0 |
| `sap_successfactors` | 1 | 0 | 0 | 1 | 0 |
| `softgarden` | 1 | 1 | 0 | 0 | 0 |
| `hrworks` | 1 | 1 | 0 | 0 | 0 |
| `redbull_jobs` | 1 | 0 | 1 | 0 | 0 |
| `external_board_only` | 1 | 0 | 0 | 0 | 0 |
| `paylocity` | 1 | 1 | 0 | 0 | 0 |

## 4. Extracted Scouting & Analysis Roles (27 total across 19 clubs)
* **Cercle Brugge K.S.V.** (`bel_pro`, `custom_club_page`): Cercle is looking for an intern Performance Analyst
* **KV Mechelen** (`bel_pro`, `custom_club_page`): Scout dames- en meisjesvoetbal
* **Royal Antwerp F.C.** (`bel_pro`, `custom_club_page`): Scout/Screener
* **Blackburn Rovers** (`eng_champ`, `efl_irecruit`): Senior 1st Team Performance Analyst; Head of Academy Performance Analysis; Recruitment Data Scientist
* **Bristol City** (`eng_champ`, `efl_irecruit`): Head of Player Pipeline Recruitment
* **Lincoln City** (`eng_champ`, `efl_irecruit`): Volunteer Academy Scout
* **Queens Park Rangers** (`eng_champ`, `efl_irecruit`): Recruitment Analyst (Academy)
* **Wolverhampton Wanderers** (`eng_champ`, `custom_club_page`): West Midlands Regional Academy Scout
* **Wrexham** (`eng_champ`, `talos_ats`): Head of UK Scouting; Men's Southern European Scout Consultant; Men's Northern European Scout Consultant
* **Crystal Palace** (`eng_pl`, `teamtailor`): Academy Scout (London)
* **Leeds United** (`eng_pl`, `custom_club_page`): Sector 5 Scout - Leeds United; Sector 6 Scout (Huddersfield) - Leeds United; Sector 5 Scout (Bradford)
* **Nottingham Forest** (`eng_pl`, `teamtailor`): Academy Head of Performance Analysis
* **Eintracht Frankfurt** (`ger_bl1`, `custom_club_page`): Data Analyst (m/w/d); Werkstudent Business Intelligence & Data Science (m/w/d)
* **FC Augsburg** (`ger_bl1`, `custom_portal_unverified_ats`): Koordinator*in Scouting (m/w/d) für das Nachwuchsleistungszentrum
* **FC Groningen** (`ned_ere`, `custom_club_page`): Videoanalist Opleiding
* **SC Cambuur** (`ned_ere`, `custom_club_page`): Jeugdscout/relatiebeheerder omgeving Lemmer
* **SC Heerenveen** (`ned_ere`, `custom_club_page`): Jeugdscout
* **FC Cincinnati** (`usa_mls`, `teamwork_online`): First Team Sports Science Intern; Data Analyst Intern
* **Portland Timbers** (`usa_mls`, `teamwork_online`): Associate Data Analyst (Soccer)

## 5. Actionable Triage Queue (22 clubs needing tuning)
| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| Belgian Pro League | RAAL La Louvière | `club_news_feed` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect raal_la_louviere. |
| Belgian Pro League | R.S.C. Anderlecht | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 202 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect rsc_anderlecht. |
| EFL Championship | Birmingham City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect birmingham_city. |
| EFL Championship | Bolton Wanderers | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 202 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect bolton_wanderers. |
| EFL Championship | Cardiff City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 202 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect cardiff_city. |
| EFL Championship | Charlton Athletic | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 202 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect charlton_athletic. |
| EFL Championship | Millwall | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Millwall' (board had 109 items, 0 matched filter). |
| EFL Championship | Portsmouth | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Portsmouth' (board had 109 items, 0 matched filter). |
| EFL Championship | Sheffield United | `efl_irecruit` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Sheffield United' (board had 109 items, 0 matched filter). |
| EFL Championship | Southampton | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): inspect hidden ATS JSON XHR or route to Playwright. |
| EFL Championship | Swansea City | `custom_club_page` | `WARN_SILENT_EMPTY_OR_JS` | 202 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect swansea_city. |
| Premier League | Chelsea | `corehr` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect chelsea. |
| Premier League | Fulham | `hibob` | `FAIL_BLOCKED_OR_HTTP` | 429 | WAF_OR_CLOUDFLARE | Blocked (HTTP 429): inspect hidden ATS JSON XHR or route to Playwright. |
| Bundesliga | FC Bayern Munich | `sap_successfactors` | `FAIL_BLOCKED_OR_HTTP` | ERR | - | Error (HTTPSConnectionPool(host='careers.fcbayern.com', port=443): Read timed out. (read timeout=): inspect with --inspect bayern_munich. |
| Bundesliga | RB Leipzig | `redbull_jobs` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect rb_leipzig. |
| Bundesliga | SV 07 Elversberg | `custom_portal_unverified_ats` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=1): run --inspect sv_elversberg. |
| Bundesliga | TSG Hoffenheim | `custom_club_page` | `FAIL_BLOCKED_OR_HTTP` | 403 | VERY_SHORT_BODY | Blocked (HTTP 403): inspect hidden ATS JSON XHR or route to Playwright. |
| Eredivisie | FC Twente | `custom_portal_unverified_ats` | `WARN_SILENT_EMPTY_OR_JS` | 200 | - | 0 non-boilerplate listings parsed (raw=0): run --inspect fc_twente. |
| Major League Soccer | Charlotte FC | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Charlotte FC' (board had 48 items, 0 matched filter). |
| Major League Soccer | Colorado Rapids | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'Colorado Rapids' (board had 48 items, 0 matched filter). |
| Major League Soccer | LA Galaxy | `teamwork_online` | `WARN_SILENT_EMPTY_OR_JS` | 200 | COMPANY_FILTER_DROPPED_ALL | Check company_filter 'LA Galaxy' (board had 48 items, 0 matched filter). |
| Major League Soccer | Toronto FC | `workday` | `FAIL_BLOCKED_OR_HTTP` | 429 | - | Blocked (HTTP 429): inspect hidden ATS JSON XHR or route to Playwright. |
