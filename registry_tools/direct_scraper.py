#!/usr/bin/env python3
"""
Global Football Scouting & Analysis Radar — Direct Club ATS & Multilingual Scraper (v1.5)
=========================================================================================
Reads data/clubs_registry.json (128 clubs, 124 directly mapped across 6 leagues),
extracts live football scouting, video analysis, and data/analytics roles directly
from official club career portals and ATS feeds, logs longitudinal job lifecycles
and scraper health into SQLite (data/scouting_history.db), and updates
data/opportunities.json for global-scouting-map.html and the FastAPI CV matcher.

v1.5 Audit-Hardened Upgrades:
  - EFL iRecruit ASP.NET WebForms pagination: follows both real href Next links
    AND ASP.NET `__doPostBack` form postbacks (`__VIEWSTATE`, `__EVENTTARGET`,
    `__EVENTVALIDATION`) to crawl all ~109 vacancies instead of only page 1 (12).
  - `__NEXT_DATA__` / embedded JSON extraction before stripping `<script>` tags
    (catches Next.js club portals like Birmingham City & Red Bull Jobs).
  - Optional HTTP/2 fallback via `httpx` when `requests` hits an Akamai/TLS read
    timeout (e.g., `careers.fcbayern.com`). Install with: `pip install "httpx[http2]"`.
  - Clean RSS/Atom parsing (silences `XMLParsedAsHTMLWarning`, falls back from
    empty `/feed/` to club HTML `career_url`).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html as html_lib
import json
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
from dataclasses import dataclass, field
from datetime import datetime, timezone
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

HOST_MIN_INTERVAL_SEC: dict[str, float] = {
    "www.teamworkonline.com": 1.15,
    "teamworkonline.com": 1.15,
    "irecruit.efl.com": 0.45,
}

SPRING_AUTUMN_LEAGUES = {"usa_mls", "usa_nwsl", "bra_s1", "jpn_j1", "swe_all"}
GRACE_MISSED_RUNS = 2

# ---------------------------------------------------------------------------
# Title Cleaning & Multilingual EN / DE / NL / FR Classifier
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
}

JOB_DESC_BULLET_START_RE = re.compile(
    r"^(?:produce|maintain|work|ensure|assist|develop|support|provide|deliver|"
    r"contribute|manage|create|collaborate|identify|attend|compile|prepare|"
    r"demonstrate|hold|have|must|ability|experience|knowledge|strong|excellent|"
    r"good|understanding|willingness|commitment|promote|adhere|follow|report|"
    r"submit|record|review|conduct|build|analyse|analyze|monitor|track|liaise|"
    r"communicate|undertake|participate|represent|uphold|complete|use|utilise|utilize)\b",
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
    r"spielanaly\w*|videoanaly\w*|leistungsanaly\w*|gegneranaly\w*|"
    r"kaderplanung|nachwuchsscout\w*|chefscout\w*|sportanaly\w*|spielbeobacht\w*|"
    r"koordinator\*?in\s+scouting|"
    r"video-?analist\w*|wedstrijdanaly\w*|wedstrijdanalist\w*|"
    r"prestatieanalist\w*|jeugdscout\w*|hoofdscout\w*|voetbaldata|"
    r"tegenstanderanaly\w*|data-?analist\w*|"
    r"analyste\s+vid[eé]o|analyse\s+vid[eé]o|analyste\s+(?:de\s+)?performance|"
    r"analyste\s+tactique|cellule\s+de\s+recrutement|recruteur\s+(?:sportif|football|jeunes)|"
    r"d[eé]pistage|analytique\s+sportive|intelligence\s+sportive"
    r")\b",
    re.IGNORECASE,
)

DATA_ROLE_RE = re.compile(
    r"\b("
    r"data\s+scien\w*|data\s+analy\w*|data\s+engineer\w*|"
    r"machine\s+learning|ai\s+engineer|ki[- ]?engineer|"
    r"datenanaly\w*|sport(?:s)?\s+scien\w*\s+intern|"
    r"quantitative\s+analy\w*|research\s+scien\w*|"
    r"stage\s+data|werkstudent\s+(?:ki|ai|data|bi)"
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
    r"billetterie|comptable|accueil|nettoyage|kin[eé]sith[eé]rapeute|"
    r"cookie|privacy\s+policy|terms\s+of\s+use|contact\s+us|sign\s+in|log\s+in"
    r")\b",
    re.IGNORECASE,
)

FOOTBALL_CONTEXT_RE = re.compile(
    r"\b(football|soccer|sporting|first\s+team|academy|player|recruitment|scout|match|tactical|nlz|jeugd|voetbal|fu[sß]ball|spiel)\b",
    re.IGNORECASE,
)

INTERN_RE = re.compile(
    r"\b(intern(?:ship)?|placement|praktik\w*|pflichtpraktik\w*|werkstudent\w*|"
    r"stage|stagiair\w*|sandwich\s+year|student\s+analyst|bsc\s+placement|msc\s+placement)\b",
    re.IGNORECASE,
)
UNPAID_INTERN_RE = re.compile(
    r"\b(unpaid|academic\s+credit|for\s+credit|educational|onbetaald|non\s+r[eé]mun[eé]r[eé]|unbezahlt)\b",
    re.IGNORECASE,
)
VOLUNTEER_RE = re.compile(
    r"\b(volunteer|voluntary|unpaid\s+scout|vrijwillig\w*|ehrenamt\w*|b[eé]n[eé]vole)\b",
    re.IGNORECASE,
)
REMOTE_RE = re.compile(
    r"\b(remote|home[- ]?based|work\s+from\s+home|homeoffice|thuiswerk\w*|t[eé]l[eé]travail)\b",
    re.IGNORECASE,
)
HYBRID_RE = re.compile(
    r"\b(hybrid|hybride|regional\s+(?:academy\s+)?scout|flexible|part[- ]?time|field[- ]?based)\b",
    re.IGNORECASE,
)
DATA_DISCIPLINE_RE = re.compile(
    r"\b(data|scien\w*|analytics|analytique|engineer|machine\s+learning|\bai\b|\bki\b|"
    r"python|sql|quantitative|daten|bi\b|intelligence)\b",
    re.IGNORECASE,
)
VIDEO_DISCIPLINE_RE = re.compile(
    r"\b(video|performance\s+analy|opposition|match\s+analy|tactical\s+analy|"
    r"spielanaly|wedstrijdanaly|prestatieanalist|analyste|tagging|coding|set[- ]?piece)\b",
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
    "French": r"\bfrench\b|\bfran[cç]ais\b|\bd[eé]pistage|\banalyste\s+vid",
}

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
    league_id: str
    continent: str
    ats_provider: str
    endpoint_url: str
    http_status: int | None
    total_scanned: int = 0
    relevant_listings: list[RawListing] = field(default_factory=list)
    error_flag: int = 0
    error_message: str = ""
    duration_ms: int = 0


# ---------------------------------------------------------------------------
# Helpers: Cleaning, Normalization, Relevance, Fingerprinting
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
    t = re.sub(r"\(\s*m\s*[/|*]\s*w\s*[/|*]\s*d\s*\)", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    return t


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

    has_strong = bool(STRONG_POSITIVE_RE.search(t))
    has_data = bool(DATA_ROLE_RE.search(t))
    if not (has_strong or has_data):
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


def classify_listing(
    listing: RawListing, club: dict[str, Any], league: dict[str, Any]
) -> dict[str, Any]:
    clean_title = normalize_job_title(listing.title)
    blob = f"{clean_title} {listing.summary} {listing.location}"

    if INTERN_RE.search(clean_title) or INTERN_RE.search(listing.summary[:250]):
        role_track = "intern"
        intern_type = "unpaid" if UNPAID_INTERN_RE.search(blob) else "paid"
    elif VOLUNTEER_RE.search(clean_title) or VOLUNTEER_RE.search(listing.summary[:250]):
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

    if DATA_DISCIPLINE_RE.search(clean_title):
        discipline = "Data / Quantitative"
    elif VIDEO_DISCIPLINE_RE.search(clean_title):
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
        "summary": clean_text(listing.summary)[:360]
        or f"Direct listing detected on {club['name']}'s official careers portal ({club.get('ats_provider')}).",
        "requirements": reqs[:8],
        "url": listing.url or club.get("career_url"),
    }
    if intern_type:
        record["internType"] = intern_type
    return record


# ---------------------------------------------------------------------------
# Next.js / Embedded JSON Payload Scanner (for React/Next.js club sites)
# ---------------------------------------------------------------------------
def extract_embedded_json_jobs(html_text: str, base_url: str, club_name: str) -> list[RawListing]:
    """Scan <script id='__NEXT_DATA__'> JSON blobs for vacancy titles or structured job nodes."""
    listings: list[RawListing] = []
    if "__NEXT_DATA__" not in html_text:
        return listings

    m = re.search(
        r"<script[^>]*id=[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>",
        html_text,
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return listings

    try:
        payload = json.loads(m.group(1).strip())
    except Exception:
        return listings

    seen_keys: set[str] = set()

    def _walk(node: Any, depth: int = 0) -> None:
        if depth > 18:
            return
        if isinstance(node, dict):
            # Case A: Structured job object ({title/jobTitle/name, url/slug})
            raw_t = node.get("jobTitle") or node.get("vacancyTitle") or node.get("positionTitle")
            if not raw_t and isinstance(node.get("title"), str) and any(k in node for k in ("applyUrl", "location", "department", "closingDate", "salary", "slug", "jobId")):
                raw_t = node.get("title")
            if isinstance(raw_t, str):
                cleaned = normalize_job_title(raw_t)
                if 5 <= len(cleaned) <= 130 and not is_sentence_like_description(cleaned):
                    if is_relevant_football_role(cleaned) or ROLE_NOUN_RE.search(cleaned):
                        k = title_dedup_key(cleaned, club_name)
                        if k and k not in seen_keys:
                            seen_keys.add(k)
                            raw_u = str(node.get("applyUrl") or node.get("url") or node.get("slug") or "")
                            full_u = urllib.parse.urljoin(base_url, raw_u) if raw_u else base_url
                            loc = clean_text(str(node.get("location") or node.get("city") or ""))
                            desc = clean_text(str(node.get("summary") or node.get("description") or node.get("department") or ""))
                            listings.append(RawListing(title=cleaned, url=full_u, summary=desc[:400], location=loc, company=club_name))

            # Case B: Rich-text HTML embedded inside CMS JSON fields (e.g., Contentful/Sanity/Next.js CMS)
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
# Thread-Safe HTTP Client (with Retries, Throttling, Form POST & Optional HTTP/2)
# ---------------------------------------------------------------------------
class SharedHTTPFetcher:
    def __init__(self, timeout: int = 20, retries: int = 2) -> None:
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

    def _throttle_host(self, url: str) -> None:
        host = urllib.parse.urlparse(url).netloc.lower()
        min_gap = HOST_MIN_INTERVAL_SEC.get(host, 0.0)
        if min_gap <= 0:
            return
        with self._host_meta_lock:
            lock = self._host_locks.setdefault(host, threading.Lock())
        with lock:
            last = self._host_last_ts.get(host, 0.0)
            wait = min_gap - (time.monotonic() - last)
            if wait > 0:
                time.sleep(wait)
            self._host_last_ts[host] = time.monotonic()

    def _httpx_http2_fallback(self, url: str) -> tuple[int | None, str, str] | None:
        """If httpx is installed, try an HTTP/2 GET when requests stalls on Akamai/HTTP1.1."""
        if httpx is None:
            return None
        try:
            with httpx.Client(http2=True, follow_redirects=True, timeout=self.timeout, headers=DEFAULT_HEADERS) as client:
                r = client.get(url)
                return r.status_code, r.text, "" if r.is_success else f"HTTP {r.status_code}"
        except Exception:
            try:
                with httpx.Client(http2=False, follow_redirects=True, timeout=self.timeout, headers=DEFAULT_HEADERS) as client:
                    r = client.get(url)
                    return r.status_code, r.text, "" if r.is_success else f"HTTP {r.status_code}"
            except Exception as exc:
                return None, "", f"httpx fallback failed: {exc}"

    def get(self, url: str, use_cache: bool = False) -> tuple[int | None, str, str]:
        if use_cache:
            with self._cache_lock:
                if url in self._get_cache:
                    return self._get_cache[url]

        last_result: tuple[int | None, str, str] = (None, "", "No attempt made")
        for attempt in range(self.retries + 1):
            self._throttle_host(url)
            try:
                if self.session is not None:
                    resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                    last_result = (resp.status_code, resp.text, "" if resp.ok else f"HTTP {resp.status_code}")
                    if resp.ok or resp.status_code in (400, 401, 403, 404):
                        break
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
            except Exception as exc:
                last_result = (None, "", str(exc))

            if attempt < self.retries:
                time.sleep(0.9 * (attempt + 1))

        # On timeout/connection failure, try HTTP/2 fallback if httpx is available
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
            try:
                if self.session is not None:
                    resp = self.session.post(url, json=payload, headers=headers, timeout=self.timeout)
                    last_status = resp.status_code
                    if not resp.ok:
                        last_err = f"HTTP {resp.status_code}"
                        if resp.status_code in (400, 401, 403, 404):
                            return resp.status_code, None, last_err
                    else:
                        return resp.status_code, resp.json(), ""
                else:
                    data_bytes = json.dumps(payload).encode("utf-8")
                    req = urllib.request.Request(url, data=data_bytes, headers=headers, method="POST")
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        return int(resp.status), json.loads(resp.read().decode("utf-8")), ""
            except urllib.error.HTTPError as exc:
                return int(exc.code), None, f"HTTP {exc.code}"
            except Exception as exc:
                last_err = str(exc)
            if attempt < self.retries:
                time.sleep(0.8 * (attempt + 1))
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
    limit = 20
    last_status: int | None = None

    for _ in range(10):
        payload = {"appliedFacets": {}, "limit": limit, "offset": offset, "searchText": ""}
        status, data, err = fetcher.post_json(endpoint, payload)
        last_status = status
        if err or not isinstance(data, dict):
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
                job_url = f"{base}/jobs/{jid}" if jid else base
                if title:
                    listings.append(RawListing(title=title, url=job_url, summary=desc[:450], location=loc, company=club["name"]))
        if listings:
            return status, listings, ""

    return adapter_multilingual_html(club, fetcher)


def adapter_redbull_jobs(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    api_url = "https://jobs.redbull.com/api/search?locale=de&searchText=Leipzig&pageSize=50"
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
                    job_url = urllib.parse.urljoin("https://jobs.redbull.com/de/", slug) if slug else club["career_url"]
                    loc = clean_text(str(row.get("location") or row.get("city") or "Leipzig"))
                    org = clean_text(str(row.get("company") or row.get("department") or "RB Leipzig"))
                    if title:
                        listings.append(RawListing(title=title, url=job_url, summary=f"{org} {loc}", location=loc, company=org))
            if listings:
                return status, listings, ""
        except Exception:
            pass

    return adapter_multilingual_html(club, fetcher)


def adapter_teamwork_online(club: dict[str, Any], fetcher: SharedHTTPFetcher) -> tuple[int | None, list[RawListing], str]:
    endpoint = club.get("feed_endpoint") or club["career_url"]
    use_cache = "mls-league-office-soccer-united-marketing" in endpoint
    status, text, err = fetcher.get(endpoint, use_cache=use_cache)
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
    """
    Parse vacancy cards on one EFL iRecruit page AND detect the 'Next' pagination target:
      returns (new_listings, next_href_or_None, postback_target_arg_or_None)
    """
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

        # Detect pagination "Next" button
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

    # Also check <input type="submit" value="Next" name="..."> ASP.NET pager buttons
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
    """
    Crawl all pages of EFL iRecruit ONCE per run and cache across all 11 EFL clubs.
    Follows direct pagination hrefs OR ASP.NET WebForms `__doPostBack` form submissions.
    """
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

        for _ in range(12):  # Cap at 12 pages (~144 vacancies)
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
            # Atom <entry> support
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
            # Valid XML feed with 0 items: fall back to the club's HTML career_url if different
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

    # 1. Extract structured JobPosting JSON-LD AND Next.js __NEXT_DATA__ BEFORE stripping scripts
    json_ld, anchors, headings, list_items = _extract_dom_elements(text)
    listings: list[RawListing] = parse_json_ld_blocks(json_ld, endpoint)
    listings.extend(extract_embedded_json_jobs(text, endpoint, club["name"]))
    seen_keys: set[str] = {title_dedup_key(x.title, club["name"]) for x in listings}

    for href, title, ctx in anchors:
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        cleaned = normalize_job_title(title)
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
    }
    for alias in aliases.get(club["club_id"], ()):
        needles.add(alias)

    filtered: list[RawListing] = []
    for item in listings:
        haystack = f"{item.company} {item.title} {item.summary} {item.url}".lower()
        if any(n in haystack for n in needles):
            filtered.append(item)
    return filtered


def scrape_single_club(
    club: dict[str, Any], league: dict[str, Any], fetcher: SharedHTTPFetcher
) -> ClubScrapeOutcome:
    provider = club.get("ats_provider", "unknown")
    endpoint = club.get("feed_endpoint") or club.get("career_url") or ""
    t0 = time.perf_counter()

    if not endpoint or club.get("monitor_status") == "needs_verification":
        return ClubScrapeOutcome(
            club_id=club["club_id"],
            league_id=league["league_id"],
            continent=league.get("continent", "Europe"),
            ats_provider=provider,
            endpoint_url=endpoint,
            http_status=None,
            error_flag=0,
            error_message="Skipped (needs_verification)",
        )

    try:
        if provider == "teamtailor":
            status, raw_list, err = adapter_teamtailor_rss(club, fetcher)
        elif provider == "workday":
            status, raw_list, err = adapter_workday_cxs(club, fetcher)
        elif provider == "pinpoint":
            status, raw_list, err = adapter_pinpoint_json(club, fetcher)
        elif provider == "hibob":
            status, raw_list, err = adapter_hibob_json(club, fetcher)
        elif provider == "redbull_jobs":
            status, raw_list, err = adapter_redbull_jobs(club, fetcher)
        elif provider == "teamwork_online":
            status, raw_list, err = adapter_teamwork_online(club, fetcher)
        elif provider == "efl_irecruit":
            status, raw_list, err = adapter_efl_irecruit(club, fetcher)
        elif provider == "paylocity":
            status, raw_list, err = adapter_paylocity(club, fetcher)
        elif provider == "club_news_feed":
            status, raw_list, err = adapter_rss_or_html(club, fetcher)
        else:
            status, raw_list, err = adapter_multilingual_html(club, fetcher)
    except Exception as exc:
        status, raw_list, err = None, [], f"Adapter exception: {exc}"

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    if err or status is None or not (200 <= status < 400):
        return ClubScrapeOutcome(
            club_id=club["club_id"],
            league_id=league["league_id"],
            continent=league.get("continent", "Europe"),
            ats_provider=provider,
            endpoint_url=endpoint,
            http_status=status,
            total_scanned=len(raw_list),
            relevant_listings=[],
            error_flag=1,
            error_message=err or f"HTTP {status}",
            duration_ms=elapsed_ms,
        )

    club_scoped = apply_company_filter(raw_list, club)
    dedup_keys: set[str] = set()
    relevant: list[RawListing] = []
    for item in club_scoped:
        clean_t = normalize_job_title(item.title)
        if not is_relevant_football_role(clean_t, item.summary):
            continue
        k = title_dedup_key(clean_t, club["name"])
        if not k or k in dedup_keys:
            continue
        dedup_keys.add(k)
        item.title = clean_t
        relevant.append(item)

    return ClubScrapeOutcome(
        club_id=club["club_id"],
        league_id=league["league_id"],
        continent=league.get("continent", "Europe"),
        ats_provider=provider,
        endpoint_url=endpoint,
        http_status=status,
        total_scanned=len(club_scoped),
        relevant_listings=relevant,
        error_flag=0,
        error_message="",
        duration_ms=elapsed_ms,
    )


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

        if out.error_flag != 0:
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
        description="Scrape direct club career pages & ATS feeds into SQLite + opportunities.json."
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY_PATH)
    parser.add_argument("--opportunities", type=Path, default=DEFAULT_OPPORTUNITIES_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_SQLITE_PATH)
    parser.add_argument("--league", type=str, default=None)
    parser.add_argument("--club", type=str, default=None)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace-curated", action="store_true")
    parser.add_argument("--export-parquet", action="store_true")
    parser.add_argument("--reload-api", type=str, default=None)
    args = parser.parse_args()

    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    leagues_by_id = {lg["league_id"]: lg for lg in registry.get("leagues", [])}
    clubs_by_id = {c["club_id"]: c for c in registry.get("clubs", [])}

    target_clubs = [
        c
        for c in registry.get("clubs", [])
        if c.get("career_url") and c.get("monitor_status") != "needs_verification"
    ]
    if args.league:
        target_clubs = [c for c in target_clubs if c.get("league_id") == args.league]
    if args.club:
        target_clubs = [c for c in target_clubs if c.get("club_id") == args.club]

    if not target_clubs:
        print("No matching mapped clubs found for the requested filter.", file=sys.stderr)
        sys.exit(1)

    run_dt = utc_now()
    batch_id = run_dt.strftime("%Y%m%dT%H%M%SZ")
    print(f"[{batch_id}] Starting direct club scrape across {len(target_clubs)} mapped clubs...")

    fetcher = SharedHTTPFetcher(timeout=args.timeout)
    shared_urls = {
        c.get("feed_endpoint")
        for c in target_clubs
        if c.get("ats_provider") == "teamwork_online"
        and c.get("feed_endpoint")
        and "mls-league-office-soccer-united-marketing" in c["feed_endpoint"]
    }
    for url in shared_urls:
        fetcher.get(url, use_cache=True)

    outcomes: list[ClubScrapeOutcome] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(scrape_single_club, club, leagues_by_id[club["league_id"]], fetcher): club
            for club in target_clubs
        }
        for fut in concurrent.futures.as_completed(futures):
            outcomes.append(fut.result())

    outcomes.sort(key=lambda o: (o.league_id, o.club_id))

    classified_by_club: dict[str, list[dict[str, Any]]] = {}
    total_found = 0
    healthy_clubs = 0
    failed_clubs = 0

    for out in outcomes:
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
        f"Scrape complete: {healthy_clubs}/{len(outcomes)} clubs healthy | "
        f"{failed_clubs} failed | {total_found} relevant scouting/analysis roles detected."
    )

    for out in outcomes:
        recs = classified_by_club.get(out.club_id, [])
        if recs:
            print(f"  + [{out.league_id}] {clubs_by_id[out.club_id]['name']} ({len(recs)}):")
            for r in recs:
                print(f"      - [{r['roleTrack'].upper()} | {r['workMode']} | {r['discipline']}] {r['title']}")

    if args.dry_run:
        print("\n[DRY RUN] No files or SQLite records were modified.")
        return

    conn = init_sqlite(args.db)
    lc_stats = persist_run_to_sqlite(conn, batch_id, run_dt, outcomes, classified_by_club, clubs_by_id)
    direct_active = load_active_direct_opportunities(conn)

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
