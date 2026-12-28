#!/usr/bin/env python3
"""
Global Scouting Radar -- Split-DB Full JD & PDF/DOCX Spec Archiver + Version Differ
===================================================================================
Captures full job descriptions and attached PDF/DOCX job packs locally while
keeping the public GitHub repository completely free of verbatim club text:

  1. Private Local Archive (`data/cache/jd_archive.db`, gitignored):
       - `jd_fetch_state` : ETag, Last-Modified, HTTP status, drift schedule
       - `jd_snapshots`   : Boilerplate-stripped HTML + PDF/DOCX attachment text,
                            canonical combined_text, parsed Essential/Desirable
                            rubric sections, and extracted hiring signals
       - `jd_diffs`       : Full line-level diffs + softening & urgency flags
  2. Public Derived Telemetry (`data/scouting_history.db`):
       - `jd_spec_telemetry`: Copyright-safe hashes, word/rubric counts,
                              softening/urgency flags & compact diff summaries
                              (ZERO verbatim job description text)
  3. Lean Projection (`data/opportunities.json`):
       - Attaches compact `jd_intel.spec_intel` (~250 bytes/role) for UI badges.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import difflib
import hashlib
import html as html_lib
import io
import json
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from pypdf import PdfReader  # type: ignore[import-not-found]
except ImportError:
    PdfReader = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ARCHIVE_DB = ROOT / "data" / "cache" / "jd_archive.db"
DEFAULT_PUBLIC_DB = ROOT / "data" / "scouting_history.db"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB cap per PDF/DOCX job pack
MAX_ATTACHMENTS_PER_ROLE = 2

ARCHIVE_DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS jd_fetch_state (
    role_key          TEXT PRIMARY KEY,
    role_id           TEXT NOT NULL,
    url               TEXT NOT NULL,
    etag              TEXT,
    last_modified     TEXT,
    last_http_status  INTEGER,
    last_checked_utc  TEXT NOT NULL,
    last_changed_utc  TEXT,
    latest_hash       TEXT,
    snapshot_count    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS jd_snapshots (
    snapshot_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    role_key          TEXT NOT NULL,
    role_id           TEXT NOT NULL,
    org               TEXT NOT NULL,
    title             TEXT NOT NULL,
    url               TEXT NOT NULL,
    captured_utc      TEXT NOT NULL,
    source_kind       TEXT NOT NULL,
    attachment_urls   TEXT NOT NULL DEFAULT '[]',
    content_hash      TEXT NOT NULL,
    word_count        INTEGER NOT NULL,
    clean_html_text   TEXT NOT NULL,
    attachment_text   TEXT NOT NULL DEFAULT '',
    combined_text     TEXT NOT NULL,
    sections_json     TEXT NOT NULL DEFAULT '{}',
    signals_json      TEXT NOT NULL DEFAULT '{}',
    UNIQUE(role_key, content_hash)
);

CREATE INDEX IF NOT EXISTS idx_jd_snapshots_role_time
    ON jd_snapshots(role_key, captured_utc DESC);

CREATE TABLE IF NOT EXISTS jd_diffs (
    diff_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    role_key           TEXT NOT NULL,
    prev_snapshot_id   INTEGER NOT NULL REFERENCES jd_snapshots(snapshot_id) ON DELETE CASCADE,
    curr_snapshot_id   INTEGER NOT NULL REFERENCES jd_snapshots(snapshot_id) ON DELETE CASCADE,
    diff_utc           TEXT NOT NULL,
    days_between       REAL NOT NULL,
    change_ratio       REAL NOT NULL,
    added_lines_json   TEXT NOT NULL DEFAULT '[]',
    removed_lines_json TEXT NOT NULL DEFAULT '[]',
    softening_flags    TEXT NOT NULL DEFAULT '[]',
    urgency_flags      TEXT NOT NULL DEFAULT '[]',
    diff_summary       TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_jd_diffs_role_time
    ON jd_diffs(role_key, diff_utc DESC);
"""

PUBLIC_TELEMETRY_DDL = """
CREATE TABLE IF NOT EXISTS jd_spec_telemetry (
    role_key          TEXT PRIMARY KEY,
    role_id           TEXT NOT NULL,
    org               TEXT NOT NULL,
    title             TEXT NOT NULL,
    url               TEXT NOT NULL,
    captured_utc      TEXT NOT NULL,
    source_kind       TEXT NOT NULL,
    content_hash      TEXT NOT NULL,
    word_count        INTEGER NOT NULL,
    snapshot_count    INTEGER NOT NULL DEFAULT 1,
    essential_count   INTEGER NOT NULL DEFAULT 0,
    desirable_count   INTEGER NOT NULL DEFAULT 0,
    has_attachment    INTEGER NOT NULL DEFAULT 0,
    attachment_url    TEXT NOT NULL DEFAULT '',
    softening_flags   TEXT NOT NULL DEFAULT '[]',
    urgency_flags     TEXT NOT NULL DEFAULT '[]',
    diff_summary      TEXT NOT NULL DEFAULT ''
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_utc(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def make_role_key(opp: dict[str, Any], *, disambig_url: bool = False) -> str:
    """Stable key linking reposts across URL changes: club_or_org|normalized_title|location."""
    org = str(opp.get("club_id") or opp.get("org") or opp.get("club") or "unknown").lower()
    org = re.sub(r"[^a-z0-9]+", "_", org).strip("_") or "unknown"
    title = str(opp.get("title") or "role").lower()
    title = re.sub(r"\([^)]*\)", " ", title)
    title = re.sub(r"[^a-z0-9]+", " ", title).strip()
    loc = str(opp.get("location") or "").lower()
    loc = re.sub(r"[^a-z0-9]+", " ", loc).strip()[:40]
    base = f"{org}|{title}|{loc}" if loc else f"{org}|{title}"
    if disambig_url:
        u = str(opp.get("url") or opp.get("applyUrl") or opp.get("id") or "")
        uh = hashlib.sha1(u.encode("utf-8")).hexdigest()[:6]
        return f"{base[:150]}#{uh}"
    return base[:160]


def assign_batch_role_keys(opps: list[dict[str, Any]]) -> dict[int, str]:
    """Prevent simultaneous multi-posting collisions (e.g. Hudl Solutions Consultant II x3)."""
    counts: Counter[str] = Counter()
    base_keys: dict[int, str] = {}
    for idx, opp in enumerate(opps):
        if not isinstance(opp, dict):
            continue
        bk = make_role_key(opp, disambig_url=False)
        base_keys[idx] = bk
        counts[bk] += 1
    out: dict[int, str] = {}
    for idx, bk in base_keys.items():
        out[idx] = make_role_key(opps[idx], disambig_url=True) if counts[bk] > 1 else bk
    return out


def ensure_archive_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(ARCHIVE_DDL)
    conn.commit()


def ensure_public_telemetry_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(PUBLIC_TELEMETRY_DDL)
    conn.commit()


ATTACH_GOOD_RE = re.compile(
    r"(job[\s_-]*desc|job[\s_-]*advert|person[\s_-]*spec|role[\s_-]*profile|"
    r"candidate[\s_-]*pack|application[\s_-]*pack|job[\s_-]*pack|job[\s_-]*spec|"
    r"vacancy[\s_-]*pack|download[\s_-]*jd|\bjd[\s_-]|[\s_-]jd\b)",
    re.I,
)
ATTACH_REJECT_RE = re.compile(
    r"(privacy|cookie|gdpr|gender[\s_-]*pay|modern[\s_-]*slavery|equal[\s_-]*opportunit|"
    r"safeguarding[\s_-]*policy|accessibility|general[\s_-]*terms|terms[\s_-]*(?:of|&|and)|"
    r"disclaimer|conditions|handbook|annual[\s_-]*report|sustainability|edi[\s_-]*policy|"
    r"diversity[\s_-]*monitoring|charter|media[\s_-]*kit|pitch[\s_-]*deck|sales[\s_-]*deck|"
    r"strategic[\s_-]*plan|state[\s_-]*of[\s_-]*affairs|brochure|prospectus|fixture|schedule)",
    re.I,
)
HREF_LINK_RE = re.compile(
    r'<a\b[^>]*\bhref\s*=\s*(?:"([^"]+)"|\'([^\']+)\'|([^\s>]+))[^>]*>(.*?)</a>',
    re.I | re.S,
)
TITLE_STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "job", "advert", "role", "position",
    "vacancy", "full", "part", "time", "fixed", "term", "permanent", "casual", "club",
    "football", "fc", "afc", "united", "city", "town", "rovers", "wanderers", "athletic",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "2025", "2026", "2027", "pdf", "docx",
    "west", "east", "north", "south", "midlands", "regional", "local", "national", "uk",
}
GENERIC_MODIFIER_WORDS = {
    "academy", "first", "team", "youth", "women", "womens", "men", "mens",
    "senior", "junior", "lead", "head", "assistant", "associate", "volunteer",
    "intern", "internship", "graduate", "placement", "pathway", "online",
}
GENERIC_JD_WORDS = {
    "job", "description", "desc", "person", "spec", "specification",
    "role", "profile", "pack", "advert", "candidate", "application",
    "details", "download", "final", "eng", "new",
}


def _stem_token(tok: str) -> str:
    t = tok.lower()
    for suf in ("ing", "tion", "ist", "sis", "er", "s"):
        if len(t) > 5 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _distinctive_title_tokens(role_title: str) -> tuple[set[str], set[str]]:
    toks = [t for t in re.findall(r"[a-z]{3,}", (role_title or "").lower()) if t not in TITLE_STOPWORDS]
    all_stems = {_stem_token(t) for t in toks}
    core_stems = {_stem_token(t) for t in toks if t not in GENERIC_MODIFIER_WORDS}
    return all_stems, core_stems


def discover_attachment_urls(raw_html: str, base_url: str, role_title: str = "") -> list[str]:
    """Discover role-specific PDF/DOCX job packs while filtering out site-wide & sibling-job PDFs."""
    if not raw_html or not base_url:
        return []

    all_title_stems, core_title_stems = _distinctive_title_tokens(role_title)
    raw_candidates: list[dict[str, Any]] = []
    seen: set[str] = set()

    for m in HREF_LINK_RE.finditer(raw_html):
        href = html_lib.unescape((m.group(1) or m.group(2) or m.group(3) or "").strip())
        if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
            continue
        anchor = re.sub(r"<[^>]+>", " ", m.group(4) or "")
        anchor = re.sub(r"\s+", " ", html_lib.unescape(anchor)).strip()
        abs_url = urllib.parse.urljoin(base_url, href)
        if not abs_url.startswith(("http://", "https://")) or abs_url in seen:
            continue

        path_lc = urllib.parse.urlsplit(abs_url).path.lower()
        fname_lc = path_lc.rsplit("/", 1)[-1]
        is_pdf = path_lc.endswith(".pdf") or ".pdf?" in abs_url.lower()
        is_docx = path_lc.endswith(".docx") or ".docx?" in abs_url.lower()
        looks_dl = any(tok in abs_url.lower() for tok in ("/download", "/attachment", "getdocument", "jobpack", "file="))
        if not (is_pdf or is_docx or looks_dl):
            continue

        hay = f"{fname_lc} {anchor} {abs_url}"
        if ATTACH_REJECT_RE.search(hay):
            continue

        is_jd_named = bool(ATTACH_GOOD_RE.search(f"{fname_lc} {anchor}"))
        hay_words = [w for w in re.findall(r"[a-z]{3,}", f"{fname_lc} {anchor}".lower()) if w not in TITLE_STOPWORDS]
        hay_stems = {_stem_token(w) for w in hay_words}

        all_overlap = all_title_stems & hay_stems
        core_overlap = core_title_stems & hay_stems
        overlap_ratio = (len(all_overlap) / len(all_title_stems)) if all_title_stems else 0.0

        if not is_jd_named and not core_overlap:
            continue

        seen.add(abs_url)
        raw_candidates.append({
            "url": abs_url,
            "is_pdf": is_pdf,
            "is_docx": is_docx,
            "is_jd_named": is_jd_named,
            "all_overlap_cnt": len(all_overlap),
            "core_overlap_cnt": len(core_overlap),
            "overlap_ratio": overlap_ratio,
            "fname_extra_words": {w for w in re.findall(r"[a-z]{3,}", fname_lc) if w not in TITLE_STOPWORDS and w not in GENERIC_JD_WORDS},
        })

    if not raw_candidates:
        return []

    multi_pdf_page = len(raw_candidates) > 1
    scored: list[tuple[float, str]] = []
    for c in raw_candidates:
        if multi_pdf_page and core_title_stems:
            if c["core_overlap_cnt"] == 0:
                continue
        elif core_title_stems and c["core_overlap_cnt"] == 0:
            if len(c["fname_extra_words"]) >= 2:
                continue

        sc = (c["core_overlap_cnt"] * 15.0) + (c["all_overlap_cnt"] * 6.0) + (c["overlap_ratio"] * 10.0)
        if c["is_jd_named"]:
            sc += 6.0
        if c["is_pdf"]:
            sc += 2.0
        elif c["is_docx"]:
            sc += 1.5
        scored.append((sc, c["url"]))

    scored.sort(key=lambda x: (-x[0], len(x[1])))
    return [u for _, u in scored[:MAX_ATTACHMENTS_PER_ROLE]]

def _strip_repeated_pdf_headers_footers(pages: list[str]) -> str:
    if len(pages) < 3:
        return "\n\n".join(pages)
    line_doc_freq: Counter[str] = Counter()
    page_lines: list[list[str]] = []
    for pg in pages:
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in pg.splitlines() if ln.strip()]
        page_lines.append(lines)
        for ln in set(lines):
            if len(ln) <= 100:
                line_doc_freq[ln] += 1

    threshold = max(2, int(len(pages) * 0.6))
    repeated = {ln for ln, cnt in line_doc_freq.items() if cnt >= threshold}
    cleaned_pages: list[str] = []
    for lines in page_lines:
        kept = [ln for ln in lines if ln not in repeated]
        if kept:
            cleaned_pages.append("\n".join(kept))
    return "\n\n".join(cleaned_pages)


def extract_pdf_text(blob: bytes) -> tuple[str, bool]:
    if not blob.startswith(b"%PDF-"):
        return "", False
    if PdfReader is None:
        return "", False
    try:
        reader = PdfReader(io.BytesIO(blob))
        pages: list[str] = []
        for page in reader.pages[:30]:
            try:
                t = page.extract_text() or ""
                if t.strip():
                    pages.append(t)
            except Exception:
                continue
        text = _strip_repeated_pdf_headers_footers(pages).strip()
        word_cnt = len(re.findall(r"[A-Za-z0-9]{2,}", text))
        if word_cnt < 30:
            return "", True
        return text, False
    except Exception:
        return "", False


def extract_docx_text(blob: bytes) -> str:
    if not blob.startswith(b"PK\x03\x04"):
        return ""
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        out_lines: list[str] = []
        body = root.find("w:body", ns)
        if body is None:
            return ""
        for child in body:
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                txt = "".join(t.text or "" for t in child.findall(".//w:t", ns)).strip()
                if txt:
                    out_lines.append(txt)
            elif tag == "tbl":
                for tr in child.findall(".//w:tr", ns):
                    cells: list[str] = []
                    for tc in tr.findall("./w:tc", ns):
                        c_txt = " ".join(
                            "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
                            for p in tc.findall(".//w:p", ns)
                        ).strip()
                        if c_txt:
                            cells.append(re.sub(r"\s+", " ", c_txt))
                    if cells:
                        out_lines.append(" | ".join(cells))
        return "\n".join(out_lines)
    except Exception:
        return ""


def _http_download_limited(url: str, *, timeout: int = 20, max_bytes: int = MAX_ATTACHMENT_BYTES) -> tuple[bytes | None, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/pdf, application/vnd.openxmlformats-officedocument.wordprocessingml.document, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            clen = resp.headers.get("Content-Length")
            if clen and clen.isdigit() and int(clen) > max_bytes:
                return None, ctype
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    return None, ctype
                chunks.append(chunk)
            return b"".join(chunks), ctype
    except Exception:
        return None, ""


PRUNE_TAG_RE = re.compile(
    r"<(script|style|noscript|svg|nav|header|footer|aside|form|iframe|button)\b[^>]*>.*?</\1>",
    re.I | re.S,
)
PRUNE_NOISE_CONTAINER_RE = re.compile(
    r'<(div|section)\b[^>]*(?:id|class)\s*=\s*["\'][^"\']*'
    r'(?:cookie|consent|breadcrumb|share|social|related-job|similar-job|newsletter|sidebar|footer|navbar|nav-menu)'
    r'[^"\']*["\'][^>]*>.*?</\1>',
    re.I | re.S,
)
MAIN_CONTAINER_RE = re.compile(r"<(?:main|article)\b[^>]*>(.*?)</(?:main|article)>", re.I | re.S)
BLOCK_BREAK_RE = re.compile(r"</?(?:p|div|li|tr|h[1-6]|br|section|article|dd|dt)\b[^>]*>", re.I)

BOILERPLATE_LINE_RES = [
    re.compile(r"^(?:apply\s+now|save\s+job|share\s+this\s+job|back\s+to\s+(?:search|jobs|results)|print\s+this\s+page|sign\s+in|register)$", re.I),
    re.compile(r"^powered\s+by\s+(?:workday|tribepad|greenhouse|lever|teamwork|icims|smartrecruiters|ashby|bamboohr)", re.I),
    re.compile(r"^(?:posted|updated)\s+\d+\s+(?:minute|hour|day|week|month)s?\s+ago$", re.I),
    re.compile(r"^\d+\s+views?$", re.I),
    re.compile(r"^page\s+\d+\s+of\s+\d+$", re.I),
    re.compile(r"(?:we\s+use\s+cookies|manage\s+cookie\s+preferences|accept\s+all\s+cookies)", re.I),
    re.compile(r"(?:is\s+an\s+equal\s+opportunit(?:y|ies)\s+employer|disability\s+confident\s+(?:committed|employer|leader))", re.I),
    re.compile(r"(?:committed\s+to\s+safeguarding\s+and\s+promoting\s+the\s+welfare\s+of\s+(?:children|young\s+people))", re.I),
    re.compile(r"(?:due\s+to\s+the\s+high\s+volume\s+of\s+applications.*unable\s+to\s+respond)", re.I),
    re.compile(r"(?:general\s+data\s+protection\s+regulation|gdpr|privacy\s+notice\s+for\s+applicants)", re.I),
]


def _normalize_unicode(text: str) -> str:
    rep = {
        "\u2013": "-", "\u2014": "-", "\u2212": "-",
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u00a0": " ", "\u2022": "- ", "\u25cf": "- ", "\u25aa": "- ", "\u00b7": " - ",
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def strip_boilerplate_lines(text: str) -> tuple[str, dict[str, bool]]:
    text = _normalize_unicode(text or "")
    flags = {"has_safeguarding_stmt": False, "has_eoe_stmt": False}
    kept: list[str] = []
    seen_recent: set[str] = set()

    for raw_ln in text.splitlines():
        ln = re.sub(r"\s+", " ", raw_ln).strip()
        if not ln or len(ln) <= 1:
            continue
        low = ln.lower()
        if "safeguarding" in low and ("children" in low or "welfare" in low):
            flags["has_safeguarding_stmt"] = True
        if "equal opportunit" in low or "disability confident" in low:
            flags["has_eoe_stmt"] = True
        if any(rx.search(ln) for rx in BOILERPLATE_LINE_RES):
            continue
        if ln in seen_recent and len(ln) < 60:
            continue
        seen_recent.add(ln)
        kept.append(ln)

    return "\n".join(kept), flags


def strip_html_to_clean_text(raw_html: str) -> tuple[str, dict[str, bool]]:
    if not raw_html:
        return "", {"has_safeguarding_stmt": False, "has_eoe_stmt": False}

    candidate = raw_html
    m_main = MAIN_CONTAINER_RE.search(raw_html)
    if m_main:
        inner = PRUNE_TAG_RE.sub(" ", m_main.group(1))
        inner_txt = re.sub(r"<[^>]+>", " ", inner)
        if len(re.findall(r"[A-Za-z]{2,}", inner_txt)) >= 120:
            candidate = m_main.group(1)

    cleaned = PRUNE_TAG_RE.sub("\n", candidate)
    cleaned = PRUNE_NOISE_CONTAINER_RE.sub("\n", cleaned)
    cleaned = BLOCK_BREAK_RE.sub("\n", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html_lib.unescape(cleaned)
    return strip_boilerplate_lines(cleaned)


def compute_canonical_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", _normalize_unicode(text or "")).strip().lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


SECTION_HEADING_RES: list[tuple[str, re.Pattern[str]]] = [
    ("essential", re.compile(r"^(?:essential(?:\s+(?:criteria|requirements|skills|qualifications|experience))?|must\s+have|required\s+(?:skills|qualifications|experience)|person\s+specification\s*[-:]?\s*essential)\b", re.I)),
    ("desirable", re.compile(r"^(?:desirable(?:\s+(?:criteria|requirements|skills|qualifications|experience))?|nice\s+to\s+have|preferred(?:\s+(?:skills|qualifications|experience))?|advantageous)\b", re.I)),
    ("responsibilities", re.compile(r"^(?:key\s+responsibilities|main\s+duties|what\s+you(?:'ll|\s+will)\s+do|role\s+responsibilities|the\s+role|duties\s+and\s+responsibilities)\b", re.I)),
    ("comp", re.compile(r"^(?:salary|remuneration|compensation|benefits|what\s+we\s+offer|package|contract\s+details)\b", re.I)),
    ("closing", re.compile(r"^(?:closing\s+date|how\s+to\s+apply|application\s+process|interview\s+dates?)\b", re.I)),
]

URGENCY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("immediate_start", re.compile(r"\b(?:immediate\s+start|start\s+immediately|available\s+immediately|asap)\b", re.I)),
    ("rolling_interviews", re.compile(r"\b(?:rolling\s+(?:basis|interviews|shortlisting)|review(?:ing)?\s+applications\s+as\s+they\s+arrive|close\s+(?:this\s+vacancy\s+)?early|early\s+applications?\s+(?:are\s+)?encouraged)\b", re.I)),
    ("urgent_hire", re.compile(r"\b(?:urgent(?:ly)?\s+(?:seeking|hiring|required|recruiting)|fast[- ]track\s+(?:process|interview))\b", re.I)),
]

YEARS_EXP_RE = re.compile(r"\b(\d{1,2})\s*(?:\+|plus)?\s*(?:-\s*\d{1,2}\s*)?years?\s+(?:of\s+)?(?:relevant\s+|proven\s+|professional\s+|football\s+)?experience\b", re.I)
SALARY_BAND_RE = re.compile(r"(?:\u00a3|GBP|\u20ac|EUR|\$|USD)\s*([1-9]\d{1,2}(?:,\d{3})+|[1-9]\d\s*k)\b", re.I)
BADGE_RE = re.compile(r"\b(UEFA\s*(?:Pro|A|B|C)|FA\s*Talent\s*ID(?:\s*L(?:evel)?\s*[1-5])?|PFSA(?:\s*Level\s*[1-3])?|BASES|UKSCA)\b", re.I)
TOOL_RE = re.compile(r"\b(Python|R\b|SQL|PyTorch|Wyscout|Hudl|StatsBomb|Opta|SkillCorner|Second\s*Spectrum|Tableau|Power\s*BI|SportsCode|TransferRoom|Impect)\b", re.I)
CLOSING_DATE_RE = re.compile(
    r"(?:closing\s+date|applications?\s+close|deadline)\s*[:\-]?\s*(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/20\d{2})",
    re.I,
)


def parse_sections(combined_text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {
        "summary": [],
        "responsibilities": [],
        "essential": [],
        "desirable": [],
        "comp": [],
        "closing": [],
    }
    current = "summary"
    for raw_ln in (combined_text or "").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue

        if " | " in ln:
            parts = [p.strip() for p in ln.split(" | ") if p.strip()]
            low_parts = [p.lower() for p in parts]
            if len(parts) >= 2 and any(p in ("essential", "e") for p in low_parts[-1:]):
                sections["essential"].append(" - ".join(parts[:-1]))
                continue
            if len(parts) >= 2 and any(p in ("desirable", "d") for p in low_parts[-1:]):
                sections["desirable"].append(" - ".join(parts[:-1]))
                continue

        matched_heading = False
        if len(ln) <= 85:
            clean_h = ln.lstrip("-*# ").rstrip(":").strip()
            for sec_name, rx in SECTION_HEADING_RES:
                if rx.search(clean_h):
                    current = sec_name
                    matched_heading = True
                    break
        if matched_heading:
            continue

        item = ln.lstrip("-* ").strip()
        if item and len(sections[current]) < 40:
            sections[current].append(item)

    return sections


def _parse_salary_value(tok: str) -> int | None:
    s = tok.lower().replace(",", "").strip()
    if s.endswith("k"):
        try:
            return int(float(s[:-1]) * 1000)
        except ValueError:
            return None
    try:
        val = int(s)
        return val if 12000 <= val <= 500000 else None
    except ValueError:
        return None


def extract_spec_signals(combined_text: str, sections: dict[str, list[str]]) -> dict[str, Any]:
    text = combined_text or ""
    low = text.lower()

    years_found = [int(m.group(1)) for m in YEARS_EXP_RE.finditer(text) if 1 <= int(m.group(1)) <= 15]
    min_years = min(years_found) if years_found else None

    if re.search(r"\b(?:fully\s+remote|remote\s+working|work\s+from\s+home)\b", low):
        work_mode = "remote"
    elif re.search(r"\b(?:hybrid|flexible\s+working)\b", low):
        work_mode = "hybrid"
    elif re.search(r"\b(?:on[- ]site|stadium[- ]based|training\s+ground\s+based)\b", low):
        work_mode = "onsite"
    else:
        work_mode = "unspecified"

    sal_nums = [v for m in SALARY_BAND_RE.finditer(text) if (v := _parse_salary_value(m.group(1))) is not None]
    sal_mid = int(round(sum(sal_nums[:2]) / len(sal_nums[:2]))) if sal_nums else None

    urgency_hits = [name for name, rx in URGENCY_PATTERNS if rx.search(text)]
    badges = sorted({m.group(1).strip() for m in BADGE_RE.finditer(text)})
    tools = sorted({m.group(1).strip() for m in TOOL_RE.finditer(text)})

    m_close = CLOSING_DATE_RE.search(text)
    closing_raw = m_close.group(1).strip() if m_close else ""

    ess_text = " ".join(sections.get("essential", []))
    des_text = " ".join(sections.get("desirable", []))
    essential_tokens = sorted(
        {m.group(1).strip().lower() for m in BADGE_RE.finditer(ess_text)}
        | {m.group(1).strip().lower() for m in TOOL_RE.finditer(ess_text)}
    )
    desirable_tokens = sorted(
        {m.group(1).strip().lower() for m in BADGE_RE.finditer(des_text)}
        | {m.group(1).strip().lower() for m in TOOL_RE.finditer(des_text)}
    )

    return {
        "min_years": min_years,
        "work_mode": work_mode,
        "salary_disclosed": sal_mid is not None,
        "salary_mid": sal_mid,
        "urgency_hits": urgency_hits,
        "badges": badges,
        "tools": tools,
        "closing_raw": closing_raw,
        "essential_tokens": essential_tokens,
        "desirable_tokens": desirable_tokens,
        "essential_count": len(sections.get("essential", [])),
        "desirable_count": len(sections.get("desirable", [])),
    }


def compute_snapshot_diff(
    prev_row: dict[str, Any],
    curr_text: str,
    curr_signals: dict[str, Any],
    curr_utc: str,
) -> dict[str, Any] | None:
    prev_text = str(prev_row.get("combined_text") or "")
    prev_signals = json.loads(prev_row.get("signals_json") or "{}")

    prev_lines = [ln.strip() for ln in prev_text.splitlines() if ln.strip()]
    curr_lines = [ln.strip() for ln in curr_text.splitlines() if ln.strip()]

    sm = difflib.SequenceMatcher(None, prev_lines, curr_lines)
    change_ratio = round(1.0 - sm.ratio(), 4)

    added: list[str] = []
    removed: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("insert", "replace"):
            added.extend(curr_lines[j1:j2])
        if tag in ("delete", "replace"):
            removed.extend(prev_lines[i1:i2])

    softening: list[str] = []
    urgency: list[str] = []
    notes: list[str] = []

    p_yr, c_yr = prev_signals.get("min_years"), curr_signals.get("min_years")
    if isinstance(p_yr, int) and (c_yr is None or (isinstance(c_yr, int) and c_yr < p_yr)):
        softening.append("years_lowered")
        notes.append(f"min experience lowered ({p_yr}y -> {f'{c_yr}y' if c_yr else 'removed'})")

    p_ess = set(prev_signals.get("essential_tokens") or [])
    c_ess = set(curr_signals.get("essential_tokens") or [])
    c_des = set(curr_signals.get("desirable_tokens") or [])
    demoted = sorted((p_ess - c_ess) & c_des)
    dropped = sorted((p_ess - c_ess) - c_des)
    if demoted:
        softening.append("essential_to_desirable")
        notes.append("moved essential -> desirable: " + ", ".join(demoted[:3]))
    elif dropped:
        softening.append("criteria_trimmed")
        notes.append("dropped essential criteria: " + ", ".join(dropped[:3]))

    p_wm, c_wm = prev_signals.get("work_mode"), curr_signals.get("work_mode")
    if p_wm in ("onsite", "unspecified") and c_wm in ("hybrid", "remote"):
        softening.append("hybrid_or_remote_unlocked")
        notes.append(f"flexibility unlocked ({p_wm} -> {c_wm})")

    p_sal, c_sal = prev_signals.get("salary_mid"), curr_signals.get("salary_mid")
    if (not prev_signals.get("salary_disclosed") and curr_signals.get("salary_disclosed")) or (
        isinstance(p_sal, int) and isinstance(c_sal, int) and c_sal > int(p_sal * 1.03)
    ):
        softening.append("salary_disclosed_or_raised")
        notes.append("salary newly disclosed/raised")

    new_urg = sorted(set(curr_signals.get("urgency_hits") or []) - set(prev_signals.get("urgency_hits") or []))
    for u in new_urg:
        urgency.append(u)
    if new_urg:
        notes.append("urgency added: " + ", ".join(new_urg))

    p_cl, c_cl = prev_signals.get("closing_raw") or "", curr_signals.get("closing_raw") or ""
    if p_cl and c_cl and p_cl != c_cl:
        urgency.append("closing_date_changed")
        notes.append(f"closing date shifted ({p_cl} -> {c_cl})")

    if change_ratio < 0.015 and not softening and not urgency:
        return None

    t0 = parse_iso_utc(prev_row.get("captured_utc"))
    t1 = parse_iso_utc(curr_utc)
    days_between = round(max(0.0, (t1 - t0).total_seconds() / 86400.0), 1) if (t0 and t1) else 0.0

    prefix = f"Updated after {days_between:.0f}d" if days_between >= 1.0 else "Updated"
    summary = f"{prefix}: {'; '.join(notes)}" if notes else f"{prefix}: spec text revised ({int(change_ratio * 100)}% delta)."

    return {
        "days_between": days_between,
        "change_ratio": change_ratio,
        "added_lines": added[:40],
        "removed_lines": removed[:40],
        "softening_flags": softening,
        "urgency_flags": urgency,
        "diff_summary": summary[:280],
    }


CHALLENGE_INTERSTITIAL_RE = re.compile(
    r"(?:just a moment\.\.\.|performing security verification|checking your browser|"
    r"cf-browser-verification|verify you are human|waiting for [a-z0-9.-]+ to respond|"
    r"enable javascript and cookies to continue|attention required! \| cloudflare)",
    re.I,
)


def _is_challenge_page(text: str, raw_html: str = "") -> bool:
    sample = (text or "")[:1500] + "\n" + (raw_html or "")[:4000]
    return bool(CHALLENGE_INTERSTITIAL_RE.search(sample))


SOFT_404_RE = re.compile(
    r"(?:page\s+not\s+found|404\s+(?:error|not\s+found)|vacancy\s+(?:is\s+)?no\s+longer\s+available|"
    r"this\s+(?:job|role|position|vacancy)\s+(?:has\s+)?(?:expired|closed|been\s+filled)|"
    r"no\s+longer\s+accepting\s+applications|position\s+no\s+longer\s+open|"
    r"sorry,\s+we\s+couldn't\s+find\s+that\s+page)",
    re.I,
)
SPEC_CUE_RE = re.compile(
    r"\b(?:responsibilit|requirement|essential|desirable|qualification|person\s+spec|"
    r"role\s+profile|key\s+duties|about\s+the\s+role|what\s+you(?:'ll|\s+will)\s+do|"
    r"ideal\s+candidate|reporting\s+to|salary|remuneration|closing\s+date|how\s+to\s+apply)\b",
    re.I,
)
NEWS_FEED_RE = re.compile(
    r"(?:nieuws\s*&\s*media|\bartikels\b|latest\s+news|match\s+report|winter\s+break|"
    r"three\s+points|\b\d-\d\s+draw\b|head\s+into\s+the)",
    re.I,
)


def _is_invalid_spec_page(
    text: str,
    *,
    role_title: str = "",
    org_name: str = "",
    requested_url: str = "",
    final_url: str = "",
) -> str:
    # Return a non-empty reason string if captured text is a soft-404, generic news index,
    # or multi-opening job directory rather than an actual role specification.
    clean = (text or "").strip()
    if not clean:
        return "empty_text"
    sample = clean[:2500]
    words = re.findall(r"[A-Za-z0-9]{2,}", clean)
    wc = len(words)

    if SOFT_404_RE.search(sample) and wc < 280:
        return "soft_404_or_expired"

    # 1. Multi-opening directory index (e.g. HiBob "Current openings | Total: 30 | Posted on ...")
    #    Unconditional when 5+ dated job cards appear or directory header + 3+ dated cards appear.
    posted_on_cnt = len(re.findall(r"\bposted\s+on\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", clean, re.I))
    has_dir_hdr = bool(re.search(r"current\s+openings|total\s*:\s*\d+|all\s+open\s+positions", sample, re.I))
    if (has_dir_hdr and posted_on_cnt >= 3) or posted_on_cnt >= 5:
        return "directory_index"

    # 2. Compute role-specific title stems, EXCLUDING the club/org's own name (e.g. "Cercle")
    #    so match reports mentioning the club name don't masquerade as a title match.
    org_stems = {_stem_token(w) for w in re.findall(r"[a-z]{3,}", (org_name or "").lower())}
    all_stems, core_stems = _distinctive_title_tokens(role_title)
    all_stems = all_stems - org_stems
    core_stems = core_stems - org_stems

    body_toks = {_stem_token(w) for w in re.findall(r"[a-z]{3,}", clean.lower())}
    has_title_hit = bool((core_stems & body_toks) or (len(all_stems & body_toks) >= 2))
    spec_cue_hits = len(SPEC_CUE_RE.findall(clean))

    # 3. Redirected from deep article/job slug back to a shallow hub (e.g. Cercle Brugge -> /en/news)
    if requested_url and final_url:
        req_segs = [s for s in urllib.parse.urlsplit(requested_url).path.split("/") if s]
        fin_segs = [s for s in urllib.parse.urlsplit(final_url).path.split("/") if s]
        if len(req_segs) >= 3 and len(fin_segs) <= len(req_segs) - 2 and not has_title_hit and spec_cue_hits == 0:
            return "redirected_to_hub"

    # 4. Generic club news feed / match reports with zero JD cues
    read_more_cnt = len(re.findall(r"\bread\s+more\b", clean, re.I))
    if spec_cue_hits == 0 and (NEWS_FEED_RE.search(sample) or (read_more_cnt >= 2 and not has_title_hit)):
        return "generic_news_feed"

    return ""

def _hibob_company_from_url(url: str) -> tuple[str, str]:
    sp = urllib.parse.urlsplit(url or "")
    host = (sp.hostname or "").lower()
    if not host.endswith(".careers.hibob.com"):
        return "", ""
    company = host[: -len(".careers.hibob.com")].strip(".")
    if not company or "." in company:
        return "", ""
    segs = [s for s in sp.path.split("/") if s]
    job_id = ""
    for idx, seg in enumerate(segs):
        if seg.lower() in ("jobs", "job", "job-ad") and idx + 1 < len(segs):
            cand = segs[idx + 1].strip()
            if cand and cand.lower() not in ("apply", "search"):
                job_id = cand
            break
    return company, job_id


def _hibob_api_get_json(api_url: str, company: str, *, timeout: int = 18) -> Any:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-GB,en;q=0.9",
        "companyIdentifier": company,
        "Origin": f"https://{company}.careers.hibob.com",
        "Referer": f"https://{company}.careers.hibob.com/jobs",
    }
    req = urllib.request.Request(api_url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_b = resp.read(MAX_ATTACHMENT_BYTES)
            return json.loads(raw_b.decode("utf-8", errors="replace"))
    except Exception:
        pass

    try:
        from curl_cffi import requests as cf_requests  # type: ignore[import-not-found]
        resp = cf_requests.get(api_url, impersonate="chrome", timeout=timeout, headers=headers)
        if int(getattr(resp, "status_code", 0) or 0) == 200:
            return resp.json()
    except Exception:
        pass
    return None


def _hibob_extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for k in ("jobAdDetails", "jobAds", "jobAd", "items", "data", "jobs", "results"):
            val = payload.get(k)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
    return []


def _hibob_field_text(ad: dict[str, Any], *keys: str) -> str:
    for k in keys:
        v = ad.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, dict):
            for sk in ("value", "name", "label", "en", "text", "html"):
                sv = v.get(sk)
                if isinstance(sv, str) and sv.strip():
                    return sv.strip()
    return ""


def _fetch_hibob_spec(url: str, *, role_title: str = "", timeout: int = 18) -> dict[str, Any] | None:
    company, url_job_id = _hibob_company_from_url(url)
    if not company:
        return None

    base_api = f"https://{company}.careers.hibob.com/api/job-ad"
    ad: dict[str, Any] | None = None

    if url_job_id:
        single = _hibob_api_get_json(f"{base_api}/{urllib.parse.quote(url_job_id)}", company, timeout=timeout)
        if isinstance(single, dict) and (_hibob_field_text(single, "title", "name") or _hibob_field_text(single, "description", "responsibilities", "requirements")):
            ad = single

    if ad is None:
        listing = _hibob_api_get_json(base_api, company, timeout=timeout)
        items = _hibob_extract_items(listing)
        if not items:
            return {"error": "HiBob API empty or unreachable", "status": 0}

        if url_job_id:
            for item in items:
                iid = str(item.get("id") or item.get("jobAdId") or "").strip()
                if iid and iid == url_job_id:
                    ad = item
                    break

        if ad is None and role_title:
            norm_target = re.sub(r"[^a-z0-9]+", " ", role_title.lower()).strip()
            all_stems, core_stems = _distinctive_title_tokens(role_title)
            best_score = 0.0
            best_item: dict[str, Any] | None = None
            for item in items:
                it_title = _hibob_field_text(item, "title", "name", "jobTitle")
                if not it_title:
                    continue
                norm_it = re.sub(r"[^a-z0-9]+", " ", it_title.lower()).strip()
                if norm_it == norm_target or (len(norm_target) >= 10 and (norm_target in norm_it or norm_it in norm_target)):
                    best_score = 100.0
                    best_item = item
                    break
                it_all, it_core = _distinctive_title_tokens(it_title)
                core_ov = len(core_stems & it_core)
                all_ov = len(all_stems & it_all)
                if core_stems and core_ov == 0:
                    continue
                denom = max(1, len(all_stems))
                ratio = all_ov / denom
                if ratio >= 0.65 and all_ov >= 2:
                    sc = (core_ov * 10.0) + (ratio * 10.0)
                    if sc > best_score:
                        best_score = sc
                        best_item = item
            ad = best_item

        if ad is None:
            return {"error": "HiBob role no longer listed on active board", "status": 404}

        ad_id = str(ad.get("id") or ad.get("jobAdId") or "").strip()
        list_body = " ".join(
            _hibob_field_text(ad, k)
            for k in ("description", "responsibilities", "requirements", "qualifications", "benefits")
        )
        if ad_id and len(re.findall(r"[A-Za-z0-9]{2,}", list_body)) < 40:
            detail = _hibob_api_get_json(f"{base_api}/{urllib.parse.quote(ad_id)}", company, timeout=timeout)
            if isinstance(detail, dict):
                merged = dict(ad)
                merged.update({k: v for k, v in detail.items() if v is not None})
                ad = merged

    ad_title = _hibob_field_text(ad, "title", "name", "jobTitle") or role_title
    dept = _hibob_field_text(ad, "department", "departmentName")
    site = _hibob_field_text(ad, "site", "jobAdSite", "location")
    emp_type = _hibob_field_text(ad, "employmentType", "workspaceType")

    sec_labels = ad.get("sectionLabels") if isinstance(ad.get("sectionLabels"), dict) else {}
    ben_lbl = str(sec_labels.get("benefits") or "Benefits").strip() or "Benefits"
    raw_blocks: list[tuple[str, str]] = [
        ("About the Role", _hibob_field_text(ad, "description", "about", "summary", "intro")),
        ("Key Responsibilities", _hibob_field_text(ad, "responsibilities", "duties")),
        ("Essential Requirements & Qualifications", _hibob_field_text(ad, "requirements", "qualifications", "skills")),
        ("Desirable", _hibob_field_text(ad, "desirable", "preferred", "niceToHave")),
        (ben_lbl, _hibob_field_text(ad, "benefits", "perks")),
    ]
    min_sal = ad.get("payTransparencyMinSalary")
    max_sal = ad.get("payTransparencyMaxSalary")
    sal_cur = str(ad.get("payTransparencySalaryCurrency") or "").strip()
    sal_per = str(ad.get("payTransparencySalaryPayPeriod") or "").strip()
    if min_sal or max_sal:
        sal_str = f"{sal_cur} {min_sal or ''} - {max_sal or ''} {sal_per}".strip()
        raw_blocks.append(("Compensation", sal_str))

    html_chunks: list[str] = []
    text_parts: list[str] = []
    meta_bits = [x for x in (ad_title, dept, site, emp_type) if x]
    if meta_bits:
        text_parts.append(" | ".join(meta_bits))

    for heading, val in raw_blocks:
        if not val:
            continue
        html_chunks.append(val)
        cleaned, _ = strip_html_to_clean_text(val) if ("<" in val and ">" in val) else strip_boilerplate_lines(val)
        if cleaned:
            text_parts.append(f"{heading}:\n{cleaned}")

    combined = "\n\n".join(text_parts).strip()
    if len(re.findall(r"[A-Za-z0-9]{2,}", combined)) < 20:
        return {"error": "HiBob ad payload contained insufficient text", "status": 200}

    ad_id = str(ad.get("id") or ad.get("jobAdId") or url_job_id or "").strip()
    detail_url = f"https://{company}.careers.hibob.com/jobs/{ad_id}" if ad_id else url
    att_urls = discover_attachment_urls("\n".join(html_chunks), detail_url, role_title=ad_title)

    return {
        "status": 200,
        "etag": None,
        "last_modified": None,
        "source_kind": "hibob_api",
        "attachment_urls": att_urls,
        "clean_html_text": combined,
        "attachment_text": "",
        "combined_text": combined,
    }


def _curl_cffi_get(url: str, *, timeout: int = 18) -> tuple[int, bytes, str, str | None, str | None]:
    # Optional TLS-impersonated HTTP GET via curl_cffi (bypasses basic WAF/Cloudflare 403s).
    try:
        from curl_cffi import requests as cf_requests  # type: ignore[import-not-found]
    except Exception:
        return 0, b"", "", None, None
    try:
        resp = cf_requests.get(
            url,
            impersonate="chrome",
            timeout=timeout,
            allow_redirects=True,
            headers={
                "Accept": "text/html, application/pdf, application/xhtml+xml, */*;q=0.8",
                "Accept-Language": "en-GB,en;q=0.9",
            },
        )
        status = int(getattr(resp, "status_code", 0) or 0)
        ctype = str(resp.headers.get("content-type") or "").lower()
        etag = resp.headers.get("etag")
        lm = resp.headers.get("last-modified")
        content = bytes(resp.content or b"")[:MAX_ATTACHMENT_BYTES]
        return status, content, ctype, etag, lm
    except Exception:
        return 0, b"", "", None, None


def _build_html_spec_payload(
    raw_html: str,
    url: str,
    *,
    role_title: str = "",
    status: int = 200,
    etag: str | None = None,
    last_modified: str | None = None,
    rendered_text: str = "",
    base_source_kind: str = "html",
) -> dict[str, Any]:
    clean_html, _ = strip_html_to_clean_text(raw_html)
    if rendered_text:
        clean_rt, _ = strip_boilerplate_lines(rendered_text)
        # Monday.com forms & React/HiBob SPAs often place copy inside <form> or shadow DOM
        w_html = len(re.findall(r"[A-Za-z0-9]{2,}", clean_html))
        w_rt = len(re.findall(r"[A-Za-z0-9]{2,}", clean_rt))
        if w_rt > max(w_html + 20, int(w_html * 1.25)):
            clean_html = clean_rt

    att_urls = discover_attachment_urls(raw_html, url, role_title=role_title)
    att_texts: list[str] = []
    source_kind = base_source_kind

    for au in att_urls:
        blob, actype = _http_download_limited(au)
        if not blob:
            c_st, c_blob, c_ct, _, _ = _curl_cffi_get(au, timeout=18)
            if c_st == 200 and c_blob:
                blob, actype = c_blob, c_ct
        if not blob:
            continue
        if blob.startswith(b"%PDF-") or "pdf" in actype:
            ptxt, scanned = extract_pdf_text(blob)
            if ptxt:
                cleaned_p, _ = strip_boilerplate_lines(ptxt)
                if cleaned_p:
                    att_texts.append(cleaned_p)
                    source_kind = f"{base_source_kind}+pdf"
            elif scanned and source_kind == base_source_kind:
                source_kind = f"{base_source_kind}+pdf_scanned"
        elif blob.startswith(b"PK\x03\x04") or "wordprocessingml" in actype:
            dtxt = extract_docx_text(blob)
            if dtxt:
                cleaned_d, _ = strip_boilerplate_lines(dtxt)
                if cleaned_d:
                    att_texts.append(cleaned_d)
                    source_kind = f"{base_source_kind}+docx" if source_kind == base_source_kind else f"{base_source_kind}+pdf+docx"

    attachment_text = "\n\n".join(att_texts).strip()
    combined = "\n\n".join(x for x in (clean_html, attachment_text) if x).strip()

    return {
        "status": status,
        "etag": etag,
        "last_modified": last_modified,
        "source_kind": source_kind,
        "attachment_urls": att_urls,
        "clean_html_text": clean_html,
        "attachment_text": attachment_text,
        "combined_text": combined,
    }


def _fetch_js_fallback_batch(
    jobs: list[tuple[dict[str, Any], str, str]],
    *,
    max_js: int = 20,
    timeout_ms: int = 22000,
) -> dict[str, dict[str, Any]]:
    # Two-stage rescue for 403/WAF-blocked or empty JS-shell listings:
    #   1) Fast curl_cffi Chrome TLS impersonation (deduplicated per unique URL).
    #   2) Single shared Playwright Chromium context for remaining JS SPAs & WAF pages.
    if not jobs:
        return {}

    unique_urls: list[str] = []
    url_to_jobs: dict[str, list[tuple[dict[str, Any], str, str]]] = {}
    for opp, rkey, url in jobs:
        if url not in url_to_jobs:
            if len(unique_urls) >= max(1, int(max_js or 20)):
                continue
            unique_urls.append(url)
            url_to_jobs[url] = []
        url_to_jobs[url].append((opp, rkey, url))

    rescued: dict[str, dict[str, Any]] = {}
    need_browser: list[str] = []

    # Stage 1: curl_cffi TLS impersonation (fast, no browser launch)
    for url in unique_urls:
        st, content, ctype, etag, lm = _curl_cffi_get(url, timeout=18)
        if st == 200 and content:
            if content.startswith(b"%PDF-") or "application/pdf" in ctype:
                pdf_txt, scanned = extract_pdf_text(content)
                clean_att, _ = strip_boilerplate_lines(pdf_txt)
                if len(re.findall(r"[A-Za-z0-9]{2,}", clean_att)) >= 20:
                    for _, rkey, _ in url_to_jobs[url]:
                        rescued[rkey] = {
                            "status": st,
                            "etag": etag,
                            "last_modified": lm,
                            "source_kind": "pdf_scanned" if scanned else "pdf_only",
                            "attachment_urls": [url],
                            "clean_html_text": "",
                            "attachment_text": clean_att,
                            "combined_text": clean_att,
                            "via_js_fallback": True,
                        }
                    continue
            raw_html = content.decode("utf-8", errors="replace")
            probe_clean, _ = strip_html_to_clean_text(raw_html)
            probe_words = len(re.findall(r"[A-Za-z0-9]{2,}", probe_clean))
            looks_challenge = bool(re.search(r"just a moment|enable javascript|checking your browser|cf-browser-verification", raw_html[:4000], re.I))
            if probe_words >= 45 and not looks_challenge:
                for opp, rkey, _ in url_to_jobs[url]:
                    pl = _build_html_spec_payload(
                        raw_html,
                        url,
                        role_title=str(opp.get("title") or ""),
                        status=st,
                        etag=etag,
                        last_modified=lm,
                        base_source_kind="html",
                    )
                    comb_cffi = str(pl.get("combined_text") or "")
                    bad_cffi = "" if pl.get("attachment_text") else _is_invalid_spec_page(
                        comb_cffi, role_title=str(opp.get("title") or ""), org_name=str(opp.get("org") or opp.get("club") or ""), requested_url=url, final_url=url
                    )
                    if not bad_cffi:
                        pl["via_js_fallback"] = True
                        rescued[rkey] = pl
                continue
        need_browser.append(url)

    if not need_browser:
        return rescued

    # Stage 2: Shared Playwright Chromium pass for JS SPAs (HiBob, Monday forms, etc.) & strict WAFs
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    except Exception:
        return rescued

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
            )
            page = context.new_page()

            def _route_filter(route: Any) -> None:
                try:
                    if route.request.resource_type in ("image", "media", "font"):
                        route.abort()
                    else:
                        route.continue_()
                except Exception:
                    pass

            page.route("**/*", _route_filter)

            for url in need_browser:
                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                    status = int(resp.status) if resp is not None else 200
                    try:
                        page.wait_for_load_state("networkidle", timeout=6000)
                    except Exception:
                        pass
                    page.wait_for_timeout(1500)

                    raw_html = page.content() or ""
                    try:
                        inner_txt = page.inner_text("body") or ""
                    except Exception:
                        inner_txt = ""

                    # Wait for Cloudflare / WAF verification redirect (e.g. TeamWork Online) to finish
                    for _ in range(9):
                        if not _is_challenge_page(inner_txt, raw_html):
                            break
                        page.wait_for_timeout(1600)
                        try:
                            page.wait_for_load_state("domcontentloaded", timeout=4000)
                        except Exception:
                            pass
                        try:
                            raw_html = page.content() or ""
                            inner_txt = page.inner_text("body") or ""
                        except Exception:
                            break

                    if _is_challenge_page(inner_txt, raw_html):
                        continue

                    # Detect generic SPA job-board index pages (e.g. HiBob /jobs) so we can click into each specific role
                    path_lc = urllib.parse.urlsplit(url).path.rstrip("/").lower()
                    is_spa_index = ("hibob.com" in url.lower()) or path_lc.endswith(("/jobs", "/careers", "/vacancies"))

                    for opp, rkey, _ in url_to_jobs[url]:
                        rtitle = str(opp.get("title") or "").strip()
                        role_html = raw_html
                        role_txt = inner_txt
                        role_url = url

                        if is_spa_index and rtitle and len(rtitle) >= 6:
                            try:
                                if page.url.rstrip("/") != url.rstrip("/"):
                                    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                                    page.wait_for_timeout(1200)
                                loc = page.get_by_text(rtitle, exact=False).first
                                if loc.count() > 0:
                                    loc.click(timeout=5000)
                                    try:
                                        page.wait_for_load_state("networkidle", timeout=5000)
                                    except Exception:
                                        pass
                                    page.wait_for_timeout(1400)
                                    cand_html = page.content() or ""
                                    cand_txt = page.inner_text("body") or ""
                                    if len(re.findall(r"[A-Za-z0-9]{2,}", cand_txt)) >= 40 and not _is_challenge_page(cand_txt, cand_html):
                                        role_html = cand_html
                                        role_txt = cand_txt
                                        role_url = page.url or url
                            except Exception:
                                pass

                        pl = _build_html_spec_payload(
                            role_html,
                            role_url,
                            role_title=rtitle,
                            status=status,
                            rendered_text=role_txt,
                            base_source_kind="html+js",
                        )
                        comb_txt = str(pl.get("combined_text") or "")
                        wc = len(re.findall(r"[A-Za-z0-9]{2,}", comb_txt))
                        bad_pw = "" if pl.get("attachment_text") else _is_invalid_spec_page(
                            comb_txt,
                            role_title=rtitle,
                            org_name=str(opp.get("org") or opp.get("club") or ""),
                            requested_url=url,
                            final_url=str(page.url or role_url or url),
                        )
                        if wc >= 20 and not _is_challenge_page(comb_txt) and not bad_pw:
                            pl["via_js_fallback"] = True
                            rescued[rkey] = pl
                except Exception:
                    continue

            try:
                context.close()
                browser.close()
            except Exception:
                pass
    except Exception:
        pass

    return rescued


def fetch_full_spec_payload(
    url: str,
    *,
    role_title: str = "",
    etag: str | None = None,
    last_modified: str | None = None,
    timeout: int = 18,
) -> dict[str, Any]:
    # Direct HiBob public JSON API resolution (avoids scraping 30-job SPA directory index)
    if ".careers.hibob.com" in (url or "").lower():
        hb = _fetch_hibob_spec(url, role_title=role_title, timeout=timeout)
        if hb is not None:
            return hb

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html, application/pdf, application/xhtml+xml, */*;q=0.8",
        "Accept-Language": "en-GB,en;q=0.9",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200) or 200)
            final_url = str(resp.geturl() or url)
            new_etag = resp.headers.get("ETag")
            new_lm = resp.headers.get("Last-Modified")
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            raw_bytes = resp.read(MAX_ATTACHMENT_BYTES)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return {"not_modified": True, "status": 304, "etag": etag, "last_modified": last_modified}
        return {"error": f"HTTP {exc.code}", "status": exc.code}
    except Exception as exc:
        return {"error": str(exc), "status": 0}

    if raw_bytes.startswith(b"%PDF-") or "application/pdf" in ctype:
        pdf_txt, scanned = extract_pdf_text(raw_bytes)
        clean_att, _ = strip_boilerplate_lines(pdf_txt)
        return {
            "status": status,
            "etag": new_etag,
            "last_modified": new_lm,
            "source_kind": "pdf_scanned" if scanned else "pdf_only",
            "attachment_urls": [url],
            "clean_html_text": "",
            "attachment_text": clean_att,
            "combined_text": clean_att,
        }

    if raw_bytes.startswith(b"PK\x03\x04"):
        docx_txt = extract_docx_text(raw_bytes)
        clean_att, _ = strip_boilerplate_lines(docx_txt)
        return {
            "status": status,
            "etag": new_etag,
            "last_modified": new_lm,
            "source_kind": "docx_only",
            "attachment_urls": [url],
            "clean_html_text": "",
            "attachment_text": clean_att,
            "combined_text": clean_att,
        }

    raw_html = raw_bytes.decode("utf-8", errors="replace")
    clean_html, _ = strip_html_to_clean_text(raw_html)
    att_urls = discover_attachment_urls(raw_html, url, role_title=role_title)

    att_texts: list[str] = []
    source_kind = "html"
    for au in att_urls:
        blob, actype = _http_download_limited(au)
        if not blob:
            continue
        if blob.startswith(b"%PDF-") or "pdf" in actype:
            ptxt, scanned = extract_pdf_text(blob)
            if ptxt:
                cleaned_p, _ = strip_boilerplate_lines(ptxt)
                if cleaned_p:
                    att_texts.append(cleaned_p)
                    source_kind = "html+pdf"
            elif scanned and source_kind == "html":
                source_kind = "html+pdf_scanned"
        elif blob.startswith(b"PK\x03\x04") or "wordprocessingml" in actype:
            dtxt = extract_docx_text(blob)
            if dtxt:
                cleaned_d, _ = strip_boilerplate_lines(dtxt)
                if cleaned_d:
                    att_texts.append(cleaned_d)
                    source_kind = "html+docx" if source_kind == "html" else "html+pdf+docx"

    attachment_text = "\n\n".join(att_texts).strip()
    combined = "\n\n".join(x for x in (clean_html, attachment_text) if x).strip()

    if not attachment_text:
        bad_reason = _is_invalid_spec_page(combined, role_title=role_title, requested_url=url, final_url=final_url)
        if bad_reason:
            return {"error": f"Filtered invalid page ({bad_reason})", "status": status}

    return {
        "status": status,
        "etag": new_etag,
        "last_modified": new_lm,
        "source_kind": source_kind,
        "attachment_urls": att_urls,
        "clean_html_text": clean_html,
        "attachment_text": attachment_text,
        "combined_text": combined,
    }


def _load_latest_spec_projection(
    archive_conn: sqlite3.Connection | None,
    public_conn: sqlite3.Connection | None,
    role_key: str,
) -> dict[str, Any] | None:
    if archive_conn is not None:
        row = archive_conn.execute(
            """
            SELECT s.snapshot_id, s.source_kind, s.attachment_urls, s.word_count, s.signals_json,
                   (SELECT COUNT(*) FROM jd_snapshots WHERE role_key = s.role_key) AS snap_cnt
            FROM jd_snapshots s
            WHERE s.role_key = ?
            ORDER BY s.captured_utc DESC, s.snapshot_id DESC
            LIMIT 1
            """,
            (role_key,),
        ).fetchone()
        if row:
            diff_row = archive_conn.execute(
                """
                SELECT softening_flags, urgency_flags, diff_summary
                FROM jd_diffs
                WHERE role_key = ?
                ORDER BY diff_utc DESC, diff_id DESC
                LIMIT 1
                """,
                (role_key,),
            ).fetchone()
            sigs = json.loads(row[4] or "{}")
            att_urls = json.loads(row[2] or "[]")
            return {
                "source_kind": row[1],
                "word_count": int(row[3] or 0),
                "snapshot_count": int(row[5] or 1),
                "essential_count": int(sigs.get("essential_count", 0)),
                "desirable_count": int(sigs.get("desirable_count", 0)),
                "has_attachment": bool(att_urls),
                "attachment_url": att_urls[0] if att_urls else "",
                "softening_flags": json.loads(diff_row[0] or "[]") if diff_row else [],
                "urgency_flags": json.loads(diff_row[1] or "[]") if diff_row else list(sigs.get("urgency_hits") or []),
                "diff_summary": str(diff_row[2] or "") if diff_row else "",
            }

    if public_conn is not None:
        prow = public_conn.execute(
            """
            SELECT source_kind, word_count, snapshot_count, essential_count, desirable_count,
                   has_attachment, attachment_url, softening_flags, urgency_flags, diff_summary
            FROM jd_spec_telemetry
            WHERE role_key = ?
            """,
            (role_key,),
        ).fetchone()
        if prow:
            return {
                "source_kind": prow[0],
                "word_count": int(prow[1] or 0),
                "snapshot_count": int(prow[2] or 1),
                "essential_count": int(prow[3] or 0),
                "desirable_count": int(prow[4] or 0),
                "has_attachment": bool(prow[5]),
                "attachment_url": str(prow[6] or ""),
                "softening_flags": json.loads(prow[7] or "[]"),
                "urgency_flags": json.loads(prow[8] or "[]"),
                "diff_summary": str(prow[9] or ""),
            }
    return None


def sync_live_specs(
    *,
    opps_path: Path = DEFAULT_OPPS,
    archive_db_path: Path = DEFAULT_ARCHIVE_DB,
    public_db_path: Path = DEFAULT_PUBLIC_DB,
    no_fetch: bool = False,
    drift_hours: float = 24.0,
    force_refetch: bool = False,
    workers: int = 6,
    js_fallback: bool = False,
    max_js: int = 20,
) -> dict[str, int]:
    if not opps_path.exists():
        return {"roles": 0, "fetched": 0, "not_modified": 0, "new_snapshots": 0, "new_diffs": 0, "attachments": 0, "projected": 0, "js_rescued": 0}

    payload = json.loads(opps_path.read_text(encoding="utf-8"))
    opps = payload.get("opportunities", payload) if isinstance(payload, dict) else payload
    if not isinstance(opps, list):
        return {"roles": 0, "fetched": 0, "not_modified": 0, "new_snapshots": 0, "new_diffs": 0, "attachments": 0, "projected": 0, "js_rescued": 0}

    archive_db_path.parent.mkdir(parents=True, exist_ok=True)
    archive_conn = sqlite3.connect(str(archive_db_path))
    ensure_archive_schema(archive_conn)

    public_conn: sqlite3.Connection | None = None
    if public_db_path.parent.exists():
        public_conn = sqlite3.connect(str(public_db_path))
        ensure_public_telemetry_schema(public_conn)

    now_dt = datetime.now(timezone.utc)
    now_iso = utc_now_iso()

    batch_keys = assign_batch_role_keys(opps)

    to_fetch: list[tuple[dict[str, Any], str, str, str | None, str | None]] = []
    if not no_fetch:
        for idx, opp in enumerate(opps):
            if not isinstance(opp, dict):
                continue
            url = str(opp.get("url") or opp.get("applyUrl") or "").strip()
            if not url.startswith(("http://", "https://")):
                continue
            rkey = batch_keys.get(idx) or make_role_key(opp)
            st = archive_conn.execute(
                "SELECT etag, last_modified, last_checked_utc, snapshot_count FROM jd_fetch_state WHERE role_key = ?",
                (rkey,),
            ).fetchone()
            prev_snaps = int(st[3] or 0) if st else 0
            etag = (st[0] if st else None) if prev_snaps > 0 else None
            lm = (st[1] if st else None) if prev_snaps > 0 else None
            last_chk = parse_iso_utc(st[2]) if st else None
            if not force_refetch and last_chk is not None:
                age_hrs = (now_dt - last_chk).total_seconds() / 3600.0
                if age_hrs < drift_hours and not (js_fallback and prev_snaps == 0):
                    continue
            to_fetch.append((opp, rkey, url, etag, lm))

    fetched = 0
    not_modified = 0
    new_snapshots = 0
    new_diffs = 0
    attachments_found = 0
    js_rescued = 0

    if to_fetch:
        def _worker(job: tuple[dict[str, Any], str, str, str | None, str | None]) -> tuple[dict[str, Any], str, str, dict[str, Any]]:
            opp, rkey, url, etag, lm = job
            res = fetch_full_spec_payload(url, role_title=str(opp.get("title") or ""), etag=etag, last_modified=lm)
            return opp, rkey, url, res

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, len(to_fetch)))) as pool:
            results = list(pool.map(_worker, to_fetch))

        if js_fallback:
            retry_jobs: list[tuple[dict[str, Any], str, str]] = []
            for opp, rkey, url, res in results:
                if res.get("not_modified"):
                    continue
                wc_chk = len(re.findall(r"[A-Za-z0-9]{2,}", str(res.get("combined_text") or "")))
                err_s = str(res.get("error") or "")
                if err_s.startswith("HiBob role no longer listed") or err_s.startswith("Filtered invalid page"):
                    continue
                if res.get("error") or wc_chk < 25:
                    retry_jobs.append((opp, rkey, url))
            if retry_jobs:
                rescued_map = _fetch_js_fallback_batch(retry_jobs, max_js=max_js)
                if rescued_map:
                    patched_results: list[tuple[dict[str, Any], str, str, dict[str, Any]]] = []
                    for opp, rkey, url, res in results:
                        if rkey in rescued_map:
                            js_rescued += 1
                            patched_results.append((opp, rkey, url, rescued_map[rkey]))
                        else:
                            patched_results.append((opp, rkey, url, res))
                    results = patched_results

        for opp, rkey, url, res in results:
            rid = str(opp.get("id") or rkey)
            org = str(opp.get("org") or opp.get("club") or "")
            title = str(opp.get("title") or "")
            status = int(res.get("status") or 0)

            if res.get("not_modified"):
                not_modified += 1
                archive_conn.execute(
                    "UPDATE jd_fetch_state SET last_http_status = 304, last_checked_utc = ? WHERE role_key = ?",
                    (now_iso, rkey),
                )
                continue

            if res.get("error"):
                archive_conn.execute(
                    """
                    INSERT INTO jd_fetch_state (role_key, role_id, url, last_http_status, last_checked_utc)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(role_key) DO UPDATE SET
                        last_http_status = excluded.last_http_status,
                        last_checked_utc = excluded.last_checked_utc
                    """,
                    (rkey, rid, url, status, now_iso),
                )
                continue

            fetched += 1
            combined = str(res.get("combined_text") or "").strip()
            word_count = len(re.findall(r"[A-Za-z0-9]{2,}", combined))
            if word_count < 20:
                archive_conn.execute(
                    """
                    INSERT INTO jd_fetch_state (role_key, role_id, url, etag, last_modified, last_http_status, last_checked_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(role_key) DO UPDATE SET
                        etag = excluded.etag,
                        last_modified = excluded.last_modified,
                        last_http_status = excluded.last_http_status,
                        last_checked_utc = excluded.last_checked_utc
                    """,
                    (rkey, rid, url, res.get("etag"), res.get("last_modified"), status, now_iso),
                )
                continue

            chash = compute_canonical_hash(combined)
            sections = parse_sections(combined)
            signals = extract_spec_signals(combined, sections)
            att_urls = list(res.get("attachment_urls") or [])
            if att_urls:
                attachments_found += 1

            prev_row = archive_conn.execute(
                """
                SELECT snapshot_id, captured_utc, content_hash, combined_text, signals_json
                FROM jd_snapshots
                WHERE role_key = ?
                ORDER BY captured_utc DESC, snapshot_id DESC
                LIMIT 1
                """,
                (rkey,),
            ).fetchone()

            is_new_hash = prev_row is None or prev_row[2] != chash
            curr_snap_id: int | None = None
            diff_obj: dict[str, Any] | None = None

            if is_new_hash:
                cur = archive_conn.execute(
                    """
                    INSERT OR IGNORE INTO jd_snapshots (
                        role_key, role_id, org, title, url, captured_utc, source_kind,
                        attachment_urls, content_hash, word_count, clean_html_text,
                        attachment_text, combined_text, sections_json, signals_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rkey, rid, org, title, url, now_iso, str(res.get("source_kind") or "html"),
                        json.dumps(att_urls), chash, word_count,
                        str(res.get("clean_html_text") or ""),
                        str(res.get("attachment_text") or ""),
                        combined,
                        json.dumps(sections, ensure_ascii=False),
                        json.dumps(signals, ensure_ascii=False),
                    ),
                )
                if cur.rowcount > 0:
                    curr_snap_id = int(cur.lastrowid)
                    new_snapshots += 1
                    if prev_row is not None:
                        diff_obj = compute_snapshot_diff(
                            {
                                "snapshot_id": prev_row[0],
                                "captured_utc": prev_row[1],
                                "combined_text": prev_row[3],
                                "signals_json": prev_row[4],
                            },
                            combined,
                            signals,
                            now_iso,
                        )
                        if diff_obj is not None:
                            archive_conn.execute(
                                """
                                INSERT INTO jd_diffs (
                                    role_key, prev_snapshot_id, curr_snapshot_id, diff_utc,
                                    days_between, change_ratio, added_lines_json, removed_lines_json,
                                    softening_flags, urgency_flags, diff_summary
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    rkey, prev_row[0], curr_snap_id, now_iso,
                                    diff_obj["days_between"], diff_obj["change_ratio"],
                                    json.dumps(diff_obj["added_lines"], ensure_ascii=False),
                                    json.dumps(diff_obj["removed_lines"], ensure_ascii=False),
                                    json.dumps(diff_obj["softening_flags"]),
                                    json.dumps(diff_obj["urgency_flags"]),
                                    diff_obj["diff_summary"],
                                ),
                            )
                            new_diffs += 1

            snap_cnt = int(
                archive_conn.execute("SELECT COUNT(*) FROM jd_snapshots WHERE role_key = ?", (rkey,)).fetchone()[0]
            )
            archive_conn.execute(
                """
                INSERT INTO jd_fetch_state (
                    role_key, role_id, url, etag, last_modified, last_http_status,
                    last_checked_utc, last_changed_utc, latest_hash, snapshot_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(role_key) DO UPDATE SET
                    role_id = excluded.role_id,
                    url = excluded.url,
                    etag = excluded.etag,
                    last_modified = excluded.last_modified,
                    last_http_status = excluded.last_http_status,
                    last_checked_utc = excluded.last_checked_utc,
                    last_changed_utc = CASE WHEN ? THEN excluded.last_changed_utc ELSE jd_fetch_state.last_changed_utc END,
                    latest_hash = excluded.latest_hash,
                    snapshot_count = excluded.snapshot_count
                """,
                (
                    rkey, rid, url, res.get("etag"), res.get("last_modified"), status,
                    now_iso, now_iso, chash, snap_cnt, 1 if is_new_hash else 0,
                ),
            )

            if public_conn is not None:
                pub_snap_cnt = snap_cnt
                soft_flags = diff_obj["softening_flags"] if diff_obj else []
                urg_flags = diff_obj["urgency_flags"] if diff_obj else list(signals.get("urgency_hits") or [])
                d_sum = diff_obj["diff_summary"] if diff_obj else ""
                # Preserve snapshot continuity & detect hash drift on ephemeral CI runners (zero verbatim text)
                pub_prev = public_conn.execute(
                    "SELECT content_hash, snapshot_count, word_count, essential_count FROM jd_spec_telemetry WHERE role_key = ?",
                    (rkey,),
                ).fetchone()
                if pub_prev is not None and prev_row is None:
                    prev_pub_hash, prev_pub_cnt, prev_pub_wc, prev_pub_ess = pub_prev
                    if prev_pub_hash == chash:
                        pub_snap_cnt = max(snap_cnt, int(prev_pub_cnt or 1))
                    else:
                        pub_snap_cnt = max(snap_cnt, int(prev_pub_cnt or 1) + 1)
                        if not d_sum:
                            d_sum = f"Spec revised in live feed (words {prev_pub_wc} -> {word_count}; essential {prev_pub_ess} -> {int(signals.get('essential_count', 0))})."
                public_conn.execute(
                    """
                    INSERT INTO jd_spec_telemetry (
                        role_key, role_id, org, title, url, captured_utc, source_kind,
                        content_hash, word_count, snapshot_count, essential_count,
                        desirable_count, has_attachment, attachment_url,
                        softening_flags, urgency_flags, diff_summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(role_key) DO UPDATE SET
                        role_id = excluded.role_id,
                        url = excluded.url,
                        captured_utc = excluded.captured_utc,
                        source_kind = excluded.source_kind,
                        content_hash = excluded.content_hash,
                        word_count = excluded.word_count,
                        snapshot_count = excluded.snapshot_count,
                        essential_count = excluded.essential_count,
                        desirable_count = excluded.desirable_count,
                        has_attachment = excluded.has_attachment,
                        attachment_url = excluded.attachment_url,
                        softening_flags = CASE WHEN excluded.diff_summary != '' THEN excluded.softening_flags ELSE jd_spec_telemetry.softening_flags END,
                        urgency_flags = CASE WHEN excluded.diff_summary != '' THEN excluded.urgency_flags ELSE jd_spec_telemetry.urgency_flags END,
                        diff_summary = CASE WHEN excluded.diff_summary != '' THEN excluded.diff_summary ELSE jd_spec_telemetry.diff_summary END
                    """,
                    (
                        rkey, rid, org, title, url, now_iso, str(res.get("source_kind") or "html"),
                        chash, word_count, pub_snap_cnt,
                        int(signals.get("essential_count", 0)),
                        int(signals.get("desirable_count", 0)),
                        1 if att_urls else 0,
                        att_urls[0] if att_urls else "",
                        json.dumps(soft_flags),
                        json.dumps(urg_flags),
                        d_sum,
                    ),
                )

        archive_conn.commit()
        if public_conn is not None:
            public_conn.commit()

    projected = 0
    for idx, opp in enumerate(opps):
        if not isinstance(opp, dict):
            continue
        rkey = batch_keys.get(idx) or make_role_key(opp)
        spec_proj = _load_latest_spec_projection(archive_conn, public_conn, rkey)
        if spec_proj:
            jd_intel = opp.get("jd_intel")
            if not isinstance(jd_intel, dict):
                jd_intel = {}
                opp["jd_intel"] = jd_intel
            jd_intel["spec_intel"] = spec_proj
            projected += 1

    if projected > 0:
        opps_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    archive_conn.close()
    if public_conn is not None:
        public_conn.close()

    return {
        "roles": len(opps),
        "fetched": fetched,
        "not_modified": not_modified,
        "new_snapshots": new_snapshots,
        "new_diffs": new_diffs,
        "attachments": attachments_found,
        "projected": projected,
        "js_rescued": js_rescued,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Split-DB Full JD & PDF/DOCX Spec Archiver + Version Differ")
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    ap.add_argument("--archive-db", type=Path, default=DEFAULT_ARCHIVE_DB, help="Private local SQLite archive (gitignored)")
    ap.add_argument("--public-db", type=Path, default=DEFAULT_PUBLIC_DB, help="Public scouting_history.db (derived telemetry only)")
    ap.add_argument("--enrich-live", action="store_true", help="Archive live role specs and project compact spec_intel into opportunities.json")
    ap.add_argument("--no-fetch", action="store_true", help="Offline mode: project cached telemetry only")
    ap.add_argument("--drift-hours", type=float, default=24.0, help="Skip HTTP re-check if checked within N hours")
    ap.add_argument("--force-refetch", action="store_true", help="Bypass drift-hours window and re-check all live URLs")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--js-fallback", action="store_true", help="Fallback to curl_cffi + Playwright Chromium for 403/JS-only boards")
    ap.add_argument("--max-js", type=int, default=20, help="Max unique URLs to process in JS fallback pass")
    args = ap.parse_args()

    if not args.enrich_live:
        ap.print_help()
        return

    st = sync_live_specs(
        opps_path=args.opps,
        archive_db_path=args.archive_db,
        public_db_path=args.public_db,
        no_fetch=args.no_fetch,
        drift_hours=args.drift_hours,
        force_refetch=args.force_refetch,
        workers=args.workers,
        js_fallback=args.js_fallback,
        max_js=args.max_js,
    )
    print(
        f"[JD Archive] Roles={st['roles']} | Fetched={st['fetched']} (304={st['not_modified']}) | "
        f"NewSnapshots={st['new_snapshots']} | Diffs={st['new_diffs']} | Attachments={st['attachments']} | JSRescued={st.get('js_rescued', 0)} | Projected={st['projected']}"
    )


if __name__ == "__main__":
    main()
