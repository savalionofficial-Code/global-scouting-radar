#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar — Direct Club ATS & Multilingual Scraper (v2.2)
=========================================================================================
Single-pass scraper + built-in confidence auditor + selective Playwright fallback.

Reads data/clubs_registry.json (128 clubs, 124 mapped across 6 leagues), scrapes each
club ONCE per run, recovers AWS WAF (HTTP 202) and JS-rendered portals via selective
headless Chromium fallback, logs longitudinal lifecycles into SQLite
(data/scouting_history.db), updates data/opportunities.json, and emits the full
confidence scorecard (data/audit_report.md, data/audit_report.csv, and GitHub Actions
GITHUB_STEP_SUMMARY).

v2.0 Production Upgrades:
  1. Single-Pass Scrape + Audit (--emit-audit): eliminates back-to-back double scraping
     that caused Workday HTTP 429 bursts in GitHub Actions and halves runtime.
  2. Host-Suffix Throttling & 429 Backoff: throttles *.myworkdayjobs.com (1.2s),
     *.hibob.com (1.5s), teamworkonline.com (1.15s), and irecruit.efl.com (0.45s) across
     both GET and POST requests, with automatic Retry-After / exponential backoff.
  3. Selective Playwright Fallback (--playwright-fallback): launches ONE shared headless
     Chromium instance ONLY for clubs that hit AWS WAF HTTP 202, 403/429/timeout, or
     return 0 non-boilerplate listings on JS SPA pages (~10-14 clubs instead of 124).
     Blocks images/fonts/media for speed and intercepts hydrated DOM + JSON XHR payloads.
  4. Longitudinal Safety Guard: HTTP 202 with 0 listings (AWS WAF challenge) is treated
     as a fetch failure if unrecovered so active SQLite roles are never falsely closed.
  5. Honest Shared-Board Zero Reporting: distinguishes verified shared boards (EFL
     iRecruit / MLS TeamWork Online) that returned 10+ listings with 0 matches for a
     specific club today (`PASS_SHARED_BOARD_ZERO`) from broken filters or JS shells.

Usage:
  python registry_tools/direct_scraper.py --playwright-fallback --emit-audit
  python registry_tools/direct_scraper.py --dry-run --emit-audit --league eng_champ
  python registry_tools/direct_scraper.py --club rsc_anderlecht --playwright-fallback --dry-run
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import html as html_lib
import json
import os
import re
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

try:
    import requests
except ImportError:
    requests = None  # type: ignore[assignment]

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]

try:
    from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
except ImportError:
    BeautifulSoup = None  # type: ignore[assignment]

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "data" / "clubs_registry.json"
DEFAULT_OPPORTUNITIES_PATH = PROJECT_ROOT / "data" / "opportunities.json"
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "data" / "scouting_history.db"
DEFAULT_AUDIT_CSV_PATH = PROJECT_ROOT / "data" / "audit_report.csv"
DEFAULT_AUDIT_MD_PATH = PROJECT_ROOT / "data" / "audit_report.md"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-GB,en;q=0.9,de;q=0.8,nl;q=0.8,fr;q=0.8",
}

# Polite per-host suffix throttling (seconds between consecutive requests to same host)
HOST_SUFFIX_MIN_INTERVAL_SEC: tuple[tuple[str, float], ...] = (
    ("teamworkonline.com", 1.15),
    ("myworkdayjobs.com", 1.25),
    ("careers.hibob.com", 1.50),
    ("irecruit.efl.com", 0.45),
)

SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "usa_uslc", "bra_s1", "swe_all"}
SHARED_TEAMWORK_PATTERNS = (
    "mls-league-office-soccer-united-marketing",
    "nwslsoccer/nwsl-league-office",
    "nwslsoccer/nwsl-jobs",
    "usl-soccer-jobs/usl-championship-jobs",
    "usl-soccer-jobs/usl-team-jobs",
    "foot-unis.fr/offres-demploi-clubs",
    "careers.cityfootballgroup.com",
)
GRACE_MISSED_RUNS = 2

# ---------------------------------------------------------------------------
# Title Cleaning, Diagnostic Patterns & Multilingual EN / DE / NL / FR Classifier
# ---------------------------------------------------------------------------
TITLE_PREFIX_STRIP_RE = re.compile(
    r"^(?:zur\s+stellenausschreibung|vacature|vacancy|job\s+opening|stellenangebot|scouting\s+rafc\s+zoekt)\s*[:\-–|]?\s*",
    re.IGNORECASE,
)
TITLE_SUFFIX_STRIP_RE = re.compile(
    r"\s*(?:[–\-|]\s*fill\s+out\s+form|ontdek\s+hier\s+meer|lees\s+meer|lees\s+verder|apply\s+now|read\s+more|meer\s+info)\s*$",
    re.IGNORECASE,
)

GENERIC_CTA_LINKS = {
    "lees verder",
    "lees meer",
    "meer info",
    "ontdek meer",
    "read more",
    "learn more",
    "view details",
    "view",
    "view job",
    "view role",
    "find out more",
    "more info",
    "view vacancy",
    "apply",
    "apply now",
    "view all jobs",
    "all jobs",
    "explore jobs",
    "solliciteer",
    "solliciteer nu",
    "jetzt bewerben",
    "mehr erfahren",
    "postuler",
}

BARE_SECTION_HEADERS = {
    "scouting",
    "recruitment",
    "analysis",
    "performance analysis",
    "video analysis",
    "data",
    "data analytics",
    "talent identification",
    "talent id",
    "spielanalyse",
    "videoanalyse",
    "vacatures",
    "vacancies",
    "jobs",
    "careers",
    "recrutement",
    "dépistage",
    "stages",
    "vrijwilligers",
    "presse, scouting & médias",
    "presse, scouting & medias",
    "recruitment & scouting",
    "recruitment and scouting",
    "scouting & recruitment",
    "scouting and recruitment",
    "analysis & scouting",
    "scouting & analysis",
    "football analysis & scouting",
    "performance & analysis",
}

BOILERPLATE_LINK_RE = re.compile(
    r"^(home|about|about us|contact|contact us|careers|jobs|vacancies|vacatures|"
    r"karriere|stellenangebote|news|nieuws|actualit[eé]s|tickets|shop|store|club|"
    r"academy|foundation|privacy|privacy policy|cookie|cookies|terms|legal|"
    r"accessibility|safeguarding|equality|diversity|login|sign in|register|"
    r"apply|apply now|read more|learn more|view all|search|skip to|menu|close|"
    r"back to|next|previous|men|women|first team|matches|fixtures|results|table|"
    r"squad|players|stadium|hospitality|partners|sponsors|media|press|faq|help)$",
    re.IGNORECASE,
)

WAF_BLOCK_PAGE_RE = re.compile(
    r"(<title>\s*(?:just\s+a\s+moment|attention\s+required!\s*\|\s*cloudflare|access\s+denied)\b|"
    r"cf-browser-verification|checking\s+if\s+the\s+site\s+connection\s+is\s+secure|"
    r"verify\s+you\s+are\s+human|sorry,\s+you\s+have\s+been\s+blocked|"
    r"pardon\s+our\s+interruption|datadome\s+captcha|incapsula\s+incident|"
    r"aws-waf-captcha|challenge\.js\?.*aws|awswaf)",
    re.IGNORECASE,
)

JS_SPA_SHELL_RE = re.compile(
    r"(you need to enable javascript|please enable javascript|"
    r"javascript is required|<div\s+id=[\"'](?:root|app|__next)[\"']\s*>\s*</div>|"
    r"<app-root\b[^>]*>\s*</app-root>)",
    re.IGNORECASE,
)

JOB_DESC_BULLET_START_RE = re.compile(
    r"^(?:produce|maintain|work|ensure|assist|develop|support|provide|deliver|"
    r"contribute|manage|create|collaborate|identify|attend|compile|prepare|"
    r"demonstrate|hold|have|must|ability|experience|knowledge|strong|excellent|"
    r"good|understanding|willingness|commitment|promote|adhere|follow|report|"
    r"submit|record|review|conduct|build|analyse|analyze|monitor|track|liaise|"
    r"communicate|undertake|participate|represent|uphold|complete|use|utilise|utilize|"
    r"mitarbeit|einblicke|unterst[u?]tzung|beobachtung|erstellung|teilnahme|"
    r"wir\s+bieten|deine\s+aufgaben|ihre\s+aufgaben)\b",
    re.IGNORECASE,
)

EDITORIAL_ARTICLE_RE = re.compile(
    r"\b("
    r"[àa]\s+la\s+rencontre\s+de|portrait\s+de|interview\s+(?:de|with|mit)|"
    r"im\s+gespr[äa]ch\s+mit|meet\s+our|q\s*&\s*a\s+with|in\s+conversation\s+with|"
    r"club\s+appoints|appointed\s+as|joins\s+as\s+new|welcome\s+to\s+the\s+club|"
    r"departs\s+as|leaves\s+role|podcast|episode\s+\d+"
    r")\b",
    re.IGNORECASE,
)

STRONG_POSITIVE_RE = re.compile(
    r"\b("
    r"scout(?:ing)?|talent\s+id(?:entification)?|recruitment\s+analy\w*|"
    r"head\s+of\s+recruitment|player\s+recruitment|recruitment\s+data|"
    r"player\s+pipeline|video\s+analy\w*|video\s+scout\w*|"
    r"performance\s+analy\w*|opposition\s+analy\w*|match\s+analy\w*|"
    r"tactical\s+analy\w*|set[- ]?piece\s+analy\w*|football\s+analy\w*|"
    r"soccer\s+analy\w*|sporting\s+analy\w*|football\s+data|soccer\s+data|"
    r"football\s+intelligence|player\s+insights?|screener|"
    r"analysis\s+(?:intern|placement|student)|"
    r"first\s+team\s+analy\w*|academy\s+analy\w*|lead\s+academy\s+analy\w*|"
    r"club\s+analy\w*|performance\s+intern\w*|"
    r"spielanaly\w*|videoanaly\w*|leistungsanaly\w*|gegneranaly\w*|"
    r"kaderplanung|nachwuchsscout\w*|chefscout\w*|sportanaly\w*|spielbeobacht\w*|"
    r"koordinator\*?in\s+scouting|"
    r"video-?analist\w*|wedstrijdanaly\w*|wedstrijdanalist\w*|"
    r"prestatieanalist\w*|jeugdscout\w*|hoofdscout\w*|voetbaldata|"
    r"tegenstanderanaly\w*|data-?analist\w*|"
    r"analyste\s+vid[eé]o|analyse\s+vid[eé]o|analyste\s+(?:de\s+)?performance|"
    r"analyste\s+tactique|cellule\s+de\s+recrutement|recruteur\s+(?:sportif|football|jeunes)|"
    r"d[eé]pistage|analytique\s+sportive|intelligence\s+sportive|"
    r"stagiaire\s+sports?\s+scien\w*|analyste\s+(?:match|data|donn[eé]es|football)|"
    r"ojeador\w*|captaci[oó]n\s+de\s+talento|secretar[ií]a\s+t[eé]cnica|"
    r"analista\s+(?:t[aá]ctico|de\s+v[ií]deo|de\s+rendimiento|de\s+f[uú]tbol|de\s+partido|de\s+rivales|de\s+datos)|"
    r"an[aá]lisis\s+(?:t[aá]ctico|de\s+v[ií]deo|de\s+rendimiento)|inteligencia\s+deportiva|"
    r"osservatore(?:\s+(?:calcistico|calcio|giovanile))?|area\s+scouting|responsabile\s+scouting|"
    r"analista\s+(?:tattico|video|calcio|di\s+performance|delle\s+prestazioni)|analisi\s+tattica|"
    r"olheiro\w*|prospec[cç][aã]o\s+(?:desportiva|de\s+talentos|de\s+jogadores)|"
    r"analista\s+(?:de\s+jogo|de\s+v[ií]deo|t[aá]tico|de\s+desempenho|de\s+performance|desportivo)|"
    r"an[aá]lise\s+(?:de\s+jogo|t[aá]tica|de\s+v[ií]deo|de\s+desempenho)|observa[cç][aã]o\s+e\s+an[aá]lise|"
    r"chefsscout\w*|talangscout\w*|ungdomsscout\w*|spelarscout\w*|fodboldscout\w*|talentscout\w*|"
    r"matchanalytiker\w*|videoanalytiker\w*|kampanalytiker\w*|fotbollsanalytiker\w*|fodboldanalytiker\w*|"
    r"prestationsanalytiker\w*|taktisk\s+analytiker\w*|matchanalys\w*|videoanalys\w*|"
    r"spelarrekrytering|spillerrekruttering|head\s+of\s+performance\s+services|"
    r"an[aá]lise\s+de\s+mercado|analista\s+de\s+mercado|intelig[eê]ncia\s+de\s+mercado|scout\s+de\s+base|"
    r"physical\s+performance\s+scient\w*|performance\s+scient\w*"
    r")\b",
    re.IGNORECASE,
)

DATA_ROLE_RE = re.compile(
    r"\b("
    r"data\s+scien\w*|data\s+analy\w*|data\s+engineer\w*|"
    r"machine\s+learning|ai\s+engineer|ki[- ]?engineer|"
    r"datenanaly\w*|sport(?:s)?\s+scien\w*\s+intern|"
    r"quantitative\s+analy\w*|research\s+scien\w*|"
    r"stage\s+data|werkstudent\s+(?:ki|ai|data|bi)|"
    r"cient[ií]fico\s+de\s+datos|ingeniero\s+de\s+datos|analista\s+de\s+datos|"
    r"scienziato\s+dei\s+dati|ingegnere\s+dei\s+dati|analista\s+dati|"
    r"cientista\s+de\s+dados|engenheiro\s+de\s+dados|analista\s+de\s+dados|"
    r"stagiaire\s+data|ing[eé]nieur\s+data|"
    r"dataanalytiker\w*|datavetare|maskininl[äa]rning|"
    r"cientista\s+do\s+esporte|analista\s+de\s+intelig[eê]ncia"
    r")\b",
    re.IGNORECASE,
)

NEGATIVE_EXCLUDE_RE = re.compile(
    r"\b("
    r"ticket(?:ing|s)?|box\s+office|hospitality|catering|chef|sous\s+chef|barista|"
    r"steward|security|cleaner|housekeeping|retail|store\s+assistant|merchandise|"
    r"sponsorship|partnership\s+sales|account\s+executive|sales\s+executive|"
    r"marketing|social\s+media|content\s+creator|graphic\s+design|copywriter|"
    r"payroll|accounts\s+payable|human\s+resources|hr\s+advisor|receptionist|"
    r"stadium\s+tour|groundsman|groundstaff|physiotherapist|physio|doctor|nurse|"
    r"massage|kit\s+man|kit\s+manager|driver|finance|accountant|legal\s+counsel|"
    r"controller|controlling|business\s+control(?:ler)?|financial\s+controller|"
    r"facilities|maintenance|electrician|plumber|bar\s+staff|waiter|waitress|"
    r"crm|fan\s+engagement|commercial\s+data|ticketing\s+data|business\s+development|"
    r"verkoop|kassa|horeca|schoonmaak|beveiliging|fysiotherapeut|"
    r"vertrieb|buchhaltung|gastronomie|reinigung|empfang|hausmeister|"
    r"billetterie|comptable|accueil|nettoyage|kin[eé]sith[eé]rapeute|presse|m[eé]dias|"
    r"taquilla\w*|limpieza|seguridad|camarero\w*|cocinero\w*|tienda|contabilidad|recursos\s+humanos|fisioterapeuta|mantenimiento|"
    r"biglietteria|pulizie|sicurezza|cameriere|cuoco|vendite|contabilit[aà]|risorse\s+umane|fisioterapista|manutenzione|hostess|magazziniere|"
    r"bilheteira|limpeza|seguran[cç]a|cozinheiro|loja|contabilidade|rececionista|manuten[cç][aã]o|armaz[eé]m|"
    r"greenkeeper|platzwart|rasenpflege|ordnungsdienst|stadionordner|fahrdienst|buchhalter|sachbearbeiter|kassendienst|fu[sß]ballschule|"
    r"publikv[äa]rd\w*|kioskpersonal|evenemangspersonal|matchdagspersonal|fysioterapeut|vaktm[äa]stare|ordningsvakt|"
    r"reng[øo]ring|bogholder\w*|kommunikation|l[øo]n\w*|k[øo]kken|billet\w*|"
    r"jovem\s+aprendiz|departamento\s+pessoal|atendimento|vendedor\w*|recep[cç][aã]o|portaria|motorista|"
    r"cookie|privacy\s+policy|terms\s+of\s+use|contact\s+us|sign\s+in|log\s+in"
    r")\b",
    re.IGNORECASE,
)

FOOTBALL_CONTEXT_RE = re.compile(
    r"\b(football|soccer|sporting|first\s+team|academy|player|recruitment|scout|match|tactical|nlz|jeugd|voetbal|fu[sß]ball|spiel|f[uú]tbol|cantera|calcio|primavera|futebol|forma[cç][aã]o|equipe\s+pro|centre\s+de\s+formation|fotboll|fodbold|akademi|allsvenskan|superliga|herrlag|damlag|f[øo]rstehold)\b",
    re.IGNORECASE,
)

INTERN_RE = re.compile(
    r"\b(intern(?:ship)?|placement|praktik\w*|pflichtpraktik\w*|werkstudent\w*|"
    r"stage|stagiair\w*|alternan\w*|becario\w*|pr[aá]cticas|tirocin\w*|est[aá]gio|estagi[aá]ri\w*|sandwich\s+year|student\s+analyst|bsc\s+placement|msc\s+placement|studentermedhj[æa]lper|studiejob|examensarbete|exjobb)\b",
    re.IGNORECASE,
)
UNPAID_INTERN_RE = re.compile(
    r"\b(unpaid|academic\s+credit|for\s+credit|educational|onbetaald|non\s+r[eé]mun[eé]r[eé]|unbezahlt)\b",
    re.IGNORECASE,
)
VOLUNTEER_RE = re.compile(
    r"\b(volunteer|voluntary|unpaid\s+scout|vrijwillig\w*|ehrenamt\w*|b[eé]n[eé]vole|voluntario\w*|volontario\w*|volunt[aá]rio\w*|frivillig\w*|ideell\w*|volont[äa]r\w*)\b",
    re.IGNORECASE,
)
REMOTE_RE = re.compile(
    r"\b(remote|home[- ]?based|work\s+from\s+home|homeoffice|thuiswerk\w*|t[eé]l[eé]travail|remoto|teletrabajo|smart\s+working|lavoro\s+agile|teletrabalho|distans\w*|hjemmearbejd\w*)\b",
    re.IGNORECASE,
)
HYBRID_RE = re.compile(
    r"\b(hybrid|hybride|regional\s+(?:academy\s+)?scout|flexible|part[- ]?time|field[- ]?based)\b",
    re.IGNORECASE,
)
DATA_DISCIPLINE_RE = re.compile(
    r"\b(data|scien\w*|analytics|analytique|engineer|machine\s+learning|\bai\b|\bki\b|"
    r"python|sql|quantitative|daten|datos|dati|dados|donn[eé]es|cient[ií]fic\w*|cientista|bi\b|intelligence|dataanalytik\w*|datavet\w*)\b",
    re.IGNORECASE,
)
VIDEO_DISCIPLINE_RE = re.compile(
    r"\b(video|performance\s+analy\w*|opposition|match\s+analy\w*|tactical\s+analy\w*|"
    r"spielanaly\w*|wedstrijdanaly\w*|prestatieanalist\w*|analyste\w*|tagging|coding|set[- ]?piece|v[ií]deo|analista\s+(?:t[aá]ctic\w*|tattic\w*|de\s+jogo|de\s+partido|de\s+rendimiento|de\s+desempenho)|an[aá]lise\s+de\s+jogo|analisi\s+tattica|videoanalytik\w*|matchanalytik\w*|kampanalytik\w*|videoanalys\w*|matchanalys\w*|taktisk\s+analytik\w*)\b",
    re.IGNORECASE,
)

REQUIREMENTS_HINTS: dict[str, str] = {
    "Python": r"\bpython\b",
    "SQL": r"\bsql\b|\bpostgresql\b|\bbigquery\b",
    "PyTorch": r"\bpytorch\b",
    "scikit-learn": r"\bscikit-?learn\b|\bsklearn\b",
    "Wyscout": r"\bwyscout\b",
    "Hudl / Sportscode": r"\bhudl\b|\bsportscode\b|\binstat\b",
    "StatsBomb": r"\bstatsbomb\b",
    "SkillCorner": r"\bskillcorner\b",
    "Opta / Stats Perform": r"\bopta\b|\bstats\s+perform\b",
    "Power BI": r"\bpower\s*bi\b",
    "Tableau": r"\btableau\b",
    "Excel / VBA": r"\bexcel\b|\bvba\b",
    "PFSA Level 2": r"\bpfsa\b",
    "FA Talent ID": r"\bfa\s+talent\s+id",
    "German": r"\bgerman\b|\bdeutsch\b|\bspielanaly|\bpraktikant",
    "Dutch": r"\bdutch\b|\bnederlands\b|\bvacature|\bjeugdscout|\bvideo-?analist",
    "French": r"\bfrench\b|\bfran[cç]ais\b|\bd[eé]pistage|\banalyste\s+vid|\bstagiaire",
    "Spanish": r"\bspanish\b|\bespa[nñ]ol\b|\bojeador|\bcaptaci[oó]n|\banalista\s+(?:t[aá]ctico|de\s+v[ií]deo|de\s+datos)",
    "Italian": r"\bitalian\b|\bitaliano\b|\bosservatore|\banalisi\s+tattica|\btirocinio",
    "Portuguese": r"\bportuguese\b|\bportugu[eê]s\b|\bolheiro|\bprospec[cç][aã]o|\ban[aá]lise\s+de\s+jogo|\best[aá]gio",
    "Swedish": r"\bswedish\b|\bsvenska\b|\bmatchanalytiker|\bvideoanalytiker|\btalangscout|\bfotboll",
    "Danish": r"\bdanish\b|\bdansk\b|\bkampanalytiker|\bfodboldscout|\bfodbold|\bstudentermedhj[æa]lper",
    "Japanese": r"\bjapanese\b|スカウト|アナリスト|強化部|分析|データサイエンティスト",
}


CJK_CHAR_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
CJK_POSITIVE_RE = re.compile(
    r"(スカウト|強化部|戦術分析|映像分析|試合分析|分析担当|アナリスト|"
    r"テクニカルスタッフ|パフォーマンスアナリスト|ビデオアナリスト|マッチアナリスト|"
    r"スポーツサイエンス|タレントID|データサイエンティスト|データアナリスト|データエンジニア)"
)
CJK_DATA_RE = re.compile(r"(データサイエンティスト|データアナリスト|データエンジニア|データ分析|機械学習|AIエンジニア)")
CJK_VIDEO_RE = re.compile(r"(映像分析|戦術分析|試合分析|ビデオアナリスト|マッチアナリスト|パフォーマンスアナリスト|アナリスト)")
CJK_NEGATIVE_RE = re.compile(
    r"(セールス|営業|受付|チケット|グッズ|経理|総務|広報|ホームタウン|"
    r"スクールコーチ|スクール部|運営スタッフ|イベント|飲食|清掃|警備|理学療法士|トレーナー|管理栄養士)"
)
CJK_INTERN_RE = re.compile(r"(インターン|学生アルバイト|学生募集)")
CJK_VOLUNTEER_RE = re.compile(r"(ボランティア)")

DEADLINE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")

ROLE_NOUN_RE = re.compile(
    r"\b(manager|coach|officer|assistant|lead|head\s+of|coordinator|specialist|executive|"
    r"analyst|scout|intern|placement|director|engineer|scientist|producer|editor|advisor|"
    r"developer|controller|electrician|plumber|host|driver|physio|doctor|trainer|analist|"
    r"stagiair|praktikant|werkstudent|medewerker|recruteur|analyste)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------
@dataclass
class RawListing:
    title: str
    url: str
    summary: str = ""
    location: str = ""
    company: str = ""
    deadline: str | None = None


@dataclass
class ClubScrapeOutcome:
    club_id: str
    club_name: str
    league_id: str
    league_name: str
    continent: str
    ats_provider: str
    endpoint_url: str
    http_status: int | None
    raw_extracted_count: int = 0
    total_scanned: int = 0
    non_boilerplate_count: int = 0
    relevant_listings: list[RawListing] = field(default_factory=list)
    sample_other: list[str] = field(default_factory=list)
    diagnostic_flags: list[str] = field(default_factory=list)
    confidence_tier: str = "WARN_SILENT_EMPTY_OR_JS"
    recommended_action: str = ""
    used_playwright: bool = False
    error_flag: int = 0
    error_message: str = ""
    duration_ms: int = 0


# ---------------------------------------------------------------------------
# Helpers: Cleaning, Normalization, Relevance, Diagnostics, Fingerprinting
# ---------------------------------------------------------------------------
def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: datetime | None = None) -> str:
    return (dt or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = html_lib.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split()).strip()


def normalize_job_title(raw: str) -> str:
    t = clean_text(raw)
    for _ in range(2):
        t = TITLE_PREFIX_STRIP_RE.sub("", t).strip()
        t = TITLE_SUFFIX_STRIP_RE.sub("", t).strip()
    return t


def title_dedup_key(title: str, club_name: str = "") -> str:
    t = normalize_job_title(title).lower()
    if club_name:
        t = t.replace(club_name.lower(), " ")
    # Strip gender markers like (m/w/d) or (m|w|d)
    t = re.sub(r"\(\s*m\s*[/|*]\s*w\s*[/|*]\s*d\s*\)", " ", t)
    # Strip leading German employment/shift prefixes (e.g. "Vollzeit ", "Teil-/Vollzeit ")
    t = re.sub(r"^(?:teil-\s*/\s*vollzeit|teilzeit|vollzeit)\s+", "", t)
    # Strip trailing location/campus suffixes when role title precedes it (e.g. "... zuzenhausen")
    t = re.sub(r"\s+(?:zuzenhausen|hoff[ei]nheim|m[uü]nchen|frankfurt|leipzig|augsburg|london|birmingham|leeds|bradford|huddersfield)$", "", t)
    ascii_key = re.sub(r"[^a-z0-9]+", " ", t).strip()
    if ascii_key:
        return ascii_key
    return re.sub(r"[^\w]+", " ", t, flags=re.UNICODE).strip()


def make_role_fingerprint(club_id: str, title: str, role_track: str) -> str:
    norm_title = title_dedup_key(title)
    key = f"{club_id.lower()}|{norm_title}|{role_track.lower()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def is_sentence_like_description(title: str) -> bool:
    t = clean_text(title)
    if t.endswith(".") and not re.search(r"(?:e\.v\.|inc\.|ltd\.|b\.v\.|k\.s\.v\.|f\.c\.)$", t, re.I):
        return True
    if JOB_DESC_BULLET_START_RE.match(t):
        return True
    if len(t.split()) > 13:
        return True
    return False


def is_boilerplate_title(title: str) -> bool:
    t = normalize_job_title(title)
    if len(t) < 5:
        return True
    low = t.lower()
    if low in BARE_SECTION_HEADERS or low in GENERIC_CTA_LINKS:
        return True
    if BOILERPLATE_LINK_RE.match(t):
        return True
    if " " not in t and not is_relevant_football_role(t):
        if CJK_CHAR_RE.search(t) and len(t) >= 4:
            return False
        return True
    return False


def is_relevant_football_role(title: str, summary: str = "") -> bool:
    t = normalize_job_title(title)
    if len(t) < 4 or len(t) > 160:
        return False

    low = t.lower()
    if low in BARE_SECTION_HEADERS or low in GENERIC_CTA_LINKS:
        return False

    if is_sentence_like_description(t):
        return False

    if EDITORIAL_ARTICLE_RE.search(t):
        return False

    has_cjk_pos = bool(CJK_POSITIVE_RE.search(t))
    has_strong = bool(STRONG_POSITIVE_RE.search(t)) or has_cjk_pos
    has_data = bool(DATA_ROLE_RE.search(t)) or bool(CJK_DATA_RE.search(t))
    if not (has_strong or has_data):
        return False

    if CJK_NEGATIVE_RE.search(t) and not has_cjk_pos:
        return False

    if NEGATIVE_EXCLUDE_RE.search(t):
        if not (has_strong and FOOTBALL_CONTEXT_RE.search(t)):
            return False

    if has_data and not has_strong and summary:
        s_low = summary[:600].lower()
        if (
            any(bad in s_low for bad in ("ticketing", "merchandise", "crm campaigns", "retail sales", "buchhaltung", "controlling"))
            and not FOOTBALL_CONTEXT_RE.search(summary[:600])
        ):
            return False

    return True


def inspect_html_signals(html_text: str, status: int | None, extracted_count: int) -> list[str]:
    flags: list[str] = []
    if status == 202 and extracted_count == 0:
        flags.append("HTTP_202_WAF_CHALLENGE")
    if not html_text:
        return flags
    sample = html_text[:30000]
    if status in (403, 429, 503) and ("cloudflare" in sample.lower() or WAF_BLOCK_PAGE_RE.search(sample)):
        flags.append("WAF_OR_CLOUDFLARE")
    elif WAF_BLOCK_PAGE_RE.search(sample) and extracted_count == 0:
        flags.append("WAF_OR_CLOUDFLARE")
    if JS_SPA_SHELL_RE.search(sample) and extracted_count == 0:
        flags.append("JS_SPA_SHELL")
    if len(html_text.strip()) < 1200:
        flags.append("VERY_SHORT_BODY")
    return sorted(set(flags))


def is_shared_league_board(club: dict[str, Any]) -> bool:
    provider = club.get("ats_provider", "")
    ep = (club.get("feed_endpoint") or "").lower()
    if provider == "efl_irecruit":
        return True
    if any(p in ep for p in SHARED_TEAMWORK_PATTERNS):
        return True
    return False


def classify_listing(
    listing: RawListing, club: dict[str, Any], league: dict[str, Any]
) -> dict[str, Any]:
    clean_title = normalize_job_title(listing.title)
    blob = f"{clean_title} {listing.summary} {listing.location}"

    if (
        INTERN_RE.search(clean_title)
        or INTERN_RE.search(listing.summary[:250])
        or CJK_INTERN_RE.search(clean_title)
    ):
        role_track = "intern"
        intern_type = "unpaid" if UNPAID_INTERN_RE.search(blob) else "paid"
    elif (
        VOLUNTEER_RE.search(clean_title)
        or VOLUNTEER_RE.search(listing.summary[:250])
        or CJK_VOLUNTEER_RE.search(clean_title)
    ):
        role_track = "volunteer"
        intern_type = None
    else:
        role_track = "paid"
        intern_type = None

    if REMOTE_RE.search(blob):
        work_mode = "Remote"
    elif HYBRID_RE.search(blob):
        work_mode = "Hybrid"
    else:
        work_mode = "On-Site"

    if DATA_DISCIPLINE_RE.search(clean_title) or CJK_DATA_RE.search(clean_title):
        discipline = "Data / Quantitative"
    elif VIDEO_DISCIPLINE_RE.search(clean_title) or CJK_VIDEO_RE.search(clean_title):
        discipline = "Video Analysis"
    elif DATA_DISCIPLINE_RE.search(listing.summary[:250]):
        discipline = "Data / Quantitative"
    else:
        discipline = "Scouting / Talent ID"

    reqs: list[str] = []
    for label, pattern in REQUIREMENTS_HINTS.items():
        if re.search(pattern, blob, re.IGNORECASE):
            reqs.append(label)
    if discipline not in reqs:
        reqs.append(discipline)
    if league["name"] not in reqs:
        reqs.append(league["name"])

    deadline = listing.deadline
    if not deadline:
        m = DEADLINE_RE.search(listing.summary)
        if m:
            deadline = m.group(1)

    fingerprint = make_role_fingerprint(club["club_id"], clean_title, role_track)
    location_str = (
        listing.location.strip()
        or f"{club.get('city', 'Unknown')}, {league.get('country', '')}".strip(", ")
    )

    record: dict[str, Any] = {
        "id": f"dir-{club['club_id']}-{fingerprint[:10]}",
        "role_fingerprint": fingerprint,
        "club_id": club["club_id"],
        "league_id": league["league_id"],
        "source_type": "direct_club_scrape",
        "ats_provider": club.get("ats_provider", "unknown"),
        "title": clean_title,
        "org": club["name"],
        "location": location_str,
        "continent": league.get("continent", "Europe"),
        "competition": league["name"],
        "lat": club.get("lat"),
        "lon": club.get("lon"),
        "roleTrack": role_track,
        "workMode": work_mode,
        "discipline": discipline,
        "status": "Open Now",
        "deadline": deadline,
        "summary": clean_text(listing.summary)[:900]
        or f"Direct listing detected on {club['name']}'s official careers portal ({club.get('ats_provider')}).",
        "requirements": reqs[:8],
        "url": listing.url or club.get("career_url"),
    }
    if intern_type:
        record["internType"] = intern_type
    return record


# ---------------------------------------------------------------------------
# Next.js / Generic JSON Payload Scanner
# ---------------------------------------------------------------------------
def extract_jobs_from_json_object(payload: Any, base_url: str, club_name: str) -> list[RawListing]:
    """Walk an arbitrary JSON response (Next.js __NEXT_DATA__, XHR API, HiBob, Red Bull) for job objects."""
    listings: list[RawListing] = []
    seen_keys: set[str] = set()

    def _walk(node: Any, depth: int = 0) -> None:
        if depth > 18:
            return
        if isinstance(node, dict):
            raw_t = (
                node.get("jobTitle")
                or node.get("vacancyTitle")
                or node.get("positionTitle")
                or node.get("postingTitle")
            )
            if (
                not raw_t
                and isinstance(node.get("title"), str)
                and any(
                    k in node
                    for k in (
                        "applyUrl",
                        "location",
                        "locationsText",
                        "department",
                        "closingDate",
                        "salary",
                        "slug",
                        "jobId",
                        "site",
                        "externalPath",
                    )
                )
            ):
                raw_t = node.get("title")
            if isinstance(raw_t, str):
                cleaned = normalize_job_title(raw_t)
                if 5 <= len(cleaned) <= 130 and not is_sentence_like_description(cleaned):
                    if is_relevant_football_role(cleaned) or ROLE_NOUN_RE.search(cleaned):
                        k = title_dedup_key(cleaned, club_name)
                        if k and k not in seen_keys:
                            seen_keys.add(k)
                            raw_u = str(
                                node.get("applyUrl")
                                or node.get("url")
                                or node.get("externalPath")
                                or node.get("slug")
                                or ""
                            )
                            full_u = urllib.parse.urljoin(base_url, raw_u) if raw_u else base_url
                            loc_val = node.get("location") or node.get("locationsText") or node.get("site") or node.get("city") or ""
                            if isinstance(loc_val, dict):
                                loc_val = loc_val.get("name") or loc_val.get("city") or ""
                            loc = clean_text(str(loc_val))
                            desc = clean_text(
                                str(node.get("summary") or node.get("description") or node.get("department") or "")
                            )
                            comp = clean_text(str(node.get("company") or node.get("organization") or club_name))
                            listings.append(
                                RawListing(title=cleaned, url=full_u, summary=desc[:400], location=loc, company=comp)
                            )

            for val in node.values():
                if isinstance(val, str) and len(val) > 40 and ("<li" in val.lower() or "<a " in val.lower()):
                    sub_items: list[tuple[str, str]] = []
                    if BeautifulSoup is not None:
                        sub_soup = BeautifulSoup(val, "html.parser")
                        for el in sub_soup.find_all(["li", "a", "h3", "h4"]):
                            sub_items.append((el.get_text(" ", strip=True), str(el.get("href") or "") if el.name == "a" else ""))
                    else:
                        _, sub_a, sub_h, sub_li = _extract_dom_elements(val)
                        for href, txt, _ in sub_a:
                            sub_items.append((txt, href))
                        for txt, _ in sub_h:
                            sub_items.append((txt, ""))
                        for txt in sub_li:
                            sub_items.append((txt, ""))
                    for raw_txt, href in sub_items:
                        txt = normalize_job_title(raw_txt)
                        if 6 <= len(txt) <= 85 and not is_sentence_like_description(txt):
                            if is_relevant_football_role(txt) or ROLE_NOUN_RE.search(txt):
                                k = title_dedup_key(txt, club_name)
                                if k and k not in seen_keys:
                                    seen_keys.add(k)
                                    full_u = urllib.parse.urljoin(base_url, href) if href else base_url
                                    listings.append(RawListing(title=txt, url=full_u, summary=txt, company=club_name))
                elif isinstance(val, (dict, list)):
                    _walk(val, depth + 1)
        elif isinstance(node, list):
            for item in node[:400]:
                if isinstance(item, (dict, list)):
                    _walk(item, depth + 1)

    _walk(payload)
    return listings


def extract_embedded_json_jobs(html_text: str, base_url: str, club_name: str) -> list[RawListing]:
    if "__NEXT_DATA__" not in html_text:
        return []
    m = re.search(
        r"<script[^>]*id=[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []
    try:
        payload = json.loads(m.group(1).strip())
    except Exception:
        return []
    return extract_jobs_from_json_object(payload, base_url, club_name)


# ---------------------------------------------------------------------------
# Lightweight Stdlib Fallback HTML Parser
# ---------------------------------------------------------------------------
class _StdlibHTMLScanner(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.json_ld_blocks: list[str] = []
        self.anchors: list[tuple[str, str, str]] = []
        self.headings: list[tuple[str, str]] = []
        self.list_items: list[str] = []

        self._skip_depth = 0
        self._in_json_ld = False
        self._json_buf: list[str] = []
        self._in_a = False
        self._a_href = ""
        self._a_buf: list[str] = []
        self._in_h = False
        self._h_buf: list[str] = []
        self._in_li = False
        self._li_buf: list[str] = []
        self._block_stack: list[list[str]] = []
        self._block_anchors: list[list[int]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t == "script":
            if "ld+json" in attr_map.get("type", "").lower():
                self._in_json_ld = True
                self._json_buf = []
            else:
                self._skip_depth += 1
            return
        if t in ("style", "noscript", "nav", "footer"):
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if t in ("tr", "li", "article", "div"):
            self._block_stack.append([])
            self._block_anchors.append([])

        if t == "a" and "href" in attr_map:
            self._in_a = True
            self._a_href = attr_map["href"].strip()
            self._a_buf = []
        elif t in ("h2", "h3", "h4", "h5"):
            self._in_h = True
            self._h_buf = []
        elif t == "li":
            self._in_li = True
            self._li_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "script":
            if self._in_json_ld:
                self.json_ld_blocks.append("".join(self._json_buf).strip())
                self._in_json_ld = False
                self._json_buf = []
            elif self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if t in ("style", "noscript", "nav", "footer"):
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if t == "a" and self._in_a:
            txt = clean_text(" ".join(self._a_buf))
            if txt:
                idx = len(self.anchors)
                self.anchors.append((self._a_href, txt, txt))
                if self._block_anchors:
                    self._block_anchors[-1].append(idx)
            self._in_a = False
            self._a_href = ""
            self._a_buf = []
        elif t in ("h2", "h3", "h4", "h5") and self._in_h:
            txt = clean_text(" ".join(self._h_buf))
            if txt:
                self.headings.append((txt, ""))
            self._in_h = False
            self._h_buf = []
        elif t == "li" and self._in_li:
            txt = clean_text(" ".join(self._li_buf))
            if txt:
                self.list_items.append(txt)
            self._in_li = False
            self._li_buf = []

        if t in ("tr", "li", "article", "div") and self._block_stack:
            blk_text = clean_text(" ".join(self._block_stack.pop()))[:500]
            idxs = self._block_anchors.pop()
            for idx in idxs:
                href, link_txt, _ = self.anchors[idx]
                self.anchors[idx] = (href, link_txt, blk_text or link_txt)
            if self._block_stack and blk_text:
                self._block_stack[-1].append(blk_text)

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            self._json_buf.append(data)
            return
        if self._skip_depth > 0:
            return
        stripped = data.strip()
        if not stripped:
            return
        if self._in_a:
            self._a_buf.append(stripped)
        if self._in_h:
            self._h_buf.append(stripped)
        if self._in_li:
            self._li_buf.append(stripped)
        if self._block_stack:
            self._block_stack[-1].append(stripped)


def _extract_dom_elements(
    html_text: str,
) -> tuple[list[str], list[tuple[str, str, str]], list[tuple[str, str]], list[str]]:
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html_text, "html.parser")
        json_ld = [
            (s.string or s.get_text() or "").strip()
            for s in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)})
            if (s.string or s.get_text() or "").strip()
        ]
        for tag in soup.find_all(["nav", "footer", "script", "style", "noscript"]):
            tag.decompose()

        def _resolve_cta_card_heading(a_tag, base_parent):
            cand = base_parent
            for _ in range(3):
                if cand is None:
                    break
                hs = cand.find_all(["h2", "h3", "h4", "h5"])
                if len(hs) == 1:
                    h_txt = clean_text(hs[0].get_text(" ", strip=True))
                    if 4 <= len(h_txt) <= 130 and h_txt.lower() not in GENERIC_CTA_LINKS:
                        return h_txt, clean_text(cand.get_text(" ", strip=True))[:520]
                if len(hs) > 1:
                    break
                cand = cand.find_parent(["tr", "li", "article", "div", "section"])
            return "", ""

        anchors: list[tuple[str, str, str]] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            txt = clean_text(a.get_text(" ", strip=True))
            parent = a.find_parent(["tr", "li", "article", "div"])
            if parent and len(clean_text(parent.get_text(" ", strip=True))) <= len(txt) + 14:
                gp = parent.find_parent(["tr", "li", "article", "div"])
                if gp is not None:
                    parent = gp
            ctx = clean_text(parent.get_text(" ", strip=True))[:520] if parent else txt
            if txt and normalize_job_title(txt).lower() in GENERIC_CTA_LINKS:
                resolved_t, resolved_ctx = _resolve_cta_card_heading(a, parent)
                if resolved_t:
                    txt = resolved_t
                    ctx = resolved_ctx or ctx
            if txt:
                anchors.append((href, txt, ctx))

        headings: list[tuple[str, str]] = []
        for h in soup.find_all(["h2", "h3", "h4", "h5"]):
            txt = clean_text(h.get_text(" ", strip=True))
            nxt = h.find_next_sibling(["p", "div", "ul"])
            sib = clean_text(nxt.get_text(" ", strip=True))[:350] if nxt else ""
            if txt:
                headings.append((txt, sib))

        list_items: list[str] = []
        for li in soup.find_all("li"):
            if li.find("a", href=True):
                continue
            txt = clean_text(li.get_text(" ", strip=True))
            if 5 <= len(txt) <= 95:
                list_items.append(txt)

        return json_ld, anchors, headings, list_items

    scanner = _StdlibHTMLScanner()
    scanner.feed(html_text)
    return scanner.json_ld_blocks, scanner.anchors, scanner.headings, scanner.list_items


# ---------------------------------------------------------------------------
# Thread-Safe HTTP Client (Suffix Throttling, 429 Backoff, HTTP/2 Fallback)
# ---------------------------------------------------------------------------
_HOST_COOLDOWN_LOCK = threading.Lock()
_HOST_COOLDOWN_UNTIL: dict[str, float] = {}


def _record_host_cooldown(url: str, cooldown_sec: float) -> None:
    host = urllib.parse.urlparse(url).netloc.lower()
    bucket, _ = SharedHTTPFetcher._min_interval_for_host(host)
    until = time.monotonic() + max(1.0, cooldown_sec)
    with _HOST_COOLDOWN_LOCK:
        prev = _HOST_COOLDOWN_UNTIL.get(bucket, 0.0)
        if until > prev:
            _HOST_COOLDOWN_UNTIL[bucket] = until


class SharedHTTPFetcher:
    def __init__(self, timeout: int = 30, retries: int = 2) -> None:
        self.timeout = timeout
        self.retries = retries
        self._get_cache: dict[str, tuple[int | None, str, str]] = {}
        self._cache_lock = threading.Lock()
        self._host_locks: dict[str, threading.Lock] = {}
        self._host_last_ts: dict[str, float] = {}
        self._host_meta_lock = threading.Lock()
        self.session = requests.Session() if requests is not None else None
        if self.session is not None:
            self.session.headers.update(DEFAULT_HEADERS)

    @staticmethod
    def _min_interval_for_host(host: str) -> tuple[str, float]:
        h = host.lower()
        if h == "myworkdayjobs.com" or h.endswith(".myworkdayjobs.com"):
            return "myworkdayjobs.com", 3.2
        if h == "hibob.com" or h.endswith(".hibob.com"):
            return "hibob.com", 2.5
        for suffix, gap in HOST_SUFFIX_MIN_INTERVAL_SEC:
            if h == suffix or h.endswith(f".{suffix}"):
                return suffix, gap
        return h, 0.0

    def _throttle_host(self, url: str) -> None:
        host = urllib.parse.urlparse(url).netloc.lower()
        bucket, min_gap = self._min_interval_for_host(host)
        if min_gap <= 0:
            return
        with self._host_meta_lock:
            lock = self._host_locks.setdefault(bucket, threading.Lock())
        with lock:
            now = time.monotonic()
            last = self._host_last_ts.get(bucket, 0.0)
            with _HOST_COOLDOWN_LOCK:
                cooldown_until = _HOST_COOLDOWN_UNTIL.get(bucket, 0.0)
            target_ts = max(last + min_gap, cooldown_until)
            wait = target_ts - now
            if wait > 0:
                time.sleep(wait)
            self._host_last_ts[bucket] = time.monotonic()

    @staticmethod
    def _backoff_seconds(attempt: int, retry_after: str | None = None, is_429: bool = False) -> float:
        if retry_after:
            try:
                return min(30.0, max(2.0, float(retry_after)))
            except ValueError:
                pass
        if is_429:
            return min(25.0, 6.0 * (attempt + 1))
        return 0.9 * (attempt + 1)

    def _httpx_http2_fallback(self, url: str) -> tuple[int | None, str, str] | None:
        if httpx is None:
            return None
        for use_h2 in (True, False):
            try:
                with httpx.Client(
                    http2=use_h2, follow_redirects=True, timeout=self.timeout, headers=DEFAULT_HEADERS
                ) as client:
                    r = client.get(url)
                    return r.status_code, r.text, "" if r.is_success else f"HTTP {r.status_code}"
            except Exception:
                continue
        return None

    def get(self, url: str, use_cache: bool = False) -> tuple[int | None, str, str]:
        if use_cache:
            with self._cache_lock:
                if url in self._get_cache:
                    return self._get_cache[url]

        last_result: tuple[int | None, str, str] = (None, "", "No attempt made")
        for attempt in range(self.retries + 1):
            self._throttle_host(url)
            retry_after: str | None = None
            is_429 = False
            try:
                if self.session is not None:
                    resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                    last_result = (resp.status_code, resp.text, "" if resp.ok else f"HTTP {resp.status_code}")
                    if resp.ok or resp.status_code in (400, 401, 403, 404):
                        break
                    if resp.status_code == 429:
                        is_429 = True
                        retry_after = resp.headers.get("Retry-After")
                else:
                    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        body = resp.read().decode("utf-8", errors="replace")
                        last_result = (int(resp.status), body, "")
                        break
            except urllib.error.HTTPError as exc:
                last_result = (int(exc.code), "", f"HTTP {exc.code}")
                if exc.code in (400, 401, 403, 404):
                    break
                if exc.code == 429:
                    is_429 = True
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
            except Exception as exc:
                last_result = (None, "", str(exc))

            if attempt < self.retries:
                time.sleep(self._backoff_seconds(attempt, retry_after, is_429))

        if last_result[0] is None and httpx is not None:
            fb = self._httpx_http2_fallback(url)
            if fb is not None and fb[0] is not None and 200 <= fb[0] < 400:
                last_result = fb

        if use_cache:
            with self._cache_lock:
                self._get_cache[url] = last_result
        return last_result

    def post_form(
        self, url: str, data: dict[str, str], referer: str | None = None
    ) -> tuple[int | None, str, str]:
        self._throttle_host(url)
        headers = dict(DEFAULT_HEADERS)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        if referer:
            headers["Referer"] = referer
        try:
            if self.session is not None:
                resp = self.session.post(url, data=data, headers=headers, timeout=self.timeout, allow_redirects=True)
                return resp.status_code, resp.text, "" if resp.ok else f"HTTP {resp.status_code}"
            encoded = urllib.parse.urlencode(data).encode("utf-8")
            req = urllib.request.Request(url, data=encoded, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return int(resp.status), resp.read().decode("utf-8", errors="replace"), ""
        except urllib.error.HTTPError as exc:
            return int(exc.code), "", f"HTTP {exc.code}"
        except Exception as exc:
            return None, "", str(exc)

    def post_json(
        self, url: str, payload: dict[str, Any], extra_headers: dict[str, str] | None = None
    ) -> tuple[int | None, dict[str, Any] | None, str]:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        last_err = ""
        last_status: int | None = None
        for attempt in range(self.retries + 1):
            self._throttle_host(url)
            retry_after: str | None = None
            is_429 = False
            try:
                if self.session is not None:
                    resp = self.session.post(url, json=payload, headers=headers, timeout=self.timeout)
                    last_status = resp.status_code
                    if not resp.ok:
                        last_err = f"HTTP {resp.status_code}"
                        if resp.status_code in (400, 401, 403, 404):
                            return resp.status_code, None, last_err
                        if resp.status_code == 429:
                            is_429 = True
                            retry_after = resp.headers.get("Retry-After")
                    else:
                        return resp.status_code, resp.json(), ""
                else:
                    data_bytes = json.dumps(payload).encode("utf-8")
                    req = urllib.request.Request(url, data=data_bytes, headers=headers, method="POST")
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        return int(resp.status), json.loads(resp.read().decode("utf-8")), ""
            except urllib.error.HTTPError as exc:
                last_status = int(exc.code)
                last_err = f"HTTP {exc.code}"
                if exc.code in (400, 401, 403, 404):
                    return last_status, None, last_err
                if exc.code == 429:
                    is_429 = True
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
            except Exception as exc:
                last_err = str(exc)
            if attempt < self.retries:
                time.sleep(self._backoff_seconds(attempt, retry_after, is_429))
        return last_status, None, last_err


# ---------------------------------------------------------------------------
# Reusable ATS & Multilingual HTML Adapters
# ---------------------------------------------------------------------------
def parse_json_ld_blocks(blocks: list[str], base_url: str) -> list[RawListing]:
    listings: list[RawListing] = []
    for raw in blocks:
        try:
            data = json.loads(raw)
        except Exception:
            continue

        nodes: list[dict[str, Any]] = []
        if isinstance(data, list):
            nodes.extend(x for x in data if isinstance(x, dict))
        elif isinstance(data, dict):
            if "@graph" in data and isinstance(data["@graph"], list):
                nodes.extend(x for x in data["@graph"] if isinstance(x, dict))
            else:
                nodes.append(data)

        for node in nodes:
            if "JobPosting" not in str(node.get("@type", "")):
                continue
            title = clean_text(str(node.get("title") or ""))
            if not title:
                continue
            url = urllib.parse.urljoin(base_url, str(node.get("url") or base_url))
            desc = clean_text(str(node.get("description") or ""))[:450]
            org = node.get("hiringOrganization")
            comp = org.get("name", "") if isinstance(org, dict) else str(org or "")
            loc_obj = node.get("jobLocation")
            loc_str = ""
            if isinstance(loc_obj, list) and loc_obj:
                loc_obj = loc_obj[0]
            if isinstance(loc_obj, dict):
                addr = loc_obj.get("address")
                if isinstance(addr, dict):
                    parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
                    loc_str = ", ".join(str(p) for p in parts if p)
            deadline = str(node.get("validThrough") or "")[:10] or None
            if deadline and not re.match(r"^20\d{2}-\d{2}-\d{2}$", deadline):
                deadline = None
            listings.append(RawListing(title=title, url=url, summary=desc, location=loc_str, company=comp, deadline=deadline))
    return listings


def adapter_teamtailor_rss(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or urllib.parse.urljoin(club["career_url"], "/jobs.rss")
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty RSS body"

    listings: list[RawListing] = []
    try:
        root = ET.fromstring(text.encode("utf-8", errors="ignore"))
        for item in root.findall(".//item"):
            title = clean_text(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_text(item.findtext("description") or "")
            if title:
                listings.append(RawListing(title=title, url=link or club["career_url"], summary=desc[:450]))
    except ET.ParseError:
        return adapter_multilingual_html(club, fetcher, override_html=(status, text))
    return status, listings, ""


def adapter_workday_cxs(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or ""
    if not endpoint:
        return None, [], "Missing Workday CXS endpoint"

    parsed = urllib.parse.urlparse(club["career_url"])
    site_origin = f"{parsed.scheme}://{parsed.netloc}"
    site_path = parsed.path.rstrip("/")

    listings: list[RawListing] = []
    offset = 0
    limit = 20  # Workday CXS caps limit at 20 on most tenants
    last_status: int | None = None

    for _ in range(8):
        payload = {"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": ""}
        status, data, err = None, None, ""
        for wd_attempt in range(3):
            status, data, err = fetcher.post_json(endpoint, payload)
            last_status = status
            if status == 429:
                cooldown = 16.0 if wd_attempt == 0 else 28.0
                _record_host_cooldown(endpoint, cooldown)
                if wd_attempt < 2:
                    time.sleep(cooldown)
                    continue
            break
        if err or not isinstance(data, dict):
            # If we already retrieved earlier pages before a late 429, return partial data cleanly
            if listings and status == 429:
                return 200, listings, ""
            return status, listings, err or "Invalid Workday JSON"

        postings = data.get("jobPostings") or []
        if not postings:
            break

        for p in postings:
            title = clean_text(str(p.get("title") or ""))
            ext_path = str(p.get("externalPath") or "")
            job_url = f"{site_origin}{site_path}{ext_path}" if ext_path else club["career_url"]
            loc = clean_text(str(p.get("locationsText") or ""))
            bullet = " ".join(str(x) for x in (p.get("bulletFields") or []))
            if title:
                listings.append(
                    RawListing(title=title, url=job_url, summary=clean_text(f"{loc} {bullet}"), location=loc, company=bullet)
                )

        total = int(data.get("total") or 0)
        offset += limit
        if offset >= total or len(postings) < limit:
            break

    return last_status, listings, ""


def adapter_pinpoint_json(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or urllib.parse.urljoin(club["career_url"], "/postings.json")
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty Pinpoint response"
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return adapter_multilingual_html(club, fetcher, override_html=(status, text))

    rows = payload.get("data") if isinstance(payload, dict) else payload
    listings: list[RawListing] = []
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            title = clean_text(str(row.get("title") or ""))
            url = str(row.get("url") or row.get("application_url") or club["career_url"])
            loc_obj = row.get("location")
            loc = loc_obj.get("name", "") if isinstance(loc_obj, dict) else str(loc_obj or "")
            summary = clean_text(str(row.get("description") or row.get("workplace_type_text") or ""))
            if title:
                listings.append(RawListing(title=title, url=url, summary=summary[:450], location=loc))
    return status, listings, ""


def adapter_hibob_json(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    base = club["career_url"].rstrip("/")
    api_url = f"{base}/api/job/list"
    status, data, err = fetcher.post_json(api_url, {})
    if not err and data is not None:
        rows = (
            data
            if isinstance(data, list)
            else (data.get("jobAdDetails") or data.get("jobs") or data.get("data") or [])
        )
        listings: list[RawListing] = []
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, dict):
                    continue
                title = clean_text(str(row.get("title") or row.get("name") or ""))
                jid = str(row.get("id") or "")
                loc = clean_text(str(row.get("site") or row.get("location") or row.get("city") or ""))
                dept = clean_text(str(row.get("department") or ""))
                desc = clean_text(str(row.get("description") or f"{dept} {loc}"))
                job_url = f"{base}/jobs/{jid}" if jid else f"{base}/jobs"
                if title:
                    listings.append(RawListing(title=title, url=job_url, summary=desc[:450], location=loc, company=club["name"]))
        if listings:
            return status, listings, ""

    # Fallback to /jobs HTML page (avoids landing-page shell at root)
    jobs_club = dict(club, feed_endpoint=f"{base}/jobs")
    return adapter_multilingual_html(jobs_club, fetcher)


def adapter_redbull_jobs(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    locale = "pt" if club.get("league_id") == "bra_s1" else "de"
    search_q = urllib.parse.quote_plus(club.get("company_filter") or club.get("city") or "Leipzig")
    api_url = f"https://jobs.redbull.com/api/search?locale={locale}&searchText={search_q}&pageSize=50"
    base_prefix = "https://jobs.redbull.com/pt-br/" if locale == "pt" else "https://jobs.redbull.com/de/"
    status, text, err = fetcher.get(api_url)
    if not err and text:
        try:
            payload = json.loads(text)
            rows = (
                payload.get("jobs")
                or payload.get("results")
                or payload.get("items")
                or (payload if isinstance(payload, list) else [])
            )
            listings: list[RawListing] = []
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    title = clean_text(str(row.get("title") or row.get("name") or ""))
                    slug = str(row.get("slug") or row.get("url") or row.get("applyUrl") or "")
                    job_url = urllib.parse.urljoin(base_prefix, slug) if slug else club["career_url"]
                    loc = clean_text(str(row.get("location") or row.get("city") or club.get("city") or ""))
                    org = clean_text(str(row.get("company") or row.get("department") or club["name"]))
                    if title:
                        listings.append(RawListing(title=title, url=job_url, summary=f"{org} {loc}", location=loc, company=org))
            if listings:
                return status, listings, ""
        except Exception:
            pass

    return adapter_multilingual_html(club, fetcher)


def adapter_foot_unis(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint, use_cache=True)
    if err or not text:
        return status, [], err or "Empty Foot Unis HTML"

    listings: list[RawListing] = []
    seen: set[tuple[str, str]] = set()

    if BeautifulSoup is not None:
        soup = BeautifulSoup(text, "html.parser")

        # 1. Primary layout: HTML table rows (Club | Poste | Location/Contract | Date | Link)
        for tr in soup.find_all("tr"):
            cells = [clean_text(td.get_text(" ", strip=True)) for td in tr.find_all(["td", "th"])]
            if len(cells) < 2:
                continue
            low0 = cells[0].lower()
            if low0 in ("clubs", "club", "poste", "offre") and len(cells) <= 4:
                continue
            club_col = cells[0]
            title_col = cells[1]
            if not title_col or len(title_col) < 4:
                continue
            if title_col.lower() in ("poste", "intitule", "date de publication") or "intitul" in title_col.lower():
                continue
            href = ""
            for a in tr.find_all("a", href=True):
                h = (a.get("href") or "").strip()
                if h and not h.lower().startswith(("javascript:", "mailto:", "#")):
                    href = urllib.parse.urljoin(endpoint, h)
                    break
            url = href or endpoint
            extra = " ".join(cells[2:])
            key = (club_col.lower(), title_col.lower())
            if key not in seen:
                seen.add(key)
                listings.append(
                    RawListing(
                        title=normalize_job_title(title_col),
                        url=url,
                        summary=clean_text(f"{club_col} {extra}")[:450],
                        location=cells[2] if len(cells) > 2 else "",
                        company=club_col,
                    )
                )

        # 2. Secondary layout: structured card/article containers if table rows were absent
        if not listings:
            for block in soup.find_all(["article", "li", "div"], class_=re.compile(r"(offre|job|item|card|post)", re.I)):
                h = block.find(["h2", "h3", "h4", "strong"])
                if not h:
                    continue
                title_txt = clean_text(h.get_text(" ", strip=True))
                full_txt = clean_text(block.get_text(" ", strip=True))
                if len(title_txt) < 4 or len(full_txt) > 900:
                    continue
                a = block.find("a", href=True)
                url = urllib.parse.urljoin(endpoint, a["href"]) if a and a.get("href") else endpoint
                key = ("card", title_txt.lower())
                if key not in seen:
                    seen.add(key)
                    listings.append(
                        RawListing(
                            title=normalize_job_title(title_txt),
                            url=url,
                            summary=full_txt[:450],
                            company=full_txt[:140],
                        )
                    )

    if listings:
        return status, listings, ""

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))


def adapter_gupy(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty Gupy HTML"

    listings: list[RawListing] = []
    seen_keys: set[str] = set()

    m = re.search(
        r"<script[^>]*id=[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        try:
            payload = json.loads(m.group(1).strip())

            def _walk_gupy(node: Any, depth: int = 0) -> None:
                if depth > 16:
                    return
                if isinstance(node, dict):
                    nm = node.get("name") or node.get("title")
                    if isinstance(nm, str) and any(
                        k in node for k in ("jobUrl", "workplaceType", "careerPageId", "departmentName", "isRemoteWork", "publishedDate")
                    ):
                        cleaned = normalize_job_title(nm)
                        k = title_dedup_key(cleaned, club["name"])
                        if cleaned and k and k not in seen_keys:
                            seen_keys.add(k)
                            jid = str(node.get("id") or "")
                            raw_u = str(node.get("jobUrl") or "")
                            if not raw_u and jid:
                                raw_u = urllib.parse.urljoin(endpoint, f"/jobs/{jid}")
                            full_u = urllib.parse.urljoin(endpoint, raw_u) if raw_u else endpoint
                            city = str(node.get("city") or "")
                            state = str(node.get("state") or "")
                            loc = ", ".join(x for x in (city, state) if x)
                            wtype = str(node.get("workplaceType") or "")
                            dept = str(node.get("departmentName") or node.get("type") or "")
                            desc = clean_text(str(node.get("description") or f"{dept} {wtype} {loc}"))
                            listings.append(
                                RawListing(title=cleaned, url=full_u, summary=desc[:450], location=loc, company=club["name"])
                            )
                    for val in node.values():
                        if isinstance(val, (dict, list)):
                            _walk_gupy(val, depth + 1)
                elif isinstance(node, list):
                    for item in node[:500]:
                        if isinstance(item, (dict, list)):
                            _walk_gupy(item, depth + 1)

            _walk_gupy(payload)
        except Exception:
            pass

    if listings:
        return status, listings, ""

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))


_TW_LOCK = None
_TW_SESSION = None
_TW_CACHE: dict[str, tuple[int | None, str, str]] = {}
_TW_LAST_TS: float = 0.0
_TW_CONSEC_403: int = 0


def _teamwork_fetch(
    endpoint: str,
    fetcher: SharedHTTPFetcher,
    use_cache: bool,
) -> tuple[int | None, str, str]:
    """Serialized, Chrome-TLS-impersonated fetch for teamworkonline.com to prevent Cloudflare 403s."""
    global _TW_LOCK, _TW_SESSION, _TW_LAST_TS, _TW_CONSEC_403
    import random
    import threading

    if _TW_LOCK is None:
        _TW_LOCK = threading.Lock()

    if use_cache and endpoint in _TW_CACHE:
        c_status, c_text, c_err = _TW_CACHE[endpoint]
        if hasattr(fetcher, "last_body") and c_text:
            fetcher.last_body = c_text
        return c_status, c_text, c_err

    try:
        from curl_cffi import requests as _cffi_req  # type: ignore
    except ImportError:
        _cffi_req = None

    with _TW_LOCK:
        if use_cache and endpoint in _TW_CACHE:
            c_status, c_text, c_err = _TW_CACHE[endpoint]
            if hasattr(fetcher, "last_body") and c_text:
                fetcher.last_body = c_text
            return c_status, c_text, c_err

        wait = (0.35 + random.uniform(0.05, 0.25)) - (time.perf_counter() - _TW_LAST_TS)
        if wait > 0 and _TW_LAST_TS > 0:
            time.sleep(wait)

        status: int | None = None
        text: str = ""
        err: str = ""

        if _cffi_req is not None:
            headers = {
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.teamworkonline.com/soccer-jobs",
                "Upgrade-Insecure-Requests": "1",
            }
            profiles = ("chrome", "chrome124", "safari15_5") if _TW_CONSEC_403 < 4 else ("chrome",)
            for idx_p, prof in enumerate(profiles):
                try:
                    if idx_p == 0 and _TW_SESSION is None:
                        _TW_SESSION = _cffi_req.Session(impersonate=prof)
                    sess = _TW_SESSION if idx_p == 0 else _cffi_req.Session(impersonate=prof)
                    resp = sess.get(endpoint, headers=headers, timeout=20, allow_redirects=True)
                    _TW_LAST_TS = time.perf_counter()
                    status = int(resp.status_code)
                    text = resp.text or ""
                    if 200 <= status < 300 and text:
                        err = ""
                        _TW_CONSEC_403 = 0
                        break
                    if status == 403:
                        err = "HTTP 403"
                        if idx_p < len(profiles) - 1:
                            time.sleep(0.8)
                            continue
                    else:
                        err = f"HTTP {status}"
                        break
                except Exception as exc:
                    _TW_LAST_TS = time.perf_counter()
                    err = str(exc)
                    break

            if status == 403:
                _TW_CONSEC_403 += 1
            if hasattr(fetcher, "last_body") and text:
                fetcher.last_body = text
        else:
            status, text, err = fetcher.get(endpoint, use_cache=use_cache)
            _TW_LAST_TS = time.perf_counter()

        if use_cache and (status is not None):
            _TW_CACHE[endpoint] = (status, text, err)
        return status, text, err


def adapter_teamwork_online(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    use_cache = any(p in endpoint.lower() for p in SHARED_TEAMWORK_PATTERNS)
    status, text, err = _teamwork_fetch(endpoint, fetcher, use_cache=use_cache)
    if err or not text:
        return status, [], err or "Empty TeamWork Online HTML"

    json_ld, anchors, _, _ = _extract_dom_elements(text)
    listings: list[RawListing] = parse_json_ld_blocks(json_ld, endpoint)
    seen_urls: set[str] = {x.url for x in listings}

    for href, title, ctx in anchors:
        if not any(seg in href for seg in ("/soccer-jobs/", "/multiple-properties/", "/jobs/")):
            continue
        if len(title) < 5 or title.lower() in GENERIC_CTA_LINKS:
            continue
        full_url = urllib.parse.urljoin(endpoint, href)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)
        comp_ctx = ctx[:300]
        if not use_cache and club["name"].lower() not in comp_ctx.lower():
            comp_ctx = f"{club['name']} | {comp_ctx}"
        listings.append(RawListing(title=title, url=full_url, summary=ctx[:420], company=comp_ctx))

    return status, listings, ""


# ---------------------------------------------------------------------------
# EFL iRecruit Multi-Page Crawler (ASP.NET __doPostBack + Direct Link Support)
# ---------------------------------------------------------------------------
_EFL_CACHE_LOCK = threading.Lock()
_EFL_BOARD_CACHE: dict[str, tuple[int | None, list[RawListing], str]] = {}


def _efl_is_vacancy_url(full_url: str) -> bool:
    u = full_url.lower()
    if re.search(r"/vacancies/\d+/", u):
        return True
    if "vacancy-details" in u or "vacancydetails" in u or "jobid=" in u or "vacancyid=" in u:
        return True
    return False


def _efl_parse_page_vacancies(
    html_text: str, page_url: str, seen_urls: set[str]
) -> tuple[list[RawListing], str | None, tuple[str, str] | None]:
    new_items: list[RawListing] = []
    next_href: str | None = None
    next_postback: tuple[str, str] | None = None

    if BeautifulSoup is None:
        _, anchors, _, _ = _extract_dom_elements(html_text)
        for href, title, ctx in anchors:
            t_low = title.lower()
            if t_low in ("next", "next >", "next »", ">", "»"):
                m_pb = re.search(r"__doPostBack\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]*)['\"]\s*\)", href)
                if m_pb:
                    next_postback = (m_pb.group(1), m_pb.group(2))
                elif not href.startswith(("#", "javascript:")):
                    cand = urllib.parse.urljoin(page_url, href)
                    if cand != page_url:
                        next_href = cand
                continue
            full_url = urllib.parse.urljoin(page_url, href)
            if not _efl_is_vacancy_url(full_url) or len(title) < 4 or t_low in GENERIC_CTA_LINKS:
                continue
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)
            new_items.append(RawListing(title=title, url=full_url, summary=ctx[:420], company=ctx[:350]))
        return new_items, next_href, next_postback

    soup = BeautifulSoup(html_text, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        txt = clean_text(a.get_text(" ", strip=True))
        txt_low = txt.lower()

        if txt_low in ("next", "next >", "next »", ">", "»") or "next" in " ".join(a.get("class") or []).lower():
            if "disabled" not in " ".join(a.get("class") or []).lower() and not a.get("disabled"):
                m_pb = re.search(r"__doPostBack\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]*)['\"]\s*\)", href)
                if m_pb:
                    next_postback = (m_pb.group(1), m_pb.group(2))
                elif not href.startswith(("#", "javascript:")):
                    cand = urllib.parse.urljoin(page_url, href)
                    if cand != page_url:
                        next_href = cand
            continue

        if href.startswith(("#", "javascript:", "mailto:")):
            continue
        full_url = urllib.parse.urljoin(page_url, href)
        if not _efl_is_vacancy_url(full_url):
            continue
        if len(txt) < 4 or txt_low in GENERIC_CTA_LINKS:
            continue
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        card = a.find_parent(["li", "tr", "article", "div"])
        ctx = clean_text(card.get_text(" ", strip=True)) if card else txt
        steps = 0
        while card is not None and "company" not in ctx.lower() and steps < 5:
            parent = card.find_parent(["li", "tr", "article", "div"])
            if parent is None:
                break
            cand_ctx = clean_text(parent.get_text(" ", strip=True))
            if len(cand_ctx) > 2500:
                break
            card = parent
            ctx = cand_ctx
            steps += 1

        comp = ctx
        m_comp = re.search(
            r"Company\s*Name\s*:\s*([^|•\n]+?)(?:\s+Location\s*:|\s+Vacancy\s*:|\s+Salary\s*:|\s+Position\s*:|$)",
            ctx,
            re.IGNORECASE,
        )
        if m_comp:
            comp = clean_text(m_comp.group(1))

        loc = ""
        m_loc = re.search(
            r"Location\s*:\s*([^|•\n]+?)(?:\s+Vacancy|\s+Salary|\s+Closing|\s+Position|$)",
            ctx,
            re.IGNORECASE,
        )
        if m_loc:
            loc = clean_text(m_loc.group(1))

        new_items.append(RawListing(title=txt, url=full_url, summary=ctx[:420], location=loc, company=comp))

    if next_href is None and next_postback is None:
        for inp in soup.find_all("input", attrs={"name": True}):
            val = str(inp.get("value") or "").strip().lower()
            nm = str(inp.get("name") or "")
            if (val in ("next", ">", "»") or "next" in nm.lower()) and not inp.get("disabled"):
                next_postback = (nm, "")
                break

    return new_items, next_href, next_postback


def _extract_aspnet_hidden_fields(html_text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html_text, "html.parser")
        for inp in soup.find_all("input", attrs={"type": re.compile(r"^hidden$", re.I), "name": True}):
            fields[str(inp["name"])] = str(inp.get("value") or "")
        return fields
    for m in re.finditer(r"<input\b[^>]*type=['\"]hidden['\"][^>]*>", html_text, re.I):
        tag = m.group(0)
        nm = re.search(r"name=['\"]([^'\"]+)['\"]", tag, re.I)
        vl = re.search(r"value=['\"]([^'\"]*)['\"]", tag, re.I)
        if nm:
            fields[nm.group(1)] = html_lib.unescape(vl.group(1)) if vl else ""
    return fields


def adapter_efl_irecruit(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    base_endpoint = club.get("feed_endpoint") or "https://irecruit.efl.com/vacancies/vacancy-search-results.aspx"
    with _EFL_CACHE_LOCK:
        if base_endpoint in _EFL_BOARD_CACHE:
            return _EFL_BOARD_CACHE[base_endpoint]

        all_listings: list[RawListing] = []
        seen_urls: set[str] = set()
        status, text, err = fetcher.get(base_endpoint)
        if err or not text:
            res = (status, [], err or "Empty EFL iRecruit HTML")
            _EFL_BOARD_CACHE[base_endpoint] = res
            return res

        current_url = base_endpoint
        current_html = text
        last_status = status

        for _ in range(12):
            page_items, next_href, next_pb = _efl_parse_page_vacancies(current_html, current_url, seen_urls)
            all_listings.extend(page_items)
            if not page_items:
                break

            if next_href:
                st, nxt_html, nxt_err = fetcher.get(next_href)
                if nxt_err or not nxt_html:
                    break
                last_status, current_url, current_html = st, next_href, nxt_html
            elif next_pb:
                target, arg = next_pb
                form_data = _extract_aspnet_hidden_fields(current_html)
                form_data["__EVENTTARGET"] = target
                form_data["__EVENTARGUMENT"] = arg
                st, nxt_html, nxt_err = fetcher.post_form(current_url, form_data, referer=current_url)
                if nxt_err or not nxt_html:
                    break
                last_status, current_html = st, nxt_html
            else:
                break

        res = (last_status, all_listings, "")
        _EFL_BOARD_CACHE[base_endpoint] = res
        return res


def adapter_paylocity(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty Paylocity HTML"

    listings: list[RawListing] = []
    m = re.search(r"window\.pageData\s*=\s*(\{.*?\});", text, re.DOTALL)
    if m:
        try:
            pdata = json.loads(m.group(1))
            for job in pdata.get("Jobs") or []:
                title = clean_text(str(job.get("JobTitle") or ""))
                jid = job.get("JobId") or ""
                loc = clean_text(str(job.get("LocationName") or ""))
                dept = clean_text(str(job.get("Department") or ""))
                job_url = f"https://recruiting.paylocity.com/Recruiting/Jobs/Details/{jid}" if jid else endpoint
                if title:
                    listings.append(RawListing(title=title, url=job_url, summary=f"{dept} {loc}".strip(), location=loc))
            if listings:
                return status, listings, ""
        except Exception:
            pass

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))


def adapter_rss_or_html(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty response"

    head = text.lstrip()[:500].lower()
    if head.startswith("<?xml") or "<rss" in head or "<feed" in head:
        listings: list[RawListing] = []
        try:
            root = ET.fromstring(text.encode("utf-8", errors="ignore"))
            for item in root.findall(".//item"):
                title = clean_text(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                desc = clean_text(item.findtext("description") or "")
                if title:
                    listings.append(RawListing(title=title, url=link or club["career_url"], summary=desc[:450]))
            if not listings:
                for entry in root.findall(".//{http://www.w3.org/2005/Atom}entry"):
                    title = clean_text(entry.findtext("{http://www.w3.org/2005/Atom}title") or "")
                    link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                    link = (link_el.get("href") if link_el is not None else "") or club["career_url"]
                    desc = clean_text(entry.findtext("{http://www.w3.org/2005/Atom}summary") or "")
                    if title:
                        listings.append(RawListing(title=title, url=link, summary=desc[:450]))
            if listings:
                return status, listings, ""
            if club.get("career_url") and club["career_url"] != endpoint:
                club_html = dict(club, feed_endpoint=club["career_url"])
                return adapter_multilingual_html(club_html, fetcher)
            return status, [], ""
        except ET.ParseError:
            pass

    return adapter_multilingual_html(club, fetcher, override_html=(status, text))


def adapter_multilingual_html(
    club: dict[str, Any],
    fetcher: SharedHTTPFetcher,
    override_html: tuple[int | None, str] | None = None,
) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    if override_html is not None:
        status, text = override_html
        err = ""
    else:
        status, text, err = fetcher.get(endpoint)
    if err or not text:
        return status, [], err or "Empty HTML"

    json_ld, anchors, headings, list_items = _extract_dom_elements(text)
    listings: list[RawListing] = parse_json_ld_blocks(json_ld, endpoint)
    listings.extend(extract_embedded_json_jobs(text, endpoint, club["name"]))
    seen_keys: set[str] = {title_dedup_key(x.title, club["name"]) for x in listings}

    heading_candidates = [
        normalize_job_title(ht)
        for ht, _ in headings
        if 4 <= len(normalize_job_title(ht)) <= 130
        and normalize_job_title(ht).lower() not in GENERIC_CTA_LINKS
    ]

    for href, title, ctx in anchors:
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        cleaned = normalize_job_title(title)
        if cleaned.lower() in GENERIC_CTA_LINKS and ctx and heading_candidates:
            ctx_low = ctx.lower()
            matched_hs = [h for h in heading_candidates if h.lower() in ctx_low]
            if len(matched_hs) == 1:
                cleaned = matched_hs[0]
        if len(cleaned) < 5 or len(cleaned) > 160 or cleaned.lower() in GENERIC_CTA_LINKS:
            continue
        k = title_dedup_key(cleaned, club["name"])
        if not k or k in seen_keys:
            continue
        full_url = urllib.parse.urljoin(endpoint, href)
        seen_keys.add(k)
        listings.append(RawListing(title=cleaned, url=full_url, summary=ctx[:420], company=ctx[:220]))

    for title, sib in headings:
        cleaned = normalize_job_title(title)
        if len(cleaned) < 5 or len(cleaned) > 130 or cleaned.lower() in GENERIC_CTA_LINKS:
            continue
        if is_sentence_like_description(cleaned):
            continue
        k = title_dedup_key(cleaned, club["name"])
        if not k or k in seen_keys:
            continue
        seen_keys.add(k)
        listings.append(RawListing(title=cleaned, url=endpoint, summary=sib, company=club["name"]))

    for li_txt in list_items:
        cleaned = normalize_job_title(li_txt)
        if len(cleaned) < 6 or len(cleaned) > 80 or len(cleaned.split()) > 9:
            continue
        if is_sentence_like_description(cleaned):
            continue
        if not (is_relevant_football_role(cleaned) or ROLE_NOUN_RE.search(cleaned)):
            continue
        k = title_dedup_key(cleaned, club["name"])
        if not k or k in seen_keys:
            continue
        seen_keys.add(k)
        listings.append(RawListing(title=cleaned, url=endpoint, summary=cleaned, company=club["name"]))

    return status, listings, ""


def apply_company_filter(listings: list[RawListing], club: dict[str, Any]) -> list[RawListing]:
    comp_filter = (club.get("company_filter") or "").strip()
    if not comp_filter:
        return listings

    needles = {comp_filter.lower(), club["name"].lower()}
    aliases = {
        "toronto_fc": ("tfc",),
        "new_york_city_fc": ("nycfc",),
        "queens_park_rangers": ("qpr",),
        "west_bromwich_albion": ("west brom", "wba"),
        "preston_north_end": ("pne",),
        "sheffield_united": ("sheff utd", "sufc"),
        "blackburn_rovers": ("blackburn",),
        "middlesbrough": ("middlesbrough fc", "mfc"),
        "bristol_city": ("bristol sport",),
        "la_galaxy": ("los angeles galaxy", "la galaxy"),
        "charlotte_fc": ("charlotte",),
        "colorado_rapids": ("rapids",),
        "real_salt_lake": ("rsl", "real salt lake"),
        "rb_leipzig": ("leipzig", "rb leipzig"),
        "kansas_city_current": ("kc current", "kansas city current"),
        "gotham_fc": ("nj/ny gotham", "gotham fc"),
        "seattle_reign_fc": ("reign fc", "seattle reign"),
        "orlando_pride": ("orlando pride", "orlando city sc & orlando pride"),
        "chicago_stars_fc": ("chicago stars", "chicago red stars"),
        "north_carolina_courage": ("nc courage", "north carolina courage"),
        "san_diego_wave_fc": ("san diego wave", "wave fc"),
        "portland_thorns_fc": ("portland thorns", "thorns fc"),
        "racing_louisville_fc": ("racing louisville",),
        "sporting_club_jacksonville": ("sporting jax", "sporting club jacksonville"),
        "pittsburgh_riverhounds_sc": ("pittsburgh riverhounds", "riverhounds"),
        "colorado_springs_switchbacks_fc": ("switchbacks", "colorado springs switchbacks"),
        "afc_wimbledon": ("wimbledon", "afc wimbledon"),
        "milton_keynes_dons": ("mk dons", "milton keynes dons"),
        "peterborough_united": ("peterborough", "posh"),
        "sheffield_wednesday": ("sheff wed", "sheffield wednesday"),
        "wycombe_wanderers": ("wycombe",),
        "stockport_county": ("stockport",),
    }
    for alias in aliases.get(club["club_id"], ()):
        needles.add(alias)

    CROSS_BRAND_EXCLUSIONS = {
        "seattle_sounders_fc": ("reign fc", "seattle reign"),
        "seattle_reign_fc": ("sounders fc", "seattle sounders"),
        "orlando_city_sc": ("orlando pride",),
        "orlando_pride": ("orlando city b",),
    }
    exclusions = CROSS_BRAND_EXCLUSIONS.get(club["club_id"], ())

    filtered: list[RawListing] = []
    for item in listings:
        title_low = (item.title or "").lower()
        if exclusions and any(ex in title_low for ex in exclusions):
            continue
        haystack = f"{item.company} {item.title} {item.summary} {item.url}".lower()
        if any(n in haystack for n in needles):
            filtered.append(item)
    return filtered


# ---------------------------------------------------------------------------
# Outcome Builder (Shared by HTTP Pass & Selective Playwright Fallback)
# ---------------------------------------------------------------------------
def _build_outcome_from_listings(
    club: dict[str, Any],
    league: dict[str, Any],
    endpoint: str,
    status: int | None,
    raw_list: list[RawListing],
    raw_html: str,
    err: str,
    elapsed_ms: int,
    used_playwright: bool = False,
    extra_flags: list[str] | None = None,
) -> ClubScrapeOutcome:
    club_id = club["club_id"]
    club_name = club["name"]
    provider = club.get("ats_provider", "unknown")

    flags = inspect_html_signals(raw_html, status, len(raw_list))
    if extra_flags:
        flags = sorted(set(flags + extra_flags))

    # HTTP 202 with 0 listings is an AWS WAF JS challenge — NEVER treat as healthy empty board
    is_waf_202 = status == 202 and len(raw_list) == 0
    is_hard_fail = (
        bool(err)
        or status is None
        or not (200 <= status < 400)
        or "WAF_OR_CLOUDFLARE" in flags
        or is_waf_202
    )

    if is_hard_fail:
        eff_err = err or ("HTTP 202 AWS WAF challenge" if is_waf_202 else f"HTTP {status}")
        short_err = eff_err[:90].replace("|", "/")
        if status in (202, 403, 429) or "WAF_OR_CLOUDFLARE" in flags or is_waf_202:
            rec = f"Blocked ({short_err}): enable --playwright-fallback or inspect ATS JSON XHR."
        elif status == 404:
            rec = f"URL 404 ({short_err}): club moved career page — re-verify career_url."
        else:
            rec = f"Error ({short_err}): inspect endpoint or timeout."
        return ClubScrapeOutcome(
            club_id=club_id,
            club_name=club_name,
            league_id=league["league_id"],
            league_name=league["name"],
            continent=league.get("continent", "Europe"),
            ats_provider=provider,
            endpoint_url=endpoint,
            http_status=status,
            raw_extracted_count=len(raw_list),
            total_scanned=0,
            non_boilerplate_count=0,
            relevant_listings=[],
            sample_other=[],
            diagnostic_flags=flags,
            confidence_tier="FAIL_BLOCKED_OR_HTTP",
            recommended_action=rec,
            used_playwright=used_playwright,
            error_flag=1,
            error_message=eff_err,
            duration_ms=elapsed_ms,
        )

    club_scoped = apply_company_filter(raw_list, club)
    if len(raw_list) > 0 and len(club_scoped) == 0 and club.get("company_filter"):
        flags = sorted(set(flags + ["COMPANY_FILTER_DROPPED_ALL"]))

    dedup_rel: set[str] = set()
    dedup_oth: set[str] = set()
    relevant: list[RawListing] = []
    other_titles: list[str] = []

    for item in club_scoped:
        clean_t = normalize_job_title(item.title)
        k = title_dedup_key(clean_t, club_name)
        if not k:
            continue
        if is_relevant_football_role(clean_t, item.summary):
            if k not in dedup_rel:
                dedup_rel.add(k)
                item.title = clean_t
                relevant.append(item)
        elif not is_boilerplate_title(clean_t):
            if k not in dedup_oth:
                dedup_oth.add(k)
                other_titles.append(clean_t)

    non_boiler = len(relevant) + len(other_titles)

    if relevant:
        tier = "PASS_ROLES_FOUND"
        action = "Spot-check extracted titles for precision."
    elif non_boiler >= 1:
        tier = "PASS_BOARD_VERIFIED"
        action = "Healthy board; 0 scouting roles open today."
    elif (
        "COMPANY_FILTER_DROPPED_ALL" in flags
        and len(raw_list) >= 3
        and (status is None or 200 <= status < 300)
        and (
            "careers.cityfootballgroup.com" in endpoint.lower()
            or any(p in endpoint.lower() for p in SHARED_TEAMWORK_PATTERNS)
            or provider in ("cfg_group_portal", "sap_successfactors", "teamwork_online", "efl_irecruit", "redbull_jobs")
        )
    ):
        tier = "PASS_BOARD_VERIFIED"
        action = f"Shared board verified healthy ({len(raw_list)} live items); 0 matched '{club.get('company_filter')}' today."
    else:
        tier = "WARN_SILENT_EMPTY_OR_JS"
        if "COMPANY_FILTER_DROPPED_ALL" in flags:
            action = f"Board had {len(raw_list)} items, 0 matched '{club.get('company_filter')}'."
        elif "JS_SPA_SHELL" in flags:
            action = "Client-side JS SPA: run with --playwright-fallback."
        else:
            action = f"0 non-boilerplate listings parsed (raw={len(raw_list)})."

    return ClubScrapeOutcome(
        club_id=club_id,
        club_name=club_name,
        league_id=league["league_id"],
        league_name=league["name"],
        continent=league.get("continent", "Europe"),
        ats_provider=provider,
        endpoint_url=endpoint,
        http_status=status,
        raw_extracted_count=len(raw_list),
        total_scanned=len(club_scoped),
        non_boilerplate_count=non_boiler,
        relevant_listings=relevant,
        sample_other=other_titles[:5],
        diagnostic_flags=flags,
        confidence_tier=tier,
        recommended_action=action,
        used_playwright=used_playwright,
        error_flag=0,
        error_message="",
        duration_ms=elapsed_ms,
    )


def scrape_single_club(
    club: dict[str, Any], league: dict[str, Any], fetcher: SharedHTTPFetcher
) -> ClubScrapeOutcome:
    provider = club.get("ats_provider", "unknown")
    endpoint = club.get("feed_endpoint") or club.get("career_url") or ""
    t0 = time.perf_counter()

    if not endpoint or club.get("monitor_status") == "needs_verification":
        return ClubScrapeOutcome(
            club_id=club["club_id"],
            club_name=club["name"],
            league_id=league["league_id"],
            league_name=league["name"],
            continent=league.get("continent", "Europe"),
            ats_provider=provider,
            endpoint_url=endpoint,
            http_status=None,
            diagnostic_flags=["NEEDS_VERIFICATION"],
            confidence_tier="SKIP_UNVERIFIED_GAP",
            recommended_action="Verify official club career URL or confirm tier3_no_public_portal.",
            error_flag=0,
            error_message="Skipped (needs_verification)",
        )

    class _BodySpy:
        def __init__(self, inner: SharedHTTPFetcher) -> None:
            self._inner = inner
            self.last_body = ""

        def get(self, url: str, use_cache: bool = False):
            st, body, er = self._inner.get(url, use_cache=use_cache)
            if body:
                self.last_body = body
            return st, body, er

        def post_form(self, url: str, data: dict[str, str], referer: str | None = None):
            st, body, er = self._inner.post_form(url, data, referer=referer)
            if body:
                self.last_body = body
            return st, body, er

        def post_json(self, url: str, payload: dict[str, Any], extra_headers: dict[str, str] | None = None):
            return self._inner.post_json(url, payload, extra_headers=extra_headers)

    spy = _BodySpy(fetcher)

    try:
        if provider == "teamtailor":
            status, raw_list, err = adapter_teamtailor_rss(club, spy)
        elif provider == "workday":
            status, raw_list, err = adapter_workday_cxs(club, spy)
        elif provider == "pinpoint":
            status, raw_list, err = adapter_pinpoint_json(club, spy)
        elif provider == "hibob":
            status, raw_list, err = adapter_hibob_json(club, spy)
        elif provider == "redbull_jobs":
            status, raw_list, err = adapter_redbull_jobs(club, spy)
        elif provider == "gupy":
            status, raw_list, err = adapter_gupy(club, spy)
        elif provider == "foot_unis":
            status, raw_list, err = adapter_foot_unis(club, spy)
        elif provider == "teamwork_online":
            status, raw_list, err = adapter_teamwork_online(club, spy)
        elif provider == "efl_irecruit":
            status, raw_list, err = adapter_efl_irecruit(club, spy)
        elif provider == "paylocity":
            status, raw_list, err = adapter_paylocity(club, spy)
        elif provider == "club_news_feed":
            status, raw_list, err = adapter_rss_or_html(club, spy)
        else:
            status, raw_list, err = adapter_multilingual_html(club, spy)
    except Exception as exc:
        status, raw_list, err = None, [], f"Adapter exception: {exc}"

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return _build_outcome_from_listings(
        club=club,
        league=league,
        endpoint=endpoint,
        status=status,
        raw_list=raw_list,
        raw_html=spy.last_body,
        err=err,
        elapsed_ms=elapsed_ms,
        used_playwright=False,
    )


# ---------------------------------------------------------------------------
# Selective Playwright Fallback (AWS WAF 202 + JS SPA + Blocked Portals Only)
# ---------------------------------------------------------------------------
def _playwright_target_url(club: dict[str, Any]) -> str:
    """Resolve the best browser URL for Playwright (e.g. HiBob /jobs, Red Bull Leipzig filter)."""
    cid = club["club_id"]
    if cid == "fulham":
        return "https://fulhamfc.careers.hibob.com/jobs"
    if cid == "rb_leipzig":
        return "https://jobs.redbull.com/de?searchText=Leipzig"
    if cid == "red_bull_bragantino":
        return "https://jobs.redbull.com/pt-br?searchText=Bragantino"
    return club.get("career_url") or club.get("feed_endpoint") or ""


def should_use_playwright_fallback(outcome: ClubScrapeOutcome, club: dict[str, Any]) -> bool:
    if outcome.confidence_tier in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED", "SKIP_UNVERIFIED_GAP"):
        return False
    # Never waste browser time on healthy shared boards that simply had 0 listings for one club today
    if is_shared_league_board(club) and outcome.raw_extracted_count >= 10:
        return False
    # Allow Playwright fallback on Workday only when CXS API returns HTTP 429
    if club.get("ats_provider") == "workday" and outcome.http_status != 429:
        return False
    return outcome.confidence_tier in ("FAIL_BLOCKED_OR_HTTP", "WARN_SILENT_EMPTY_OR_JS")


def _render_club_with_playwright_page(
    context: Any, club: dict[str, Any], timeout_ms: int = 28000
) -> tuple[int | None, str, list[RawListing], str]:
    """
    Render a single club URL in Playwright Chromium:
      - Blocks image/font/media assets for speed.
      - Solves AWS WAF HTTP 202 JS challenges automatically by waiting for reload.
      - Captures both hydrated DOM HTML and any JSON XHR job payloads.
    """
    target_url = _playwright_target_url(club)
    captured_json_jobs: list[RawListing] = []
    page = context.new_page()

    def _route_filter(route: Any) -> None:
        if route.request.resource_type in ("image", "media", "font"):
            route.abort()
        else:
            route.continue_()

    def _on_response(resp: Any) -> None:
        try:
            if resp.status != 200:
                return
            ctype = (resp.headers.get("content-type") or "").lower()
            if "json" not in ctype:
                return
            u = resp.url.lower()
            if not any(k in u for k in ("job", "vacanc", "career", "posting", "search", "recruit", "position", "graphql", "api")):
                return
            body = resp.text()
            if len(body) < 40 or len(body) > 2_000_000:
                return
            data = json.loads(body)
            captured_json_jobs.extend(extract_jobs_from_json_object(data, target_url, club["name"]))
        except Exception:
            pass

    try:
        page.route("**/*", _route_filter)
        page.on("response", _on_response)

        resp = page.goto(target_url, wait_until="domcontentloaded", timeout=timeout_ms)
        status = resp.status if resp is not None else None

        # AWS WAF (HTTP 202) or Cloudflare JS challenge: wait for automatic challenge solve & reload
        html_initial = page.content()
        if status == 202 or WAF_BLOCK_PAGE_RE.search(html_initial[:20000]):
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except Exception:
                pass
            page.wait_for_timeout(3500)
            # If page reloaded cleanly after WAF token, treat rendered page as 200
            rendered = page.content()
            if len(rendered) > len(html_initial) + 400 and not WAF_BLOCK_PAGE_RE.search(rendered[:20000]):
                status = 200
        else:
            try:
                page.wait_for_load_state("networkidle", timeout=7000)
            except Exception:
                pass
            page.wait_for_timeout(1500)

        # CoreHR / Access search portals sometimes need clicking "Search" to populate results
        if club.get("ats_provider") == "corehr":
            try:
                btn = page.locator("input[type='submit'], button:has-text('Search')").first
                if btn.is_visible(timeout=1500):
                    btn.click()
                    page.wait_for_load_state("networkidle", timeout=6000)
                    page.wait_for_timeout(1200)
            except Exception:
                pass

        rendered_html = page.content()
        return status, rendered_html, captured_json_jobs, ""
    except Exception as exc:
        return None, "", captured_json_jobs, f"Playwright error: {exc}"
    finally:
        try:
            page.close()
        except Exception:
            pass


def _normalize_pw_host(url: str) -> str:
    """Normalize target URL into a canonical host key for per-host WAF circuit breaking."""
    try:
        host = (urllib.parse.urlparse(url).netloc or "").lower().split(":", 1)[0].strip()
    except Exception:
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host


def _order_playwright_candidates_by_host(
    candidate_indices: list[int],
    outcomes: list[ClubScrapeOutcome],
    clubs_by_id: dict[str, dict[str, Any]],
) -> list[int]:
    """
    Order candidates by ascending host bucket size and round-robin across hosts so
    single-club JS SPAs never starve behind a large blocked ATS host (e.g. teamworkonline.com).
    """
    buckets: dict[str, list[int]] = {}
    for idx in candidate_indices:
        club = clubs_by_id[outcomes[idx].club_id]
        host = _normalize_pw_host(_playwright_target_url(club)) or f"__idx_{idx}"
        buckets.setdefault(host, []).append(idx)

    ordered_hosts = sorted(buckets.keys(), key=lambda h: (len(buckets[h]), h))
    queues = [list(buckets[h]) for h in ordered_hosts]
    ordered: list[int] = []
    while queues:
        next_queues: list[list[int]] = []
        for q in queues:
            ordered.append(q.pop(0))
            if q:
                next_queues.append(q)
        queues = next_queues
    return ordered


def run_selective_playwright_fallback(
    outcomes: list[ClubScrapeOutcome],
    clubs_by_id: dict[str, dict[str, Any]],
    leagues_by_id: dict[str, dict[str, Any]],
    fetcher: SharedHTTPFetcher,
    max_clubs: int = 45,
    waf_strike_limit: int = 2,
) -> int:
    """
    Re-scrape ONLY the small subset of clubs that failed or came back empty in the HTTP pass.
    Includes a 2-strike per-host WAF circuit breaker so Cloudflare/WAF blocks on one ATS domain
    never exhaust --max-playwright slots for other clubs.
    Returns count of clubs recovered to PASS_ROLES_FOUND or PASS_BOARD_VERIFIED.
    """
    raw_candidates = [
        idx
        for idx, out in enumerate(outcomes)
        if should_use_playwright_fallback(out, clubs_by_id[out.club_id])
    ]
    if not raw_candidates:
        return 0

    candidate_indices = _order_playwright_candidates_by_host(raw_candidates, outcomes, clubs_by_id)
    if len(candidate_indices) > max_clubs:
        print(
            f"[Playwright] {len(candidate_indices)} candidates queued (budget={max_clubs}, "
            f"per-host WAF circuit breaker={waf_strike_limit} strikes; circuit-skipped clubs do not consume budget).",
            file=sys.stderr,
        )

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(
            "[Playwright] Requested --playwright-fallback, but `playwright` is not installed. "
            "Install with: pip install playwright && python -m playwright install chromium",
            file=sys.stderr,
        )
        return 0

    print(
        f"[Playwright] Launching selective Chromium fallback "
        f"(candidates={len(candidate_indices)}, max_attempts={max_clubs}, waf_strikes={waf_strike_limit})..."
    )
    recovered = 0
    attempted = 0
    circuit_skipped = 0
    budget_skipped = 0
    host_waf_strikes: dict[str, int] = {}
    open_circuits: set[str] = set()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            context = browser.new_context(
                user_agent=USER_AGENT,
                viewport={"width": 1366, "height": 900},
                locale="en-GB",
                ignore_https_errors=True,
            )
            context.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', { get: () => undefined });"
            )

            for idx in candidate_indices:
                prev = outcomes[idx]
                club = clubs_by_id[prev.club_id]
                league = leagues_by_id[prev.league_id]
                target_url = _playwright_target_url(club)
                host = _normalize_pw_host(target_url)

                if host and host in open_circuits:
                    prev.diagnostic_flags = sorted(set(prev.diagnostic_flags + ["PLAYWRIGHT_CIRCUIT_OPEN"]))
                    circuit_skipped += 1
                    continue

                if attempted >= max_clubs:
                    budget_skipped += 1
                    continue

                attempted += 1
                t0 = time.perf_counter()

                st, html_body, xhr_jobs, pw_err = _render_club_with_playwright_page(context, club)
                elapsed_ms = prev.duration_ms + int((time.perf_counter() - t0) * 1000)

                if pw_err or not html_body:
                    prev.diagnostic_flags = sorted(set(prev.diagnostic_flags + ["PLAYWRIGHT_FAILED"]))
                    if host and (
                        "WAF_OR_CLOUDFLARE" in prev.diagnostic_flags
                        or prev.http_status in (403, 202, 429)
                        or st in (403, 202, 429)
                    ):
                        host_waf_strikes[host] = host_waf_strikes.get(host, 0) + 1
                        if host_waf_strikes[host] >= waf_strike_limit:
                            open_circuits.add(host)
                            print(
                                f"  [Playwright CIRCUIT OPEN] Host '{host}' hit {host_waf_strikes[host]} consecutive "
                                f"WAF/block failures -- skipping remaining clubs on this host."
                            )
                    continue

                club_override = dict(club, feed_endpoint=target_url)
                _, dom_jobs, _ = adapter_multilingual_html(
                    club_override, fetcher, override_html=(st or 200, html_body)
                )
                combined_jobs = xhr_jobs + dom_jobs

                cand = _build_outcome_from_listings(
                    club=club,
                    league=league,
                    endpoint=target_url,
                    status=st or 200,
                    raw_list=combined_jobs,
                    raw_html=html_body,
                    err="",
                    elapsed_ms=elapsed_ms,
                    used_playwright=True,
                )

                if cand.confidence_tier in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"):
                    if host:
                        host_waf_strikes[host] = 0
                    cand.diagnostic_flags = sorted(set(cand.diagnostic_flags + ["PLAYWRIGHT_RECOVERED"]))
                    outcomes[idx] = cand
                    recovered += 1
                    print(
                        f"  [Playwright OK] {club['name']}: {prev.confidence_tier} ({prev.http_status}) "
                        f"-> {cand.confidence_tier} (roles={len(cand.relevant_listings)}, other={cand.non_boilerplate_count})"
                    )
                else:
                    prev.diagnostic_flags = sorted(set(prev.diagnostic_flags + ["PLAYWRIGHT_ATTEMPTED"]))
                    print(f"  [Playwright --] {club['name']}: still {cand.confidence_tier} (HTTP {st}, raw={len(combined_jobs)})")
                    is_waf_block = (
                        st in (403, 202, 429, 503)
                        or "WAF_OR_CLOUDFLARE" in cand.diagnostic_flags
                        or bool(WAF_BLOCK_PAGE_RE.search(html_body[:20000]))
                    )
                    if host and is_waf_block:
                        host_waf_strikes[host] = host_waf_strikes.get(host, 0) + 1
                        if host_waf_strikes[host] >= waf_strike_limit:
                            open_circuits.add(host)
                            print(
                                f"  [Playwright CIRCUIT OPEN] Host '{host}' hit {host_waf_strikes[host]} consecutive "
                                f"WAF/block responses (HTTP {st}) -- skipping remaining clubs on this host."
                            )

            context.close()
            browser.close()
    except Exception as exc:
        print(f"[Playwright] Browser launch failed: {exc}", file=sys.stderr)

    extra = []
    if circuit_skipped:
        extra.append(f"circuit_skipped={circuit_skipped}")
    if budget_skipped:
        extra.append(f"budget_capped={budget_skipped}")
    if open_circuits:
        extra.append(f"open_hosts={sorted(open_circuits)}")
    suffix = f" ({', '.join(extra)})" if extra else ""
    print(f"[Playwright] Recovered {recovered}/{attempted} attempted clubs{suffix}.")
    return recovered


# ---------------------------------------------------------------------------
# Stage-2 Detail-Page JD Enrichment (Runs ONLY on the ~33 Matched Role URLs)
# ---------------------------------------------------------------------------
def _extract_jd_snippet(html_text: str) -> str:
    """Extract clean job-description paragraphs/bullets from an individual vacancy page."""
    if not html_text:
        return ""
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html_text, "html.parser")
        for tag in soup.find_all(["nav", "footer", "header", "script", "style", "noscript", "aside", "form", "svg"]):
            tag.decompose()
        container = (
            soup.find("main")
            or soup.find("article")
            or soup.find(attrs={"role": "main"})
            or soup.body
            or soup
        )
        chunks: list[str] = []
        seen: set[str] = set()
        for el in container.find_all(["p", "li"]):
            txt = clean_text(el.get_text(" ", strip=True))
            if len(txt) < 30 or len(txt) > 550:
                continue
            low = txt.lower()
            if any(
                skip in low
                for skip in (
                    "cookie",
                    "privacy policy",
                    "all rights reserved",
                    "javascript",
                    "sign in",
                    "subscribe to our newsletter",
                )
            ):
                continue
            if low in seen:
                continue
            seen.add(low)
            chunks.append(txt)
            if sum(len(c) for c in chunks) >= 920:
                break
        return " ".join(chunks)[:900].strip()

    # Stdlib fallback
    stripped = re.sub(r"<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", html_text, flags=re.I | re.S)
    return clean_text(stripped)[:900]


def enrich_matched_listings(
    outcomes: list[ClubScrapeOutcome],
    fetcher: SharedHTTPFetcher,
    max_workers: int = 8,
) -> int:
    """
    Fetch individual detail pages ONLY for matched scouting/analysis roles that have
    a distinct detail URL and a sparse summary (<180 chars or generic card text).
    Replaces sparse summaries with real JD text so the CV matcher sees full skills/context.
    """
    tasks: list[tuple[ClubScrapeOutcome, RawListing]] = []
    for out in outcomes:
        if not out.relevant_listings:
            continue
        base_ep = (out.endpoint_url or "").rstrip("/")
        for item in out.relevant_listings:
            u = (item.url or "").strip()
            if not u or not u.startswith(("http://", "https://")):
                continue
            # Skip if detail URL is identical to the listing index page or an external form
            if u.rstrip("/") == base_ep:
                continue
            if any(skip in u.lower() for skip in ("forms.monday.com", "docs.google.com/forms", ".pdf", "mailto:")):
                continue
            cur_sum = clean_text(item.summary)
            if len(cur_sum) >= 240 and not cur_sum.lower().startswith("direct listing detected"):
                continue
            tasks.append((out, item))

    if not tasks:
        return 0

    enriched = 0

    def _fetch_one(pair: tuple[ClubScrapeOutcome, RawListing]) -> bool:
        _, listing = pair
        st, body, err = fetcher.get(listing.url)
        if err or not body or st is None or not (200 <= st < 400):
            return False
        # Prefer structured JSON-LD description if present on the detail page
        json_ld, _, _, _ = _extract_dom_elements(body)
        ld_items = parse_json_ld_blocks(json_ld, listing.url)
        jd_text = ""
        if ld_items and len(ld_items[0].summary) >= 120:
            jd_text = ld_items[0].summary
        if len(jd_text) < 180:
            extracted = _extract_jd_snippet(body)
            if len(extracted) > len(jd_text):
                jd_text = extracted
        if len(jd_text) > max(120, len(clean_text(listing.summary)) + 40):
            listing.summary = jd_text[:900]
            return True
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(tasks)))) as pool:
        for ok in pool.map(_fetch_one, tasks):
            if ok:
                enriched += 1

    print(f"[JD Enrich] Enriched {enriched}/{len(tasks)} sparse live role summaries from detail pages.")
    return enriched


# ---------------------------------------------------------------------------
# Shared-Board Post-Reconciliation (Honest Zero-Today Verification)
# ---------------------------------------------------------------------------
def reconcile_shared_board_zeros(
    outcomes: list[ClubScrapeOutcome], clubs_by_id: dict[str, dict[str, Any]]
) -> None:
    """
    If a shared league board (EFL iRecruit or MLS TeamWork Online) returned >=10 listings
    AND successfully matched >=2 clubs in this run, then other clubs on that exact board
    with 0 matches are verified healthy (0 openings posted today) rather than broken.
    """
    board_matched_clubs: Counter[str] = Counter()
    board_raw_max: dict[str, int] = {}

    for out in outcomes:
        club = clubs_by_id[out.club_id]
        if not is_shared_league_board(club):
            continue
        ep = out.endpoint_url
        board_raw_max[ep] = max(board_raw_max.get(ep, 0), out.raw_extracted_count)
        if out.confidence_tier in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"):
            board_matched_clubs[ep] += 1

    for out in outcomes:
        club = clubs_by_id[out.club_id]
        if not is_shared_league_board(club):
            continue
        ep = out.endpoint_url
        if (
            out.confidence_tier == "WARN_SILENT_EMPTY_OR_JS"
            and "COMPANY_FILTER_DROPPED_ALL" in out.diagnostic_flags
            and board_raw_max.get(ep, 0) >= 10
            and board_matched_clubs.get(ep, 0) >= 2
        ):
            out.confidence_tier = "PASS_BOARD_VERIFIED"
            out.diagnostic_flags = sorted(
                set(f for f in out.diagnostic_flags if f != "COMPANY_FILTER_DROPPED_ALL")
                | {"SHARED_BOARD_ZERO_TODAY"}
            )
            out.recommended_action = (
                f"Shared board healthy ({board_raw_max[ep]} listings across {board_matched_clubs[ep]} clubs); "
                f"0 roles posted for {club['name']} today."
            )


# ---------------------------------------------------------------------------
# Built-In Confidence Audit Reporter (CSV + Markdown + GITHUB_STEP_SUMMARY)
# ---------------------------------------------------------------------------
def write_audit_csv(outcomes: list[ClubScrapeOutcome], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "league_id",
        "league_name",
        "club_id",
        "club_name",
        "ats_provider",
        "confidence_tier",
        "used_playwright",
        "http_status",
        "duration_ms",
        "raw_extracted_count",
        "club_scoped_count",
        "non_boilerplate_count",
        "relevant_count",
        "diagnostic_flags",
        "error_message",
        "sample_relevant",
        "sample_other",
        "recommended_action",
        "endpoint_url",
    ]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in outcomes:
            writer.writerow(
                {
                    "league_id": r.league_id,
                    "league_name": r.league_name,
                    "club_id": r.club_id,
                    "club_name": r.club_name,
                    "ats_provider": r.ats_provider,
                    "confidence_tier": r.confidence_tier,
                    "used_playwright": "yes" if r.used_playwright else "no",
                    "http_status": r.http_status if r.http_status is not None else "",
                    "duration_ms": r.duration_ms,
                    "raw_extracted_count": r.raw_extracted_count,
                    "club_scoped_count": r.total_scanned,
                    "non_boilerplate_count": r.non_boilerplate_count,
                    "relevant_count": len(r.relevant_listings),
                    "diagnostic_flags": ";".join(r.diagnostic_flags),
                    "error_message": r.error_message,
                    "sample_relevant": " | ".join(x.title for x in r.relevant_listings[:5]),
                    "sample_other": " | ".join(r.sample_other[:5]),
                    "recommended_action": r.recommended_action,
                    "endpoint_url": r.endpoint_url,
                }
            )


def build_audit_markdown(outcomes: list[ClubScrapeOutcome], generated_utc: str) -> str:
    total = len(outcomes)
    tier_counts = Counter(r.confidence_tier for r in outcomes)
    verified_working = tier_counts["PASS_ROLES_FOUND"] + tier_counts["PASS_BOARD_VERIFIED"]
    addressable = total - tier_counts["SKIP_UNVERIFIED_GAP"]
    pct_total = round((verified_working / total) * 100.0, 1) if total else 0.0
    pct_addr = round((verified_working / addressable) * 100.0, 1) if addressable else 0.0
    total_roles = sum(len(r.relevant_listings) for r in outcomes)
    pw_recovered = sum(1 for r in outcomes if "PLAYWRIGHT_RECOVERED" in r.diagnostic_flags)
    shared_zeros = sum(1 for r in outcomes if "SHARED_BOARD_ZERO_TODAY" in r.diagnostic_flags)

    lines: list[str] = [
        "# Direct Club Feed Confidence Audit (Single-Pass v2.1)",
        f"**Generated:** `{generated_utc}` | **Clubs Audited:** `{total}` | "
        f"**Verified Working:** `{verified_working}/{total} ({pct_total}%)` "
        f"(`{verified_working}/{addressable} = {pct_addr}%` of mapped clubs) | "
        f"**Roles Found:** `{total_roles}` | **Playwright Recovered:** `{pw_recovered}`",
        "",
        "## 1. Confidence Tier Breakdown",
        "| Confidence Tier | Clubs | Share | Meaning |",
        "| :--- | :---: | :---: | :--- |",
    ]
    tier_meta = [
        ("PASS_ROLES_FOUND", "HTTP/Browser 2xx + live scouting/analysis roles extracted"),
        (
            "PASS_BOARD_VERIFIED",
            f"Verified healthy board with 0 scouting roles today (includes {shared_zeros} verified shared-board 0-posting clubs)",
        ),
        ("WARN_SILENT_EMPTY_OR_JS", "HTTP 2xx, but 0 valid listings parsed (JS SPA or empty custom board)"),
        ("FAIL_BLOCKED_OR_HTTP", "HTTP 202/4xx/5xx, WAF/Cloudflare challenge, or timeout"),
        ("SKIP_UNVERIFIED_GAP", "Marked `needs_verification` in `clubs_registry.json`"),
    ]
    for tier, desc in tier_meta:
        cnt = tier_counts[tier]
        share = round((cnt / total) * 100.0, 1) if total else 0.0
        lines.append(f"| `{tier}` | {cnt} | {share}% | {desc} |")

    lines.extend([
        "",
        "## 2. League Reliability Scorecard",
        "| League | Clubs | Pass (Roles) | Pass (Verified 0) | Warn (Silent/JS) | Fail (HTTP/WAF) | Gap | Verified Working % |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for lg_id, lg_name in list(dict.fromkeys((r.league_id, r.league_name) for r in outcomes)):
        lg_rows = [r for r in outcomes if r.league_id == lg_id]
        c = Counter(r.confidence_tier for r in lg_rows)
        ok = c["PASS_ROLES_FOUND"] + c["PASS_BOARD_VERIFIED"]
        p = round((ok / len(lg_rows)) * 100.0, 1) if lg_rows else 0.0
        lines.append(
            f"| {lg_name} | {len(lg_rows)} | {c['PASS_ROLES_FOUND']} | {c['PASS_BOARD_VERIFIED']} | "
            f"{c['WARN_SILENT_EMPTY_OR_JS']} | {c['FAIL_BLOCKED_OR_HTTP']} | {c['SKIP_UNVERIFIED_GAP']} | **{p}%** |"
        )

    lines.extend([
        "",
        "## 3. Adapter Performance (By ATS Provider)",
        "| ATS Provider | Clubs | Verified Working | Playwright Recovered | Warn | Fail | Roles Found |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for prov, cnt in Counter(r.ats_provider for r in outcomes).most_common():
        pr = [r for r in outcomes if r.ats_provider == prov]
        ok = sum(1 for r in pr if r.confidence_tier in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"))
        pw = sum(1 for r in pr if "PLAYWRIGHT_RECOVERED" in r.diagnostic_flags)
        wn = sum(1 for r in pr if r.confidence_tier == "WARN_SILENT_EMPTY_OR_JS")
        fl = sum(1 for r in pr if r.confidence_tier == "FAIL_BLOCKED_OR_HTTP")
        rf = sum(len(r.relevant_listings) for r in pr)
        lines.append(f"| `{prov}` | {cnt} | {ok} | {pw} | {wn} | {fl} | {rf} |")

    role_rows = [r for r in outcomes if r.relevant_listings]
    lines.extend(["", f"## 4. Extracted Scouting & Analysis Roles ({total_roles} total across {len(role_rows)} clubs)"])
    if role_rows:
        for r in role_rows:
            pw_tag = " `[PW]`" if r.used_playwright else ""
            titles = "; ".join(x.title for x in r.relevant_listings[:5])
            lines.append(f"* **{r.club_name}** (`{r.league_id}`, `{r.ats_provider}`){pw_tag}: {titles}")
    else:
        lines.append("_No relevant roles detected in this pass._")

    triage = [r for r in outcomes if r.confidence_tier in ("FAIL_BLOCKED_OR_HTTP", "WARN_SILENT_EMPTY_OR_JS")]
    lines.extend(["", f"## 5. Actionable Triage Queue ({len(triage)} clubs needing tuning)"])
    if triage:
        lines.extend([
            "| League | Club | Provider | Tier | HTTP | Flags | Recommended Action |",
            "| :--- | :--- | :--- | :--- | :---: | :--- | :--- |",
        ])
        for r in triage:
            st = str(r.http_status) if r.http_status is not None else "ERR"
            fl = ", ".join(r.diagnostic_flags) or "-"
            lines.append(
                f"| {r.league_name} | {r.club_name} | `{r.ats_provider}` | `{r.confidence_tier}` | "
                f"{st} | {fl} | {r.recommended_action} |"
            )
    else:
        lines.append("_Zero failures or silent-empty portals detected._")

    return "\n".join(lines) + "\n"


def emit_audit_artifacts(
    outcomes: list[ClubScrapeOutcome], generated_utc: str, csv_path: Path, md_path: Path
) -> None:
    write_audit_csv(outcomes, csv_path)
    md_text = build_audit_markdown(outcomes, generated_utc)
    md_path.write_text(md_text, encoding="utf-8")

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        try:
            with open(gh_summary, "a", encoding="utf-8") as fh:
                fh.write(md_text + "\n")
        except Exception as exc:
            print(f"[Warn] Could not write GITHUB_STEP_SUMMARY: {exc}", file=sys.stderr)

    c = Counter(r.confidence_tier for r in outcomes)
    total = len(outcomes)
    ok = c["PASS_ROLES_FOUND"] + c["PASS_BOARD_VERIFIED"]
    addr = total - c["SKIP_UNVERIFIED_GAP"]
    pw = sum(1 for r in outcomes if "PLAYWRIGHT_RECOVERED" in r.diagnostic_flags)
    print("\n=========== SINGLE-PASS FEED CONFIDENCE SCORECARD ===========")
    print(f"Clubs Audited       : {total} ({addr} mapped)")
    print(f"Verified Working    : {ok}/{total} ({round(ok/total*100,1) if total else 0}%) | {ok}/{addr} ({round(ok/addr*100,1) if addr else 0}%) of mapped")
    print(f"Playwright Recovered: {pw} clubs")
    print(f"  - PASS_ROLES_FOUND     : {c['PASS_ROLES_FOUND']} clubs ({sum(len(r.relevant_listings) for r in outcomes)} roles)")
    print(f"  - PASS_BOARD_VERIFIED  : {c['PASS_BOARD_VERIFIED']} clubs")
    print(f"  - WARN_SILENT_EMPTY_JS : {c['WARN_SILENT_EMPTY_OR_JS']} clubs")
    print(f"  - FAIL_BLOCKED_OR_HTTP : {c['FAIL_BLOCKED_OR_HTTP']} clubs")
    print(f"  - SKIP_UNVERIFIED_GAP  : {c['SKIP_UNVERIFIED_GAP']} clubs")
    print("=============================================================\n")


# ---------------------------------------------------------------------------
# SQLite Longitudinal Job Lifecycle & Scraper Health Store
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs_history (
    role_fingerprint      TEXT PRIMARY KEY,
    opportunity_id        TEXT NOT NULL,
    club_id               TEXT NOT NULL,
    club_name             TEXT NOT NULL,
    league_id             TEXT NOT NULL,
    competition           TEXT NOT NULL,
    continent             TEXT NOT NULL,
    city                  TEXT,
    lat                   REAL,
    lon                   REAL,
    title                 TEXT NOT NULL,
    canonical_url         TEXT,
    ats_provider          TEXT,
    source_tier           TEXT,
    role_track            TEXT NOT NULL,
    intern_type           TEXT,
    work_mode             TEXT NOT NULL,
    discipline            TEXT NOT NULL,
    deadline              TEXT,
    summary               TEXT,
    requirements_json     TEXT,
    first_seen_utc        TEXT NOT NULL,
    last_seen_utc         TEXT NOT NULL,
    closed_utc            TEXT,
    days_open             INTEGER DEFAULT 0,
    missed_runs           INTEGER DEFAULT 0,
    repost_count          INTEGER DEFAULT 0,
    is_active             INTEGER DEFAULT 1,
    iso_year              INTEGER NOT NULL,
    iso_week              INTEGER NOT NULL,
    day_of_year           INTEGER NOT NULL,
    league_calendar_type  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scraper_runs (
    run_id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id                TEXT NOT NULL,
    run_utc                 TEXT NOT NULL,
    club_id                 TEXT NOT NULL,
    league_id               TEXT NOT NULL,
    continent               TEXT NOT NULL,
    ats_provider            TEXT,
    endpoint_url            TEXT,
    http_status             INTEGER,
    total_listings_scanned  INTEGER DEFAULT 0,
    relevant_roles_found    INTEGER DEFAULT 0,
    error_flag              INTEGER DEFAULT 0,
    error_message           TEXT,
    duration_ms             INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_jobs_league_active ON jobs_history(league_id, is_active);
CREATE INDEX IF NOT EXISTS idx_jobs_first_seen ON jobs_history(first_seen_utc);
CREATE INDEX IF NOT EXISTS idx_runs_league_utc ON scraper_runs(league_id, run_utc);
"""


def init_sqlite(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    return conn


def persist_run_to_sqlite(
    conn: sqlite3.Connection,
    batch_id: str,
    run_dt: datetime,
    outcomes: list[ClubScrapeOutcome],
    classified_by_club: dict[str, list[dict[str, Any]]],
    clubs_by_id: dict[str, dict[str, Any]],
) -> dict[str, int]:
    run_ts = utc_iso(run_dt)
    iso_cal = run_dt.isocalendar()
    iso_year, iso_week, doy = int(iso_cal.year), int(iso_cal.week), int(run_dt.timetuple().tm_yday)

    stats = {"new_roles": 0, "updated_active": 0, "reposted": 0, "closed_roles": 0}
    cur = conn.cursor()

    for out in outcomes:
        if out.confidence_tier == "SKIP_UNVERIFIED_GAP":
            continue

        cur.execute(
            """
            INSERT INTO scraper_runs (
                batch_id, run_utc, club_id, league_id, continent, ats_provider,
                endpoint_url, http_status, total_listings_scanned,
                relevant_roles_found, error_flag, error_message, duration_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                run_ts,
                out.club_id,
                out.league_id,
                out.continent,
                out.ats_provider,
                out.endpoint_url,
                out.http_status,
                out.total_scanned,
                len(out.relevant_listings),
                out.error_flag,
                out.error_message,
                out.duration_ms,
            ),
        )

        # Protect job lifecycles on ANY failed or unverified-empty scrape
        if out.error_flag != 0 or out.confidence_tier not in ("PASS_ROLES_FOUND", "PASS_BOARD_VERIFIED"):
            continue

        club = clubs_by_id[out.club_id]
        cal_type = "spring_autumn" if out.league_id in SPRING_AUTUMN_LEAGUES else "autumn_spring"
        seen_fps: set[str] = set()

        for rec in classified_by_club.get(out.club_id, []):
            fp = rec["role_fingerprint"]
            seen_fps.add(fp)
            existing = cur.execute(
                "SELECT first_seen_utc, is_active, repost_count FROM jobs_history WHERE role_fingerprint = ?",
                (fp,),
            ).fetchone()

            if existing is None:
                cur.execute(
                    """
                    INSERT INTO jobs_history (
                        role_fingerprint, opportunity_id, club_id, club_name, league_id,
                        competition, continent, city, lat, lon, title, canonical_url,
                        ats_provider, source_tier, role_track, intern_type, work_mode,
                        discipline, deadline, summary, requirements_json,
                        first_seen_utc, last_seen_utc, closed_utc, days_open,
                        missed_runs, repost_count, is_active,
                        iso_year, iso_week, day_of_year, league_calendar_type
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 0, 0, 0, 1, ?, ?, ?, ?)
                    """,
                    (
                        fp,
                        rec["id"],
                        club["club_id"],
                        club["name"],
                        out.league_id,
                        rec["competition"],
                        rec["continent"],
                        club.get("city"),
                        rec.get("lat"),
                        rec.get("lon"),
                        rec["title"],
                        rec.get("url"),
                        club.get("ats_provider"),
                        club.get("source_tier"),
                        rec["roleTrack"],
                        rec.get("internType"),
                        rec["workMode"],
                        rec["discipline"],
                        rec.get("deadline"),
                        rec["summary"],
                        json.dumps(rec["requirements"], ensure_ascii=False),
                        run_ts,
                        run_ts,
                        iso_year,
                        iso_week,
                        doy,
                        cal_type,
                    ),
                )
                stats["new_roles"] += 1
            else:
                first_dt = datetime.fromisoformat(existing["first_seen_utc"].replace("Z", "+00:00"))
                days_open = max(0, (run_dt - first_dt).days)
                repost_count = int(existing["repost_count"])
                if int(existing["is_active"]) == 0:
                    repost_count += 1
                    stats["reposted"] += 1
                else:
                    stats["updated_active"] += 1

                cur.execute(
                    """
                    UPDATE jobs_history
                    SET last_seen_utc = ?, closed_utc = NULL, days_open = ?,
                        missed_runs = 0, repost_count = ?, is_active = 1,
                        canonical_url = ?, deadline = ?, summary = ?
                    WHERE role_fingerprint = ?
                    """,
                    (
                        run_ts,
                        days_open,
                        repost_count,
                        rec.get("url"),
                        rec.get("deadline"),
                        rec["summary"],
                        fp,
                    ),
                )

        active_rows = cur.execute(
            "SELECT role_fingerprint, first_seen_utc, missed_runs FROM jobs_history WHERE club_id = ? AND is_active = 1",
            (out.club_id,),
        ).fetchall()
        for row in active_rows:
            fp = row["role_fingerprint"]
            if fp in seen_fps:
                continue
            new_missed = int(row["missed_runs"]) + 1
            if new_missed >= GRACE_MISSED_RUNS:
                first_dt = datetime.fromisoformat(row["first_seen_utc"].replace("Z", "+00:00"))
                days_open = max(0, (run_dt - first_dt).days)
                cur.execute(
                    """
                    UPDATE jobs_history
                    SET missed_runs = ?, is_active = 0, closed_utc = ?, days_open = ?
                    WHERE role_fingerprint = ?
                    """,
                    (new_missed, run_ts, days_open, fp),
                )
                stats["closed_roles"] += 1
            else:
                cur.execute(
                    "UPDATE jobs_history SET missed_runs = ? WHERE role_fingerprint = ?",
                    (new_missed, fp),
                )

    conn.commit()
    return stats


def load_active_direct_opportunities(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    _cutoff_90d = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    _cadence_90d: dict[str, int] = {}
    _total_seen: dict[str, int] = {}
    for _cr in conn.execute(
        "SELECT club_id, COUNT(DISTINCT role_fingerprint) AS tot, "
        "COUNT(DISTINCT CASE WHEN first_seen_utc >= ? OR last_seen_utc >= ? THEN role_fingerprint END) AS c90 "
        "FROM jobs_history GROUP BY club_id",
        (_cutoff_90d, _cutoff_90d),
    ):
        _cadence_90d[_cr[0]] = int(_cr[2] or 0)
        _total_seen[_cr[0]] = int(_cr[1] or 0)
    rows = conn.execute(
        """
        SELECT * FROM jobs_history
        WHERE is_active = 1
        ORDER BY first_seen_utc DESC, club_name ASC
        """
    ).fetchall()

    items: list[dict[str, Any]] = []
    for r in rows:
        rec: dict[str, Any] = {
            "id": r["opportunity_id"],
            "role_fingerprint": r["role_fingerprint"],
            "source_type": "direct_club_scrape",
            "title": r["title"],
            "org": r["club_name"],
            "location": r["city"] or r["continent"],
            "continent": r["continent"],
            "competition": r["competition"],
            "lat": r["lat"],
            "lon": r["lon"],
            "roleTrack": r["role_track"],
            "workMode": r["work_mode"],
            "discipline": r["discipline"],
            "status": "Open Now",
            "deadline": r["deadline"],
            "first_seen_utc": r["first_seen_utc"],
            "days_open": r["days_open"],
            "repost_count": int(r["repost_count"] or 0),
            "is_reposted": bool((r["repost_count"] or 0) > 0),
            "club_hiring_cadence_90d": _cadence_90d.get(r["club_id"], 1),
            "club_total_roles_seen": _total_seen.get(r["club_id"], 1),
            "urgency_tier": (
                "reposted" if (r["repost_count"] or 0) > 0
                else "new_today" if (r["days_open"] or 0) < 1
                else "fresh" if (r["days_open"] or 0) < 7
                else "evergreen" if (r["days_open"] or 0) >= 30
                else "active"
            ),
            "summary": r["summary"] or "",
            "requirements": json.loads(r["requirements_json"] or "[]"),
            "url": r["canonical_url"],
        }
        if r["intern_type"]:
            rec["internType"] = r["intern_type"]
        items.append(rec)
    return items


def export_yearly_parquet(conn: sqlite3.Connection, archive_dir: Path, year: int) -> Path | None:
    try:
        import pandas as pd
    except ImportError:
        return None
    df = pd.read_sql_query("SELECT * FROM jobs_history WHERE iso_year = ?", conn, params=(year,))
    if df.empty:
        return None
    archive_dir.mkdir(parents=True, exist_ok=True)
    out_path = archive_dir / f"{year}.parquet"
    try:
        df.to_parquet(out_path, index=False)
        return out_path
    except Exception:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Single-pass direct club scraper + selective Playwright fallback + confidence auditor."
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY_PATH)
    parser.add_argument("--opportunities", type=Path, default=DEFAULT_OPPORTUNITIES_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_SQLITE_PATH)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV_PATH)
    parser.add_argument("--audit-md", type=Path, default=DEFAULT_AUDIT_MD_PATH)
    parser.add_argument("--league", type=str, default=None)
    parser.add_argument("--club", type=str, default=None)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument(
        "--playwright-fallback",
        action="store_true",
        help="Run selective headless Chromium fallback for AWS WAF (202), 403/429/timeout, and JS SPA clubs.",
    )
    parser.add_argument(
        "--max-playwright",
        type=int,
        default=45,
        help="Safety cap on number of clubs sent to Playwright per run (default: 45).",
    )
    parser.add_argument(
        "--emit-audit",
        action="store_true",
        help="Write data/audit_report.md, data/audit_report.csv, and GITHUB_STEP_SUMMARY from this single pass.",
    )
    parser.add_argument("--no-enrich-jd", action="store_true", help="Skip Stage-2 detail-page JD enrichment for matched roles.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace-curated", action="store_true")
    parser.add_argument("--export-parquet", action="store_true")
    parser.add_argument("--reload-api", type=str, default=None)
    args = parser.parse_args()

    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    leagues_by_id = {lg["league_id"]: lg for lg in registry.get("leagues", [])}
    clubs_by_id = {c["club_id"]: c for c in registry.get("clubs", [])}

    all_clubs = list(registry.get("clubs", []))
    if args.league:
        all_clubs = [c for c in all_clubs if c.get("league_id") == args.league]
    if args.club:
        all_clubs = [c for c in all_clubs if c.get("club_id") == args.club]

    if not all_clubs:
        print("No matching clubs found for the requested filter.", file=sys.stderr)
        sys.exit(1)

    run_dt = utc_now()
    batch_id = run_dt.strftime("%Y%m%dT%H%M%SZ")
    mapped_count = sum(1 for c in all_clubs if c.get("career_url") and c.get("monitor_status") != "needs_verification")
    print(f"[{batch_id}] Starting single-pass direct scrape across {len(all_clubs)} clubs ({mapped_count} mapped)...")

    fetcher = SharedHTTPFetcher(timeout=args.timeout)
    # Pre-warm shared MLS directory once
    shared_urls = {
        c.get("feed_endpoint")
        for c in all_clubs
        if c.get("feed_endpoint")
        and any(p in c["feed_endpoint"].lower() for p in SHARED_TEAMWORK_PATTERNS)
    }
    for url in sorted(shared_urls):
        _teamwork_fetch(url, fetcher, use_cache=True)

    # Pass 1: Fast parallel HTTP/API scrape across all clubs
    outcomes: list[ClubScrapeOutcome] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(scrape_single_club, club, leagues_by_id[club["league_id"]], fetcher): club
            for club in all_clubs
        }
        for fut in concurrent.futures.as_completed(futures):
            outcomes.append(fut.result())

    outcomes.sort(key=lambda o: (o.league_id, o.club_id))

    # Reconcile shared-board 0-posting clubs BEFORE Playwright so we never waste browser time on them
    reconcile_shared_board_zeros(outcomes, clubs_by_id)

    # Pass 2 (Optional): Selective Playwright Chromium fallback for AWS WAF 202 / JS SPAs / blocked clubs only
    if args.playwright_fallback:
        run_selective_playwright_fallback(
            outcomes=outcomes,
            clubs_by_id=clubs_by_id,
            leagues_by_id=leagues_by_id,
            fetcher=fetcher,
            max_clubs=args.max_playwright,
        )

    # Pass 3: Stage-2 Detail-Page JD Enrichment (only the ~33 matched live roles)
    if not args.no_enrich_jd:
        enrich_matched_listings(outcomes, fetcher, max_workers=args.workers)

    # Emit single-pass confidence audit scorecard (works even with --dry-run)
    if args.emit_audit:
        emit_audit_artifacts(outcomes, utc_iso(run_dt), args.audit_csv, args.audit_md)

    classified_by_club: dict[str, list[dict[str, Any]]] = {}
    total_found = 0
    healthy_clubs = 0
    failed_clubs = 0

    for out in outcomes:
        if out.confidence_tier == "SKIP_UNVERIFIED_GAP":
            continue
        club = clubs_by_id[out.club_id]
        league = leagues_by_id[out.league_id]
        if out.error_flag == 0:
            healthy_clubs += 1
            recs = [classify_listing(item, club, league) for item in out.relevant_listings]
            classified_by_club[out.club_id] = recs
            total_found += len(recs)
        else:
            failed_clubs += 1

        club["last_checked_utc"] = utc_iso(run_dt)
        club["last_http_status"] = out.http_status
        if out.error_flag == 0:
            club["consecutive_failures"] = 0
            club["monitor_status"] = "active"
            club.pop("last_error", None)
        else:
            club["consecutive_failures"] = int(club.get("consecutive_failures", 0)) + 1
            club["last_error"] = out.error_message

    print(
        f"Scrape complete: {healthy_clubs}/{mapped_count} mapped clubs healthy | "
        f"{failed_clubs} failed | {total_found} relevant scouting/analysis roles detected."
    )

    for out in outcomes:
        recs = classified_by_club.get(out.club_id, [])
        if recs:
            pw_tag = " [PW]" if out.used_playwright else ""
            print(f"  + [{out.league_id}] {clubs_by_id[out.club_id]['name']}{pw_tag} ({len(recs)}):")
            for r in recs:
                print(f"      - [{r['roleTrack'].upper()} | {r['workMode']} | {r['discipline']}] {r['title']}")

    if args.dry_run:
        print("\n[DRY RUN] No SQLite, registry, or opportunities.json files were modified.")
        return

    conn = init_sqlite(args.db)
    lc_stats = persist_run_to_sqlite(conn, batch_id, run_dt, outcomes, classified_by_club, clubs_by_id)
    direct_active = load_active_direct_opportunities(conn)
    try:
        import jd_intelligence as _jd_intel
        _jd_stats = _jd_intel.enrich_opportunity_records(direct_active, conn=conn, fetch_remote=True)
        print(f"[JD Intelligence] Enriched {_jd_stats['total']} roles (cache={_jd_stats['cache_hits']}, fetched={_jd_stats['fetched']}, high_conf={_jd_stats['high_conf']}, salary={_jd_stats['with_salary']}).")
    except Exception as _jd_err:
        print(f"[JD Intelligence WARN] Non-fatal enrichment skip: {_jd_err}")

    if args.export_parquet:
        pq = export_yearly_parquet(conn, PROJECT_ROOT / "data" / "archive", run_dt.year)
        if pq:
            print(f"Exported yearly archive: {pq}")

    conn.close()
    print(
        f"SQLite lifecycle ({args.db.name}): "
        f"+{lc_stats['new_roles']} new, {lc_stats['updated_active']} active updated, "
        f"{lc_stats['reposted']} reposted, {lc_stats['closed_roles']} closed."
    )

    curated_preserved: list[dict[str, Any]] = []
    if not args.replace_curated and args.opportunities.exists():
        try:
            existing_payload = json.loads(args.opportunities.read_text(encoding="utf-8"))
            existing_list = (
                existing_payload.get("opportunities", [])
                if isinstance(existing_payload, dict)
                else existing_payload
            )
            for item in existing_list:
                if not isinstance(item, dict):
                    continue
                if item.get("source_type") == "direct_club_scrape":
                    continue
                if item.get("source_type") == "ecosystem_tier2":
                    curated_preserved.append(item)
                    continue
                if item.get("status") in ("Ongoing Pathway", "Benchmark / Target") or item.get("continent") in (
                    "South America",
                    "Asia",
                    "Africa",
                ):
                    item.setdefault("source_type", "curated_pathway")
                    curated_preserved.append(item)
        except Exception:
            pass

    merged = direct_active + curated_preserved
    out_payload = {
        "schema_version": "1.2",
        "generated_utc": utc_iso(run_dt),
        "batch_id": batch_id,
        "direct_club_roles": len(direct_active),
        "curated_pathways": len(curated_preserved),
        "opportunities": merged,
    }
    args.opportunities.write_text(json.dumps(out_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.registry.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated {args.opportunities} ({len(direct_active)} direct club roles + {len(curated_preserved)} curated pathways).")
    print(f"Updated health telemetry in {args.registry}.")

    if args.reload_api:
        reload_url = f"{args.reload_api.rstrip('/')}/api/v1/opportunities/reload"
        try:
            if requests is not None:
                r = requests.post(reload_url, timeout=15)
                print(f"FastAPI reload ({reload_url}): HTTP {r.status_code} -> {r.text}")
            else:
                req = urllib.request.Request(reload_url, data=b"", method="POST")
                with urllib.request.urlopen(req, timeout=15) as resp:
                    print(f"FastAPI reload ({reload_url}): HTTP {resp.status} -> {resp.read().decode('utf-8')}")
        except Exception as exc:
            print(f"FastAPI reload skipped/failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
