#!/usr/bin/env python3
"""
Global Scouting Radar -- Structured JD Intelligence & SQLite Cache Engine
=========================================================================
Fetches (and caches in `data/scouting_history.db` -> `job_jd_enrichment`) full
cleaned Job Description bodies for active scouting/analytics roles, then runs
deterministic structured extraction across 5 suitability dimensions:
  1. Tools & Tech Stack (required vs nice-to-have, football + data/ML tools)
  2. Languages (required vs preferred, English + major European/global terms)
  3. Badges, Licenses & Hard Logistics (FA Talent ID, UEFA, PFSA, DBS, Driving)
  4. Explicit Salary & Compensation (ranges, currencies, hourly/match-fee/annual)
  5. Visa & Work Authorization Friction + Data Confidence & Provenance

Usage (standalone):
  python registry_tools/jd_intelligence.py --enrich-live
  python registry_tools/jd_intelligence.py --enrich-live --no-fetch
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    from bs4 import BeautifulSoup  # type: ignore
except ImportError:
    BeautifulSoup = None

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "scouting_history.db"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# ---------------------------------------------------------------------------
# 1. Lexicons & Extraction Patterns (100% ASCII source via \uXXXX escapes)
# ---------------------------------------------------------------------------

TOOL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # Football Scouting, Video & Tracking Platforms
    ("Wyscout", re.compile(r"\bwyscout\b", re.I)),
    ("Hudl", re.compile(r"\bhudl\b", re.I)),
    ("Sportscode", re.compile(r"\bsports\s?code\b", re.I)),
    ("StatsBomb", re.compile(r"\bstatsbomb\b", re.I)),
    ("Opta / Stats Perform", re.compile(r"\b(?:opta|stats\s?perform)\b", re.I)),
    ("SkillCorner", re.compile(r"\bskillcorner\b", re.I)),
    ("Second Spectrum", re.compile(r"\bsecond\s+spectrum\b", re.I)),
    ("Impect", re.compile(r"\bimpect\b", re.I)),
    ("Catapult", re.compile(r"\bcatapult\b", re.I)),
    ("TransferRoom", re.compile(r"\btransferroom\b", re.I)),
    ("InStat", re.compile(r"\binstat\b", re.I)),
    ("CoachPaint", re.compile(r"\bcoachpaint\b", re.I)),
    ("ChyronHego / TRACAB", re.compile(r"\b(?:chyronhego|tracab)\b", re.I)),
    ("Metrica Sports", re.compile(r"\bmetrica(?:\s+sports)?\b", re.I)),
    ("SBG / Focus", re.compile(r"\b(?:sbg\s+sports|matchtracker)\b", re.I)),
    ("Scout7 / ISF", re.compile(r"\bscout7\b", re.I)),
    ("Smarterscout", re.compile(r"\bsmarterscout\b", re.I)),
    # Programming, ML & Data Engineering
    ("Python", re.compile(r"\bpython\b", re.I)),
    ("SQL", re.compile(r"\b(?:sql|postgresql|postgres|mysql|bigquery|snowflake|sqlite)\b", re.I)),
    ("PyTorch", re.compile(r"\bpytorch\b", re.I)),
    ("TensorFlow", re.compile(r"\btensorflow\b", re.I)),
    ("scikit-learn", re.compile(r"\b(?:scikit[\s-]?learn|sklearn)\b", re.I)),
    ("Pandas", re.compile(r"\bpandas\b", re.I)),
    ("Spark", re.compile(r"\b(?:pyspark|apache\s+spark)\b", re.I)),
    ("dbt", re.compile(r"\bdbt\b", re.I)),
    ("Git", re.compile(r"\b(?:git|github|gitlab)\b", re.I)),
    ("Docker", re.compile(r"\bdocker\b", re.I)),
    ("AWS", re.compile(r"\b(?:aws|amazon\s+web\s+services)\b", re.I)),
    ("GCP", re.compile(r"\b(?:gcp|google\s+cloud)\b", re.I)),
    ("Azure", re.compile(r"\bazure\b", re.I)),
    # BI & Visualization
    ("Power BI", re.compile(r"\bpower\s?bi\b", re.I)),
    ("Tableau", re.compile(r"\btableau\b", re.I)),
    ("Looker", re.compile(r"\blooker(?:\s+studio)?\b", re.I)),
    ("Excel", re.compile(r"\b(?:microsoft\s+excel|ms\s+excel|excel)\b", re.I)),
    ("Computer Vision", re.compile(r"\bcomputer\s+vision\b", re.I)),
    ("Tracking Data", re.compile(r"\b(?:tracking\s+data|optical\s+tracking|spatio[\s-]?temporal)\b", re.I)),
]

# Context-guarded pattern for standalone "R" language (avoids R&D, R.S.C., etc.)
R_LANG_STRICT = re.compile(
    r"(?:\b(?:rstudio|r\s+programming|r\s+language|shiny|tidyverse|ggplot)\b"
    r"|\b(?:python|sql|matlab|sas|stata|power\s?bi|tableau|excel|spark|pytorch)\s*(?:,|/|and|or)\s*R\b"
    r"|\bR\s*(?:,|/|and|or)\s*(?:python|sql|matlab|sas|stata|power\s?bi|tableau|excel|spark|pytorch)\b)",
    re.I,
)

LANGUAGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("English", re.compile(r"\b(?:english|englisch|anglais|ingles|ingl[e\u00ea]s|engels)\b", re.I)),
    ("Spanish", re.compile(r"\b(?:spanish|espa[n\u00f1]ol|castellano|spanisch|espagnol)\b", re.I)),
    ("German", re.compile(r"\b(?:german|deutsch|allemand|alem[a\u00e1]n)\b", re.I)),
    ("French", re.compile(r"\b(?:french|fran[c\u00e7]ais|franz[o\u00f6]sisch|franc[e\u00ea]s)\b", re.I)),
    ("Italian", re.compile(r"\b(?:italian|italiano|italienisch|italien)\b", re.I)),
    ("Portuguese", re.compile(r"\b(?:portuguese|portugu[e\u00ea]s|portugais|portugiesisch)\b", re.I)),
    ("Dutch", re.compile(r"\b(?:dutch|nederlands|niederl[a\u00e4]ndisch|flemish|vlaams)\b", re.I)),
    ("Swedish", re.compile(r"\b(?:swedish|svenska)\b", re.I)),
    ("Danish", re.compile(r"\b(?:danish|dansk)\b", re.I)),
    ("Norwegian", re.compile(r"\b(?:norwegian|norsk)\b", re.I)),
    ("Japanese", re.compile(r"\b(?:japanese|nihongo)\b", re.I)),
    ("Arabic", re.compile(r"\b(?:arabic|arabisch)\b", re.I)),
    ("Turkish", re.compile(r"\b(?:turkish|t[u\u00fc]rkisch|t[u\u00fc]rk[c\u00e7]e)\b", re.I)),
    ("Polish", re.compile(r"\b(?:polish|polski)\b", re.I)),
]

BADGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("FA Talent ID L4", re.compile(r"\bfa\s+talent\s+(?:id|identification)\s*(?:level\s*4|l4)\b", re.I)),
    ("FA Talent ID L3", re.compile(r"\bfa\s+talent\s+(?:id|identification)\s*(?:level\s*3|l3)\b", re.I)),
    ("FA Talent ID L2", re.compile(r"\bfa\s+talent\s+(?:id|identification)\s*(?:level\s*2|l2)\b", re.I)),
    ("FA Talent ID L1", re.compile(r"\bfa\s+talent\s+(?:id|identification)\s*(?:level\s*1|l1)\b", re.I)),
    ("FA Talent ID", re.compile(r"\bfa\s+(?:level\s*[1-4]\s+in\s+)?talent\s+(?:id|identification)\b", re.I)),
    ("PFSA Scouting", re.compile(r"\bpfsa\b", re.I)),
    ("IPSO Scouting", re.compile(r"\bipso\b", re.I)),
    ("UEFA Pro", re.compile(r"\buefa\s+pro\b", re.I)),
    ("UEFA A", re.compile(r"\buefa\s+a\s*(?:licen[cs]e|diploma)?\b", re.I)),
    ("UEFA B", re.compile(r"\buefa\s+b\s*(?:licen[cs]e|diploma)?\b", re.I)),
    ("UEFA C", re.compile(r"\buefa\s+c\s*(?:licen[cs]e|diploma)?\b", re.I)),
    ("FA Coaching", re.compile(r"\bfa\s+(?:level\s*[1-3]|coaching)\s*(?:licen[cs]e|qualification|badge)?\b", re.I)),
    ("BASES / UKSCA", re.compile(r"\b(?:bases|uksca)\b", re.I)),
    ("ISPAS", re.compile(r"\bispas\b", re.I)),
]

DEGREE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PhD", re.compile(r"\b(?:ph\.?d\.?|doctorate)\b", re.I)),
    ("MSc / Master's", re.compile(r"\b(?:m\.?sc\.?|master'?s\s+degree|postgraduate\s+degree)\b", re.I)),
    ("BSc / Bachelor's", re.compile(r"\b(?:b\.?sc\.?|bachelor'?s\s+degree|undergraduate\s+degree|degree\s+in\s+(?:computer|data|math|stat|sport))\b", re.I)),
]

DRIVING_RE = re.compile(
    r"\b(?:full\s+(?:clean\s+)?(?:uk\s+)?driving\s+licen[cs]e|driver'?s\s+licen[cs]e|"
    r"own\s+(?:transport|vehicle|car)|access\s+to\s+a\s+(?:car|vehicle)|f[u\u00fc]hrerschein|rijbewijs|permis\s+b)\b",
    re.I,
)

DBS_SAFEGUARDING_RE = re.compile(
    r"\b(?:enhanced\s+dbs|dbs\s+check|disclosure\s+and\s+barring|safeguarding\s+children|"
    r"pvg\s+(?:scheme|check)|working\s+with\s+children\s+check|erweitertes\s+f[u\u00fc]hrungszeugnis|vog)\b",
    re.I,
)

VISA_NO_SPONSOR_RE = re.compile(
    r"(?:unable\s+to\s+(?:provide|offer)\s+(?:visa\s+)?sponsorship|"
    r"cannot\s+(?:provide|offer)\s+(?:visa\s+)?sponsorship|"
    r"do(?:es)?\s+not\s+(?:provide|offer)\s+(?:visa\s+)?sponsorship|"
    r"no\s+(?:visa\s+)?sponsorship\s+(?:is\s+)?available|"
    r"not\s+eligible\s+for\s+(?:visa\s+)?sponsorship|"
    r"without\s+(?:the\s+need\s+for\s+)?(?:visa\s+)?sponsorship|"
    r"will\s+not\s+sponsor)",
    re.I,
)

VISA_SPONSOR_OK_RE = re.compile(
    r"(?:visa\s+sponsorship\s+(?:is\s+)?(?:available|provided|offered|supported)|"
    r"(?:we\s+)?(?:can|will)\s+(?:provide|offer)\s+(?:visa\s+)?sponsorship|"
    r"skilled\s+worker\s+visa\s+sponsorship|"
    r"relocation\s+(?:and\s+visa\s+)?(?:package|support|assistance)\s+(?:available|provided))",
    re.I,
)

VISA_RTW_REQUIRED_RE = re.compile(
    r"(?:must\s+(?:already\s+)?(?:have|hold|possess)\s+(?:the\s+)?(?:legal\s+)?right\s+to\s+work|"
    r"eligible\s+to\s+work\s+in\s+(?:the\s+)?(?:uk|united\s+kingdom|us|united\s+states|eu|european\s+union|canada|germany|france|netherlands)|"
    r"legally\s+authori[sz]ed\s+to\s+work\s+in|"
    r"valid\s+(?:eu\s+|uk\s+)?work\s+permit\s+(?:is\s+)?required|"
    r"arbeitserlaubnis\s+erforderlich)",
    re.I,
)

CURRENCY_MAP = {
    "\u00a3": "GBP", "gbp": "GBP",
    "\u20ac": "EUR", "eur": "EUR",
    "$": "USD", "usd": "USD",
    "chf": "CHF", "cad": "CAD", "aud": "AUD",
    "sek": "SEK", "dkk": "DKK", "nok": "NOK",
}

SALARY_RANGE_RE = re.compile(
    r"(?P<cur1>\u00a3|\u20ac|\$|GBP|EUR|USD|CHF|CAD|AUD)\s*"
    r"(?P<lo>\d{1,3}(?:[,\.\s]\s*\d{3})+|\d{2,6}(?:\.\d{1,2})?)\s*(?P<k1>[kK])?"
    r"(?:\s*(?:-|\u2013|\u2014|to)\s*"
    r"(?P<cur2>\u00a3|\u20ac|\$|GBP|EUR|USD|CHF|CAD|AUD)?\s*"
    r"(?P<hi>\d{1,3}(?:[,\.\s]\s*\d{3})+|\d{2,6}(?:\.\d{1,2})?)\s*(?P<k2>[kK])?)?"
    r"(?:\s*(?:/|per\s+)?(?P<unit>year|yr|annum|pa|p\.a\.|annually|month|mo|monthly|hour|hr|hourly|day|daily|match|game|report))?",
    re.I,
)

NICE_TO_HAVE_SPLIT_RE = re.compile(
    r"(?i)(?:desirable|nice\s+to\s+have|preferred\s+(?:experience|qualifications|skills)|"
    r"bonus\s+points|advantageous|w[u\u00fc]nschenswert|un\s+plus)"
)
PREF_CONTEXT_RE = re.compile(
    r"\b(?:preferred|desirable|advantage|bonus|plus|nice\s+to\s+have|ideal(?:ly)?|w[u\u00fc]nschenswert)\b",
    re.I,
)
REQ_CONTEXT_RE = re.compile(
    r"\b(?:fluent|fluency|native|proficient|required|essential|must|mandatory|verhandlungssicher|flie[s\u00df]end|courant|vloeiend)\b",
    re.I,
)
VOLUNTEER_RE = re.compile(r"\b(?:volunteer|unpaid|expenses\s+only|vrijwillig|ehrenamt)\b", re.I)
INTERN_RE = re.compile(r"\b(?:intern(?:ship)?|placement|werkstudent|stagiaire|stage\b|educational\s+internship)\b", re.I)
CASUAL_RE = re.compile(r"\b(?:casual|part[\s-]?time|per\s+match|per\s+game|per\s+report|match\s+fee|zero[\s-]?hour)\b", re.I)


# ---------------------------------------------------------------------------
# 2. HTML Cleaning & Detail Page Fetching
# ---------------------------------------------------------------------------


def clean_html_to_text(raw_html: str) -> str:
    if not raw_html:
        return ""
    if BeautifulSoup is not None:
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "iframe"]):
            tag.decompose()
        main = soup.find("main") or soup.find("article") or soup.body or soup
        text = main.get_text("\n", strip=True)
    else:
        cleaned = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", raw_html)
        cleaned = re.sub(r"(?i)<(?:br|/p|/div|/li|/h[1-6])[^>]*>", "\n", cleaned)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        text = html.unescape(cleaned)

    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)[:25000]


def fetch_jd_body(url: str, timeout: int = 12) -> tuple[str, int]:
    if not url or not url.startswith(("http://", "https://")):
        return "", 0
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200) or 200)
            ct = (resp.headers.get("Content-Type") or "").lower()
            raw_bytes = resp.read(1_500_000)
            decoded = raw_bytes.decode("utf-8", errors="replace")
            if "application/json" in ct:
                try:
                    data = json.loads(decoded)
                    if isinstance(data, dict):
                        body = data.get("content") or data.get("description") or data.get("jobDescription") or ""
                        if isinstance(body, str) and body:
                            return clean_html_to_text(html.unescape(body)), status
                except Exception:
                    pass
            return clean_html_to_text(decoded), status
    except urllib.error.HTTPError as exc:
        return "", int(exc.code)
    except Exception:
        return "", 0


# ---------------------------------------------------------------------------
# 3. Deterministic 5-Domain Structured Extraction
# ---------------------------------------------------------------------------


def _parse_money_num(raw_num: str, has_k: bool) -> float | None:
    cleaned = re.sub(r"\s+", "", raw_num)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        cleaned = cleaned.replace(".", "")
    else:
        cleaned = cleaned.replace(",", "")
    try:
        val = float(cleaned)
    except ValueError:
        return None
    if has_k:
        val *= 1000.0
    return val


def _extract_salary(title: str, text: str) -> dict[str, Any]:
    combined = f"{title}\n{text}"
    best: dict[str, Any] | None = None

    for m in SALARY_RANGE_RE.finditer(combined):
        cur_tok = (m.group("cur1") or "").lower()
        currency = CURRENCY_MAP.get(cur_tok)
        if not currency:
            continue

        lo = _parse_money_num(m.group("lo"), bool(m.group("k1")))
        hi = _parse_money_num(m.group("hi"), bool(m.group("k2"))) if m.group("hi") else lo
        if lo is None or hi is None:
            continue
        if lo > hi:
            lo, hi = hi, lo

        unit_raw = (m.group("unit") or "").lower()
        after_ctx = combined[m.end() : m.end() + 36].lower()
        before_ctx = combined[max(0, m.start() - 45) : m.start()].lower()

        if re.search(r"\b(?:million|billion|mn|bn|funding|revenue|turnover|budget|transfer|grant)\b", before_ctx + " " + after_ctx):
            continue

        period = "annual"
        if unit_raw in {"hour", "hr", "hourly"} or re.search(r"\b(?:per\s+hour|hourly|/hr|/h)\b", after_ctx):
            period = "hourly"
        elif unit_raw in {"month", "mo", "monthly"} or re.search(r"\b(?:per\s+month|monthly|/mo)\b", after_ctx):
            period = "monthly"
        elif unit_raw in {"day", "daily"} or re.search(r"\b(?:per\s+day|daily|/day)\b", after_ctx):
            period = "daily"
        elif unit_raw in {"match", "game", "report"} or re.search(r"\b(?:per\s+(?:match|game|report))\b", after_ctx):
            period = "per_match"
        elif unit_raw in {"year", "yr", "annum", "pa", "p.a.", "annually"} or re.search(r"\b(?:per\s+year|per\s+annum|annually|p\.a\.)\b", after_ctx):
            period = "annual"
        else:
            if lo < 100 and re.search(r"\b(?:match|game|report|scout)\b", before_ctx + " " + after_ctx):
                period = "per_match"
            elif 8 <= lo <= 120 and re.search(r"\b(?:hour|wage|rate)\b", before_ctx + " " + after_ctx):
                period = "hourly"
            elif lo < 12000:
                continue

        if period == "annual" and not (10_000 <= lo <= 600_000 and hi <= 800_000):
            continue
        if period == "monthly" and not (400 <= lo <= 40_000):
            continue
        if period == "hourly" and not (8 <= lo <= 250):
            continue
        if period == "daily" and not (60 <= lo <= 2500):
            continue
        if period == "per_match" and not (10 <= lo <= 500):
            continue

        mult = {"annual": 1.0, "monthly": 12.0, "hourly": 2080.0, "daily": 240.0}.get(period)
        ann_lo = int(round(lo * mult)) if mult else None
        ann_hi = int(round(hi * mult)) if mult else None

        cand = {
            "salary_min": int(round(lo)) if lo == int(lo) else round(lo, 2),
            "salary_max": int(round(hi)) if hi == int(hi) else round(hi, 2),
            "salary_currency": currency,
            "salary_period": period,
            "salary_annual_min": ann_lo,
            "salary_annual_max": ann_hi,
            "salary_raw": re.sub(r"\s+", " ", m.group(0)).strip(),
            "comp_signal": "match_fee" if period == "per_match" else "explicit_salary",
        }
        if best is None or (cand["salary_min"] != cand["salary_max"] and best["salary_min"] == best["salary_max"]):
            best = cand
            if period == "annual" and cand["salary_min"] != cand["salary_max"]:
                break

    if best:
        return best

    comp_signal = "unlisted"
    if VOLUNTEER_RE.search(combined):
        comp_signal = "volunteer_unpaid"
    elif INTERN_RE.search(combined):
        comp_signal = "intern_or_stipend"
    elif CASUAL_RE.search(combined):
        comp_signal = "casual_part_time"
    elif re.search(r"\bcompetitive\s+(?:salary|package|remuneration)\b", combined, re.I):
        comp_signal = "competitive_unlisted"

    return {
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
        "salary_annual_min": None,
        "salary_annual_max": None,
        "salary_raw": None,
        "comp_signal": comp_signal,
    }


def _extract_tools(text: str) -> tuple[list[str], list[str], list[str]]:
    split_m = NICE_TO_HAVE_SPLIT_RE.search(text)
    req_section = text[: split_m.start()] if split_m else text
    nice_section = text[split_m.start() :] if split_m else ""

    req_tools: list[str] = []
    nice_tools: list[str] = []

    def _check(label: str, pattern: re.Pattern[str]) -> None:
        in_req = bool(pattern.search(req_section))
        in_nice = bool(nice_section and pattern.search(nice_section))
        if in_req:
            req_tools.append(label)
        elif in_nice:
            nice_tools.append(label)

    for label, pat in TOOL_PATTERNS:
        _check(label, pat)
    _check("R", R_LANG_STRICT)

    all_tools = list(dict.fromkeys(req_tools + nice_tools))
    return req_tools, nice_tools, all_tools


def _extract_languages(text: str) -> tuple[list[str], list[str]]:
    req_langs: list[str] = []
    pref_langs: list[str] = []

    for lang, pat in LANGUAGE_PATTERNS:
        matches = list(pat.finditer(text))
        if not matches:
            continue
        is_req = False
        is_pref = False
        for m in matches:
            win = text[max(0, m.start() - 75) : min(len(text), m.end() + 75)]
            if PREF_CONTEXT_RE.search(win) and not REQ_CONTEXT_RE.search(win):
                is_pref = True
            elif REQ_CONTEXT_RE.search(win):
                is_req = True
            else:
                if re.search(r"\b(?:language|sprache|langue|speak|spoken|written|communication)\b", win, re.I):
                    is_req = True
        if is_req:
            req_langs.append(lang)
        elif is_pref:
            pref_langs.append(lang)

    return req_langs, pref_langs


def _extract_visa_friction(title: str, text: str, comp_signal: str) -> dict[str, Any]:
    combined = f"{title}\n{text}"
    signals: list[str] = []

    m_no = VISA_NO_SPONSOR_RE.search(combined)
    m_ok = VISA_SPONSOR_OK_RE.search(combined)
    m_rtw = VISA_RTW_REQUIRED_RE.search(combined)

    if m_no:
        signals.append(m_no.group(0).strip())
    if m_ok:
        signals.append(m_ok.group(0).strip())
    if m_rtw:
        signals.append(m_rtw.group(0).strip())

    if m_no:
        friction = "no_sponsorship"
        stated = True
    elif m_ok:
        friction = "sponsorship_available"
        stated = True
    elif m_rtw:
        friction = "right_to_work_required"
        stated = True
    elif comp_signal in {"volunteer_unpaid", "casual_part_time"}:
        friction = "local_only_likely"
        stated = False
    else:
        friction = "unspecified"
        stated = False

    return {
        "visa_friction": friction,
        "visa_sponsorship_stated": stated,
        "visa_signals": signals[:3],
    }


def extract_structured_jd(
    title: str,
    text: str,
    *,
    org: str = "",
    country: str = "",
    jd_source: str = "detail_page",
) -> dict[str, Any]:
    clean_text = (text or "").strip()
    combined = f"{title}\n{clean_text}"

    req_tools, nice_tools, all_tools = _extract_tools(combined)
    req_langs, pref_langs = _extract_languages(combined)

    badges = [lbl for lbl, pat in BADGE_PATTERNS if pat.search(combined)]
    if any(b.startswith("FA Talent ID L") for b in badges) and "FA Talent ID" in badges:
        badges.remove("FA Talent ID")

    degrees = [lbl for lbl, pat in DEGREE_PATTERNS if pat.search(combined)]
    driving_required = bool(DRIVING_RE.search(combined))
    dbs_required = bool(DBS_SAFEGUARDING_RE.search(combined))

    salary_info = _extract_salary(title, clean_text)
    visa_info = _extract_visa_friction(title, clean_text, salary_info["comp_signal"])

    signal_families = sum([
        1 if all_tools else 0,
        1 if (req_langs or pref_langs) else 0,
        1 if (badges or degrees or driving_required or dbs_required) else 0,
        1 if salary_info["salary_min"] is not None else 0,
        1 if visa_info["visa_sponsorship_stated"] else 0,
    ])

    char_len = len(clean_text)
    if char_len >= 600 and signal_families >= 2:
        confidence = "high"
    elif char_len >= 200 or signal_families >= 1:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "tools_required": req_tools,
        "tools_nice_to_have": nice_tools,
        "tools_all": all_tools,
        "languages_required": req_langs,
        "languages_preferred": pref_langs,
        "badges_required": badges,
        "degrees_mentioned": degrees,
        "driving_required": driving_required,
        "safeguarding_dbs_required": dbs_required,
        **salary_info,
        **visa_info,
        "jd_confidence": confidence,
        "jd_char_count": char_len,
        "jd_signal_families": signal_families,
        "jd_source": jd_source,
    }


# ---------------------------------------------------------------------------
# 4. SQLite Companion Cache (`job_jd_enrichment`) & Live Feed Enrichment
# ---------------------------------------------------------------------------


def ensure_jd_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS job_jd_enrichment (
            opp_key TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            org TEXT,
            title TEXT,
            jd_text TEXT,
            jd_hash TEXT,
            jd_char_count INTEGER DEFAULT 0,
            http_status INTEGER DEFAULT 0,
            extracted_json TEXT NOT NULL,
            fetched_utc TEXT NOT NULL,
            updated_utc TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_jd_enrich_url ON job_jd_enrichment(url)")
    conn.commit()


def _make_opp_key(opp: dict[str, Any]) -> str:
    raw = str(opp.get("id") or opp.get("url") or f"{opp.get('org', '')}|{opp.get('title', '')}")
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:20]


def enrich_opportunity_records(
    opportunities: list[dict[str, Any]],
    conn: sqlite3.Connection | None = None,
    *,
    fetch_remote: bool = True,
    refresh_days: int = 14,
    max_fetches: int = 80,
) -> dict[str, int]:
    if conn is not None:
        ensure_jd_schema(conn)

    now_utc = datetime.now(timezone.utc)
    cutoff_iso = (now_utc - timedelta(days=refresh_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    stats = {"total": len(opportunities), "cache_hits": 0, "fetched": 0, "high_conf": 0, "with_salary": 0}
    fetch_count = 0

    for opp in opportunities:
        if not isinstance(opp, dict):
            continue
        opp_key = _make_opp_key(opp)
        url = str(opp.get("url") or opp.get("apply_url") or "").strip()
        title = str(opp.get("title") or "").strip()
        org = str(opp.get("org") or opp.get("club") or "").strip()
        existing_body = str(opp.get("jd_text") or opp.get("description") or opp.get("summary") or "").strip()

        jd_text = existing_body
        jd_source = "inline_summary"
        http_status = 0

        cached_row = None
        if conn is not None:
            cur = conn.execute(
                "SELECT jd_text, http_status, fetched_utc, url FROM job_jd_enrichment WHERE opp_key = ?",
                (opp_key,),
            )
            cached_row = cur.fetchone()

        cache_fresh = False
        if cached_row:
            c_text, c_status, c_fetched, c_url = (
                cached_row[0] or "",
                int(cached_row[1] or 0),
                str(cached_row[2] or ""),
                str(cached_row[3] or ""),
            )
            if c_url == url and c_fetched >= cutoff_iso and len(c_text) >= len(existing_body):
                jd_text = c_text
                http_status = c_status
                jd_source = "sqlite_cache" if c_text else "inline_summary"
                cache_fresh = True
                stats["cache_hits"] += 1

        if not cache_fresh and fetch_remote and url and len(jd_text) < 500 and fetch_count < max_fetches:
            fetched_txt, http_status = fetch_jd_body(url)
            fetch_count += 1
            stats["fetched"] += 1
            if len(fetched_txt) > len(jd_text):
                jd_text = fetched_txt
                jd_source = "detail_page"

        extracted = extract_structured_jd(
            title,
            jd_text,
            org=org,
            country=str(opp.get("country") or ""),
            jd_source=jd_source,
        )

        if conn is not None:
            jd_hash = hashlib.sha256(jd_text.encode("utf-8", errors="ignore")).hexdigest()[:16] if jd_text else ""
            conn.execute(
                """
                INSERT INTO job_jd_enrichment (
                    opp_key, url, org, title, jd_text, jd_hash, jd_char_count,
                    http_status, extracted_json, fetched_utc, updated_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(opp_key) DO UPDATE SET
                    url = excluded.url,
                    org = excluded.org,
                    title = excluded.title,
                    jd_text = CASE WHEN length(excluded.jd_text) >= length(job_jd_enrichment.jd_text) THEN excluded.jd_text ELSE job_jd_enrichment.jd_text END,
                    jd_hash = excluded.jd_hash,
                    jd_char_count = excluded.jd_char_count,
                    http_status = CASE WHEN excluded.http_status > 0 THEN excluded.http_status ELSE job_jd_enrichment.http_status END,
                    extracted_json = excluded.extracted_json,
                    fetched_utc = CASE WHEN excluded.http_status > 0 THEN excluded.fetched_utc ELSE job_jd_enrichment.fetched_utc END,
                    updated_utc = excluded.updated_utc
                """,
                (
                    opp_key, url, org, title, jd_text, jd_hash, len(jd_text),
                    http_status, json.dumps(extracted, ensure_ascii=False), now_iso, now_iso,
                ),
            )

        opp["jd_structured"] = extracted
        opp["tools_required"] = extracted["tools_required"]
        opp["tools_all"] = extracted["tools_all"]
        opp["languages_required"] = extracted["languages_required"]
        opp["badges_required"] = extracted["badges_required"]
        opp["driving_required"] = extracted["driving_required"]
        opp["safeguarding_dbs_required"] = extracted["safeguarding_dbs_required"]
        opp["visa_friction"] = extracted["visa_friction"]
        opp["jd_confidence"] = extracted["jd_confidence"]
        if extracted["salary_min"] is not None:
            opp["salary_extracted"] = {
                "min": extracted["salary_min"],
                "max": extracted["salary_max"],
                "currency": extracted["salary_currency"],
                "period": extracted["salary_period"],
                "annual_min": extracted["salary_annual_min"],
                "annual_max": extracted["salary_annual_max"],
                "raw": extracted["salary_raw"],
            }
            stats["with_salary"] += 1
        if extracted["jd_confidence"] == "high":
            stats["high_conf"] += 1

        # Keep opportunities.json lean (full JD text stays cached in SQLite)
        opp.pop("jd_text", None)

        if len(str(opp.get("summary") or "")) < 180 and len(jd_text) > 180:
            opp["summary"] = re.sub(r"\s+", " ", jd_text)[:650].strip()

    if conn is not None:
        conn.commit()

    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Enrich live opportunities.json with structured JD extraction & SQLite cache.")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to scouting_history.db")
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS, help="Path to opportunities.json")
    ap.add_argument("--enrich-live", action="store_true", help="Run structured enrichment over opportunities.json")
    ap.add_argument("--no-fetch", action="store_true", help="Skip live HTTP fetches; extract from cached/inline text only")
    ap.add_argument("--refresh-days", type=int, default=14, help="Days before re-fetching cached JD bodies")
    ap.add_argument("--archive-db", type=Path, default=ROOT / "data" / "cache" / "jd_archive.db", help="Private local SQLite archive for verbatim specs (gitignored)")
    ap.add_argument("--drift-hours", type=float, default=24.0, help="Minimum hours between conditional HTTP drift checks per role")
    ap.add_argument("--skip-archive", action="store_true", help="Skip split-DB full spec archiving & version diffing")
    ap.add_argument("--js-fallback", action="store_true", help="Fallback to curl_cffi + Playwright Chromium for 403/JS-only boards")
    ap.add_argument("--max-js", type=int, default=20, help="Max unique URLs for Playwright/curl_cffi fallback")
    args = ap.parse_args()

    if not args.enrich_live:
        ap.print_help()
        return

    if not args.opps.exists():
        raise SystemExit(f"Not found: {args.opps}")

    payload = json.loads(args.opps.read_text(encoding="utf-8"))
    items = payload.get("opportunities", []) if isinstance(payload, dict) else payload
    for _it in (items if isinstance(items, list) else []):
        if isinstance(_it, dict) and not str(_it.get("competition") or "").strip():
            _it["competition"] = "Football Ecosystem / Vendor"

    args.db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(args.db))
    try:
        stats = enrich_opportunity_records(
            items,
            conn=conn,
            fetch_remote=not args.no_fetch,
            refresh_days=args.refresh_days,
        )
    finally:
        conn.close()

    if isinstance(payload, dict):
        meta = payload.setdefault("metadata", {})
        meta["jd_intelligence_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        meta["jd_intelligence_stats"] = stats

    args.opps.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[JD Intelligence] Enriched {stats['total']} roles "
        f"(cache_hits={stats['cache_hits']}, fetched={stats['fetched']}, "
        f"high_conf={stats['high_conf']}, explicit_salary={stats['with_salary']})."
    )



    if args.enrich_live and not args.skip_archive:
        try:
            try:
                from registry_tools import jd_archive as _jd_archive
            except ImportError:
                import jd_archive as _jd_archive  # type: ignore[no-redef]
            arch_st = _jd_archive.sync_live_specs(
                opps_path=args.opps,
                archive_db_path=args.archive_db,
                public_db_path=args.db,
                no_fetch=args.no_fetch,
                drift_hours=args.drift_hours,
                js_fallback=args.js_fallback,
                max_js=args.max_js,
            )
            print(
                f"[JD Archive] Roles={arch_st['roles']} | Fetched={arch_st['fetched']} (304={arch_st['not_modified']}) | "
                f"NewSnapshots={arch_st['new_snapshots']} | Diffs={arch_st['new_diffs']} | "
                f"Attachments={arch_st['attachments']} | JSRescued={arch_st.get('js_rescued', 0)} | Projected={arch_st['projected']}"
            )
        except Exception as _arch_exc:
            print(f"[JD Archive WARN] Skipped spec archive sync: {_arch_exc}")

if __name__ == "__main__":
    main()
