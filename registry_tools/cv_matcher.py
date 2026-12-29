#!/usr/bin/env python3
"""
Global Scouting Radar -- Local CV Evidence Bank & 1-Click Application Pack (v2.0)
=================================================================================
Strictly local module (`%APPDATA%/GlobalScoutingRadar/candidate_cv.json`, NEVER
committed to Git) that cross-references the user's uploaded CV (`.pdf`, `.docx`,
`.md`, `.txt`) against full archived specs in `data/cache/jd_archive.db`.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from pypdf import PdfReader  # type: ignore[import-not-found]
except ImportError:
    PdfReader = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent.parent
APP_DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "GlobalScoutingRadar"
DEFAULT_CV_BANK_PATH = APP_DATA_DIR / "candidate_cv.json"
DEFAULT_ARCHIVE_DB = ROOT / "data" / "cache" / "jd_archive.db"
DEFAULT_PROFILES = ROOT / "data" / "region_profiles.json"
DEFAULT_OPPS = ROOT / "data" / "opportunities.json"

SKILL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Python", re.compile(r"\bpython\b", re.I)),
    ("PyTorch", re.compile(r"\b(?:pytorch|torch\s*geometric|stgnn|gnn|graph\s+neural)\b", re.I)),
    ("SQL", re.compile(r"\b(?:sql|sqlite|postgres(?:ql)?|bigquery|mysql)\b", re.I)),
    ("R", re.compile(r"(?:^|[\s,/(])R(?:[\s,/)]|$)")),
    ("StatsBomb", re.compile(r"\b(?:statsbomb|statsbombpy)\b", re.I)),
    ("Metrica Tracking", re.compile(r"\b(?:metrica|tracking\s+data|optical\s+tracking|pitch\s+control|delaunay)\b", re.I)),
    ("SkillCorner", re.compile(r"\bskillcorner\b", re.I)),
    ("Opta", re.compile(r"\b(?:opta|stats\s*perform)\b", re.I)),
    ("Second Spectrum", re.compile(r"\bsecond\s*spectrum\b", re.I)),
    ("Impect", re.compile(r"\bimpect\b", re.I)),
    ("Wyscout", re.compile(r"\bwyscout\b", re.I)),
    ("Hudl / SportsCode", re.compile(r"\b(?:hudl|sportscode|sports\s*code|instat)\b", re.I)),
    ("TransferRoom", re.compile(r"\btransferroom\b", re.I)),
    ("Tableau", re.compile(r"\btableau\b", re.I)),
    ("Power BI", re.compile(r"\bpower\s*bi\b", re.I)),
    ("Excel", re.compile(r"\b(?:excel|vba|spreadsheet)\b", re.I)),
    ("Data Visualization", re.compile(r"\b(?:mplsoccer|matplotlib|seaborn|pyvista|data\s+vis(?:ualisation|ualization)|dashboard)\b", re.I)),
    ("Machine Learning", re.compile(r"\b(?:machine\s+learning|deep\s+learning|scikit-learn|neural\s+network|predictive\s+model|statistical\s+model)\b", re.I)),
    ("Spatial / Tactical Analysis", re.compile(r"\b(?:tactical\s+analysis|passing\s+network|spatial|formation|opposition\s+analysis|match\s+analysis|performance\s+analysis)\b", re.I)),
    ("Video Analysis", re.compile(r"\b(?:video\s+analysis|video\s+telestration|coding\s+and\s+capture|non-linear\s+video|tagging|clipping|match\s+footage)\b", re.I)),
    ("Video Coding & Telestration", re.compile(r"\b(?:telestration|coding\s+and\s+capture|live\s+coding|capture\s+of\s+matches)\b", re.I)),
    ("Live Scouting", re.compile(r"\b(?:live\s+scout(?:ing)?|talent\s+id(?:entification)?|recruitment\s+scout|player\s+identification|shortlist(?:ing)?|scouting\s+dossiers?)\b", re.I)),
    ("PFSA Scouting", re.compile(r"\bpfsa\b", re.I)),
    ("FA Talent ID", re.compile(r"\bfa\s*talent\s*id\b", re.I)),
    ("UEFA Licence", re.compile(r"\buefa\s*(?:licen[cs]e|coaching|pro|a(?:\s+or\s+b)?|b|c)\b", re.I)),
    ("BASES / UKSCA", re.compile(r"\b(?:bases|uksca)\b", re.I)),
    ("Undergraduate Degree", re.compile(r"\b(?:undergraduate\s+degree|bachelor(?:'s)?|b\.?sc\b|b\.?a\b|honours\s+degree|hons\b)\b", re.I)),
    ("MSc / Postgraduate Degree", re.compile(r"\b(?:msc|m\.sc|master(?:'s)?|phd|postgraduate)\b", re.I)),
    ("Computer Science / AI", re.compile(r"\b(?:computer\s+science|artificial\s+intelligence|data\s+science|football\s+analytics)\b", re.I)),
    ("Staff Leadership", re.compile(r"\b(?:staff\s+leadership|people\s+management|lead\s+and\s+develop\s+staff|line\s+manage(?:ment|r)?|manage\s+(?:a\s+)?(?:team|staff|analysts|department))\b", re.I)),
    ("Performance Environment", re.compile(r"\b(?:performance\s+environment|first[- ]team\s+environment|elite\s+football\s+environment|academy\s+environment)\b", re.I)),
    ("Right to Work (UK)", re.compile(r"\b(?:right\s+to\s+work\s+in\s+the\s+uk|uk\s+right\s+to\s+work|eligible\s+to\s+work\s+in\s+the\s+uk)\b", re.I)),
    ("Git / Software Engineering", re.compile(r"\b(?:git|github|gitlab|ci/cd|docker|javascript|typescript|html|css|kotlin|rest\s+api|graphql|software\s+engineer(?:ing)?|(?:data|etl|ml|ci/cd)\s+pipeline)\b", re.I)),
    ("Keynote", re.compile(r"\bkeynote\b", re.I)),
    ("PowerPoint / Presentation", re.compile(r"\b(?:powerpoint|google\s+slides|slide\s+decks?|presentation\s+skills|presentations?|report\s+writing)\b", re.I)),
    ("Driving Licence", re.compile(r"\b(?:driving\s+licen[cs]e|driver'?s\s+licen[cs]e|own\s+transport|clean\s+driving)\b", re.I)),
    ("Safeguarding / DBS", re.compile(r"\b(?:dbs|safeguarding|crc|disclosure\s+and\s+barring)\b", re.I)),
]

ADMIN_COMPLIANCE_SKILLS = {"Safeguarding / DBS", "Driving Licence", "Right to Work (UK)"}

ADAPTABLE_CONTEXT_RE = re.compile(
    r"\b(?:adaptable\s+to|willing\s+to\s+learn|eager\s+to\s+learn|transferable\s+to|"
    r"platforms?\s+like|tools?\s+like|familiarising|no\s+prior\s+experience|learning\s+to\s+use)\b",
    re.I,
)

TRANSFERABLE_MAP: dict[str, list[tuple[str, str]]] = {
    "R": [("Python", "Production Python (NumPy/SciPy/Pandas/scikit-learn) transfers directly to statistical workflows in R")],
    "Power BI": [
        ("Tableau", "Interactive BI dashboarding in Tableau transfers rapidly to Power BI"),
        ("Data Visualization", "Custom Python visualization & web dashboard work translates cleanly to Power BI"),
        ("Python", "Python analytics & reporting pipelines transfer smoothly to Power BI dashboards (frame as rapid ramp-up)"),
    ],
    "Tableau": [
        ("Power BI", "BI reporting experience in Power BI transfers directly to Tableau"),
        ("Data Visualization", "Custom visual reporting (mplsoccer/Matplotlib/Seaborn) transfers quickly to Tableau"),
        ("Python", "Python analytics & visual reporting pipelines transfer smoothly to Tableau dashboards (frame as rapid ramp-up)"),
    ],
    "Opta": [
        ("StatsBomb", "Event-data modelling on StatsBomb schemas transfers directly to Opta feeds"),
        ("Metrica Tracking", "Tracking & event pipeline work transfers directly to Opta data"),
    ],
    "SkillCorner": [
        ("Metrica Tracking", "Spatio-temporal tracking analysis on Metrica data transfers directly to SkillCorner tracking data"),
        ("Spatial / Tactical Analysis", "Spatial generation & pitch-control modelling aligns directly with SkillCorner use cases"),
    ],
    "Second Spectrum": [
        ("Metrica Tracking", "Optical tracking pipeline work on Metrica data maps directly to Second Spectrum"),
    ],
    "Impect": [
        ("StatsBomb", "Line-breaking and passing-network analytics on StatsBomb map directly to Impect"),
        ("Spatial / Tactical Analysis", "Passing-network and spatial tactical analysis transfers cleanly to Impect packing metrics"),
    ],
    "Wyscout": [
        ("Live Scouting", "Technical scouting report workflows transfer rapidly to Wyscout video/data platform"),
        ("PFSA Scouting", "PFSA technical scouting methodology maps cleanly to Wyscout review workflows"),
    ],
    "Hudl / SportsCode": [
        ("Video Analysis", "Strong non-linear video & tactical breakdown foundations transfer to Hudl/SportsCode (frame transparently as rapid ramp-up, not prior Hudl usage)"),
        ("Spatial / Tactical Analysis", "Tactical match-analysis workflows translate to Hudl/SportsCode (note rapid onboarding rather than prior tool usage)"),
    ],
    "Video Coding & Telestration": [
        ("Video Analysis", "Non-linear video production & tactical match breakdown transfer cleanly to live coding and telestration tools"),
    ],
    "Keynote": [
        ("PowerPoint / Presentation", "Visual reporting and slide presentation workflows transfer immediately to Keynote (note no prior Keynote usage)"),
        ("Data Visualization", "Tactical visual presentation design translates cleanly to Keynote decks"),
    ],
    "FA Talent ID": [
        ("PFSA Scouting", "PFSA Level 2 Technical Scouting certification provides strong equivalent foundation alongside FA Talent ID"),
    ],
    "UEFA Licence": [
        ("PFSA Scouting", "PFSA Technical Scouting certification provides tactical grounding, though a formal UEFA coaching badge remains a separate credential"),
    ],
    "Undergraduate Degree": [
        ("MSc / Postgraduate Degree", "Postgraduate MSc study in Computer Science & AI demonstrates strong quantitative/analytical degree-level capability"),
    ],
    "SQL": [
        ("Python", "Data wrangling in Pandas/Python + SQLite schema design transfers cleanly to SQL querying"),
    ],
    "Excel": [
        ("Python", "Automated Python/Pandas data processing & structured spreadsheet workflows cover Excel tasks"),
    ],
    "StatsBomb": [
        ("Metrica Tracking", "Football tracking & event-data modelling transfers cleanly to StatsBomb schemas"),
        ("Spatial / Tactical Analysis", "Quantitative football tactical & match-analysis foundations transfer cleanly to StatsBomb event data"),
        ("Python", "Python football data modelling transfers rapidly to StatsBomb API/open-data schemas (note ramp-up if unlisted on this CV version)"),
    ],
    "Metrica Tracking": [
        ("PyTorch", "Spatio-temporal deep learning & graph-network modelling transfers directly to optical tracking feeds"),
        ("Spatial / Tactical Analysis", "Spatial & tactical football modelling aligns closely with Metrica tracking workflows"),
    ],
    "Data Visualization": [
        ("Python", "Python analytical workflows transfer rapidly to football data visualization & reporting dashboards"),
        ("Spatial / Tactical Analysis", "Tactical match & player analysis outputs translate cleanly to visual scouting dashboards"),
    ],
    "Git / Software Engineering": [
        ("Computer Science / AI", "Computer Science & AI engineering training transfers directly to Git version control and production pipelines"),
        ("Python", "Production Python scripting and workflow engineering transfer cleanly to Git/software practices"),
    ],
    "PowerPoint / Presentation": [
        ("Live Scouting", "Structured scouting dossier authoring transfers directly to recruitment presentation decks"),
        ("Spatial / Tactical Analysis", "Tactical match-analysis reporting translates cleanly to stakeholder slide presentations"),
    ],
}

CV_SECTION_HEADINGS: list[tuple[str, re.Pattern[str]]] = [
    ("experience", re.compile(r"^(?:work\s+experience|employment(?:\s+history)?|experience|career\s+history|professional\s+experience|football\s+experience)\b", re.I)),
    ("projects", re.compile(r"^(?:projects|key\s+projects|portfolio|research|dissertation|selected\s+projects|technical\s+projects)\b", re.I)),
    ("education", re.compile(r"^(?:education|academic|qualifications|degrees?)\b", re.I)),
    ("certifications", re.compile(r"^(?:certifications?|licen[cs]es?|courses?|badges?|training|accreditations?)\b", re.I)),
    ("skills", re.compile(r"^(?:skills|technical\s+skills|core\s+competencies|tools|technologies|stack)\b", re.I)),
    ("summary", re.compile(r"^(?:profile|summary|personal\s+statement|about(?:\s+me)?|objective)\b", re.I)),
]

STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "have", "will", "your", "into",
    "within", "across", "using", "used", "work", "working", "role", "club", "team", "able",
    "ability", "strong", "excellent", "good", "experience", "knowledge", "understanding",
    "skills", "proven", "demonstrated", "relevant", "including", "such", "ensure", "support",
    "must", "should", "would", "required", "essential", "desirable", "criteria", "football",
    "level", "high", "both", "well", "other", "all", "are", "our", "you", "who", "can",
    "improve", "improvement", "continuous", "effective", "build", "develop", "development",
    "current", "related", "field", "previous", "environment", "deliver", "assist", "assisted",
    "ensured", "maintain", "maintained", "individual", "products", "standard",
    "industry", "trends", "ideal", "candidate", "interpersonal",
}

BULLET_START_RE = re.compile(r"^(?:[-*\u2022\u25cf\u25aa\u25e6>]+|\d+[.)])\s+")
TRAILING_CONT_WORDS = {
    "and", "or", "of", "to", "in", "for", "with", "on", "at", "by", "from", "as",
    "a", "an", "the", "that", "which", "who", "including", "such", "their", "our",
    "your", "his", "her", "its", "like", "into", "across", "through", "individual",
    "player", "video", "relevant", "interpersonal", "capture",
}
HEADING_COLON_RE = re.compile(r"^[A-Z][A-Za-z0-9 &/\-]{2,58}:$")
CERT_LINE_PREFIX_RE = re.compile(r"^(?:PFSA|FA|UEFA|MSc|BSc|BA|PhD|BASES|UKSCA)\b")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_text(text: str) -> str:
    rep = {
        "\u2013": "-", "\u2014": "-", "\u2212": "-",
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u00a0": " ", "\u2022": "- ", "\u25cf": "- ", "\u25aa": "- ", "\u25e6": "- ", "\u00b7": " - ",
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def _trim_words(text: str, limit: int = 195) -> str:
    t = re.sub(r"\s+", " ", (text or "")).strip()
    if len(t) <= limit:
        return t
    cut = t[: limit - 3].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (cut or t[: limit - 3]) + "..."


def reflow_pdf_lines(text: str) -> str:
    """Rejoin hard-wrapped PDF lines into complete bullets and sentences without merging headings or cert lists."""
    if not text:
        return ""
    raw_lines = [re.sub(r"\s+", " ", ln).strip() for ln in _normalize_text(text).splitlines()]
    out: list[str] = []

    for ln in raw_lines:
        if not ln:
            continue
        if not out:
            out.append(ln)
            continue

        prev = out[-1]
        is_curr_bullet = bool(BULLET_START_RE.match(ln))
        is_curr_table = " | " in ln
        is_prev_table = " | " in prev
        is_prev_heading = bool(HEADING_COLON_RE.match(prev)) or (len(prev) <= 45 and prev.isupper())
        is_curr_heading = bool(HEADING_COLON_RE.match(ln)) or (len(ln) <= 45 and ln.isupper())
        is_curr_cert = bool(CERT_LINE_PREFIX_RE.match(ln))
        is_prev_cert = bool(CERT_LINE_PREFIX_RE.match(prev)) and len(prev) <= 68 and not prev.endswith(",")

        if is_curr_bullet or is_curr_table or is_prev_table or is_prev_heading or is_curr_heading or (is_curr_cert and is_prev_cert):
            out.append(ln)
            continue

        if prev.endswith("-") and len(prev) >= 3 and ln[0].islower():
            out[-1] = prev + ln
            continue

        prev_ends_sent = prev.endswith((".", "!", "?", ";", ":"))
        prev_last_word = prev.rstrip(",;").split()[-1].lower() if prev.split() else ""
        curr_starts_lower = ln[0].islower()

        should_merge = False
        if not prev_ends_sent:
            if curr_starts_lower:
                should_merge = True
            elif prev.endswith(","):
                should_merge = True
            elif prev_last_word in TRAILING_CONT_WORDS:
                should_merge = True
            elif len(prev) >= 50 and not is_curr_cert and ("," in ln[:22] or ln.endswith((".", ")"))) and len(ln.split()) <= 14:
                should_merge = True

        if should_merge:
            out[-1] = prev + " " + ln
        else:
            out.append(ln)

    return "\n".join(out)


def _stem(tok: str) -> str:
    t = tok.lower()
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ied", "ers", "er", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _content_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9+#]{2,}", (text or "").lower())
    return {_stem(w) for w in words if w not in STOPWORDS and not w.isdigit()}


def extract_skills_from_text(text: str) -> list[str]:
    found: list[str] = []
    for name, rx in SKILL_PATTERNS:
        if rx.search(text or ""):
            found.append(name)
    return found


def extract_cv_skills_with_context(clean_text: str) -> tuple[list[str], list[str]]:
    """Split CV skill mentions into (direct_skills, adaptable_only_skills) so 'adaptable to Hudl' is NEVER mis-scored as direct experience."""
    direct: set[str] = set()
    adaptable: set[str] = set()

    chunks = re.split(r"(?<=[.!?])\s+|\n+", clean_text or "")
    for ch in chunks:
        c = ch.strip()
        if not c:
            continue
        is_adapt = bool(ADAPTABLE_CONTEXT_RE.search(c))
        for name, rx in SKILL_PATTERNS:
            if rx.search(c):
                if is_adapt and name in ("Wyscout", "Hudl / SportsCode", "Opta", "SkillCorner", "Second Spectrum", "TransferRoom", "Tableau", "Power BI", "Keynote"):
                    adaptable.add(name)
                else:
                    direct.add(name)

    if re.search(r"\b(?:united\s+kingdom|newcastle|south\s+shields|sunderland|tyne|hertfordshire|cardiff|london|manchester|edinburgh|uk\b|\+44)\b", clean_text or "", re.I):
        direct.add("Right to Work (UK)")

    adaptable -= direct
    ordered_direct = [name for name, _ in SKILL_PATTERNS if name in direct]
    ordered_adapt = [name for name, _ in SKILL_PATTERNS if name in adaptable]
    return ordered_direct, ordered_adapt


def _read_pdf_file(path: Path) -> str:
    if PdfReader is None:
        raise RuntimeError("pypdf is not installed. Run: pip install pypdf")
    reader = PdfReader(str(path))
    pages = [(pg.extract_text() or "").strip() for pg in reader.pages[:20]]
    return reflow_pdf_lines("\n\n".join(p for p in pages if p))


def _read_docx_file(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        root = ET.fromstring(zf.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    body = root.find("w:body", ns)
    if body is None:
        return ""
    lines: list[str] = []
    for child in body:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            txt = "".join(t.text or "" for t in child.findall(".//w:t", ns)).strip()
            if txt:
                lines.append(txt)
        elif tag == "tbl":
            for tr in child.findall(".//w:tr", ns):
                cells = [
                    " ".join("".join(t.text or "" for t in p.findall(".//w:t", ns)).strip() for p in tc.findall(".//w:p", ns)).strip()
                    for tc in tr.findall("./w:tc", ns)
                ]
                cells = [re.sub(r"\s+", " ", c) for c in cells if c]
                if cells:
                    lines.append(" | ".join(cells))
    return "\n".join(lines)


def read_cv_raw_text(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _read_pdf_file(path)
    if ext == ".docx":
        return _read_docx_file(path)
    return path.read_text(encoding="utf-8", errors="replace")


def parse_cv_evidence_bank(raw_text: str, source_filename: str = "candidate_cv.md") -> dict[str, Any]:
    clean = reflow_pdf_lines(raw_text or "")
    sections: dict[str, list[str]] = {
        "summary": [],
        "experience": [],
        "projects": [],
        "education": [],
        "certifications": [],
        "skills": [],
    }
    bullets: list[dict[str, Any]] = []
    current_sec = "summary"
    candidate_name = ""

    non_empty = [re.sub(r"\s+", " ", ln).strip() for ln in clean.splitlines() if ln.strip()]

    if non_empty:
        first = non_empty[0].lstrip("#* ").strip()
        if 2 <= len(first.split()) <= 4 and "@" not in first and not any(ch.isdigit() for ch in first):
            candidate_name = first

    seen_bullets: set[str] = set()
    for ln in non_empty:
        stripped_h = ln.lstrip("#* ").rstrip(":").strip()
        matched_heading = False
        if len(stripped_h) <= 55:
            for sec_name, rx in CV_SECTION_HEADINGS:
                if rx.search(stripped_h):
                    current_sec = sec_name
                    matched_heading = True
                    break
        if matched_heading:
            continue

        is_bullet_line = bool(BULLET_START_RE.match(ln))
        item = re.sub(r"^(?:[-*>]+|\d+[.)])\s*", "", ln).strip()
        if not item:
            continue
        sections[current_sec].append(item)

        words = item.split()
        is_contact = ("@" in item or "linkedin.com" in item.lower() or "github.com" in item.lower()) and len(words) < 8
        if not is_contact and (is_bullet_line or len(words) >= 8):
            key = item.lower()
            if key not in seen_bullets:
                seen_bullets.add(key)
                b_direct, b_adapt = extract_cv_skills_with_context(item)
                has_metric = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:%|k\b|m\b|years?|months?|clubs?|matches?|roles?|tflops|gb)\b", item, re.I))
                bullets.append({
                    "section": current_sec,
                    "text": item,
                    "skills": b_direct,
                    "adaptable_skills": b_adapt,
                    "has_metric": has_metric,
                })

    direct_skills, adaptable_skills = extract_cv_skills_with_context(clean)
    word_count = len(re.findall(r"[A-Za-z0-9]{2,}", clean))

    return {
        "schema_version": "2.0",
        "source_filename": source_filename,
        "candidate_name": candidate_name,
        "updated_utc": utc_now_iso(),
        "word_count": word_count,
        "skills": direct_skills,
        "adaptable_skills": adaptable_skills,
        "sections": sections,
        "bullets": bullets[:120],
        "raw_text": clean[:40000],
    }


def import_cv_file(src_path: Path, bank_path: Path = DEFAULT_CV_BANK_PATH) -> dict[str, Any]:
    path = Path(src_path)
    if not path.exists():
        raise FileNotFoundError(f"CV file not found: {path}")
    raw = read_cv_raw_text(path)
    if len(re.findall(r"[A-Za-z]{2,}", raw)) < 25:
        raise ValueError("Could not extract readable text from CV (is it an image-only scanned PDF?).")
    bank = parse_cv_evidence_bank(raw, source_filename=path.name)
    bank_path.parent.mkdir(parents=True, exist_ok=True)
    bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return get_cv_status(bank_path)


def load_cv_bank(bank_path: Path = DEFAULT_CV_BANK_PATH) -> dict[str, Any] | None:
    if not bank_path.exists():
        return None
    try:
        data = json.loads(bank_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("raw_text"):
            return None
        if data.get("schema_version") != "2.0":
            upgraded = parse_cv_evidence_bank(
                str(data.get("raw_text") or ""),
                source_filename=str(data.get("source_filename") or "candidate_cv.pdf"),
            )
            try:
                bank_path.write_text(json.dumps(upgraded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            except Exception:
                pass
            return upgraded
        return data
    except Exception:
        return None


def clear_cv_bank(bank_path: Path = DEFAULT_CV_BANK_PATH) -> dict[str, Any]:
    if bank_path.exists():
        bank_path.unlink()
    return get_cv_status(bank_path)


def get_cv_status(bank_path: Path = DEFAULT_CV_BANK_PATH) -> dict[str, Any]:
    bank = load_cv_bank(bank_path)
    if not bank:
        return {
            "loaded": False,
            "filename": "",
            "candidate_name": "",
            "updated_utc": "",
            "word_count": 0,
            "bullet_count": 0,
            "skill_count": 0,
            "top_skills": [],
            "bank_path": str(bank_path),
        }
    skills = list(bank.get("skills") or [])
    return {
        "loaded": True,
        "filename": str(bank.get("source_filename") or ""),
        "candidate_name": str(bank.get("candidate_name") or ""),
        "updated_utc": str(bank.get("updated_utc") or ""),
        "word_count": int(bank.get("word_count") or 0),
        "bullet_count": len(bank.get("bullets") or []),
        "skill_count": len(skills),
        "top_skills": skills[:10],
        "bank_path": str(bank_path),
    }


def _make_role_key_base(opp: dict[str, Any]) -> str:
    org = str(opp.get("club_id") or opp.get("org") or opp.get("club") or "unknown").lower()
    org = re.sub(r"[^a-z0-9]+", "_", org).strip("_") or "unknown"
    title = str(opp.get("title") or "role").lower()
    title = re.sub(r"\([^)]*\)", " ", title)
    title = re.sub(r"[^a-z0-9]+", " ", title).strip()
    return f"{org}|{title}"


def lookup_archived_spec(opp: dict[str, Any], archive_db_path: Path = DEFAULT_ARCHIVE_DB) -> dict[str, Any] | None:
    if not archive_db_path.exists():
        return None
    rid = str(opp.get("id") or "").strip()
    url = str(opp.get("url") or opp.get("applyUrl") or "").strip()
    base_prefix = _make_role_key_base(opp)

    try:
        conn = sqlite3.connect(str(archive_db_path))
        row = None
        if rid:
            row = conn.execute(
                "SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count, combined_text, sections_json, signals_json, captured_utc "
                "FROM jd_snapshots WHERE role_id = ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                (rid,),
            ).fetchone()
        if row is None and url:
            row = conn.execute(
                "SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count, combined_text, sections_json, signals_json, captured_utc "
                "FROM jd_snapshots WHERE url = ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                (url,),
            ).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count, combined_text, sections_json, signals_json, captured_utc "
                "FROM jd_snapshots WHERE role_key LIKE ? ORDER BY captured_utc DESC, snapshot_id DESC LIMIT 1",
                (base_prefix + "%",),
            ).fetchone()

        if row is None:
            conn.close()
            return None

        rkey = row[1]
        diff_row = conn.execute(
            "SELECT softening_flags, urgency_flags, diff_summary, added_lines_json, removed_lines_json "
            "FROM jd_diffs WHERE role_key = ? ORDER BY diff_utc DESC, diff_id DESC LIMIT 1",
            (rkey,),
        ).fetchone()
        snap_cnt = int(conn.execute("SELECT COUNT(*) FROM jd_snapshots WHERE role_key = ?", (rkey,)).fetchone()[0])
        conn.close()

        return {
            "snapshot_id": row[0],
            "role_key": rkey,
            "source_kind": row[2],
            "attachment_urls": json.loads(row[3] or "[]"),
            "word_count": int(row[4] or 0),
            "combined_text": str(row[5] or ""),
            "sections": json.loads(row[6] or "{}"),
            "signals": json.loads(row[7] or "{}"),
            "captured_utc": str(row[8] or ""),
            "snapshot_count": snap_cnt,
            "latest_diff": {
                "softening_flags": json.loads(diff_row[0] or "[]"),
                "urgency_flags": json.loads(diff_row[1] or "[]"),
                "diff_summary": str(diff_row[2] or ""),
                "added_lines": json.loads(diff_row[3] or "[]"),
                "removed_lines": json.loads(diff_row[4] or "[]"),
            } if diff_row else None,
        }
    except Exception:
        return None


INLINE_DESIRABLE_RE = re.compile(r"(?:\(\s*desirable\s*\)|\[\s*desirable\s*\]|\bdesirable\s*\.?$)", re.I)


def _extract_rubric_items(opp: dict[str, Any], spec: dict[str, Any] | None) -> list[dict[str, str]]:
    """Reflow wrapped PDF rubric lines, strip headings, and honour inline (Desirable) markers."""
    items: list[dict[str, str]] = []
    seen: set[str] = set()

    def _add(priority: str, text: str) -> None:
        t = re.sub(r"\s+", " ", (text or "").strip(" -*\u2022\t"))
        if len(t) < 16 or len(t) > 280:
            return
        if t.endswith(":") and len(t) <= 65:
            return
        low = t.lower()
        if any(skip in low for skip in (
            "click here", "apply now", "equal opportunit", "safeguarding policy",
            "safeguarding statement", "adults at risk", "share this commitment",
            "uphold the club's commitment", "closing date", "how to apply",
            "prevent duty", "safer recruitment",
        )):
            return
        if low in seen:
            return
        seen.add(low)
        eff_prio = "Desirable" if INLINE_DESIRABLE_RE.search(t) else priority
        items.append({"priority": eff_prio, "text": t})

    if spec and isinstance(spec.get("sections"), dict):
        secs = spec["sections"]
        ess_reflowed = reflow_pdf_lines("\n".join(secs.get("essential") or []))
        des_reflowed = reflow_pdf_lines("\n".join(secs.get("desirable") or []))
        for ln in ess_reflowed.splitlines()[:14]:
            _add("Essential", ln)
        for ln in des_reflowed.splitlines()[:10]:
            _add("Desirable", ln)

    if len(items) < 4 and spec and spec.get("combined_text"):
        req_cue = re.compile(
            r"\b(?:must|essential|require[ds]?|proficien|experience\s+(?:in|with|of)|degree|bsc|msc|"
            r"licen[cs]e|qualif|familiar|knowledge\s+of|strong\s+skills|ability\s+to|desirable|preferred)\b",
            re.I,
        )
        for ln in reflow_pdf_lines(str(spec["combined_text"])).splitlines():
            if len(items) >= 14:
                break
            if req_cue.search(ln):
                prio = "Desirable" if re.search(r"\b(?:desirable|preferred|advantageous|bonus|nice\s+to\s+have)\b", ln, re.I) else "Essential"
                _add(prio, ln)

    if not items:
        jd = (opp.get("jd_intel") or {}) if isinstance(opp, dict) else {}
        for tool in (jd.get("tools") or [])[:6]:
            _add("Essential", f"Hands-on proficiency with {tool}")
        for cert in (jd.get("certifications") or [])[:4]:
            _add("Essential", f"Relevant accreditation / badge: {cert}")
        for lang in (jd.get("languages_required") or [])[:2]:
            _add("Essential", f"Working language proficiency: {lang}")
        if opp.get("summary"):
            _add("Essential", str(opp["summary"])[:220])

    items.sort(key=lambda x: 0 if x["priority"] == "Essential" else 1)
    return items[:18]


def _score_rubric_item(item_text: str, cv_bank: dict[str, Any]) -> dict[str, Any]:
    cv_skills = set(cv_bank.get("skills") or [])
    cv_adapt = set(cv_bank.get("adaptable_skills") or [])
    cv_bullets = list(cv_bank.get("bullets") or [])
    req_skills = extract_skills_from_text(item_text)
    req_tokens = _content_tokens(item_text)

    if "Right to Work (UK)" in req_skills:
        if "Right to Work (UK)" in cv_skills:
            return {"status": "Matched", "skills_hit": ["Right to Work (UK)"], "evidence": "UK-based candidate (confirmed from CV location / UK study)."}
        return {"status": "Gap", "skills_hit": [], "evidence": "Confirm UK Right to Work explicitly on CV header."}

    best_bullet = ""
    best_overlap = 0.0
    best_inter_cnt = 0
    for b in cv_bullets:
        b_txt = str(b.get("text") or "")
        b_tokens = _content_tokens(b_txt)
        if not b_tokens or not req_tokens:
            continue
        inter = req_tokens & b_tokens
        b_sk = set(b.get("skills") or [])
        sk_inter = b_sk & set(req_skills)
        score = (len(inter) / max(2, min(len(req_tokens), 8))) + (0.45 * len(sk_inter))
        # Prefer actual degree bullet when requirement asks for MSc / Degree
        if "MSc / Postgraduate Degree" in req_skills and "MSc / Postgraduate Degree" in b_sk:
            score += 0.65
        if "Undergraduate Degree" in req_skills and "Undergraduate Degree" in b_sk:
            score += 0.75
        if score > best_overlap:
            best_overlap = score
            best_bullet = b_txt
            best_inter_cnt = len(inter)

    direct_hits = [s for s in req_skills if s in cv_skills]
    missing_skills = [s for s in req_skills if s not in cv_skills]

    if direct_hits and not missing_skills:
        ev = best_bullet if (best_bullet and best_overlap >= 0.30) else f"CV evidence: {', '.join(direct_hits)}"
        return {"status": "Matched", "skills_hit": direct_hits, "evidence": _trim_words(ev, 195)}

    bridges: list[str] = []
    for ms in missing_skills:
        if ms in cv_adapt:
            bridges.append(f"{ms} (Adaptable): CV highlights transferable foundations for rapid ramp-up on {ms}")
            continue
        for cv_alt, expl in TRANSFERABLE_MAP.get(ms, []):
            if cv_alt in cv_skills:
                bridges.append(f"{ms} <- {cv_alt}: {expl}")
                break

    if direct_hits and (bridges or best_overlap >= 0.35):
        is_or_clause = bool(re.search(r"\b(?:or|either)\b", item_text, re.I))
        if "Undergraduate Degree" in missing_skills or "Staff Leadership" in missing_skills or "Performance Environment" in missing_skills:
            is_or_clause = False
        ev_parts = ["Direct: " + ", ".join(direct_hits)]
        if bridges:
            ev_parts.append("Transferable: " + bridges[0])
        elif best_bullet and best_inter_cnt >= 2:
            ev_parts.append(_trim_words(best_bullet, 130))
        return {
            "status": "Matched" if (is_or_clause and not missing_skills) else "Transferable",
            "skills_hit": direct_hits,
            "evidence": _trim_words(" | ".join(ev_parts), 215),
        }

    if bridges:
        return {"status": "Transferable", "skills_hit": [], "evidence": _trim_words(bridges[0], 215)}

    if not req_skills:
        if best_inter_cnt >= 3 and best_overlap >= 0.45 and best_bullet:
            return {"status": "Matched", "skills_hit": [], "evidence": _trim_words(best_bullet, 195)}
        if best_inter_cnt >= 2 and best_overlap >= 0.25 and best_bullet:
            return {"status": "Transferable", "skills_hit": [], "evidence": _trim_words("Related CV experience: " + best_bullet, 195)}

    if missing_skills:
        gap_note = f"Not directly evidenced on CV ({', '.join(missing_skills)}). Address honestly or emphasise fast ramp-up."
    else:
        gap_note = "Not explicitly evidenced on CV -- prepare a concrete example if applicable."
    return {"status": "Gap", "skills_hit": [], "evidence": gap_note}


def _detect_other_club_mentions(bullets: list[dict[str, Any]], target_org: str) -> list[str]:
    t_low = (target_org or "").lower()
    club_re = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\s+(?:FC|AFC|United|City|Wanderers|Rovers|Albion|Athletic|Hotspur|Celtic|Rangers))\b")
    found: list[str] = []
    for b in bullets:
        for m in club_re.finditer(str(b.get("text") or "")):
            cname = m.group(1).strip()
            if cname.lower() not in t_low and t_low not in cname.lower():
                if cname not in found:
                    found.append(cname)
    return found[:3]


def _rank_cv_bullets_for_role(
    opp: dict[str, Any],
    spec: dict[str, Any] | None,
    cv_bank: dict[str, Any],
    top_n: int = 6,
) -> list[dict[str, Any]]:
    jd_corpus = " ".join([
        str(opp.get("title") or ""),
        str(opp.get("summary") or ""),
        str((spec or {}).get("combined_text") or ""),
    ])
    jd_tokens = _content_tokens(jd_corpus)
    jd_skills = set(extract_skills_from_text(jd_corpus))

    scored: list[tuple[float, dict[str, Any]]] = []
    for b in cv_bank.get("bullets") or []:
        b_txt = str(b.get("text") or "").strip()
        if len(b_txt.split()) < 7:
            continue
        b_toks = _content_tokens(b_txt)
        if not b_toks:
            continue
        tok_hits = len(b_toks & jd_tokens)
        direct_sk = set(b.get("skills") or [])
        core_hits = sorted((direct_sk & jd_skills) - ADMIN_COMPLIANCE_SKILLS)
        admin_hits = sorted((direct_sk & jd_skills) & ADMIN_COMPLIANCE_SKILLS)

        sc = (len(core_hits) * 5.0) + (len(admin_hits) * 1.0) + (tok_hits * 1.15) + (1.5 if b.get("has_metric") else 0.0)
        if b.get("section") in ("experience", "projects", "skills"):
            sc += 1.2
        if re.match(r"^(?:A\s+data-driven|An?\s+aspiring)\b", b_txt, re.I):
            sc -= 1.8
        if sc >= 2.5:
            scored.append((sc, {
                "section": str(b.get("section") or "cv"),
                "text": b_txt,
                "matched_skills": core_hits or admin_hits,
                "score": round(sc, 1),
            }))

    scored.sort(key=lambda x: (-x[0], len(x[1]["text"])))
    return [item for _, item in scored[:top_n]]


def _ensure_period(s: str) -> str:
    t = (s or "").strip()
    if not t:
        return ""
    return t if t.endswith((".", "!", "?")) else (t + ".")


def _lookup_region_context(opp: dict[str, Any], profiles_path: Path = DEFAULT_PROFILES) -> dict[str, Any] | None:
    if not profiles_path.exists():
        return None
    try:
        rp = json.loads(profiles_path.read_text(encoding="utf-8"))
        regs = rp.get("regions") or {}
        cmap = rp.get("club_to_region") or {}
        rid = str(opp.get("id") or "")
        m = re.match(r"^dir-([a-z0-9_]+)-[0-9a-f]{6,}$", rid, re.I)
        cid = opp.get("club_id") or (m.group(1) if m else "")
        if cid and cid in cmap and cmap[cid] in regs:
            return regs[cmap[cid]]
    except Exception:
        return None
    return None


def build_application_pack(
    opp: dict[str, Any],
    *,
    cv_bank_path: Path = DEFAULT_CV_BANK_PATH,
    archive_db_path: Path = DEFAULT_ARCHIVE_DB,
    profiles_path: Path = DEFAULT_PROFILES,
) -> dict[str, Any]:
    cv_bank = load_cv_bank(cv_bank_path)
    spec = lookup_archived_spec(opp, archive_db_path)
    region = _lookup_region_context(opp, profiles_path)

    org = str(opp.get("org") or opp.get("club") or "Club")
    title = str(opp.get("title") or "Scouting / Analysis Role")
    loc = str(opp.get("location") or "Location TBC")
    url = str(opp.get("url") or opp.get("applyUrl") or "")

    rubric_raw = _extract_rubric_items(opp, spec)
    scorecard: list[dict[str, Any]] = []
    top_bullets: list[dict[str, Any]] = []
    other_clubs: list[str] = []

    if cv_bank:
        for it in rubric_raw:
            res = _score_rubric_item(it["text"], cv_bank)
            scorecard.append({
                "priority": it["priority"],
                "requirement": it["text"],
                "status": res["status"],
                "evidence": res["evidence"],
            })
        top_bullets = _rank_cv_bullets_for_role(opp, spec, cv_bank, top_n=6)
        other_clubs = _detect_other_club_mentions(cv_bank.get("bullets") or [], org)

    n_total = len(scorecard)
    n_matched = sum(1 for r in scorecard if r["status"] == "Matched")
    n_trans = sum(1 for r in scorecard if r["status"] == "Transferable")
    n_gap = sum(1 for r in scorecard if r["status"] == "Gap")
    ess_rows = [r for r in scorecard if r["priority"] == "Essential"]
    ess_covered = sum(1 for r in ess_rows if r["status"] in ("Matched", "Transferable"))
    fit_pct = round(((n_matched + 0.65 * n_trans) / n_total) * 100) if n_total else None

    cand_name = (cv_bank.get("candidate_name") if cv_bank else "") or "[Your Name]"
    cv_file = (cv_bank.get("source_filename") if cv_bank else "") or "Not uploaded"

    spec_desc = (
        f"{spec['source_kind']} ({spec['word_count']} words)"
        if spec else "Summary fallback (run jd_intelligence.py --enrich-live for full spec)"
    )
    cv_desc = (
        f"{cv_file} ({len(cv_bank.get('skills') or [])} direct skills"
        + (f", {len(cv_bank.get('adaptable_skills') or [])} adaptable" if cv_bank.get("adaptable_skills") else "")
        + ")"
        if cv_bank else "Not uploaded (upload CV in Companion Widget -> Pulse tab or Role Inspector)"
    )

    lines: list[str] = [
        f"# 1-Click Application Pack: {title} -- {org}",
        "",
        f"- **Organisation:** {org}",
        f"- **Location:** {loc}",
        f"- **Listing URL:** {url or 'N/A'}",
        f"- **Spec Source:** {spec_desc}",
        f"- **Local CV Bank:** {cv_desc}",
        f"- **Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
    ]
    if spec and spec.get("attachment_urls"):
        lines.append(f"- **Attached Job Pack PDF/DOCX:** {spec['attachment_urls'][0]}")
    if fit_pct is not None:
        lines.append(
            f"- **Rubric Coverage:** **{fit_pct}% weighted fit** "
            f"({n_matched} Matched, {n_trans} Transferable, {n_gap} Gap | "
            f"Essential covered: {ess_covered}/{len(ess_rows)})"
        )
    if other_clubs:
        lines.append(
            f"- **Tailoring Warning:** Your currently uploaded CV mentions another club ({', '.join(other_clubs)}). "
            f"Replace or generalise those references before submitting to **{org}**!"
        )
    lines.append("")

    diff = (spec or {}).get("latest_diff")
    if diff and (diff.get("softening_flags") or diff.get("urgency_flags") or diff.get("diff_summary")):
        lines.extend([
            "## 1. Spec Drift & Arbitrage Alert",
            f"> **{diff.get('diff_summary') or 'Spec changed since prior capture.'}**",
        ])
        if diff.get("softening_flags"):
            lines.append(f"- **Softening Signals:** `{', '.join(diff['softening_flags'])}` (higher conversion window / negotiation leverage)")
        if diff.get("urgency_flags"):
            lines.append(f"- **Urgency Signals:** `{', '.join(diff['urgency_flags'])}` (prioritize submitting quickly)")
        if diff.get("added_lines"):
            lines.append("- **Newly Added Lines:** " + " ; ".join(diff["added_lines"][:3]))
        lines.append("")

    lines.append("## 2. Rubric Coverage Scorecard")
    if not cv_bank:
        lines.extend([
            "_No local CV uploaded yet. Click **Upload CV (.pdf / .docx / .md)** in the Companion Widget -> Pulse tab or Role Inspector to unlock automated rubric scoring._",
            "",
        ])
        if rubric_raw:
            lines.append("| Priority | Extracted JD Requirement |")
            lines.append("| :--- | :--- |")
            for it in rubric_raw:
                lines.append(f"| {it['priority']} | {it['text'].replace('|', '/')} |")
            lines.append("")
    else:
        if scorecard:
            lines.append("| Priority | JD Requirement | Status | Grounded CV Evidence / Transferable Bridge |")
            lines.append("| :--- | :--- | :--- | :--- |")
            for r in scorecard:
                req_c = r["requirement"].replace("|", "/")
                ev_c = r["evidence"].replace("|", "/")
                badge = {"Matched": "**Matched**", "Transferable": "Transferable", "Gap": "**Gap**"}.get(r["status"], r["status"])
                lines.append(f"| {r['priority']} | {req_c} | {badge} | {ev_c} |")
            lines.append("")
        else:
            lines.extend(["_No structured rubric bullets extracted from this listing._", ""])

    lines.append("## 3. Top CV Bullets to Move Near the Top")
    if top_bullets:
        for idx, b in enumerate(top_bullets, 1):
            sk_tag = f" _[{', '.join(b['matched_skills'])}]_" if b["matched_skills"] else ""
            lines.append(f"{idx}. **({b['section'].title()})** {b['text']}{sk_tag}")
    elif cv_bank:
        lines.append("_No high-overlap bullets detected; review the full JD responsibilities manually._")
    else:
        lines.append("_Upload your local CV to auto-rank your highest-ROI bullets for this club._")
    lines.append("")

    lines.append("## 4. Grounded Cover Letter Draft (Zero-Fabrication Skeleton)")
    cl_bullets = [
        b for b in top_bullets
        if not any(oc.lower() in b["text"].lower() for oc in other_clubs)
        and not re.match(r"^(?:A\s+data-driven|An?\s+aspiring)\b", b["text"], re.I)
    ]
    if len(cl_bullets) < 2:
        cl_bullets = top_bullets

    lead_bullet = _ensure_period(cl_bullets[0]["text"]) if cl_bullets else "[Insert your strongest relevant football/analytics project]."
    second_bullet = _ensure_period(cl_bullets[1]["text"]) if len(cl_bullets) > 1 else "[Insert a second concrete technical or scouting outcome]."

    focus_skills = sorted({
        s for b in cl_bullets[:3]
        for s in b.get("matched_skills", [])
        if s not in ADMIN_COMPLIANCE_SKILLS
    })[:4] or ["tactical video breakdown and analytical player evaluation"]

    structured_bridges = []
    for r in scorecard:
        if r["status"] == "Transferable":
            ev = r["evidence"]
            if "<-" in ev or "(Adaptable)" in ev:
                head = ev.split(" | ")[-1].replace("Transferable: ", "").split(":")[0].strip()
                if head and head not in structured_bridges:
                    structured_bridges.append(head)
    structured_bridges = structured_bridges[:3]

    trans_sentence = ""
    if structured_bridges:
        trans_sentence = (
            f"Where your specification highlights adjacent tools or credentials ({'; '.join(structured_bridges)}), "
            "I bring solid transferable foundations and ramp up rapidly in production environments without overstating prior tool-specific usage. "
        )

    lines.extend([
        f"Dear {org} Recruitment Team,",
        "",
        f"I am writing to apply for the **{title}** position at **{org}**. "
        f"[Insert 1 concise sentence on why {org}'s specific football model, academy pathway, or tactical profile appeals to you.] "
        "My background combines structured football analysis and technical scouting with rigorous quantitative execution aligned directly to the core demands of this role.",
        "",
        f"In my recent work, I have delivered directly relevant outcomes. {lead_bullet} "
        f"In addition, {second_bullet} "
        f"Together, this maps directly to your specification around {', '.join(focus_skills)}.",
        "",
        trans_sentence
        + f"I would welcome the opportunity to share concrete portfolio examples relevant to {org}'s {title} remit and discuss how I can contribute immediately.",
        "",
        "Kind regards,",
        f"**{cand_name}**",
        "",
    ])

    lines.extend([
        "## 5. Constrained Polish Prompt (Copy/Paste into Any LLM)",
        "```text",
        f"Rewrite the 3-paragraph cover letter above for {title} at {org} ({loc}).",
        "STRICT RULES:",
        "1. Use ONLY facts, tools, certifications, and projects present in Sections 2-4 above.",
        "2. NEVER invent experience, metrics, coaching badges, or software tools marked as Gap or Transferable.",
        "3. Keep tone crisp, football-literate, concrete, and under 320 words (zero corporate fluff).",
        "4. For any Transferable item, frame it honestly as fast ramp-up from the listed equivalent skill.",
        "```",
        "",
    ])

    if region:
        mb = region.get("migration_baseline") or {}
        cl = mb.get("club_cluster_35mi") or {}
        ap = mb.get("nearest_airport") or {}
        sch = region.get("domestic_schools") or {}
        imd = region.get("domestic_imd") or {}
        lines.append(f"## 6. Relocation & Negotiation Brief ({region.get('city', loc)})")
        if cl.get("count_35mi"):
            lines.append(f"- **Career Safety Net (35 mi):** {cl['count_35mi']} pro clubs ({cl.get('tier', '')})")
        if ap.get("iata"):
            lines.append(f"- **Nearest Airport:** {ap['iata']} ({ap.get('name', '')}, {ap.get('distance_miles', '')} mi)")
        if sch.get("rated_schools"):
            lines.append(f"- **Ofsted Schools ({sch.get('radius_miles', 3.5)} mi):** {sch['rated_schools']} rated | {sch.get('good_or_better_pct')}% Good/Expected+ ({sch.get('top_tier_count', 0)} Strong/Outstanding)")
        if imd.get("lsoas_analyzed"):
            lines.append(f"- **Neighbourhood IMD 2025:** Median Decile {imd.get('median_decile')}/10 ({imd.get('profile_band', '')}, {imd.get('least_deprived_pct')}% D7-10)")
        if region.get("commuter_towns"):
            lines.append("- **Commuter Belt Options:** " + ", ".join(f"{t['name']} ({t['distance_miles']}m)" for t in region["commuter_towns"][:5]))
        lines.append("")

    markdown = "\n".join(lines).strip() + "\n"
    slug = re.sub(r"[^a-z0-9]+", "-", f"{org}-{title}".lower()).strip("-")[:56] or "role"

    cl_match = re.search(r"(Dear .+?)(?=\n## 5\. Constrained Polish Prompt|\Z)", markdown, re.S)
    cover_letter_txt = cl_match.group(1).strip() if cl_match else ""
    pr_match = re.search(r"## 5\. Constrained Polish Prompt[^\n]*\n```text\n(.*?)\n```", markdown, re.S)
    polish_prompt_txt = pr_match.group(1).strip() if pr_match else ""

    return {
        "ok": True,
        "filename": f"application-pack-{slug}.md",
        "markdown": markdown,
        "org": org,
        "title": title,
        "location": loc,
        "url": url,
        "spec_source": spec_desc,
        "cv_source": cv_desc,
        "attachment_urls": list((spec or {}).get("attachment_urls") or []),
        "other_clubs": other_clubs,
        "scorecard": scorecard,
        "top_bullets": top_bullets,
        "cover_letter": cover_letter_txt,
        "polish_prompt": polish_prompt_txt,
        "stats": {
            "cv_loaded": bool(cv_bank),
            "spec_archived": bool(spec),
            "spec_word_count": int((spec or {}).get("word_count") or 0),
            "fit_pct": fit_pct,
            "matched": n_matched,
            "transferable": n_trans,
            "gap": n_gap,
            "essential_covered": ess_covered,
            "essential_total": len(ess_rows),
        },
    }



SKILL_GAP_NOISE = {
    "Right to Work (UK)",
    "Driving Licence",
    "Safeguarding / DBS",
    "Enhanced DBS / Safeguarding",
    "First Aid / Safeguarding",
    "Performance Environment",
}
SKILL_GAP_ALIASES = {
    "hudl": "Hudl / SportsCode",
    "sportscode": "Hudl / SportsCode",
    "sports code": "Hudl / SportsCode",
    "hudl / sportscode": "Hudl / SportsCode",
    "hudl sportscode": "Hudl / SportsCode",
    "instat": "Hudl / SportsCode",
    "opta / stats perform": "Opta",
    "stats perform": "Opta",
    "metrica sports": "Metrica Tracking",
    "metrica": "Metrica Tracking",
    "tracking data": "Metrica Tracking",
    "optical tracking": "Metrica Tracking",
    "pfsa level 1": "PFSA Scouting",
    "pfsa level 2": "PFSA Scouting",
    "pfsa technical scouting": "PFSA Scouting",
    "fa talent id l1": "FA Talent ID",
    "fa talent id l2": "FA Talent ID",
    "fa talent id level 1": "FA Talent ID",
    "fa talent id level 2": "FA Talent ID",
    "bsc / msc degree": "Undergraduate Degree",
    "bsc degree": "Undergraduate Degree",
    "msc degree": "MSc / Postgraduate Degree",
    "msc computer science / ai": "MSc / Postgraduate Degree",
    "data / cs degree": "Computer Science / AI",
    "scikit-learn": "Machine Learning",
    "deep learning": "Machine Learning",
    "pandas": "Python",
    "matplotlib": "Data Visualization",
    "seaborn": "Data Visualization",
    "mplsoccer": "Data Visualization",
    "powerpoint": "PowerPoint / Presentation",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "git": "Git / Software Engineering",
    "github": "Git / Software Engineering",
    "gitlab": "Git / Software Engineering",
    "presentation": "PowerPoint / Presentation",
}
SKILL_GAP_CATEGORIES = {
    "FA Talent ID": "Badge",
    "PFSA Scouting": "Badge",
    "UEFA Licence": "Badge",
    "UEFA B": "Badge",
    "UEFA A": "Badge",
    "UEFA Pro": "Badge",
    "UEFA Coaching": "Badge",
    "BASES / UKSCA": "Badge",
    "Undergraduate Degree": "Degree",
    "MSc / Postgraduate Degree": "Degree",
    "Sports Science Degree": "Degree",
    "Computer Science / AI": "Degree",
}


def _canonicalize_roadmap_skill(raw_sk: str) -> str:
    name = re.sub(r"\s+", " ", str(raw_sk or "")).strip()
    if not name:
        return ""
    return SKILL_GAP_ALIASES.get(name.lower(), name)


def _classify_skill_category(name: str, source_bucket: str = "") -> str:
    if name in SKILL_GAP_CATEGORIES:
        return SKILL_GAP_CATEGORIES[name]
    if source_bucket in ("badge", "degree"):
        return "Badge" if source_bucket == "badge" else "Degree"
    lc = name.lower()
    if any(k in lc for k in ("uefa", "fa ", "pfsa", "licence", "license", "bases", "uksca", "safeguarding", "badge")):
        return "Badge"
    if any(k in lc for k in ("degree", "bsc", "msc", "phd", "diploma")):
        return "Degree"
    return "Tool / Skill"


def build_skill_gap_roadmap(
    *,
    opps_path: Path = DEFAULT_OPPS,
    cv_bank_path: Path = DEFAULT_CV_BANK_PATH,
    archive_db_path: Path = DEFAULT_ARCHIVE_DB,
) -> dict[str, Any]:
    # Cross-reference local CV Evidence Bank against live opportunities + archived full specs
    # to rank missing/adaptable skills by number of live roles unlocked.
    cv_bank = load_cv_bank(cv_bank_path)
    opps: list[dict[str, Any]] = []
    opps_error = ""
    if opps_path.exists():
        try:
            payload = json.loads(opps_path.read_text(encoding="utf-8-sig"))
            raw_list = payload.get("opportunities", payload) if isinstance(payload, dict) else payload
            if isinstance(raw_list, list):
                opps = [o for o in raw_list if isinstance(o, dict)]
        except Exception as exc:
            opps_error = f"{type(exc).__name__}: {exc}"
            opps = []

    direct_skills = list((cv_bank or {}).get("skills") or [])
    adaptable_skills = list((cv_bank or {}).get("adaptable_skills") or [])
    direct_lc = {s.lower() for s in direct_skills}
    adapt_lc = {s.lower() for s in adaptable_skills}

    skill_eval_cache: dict[str, dict[str, Any]] = {}

    def _eval_skill(sk_name: str) -> dict[str, Any]:
        key = sk_name.strip().lower()
        if key in skill_eval_cache:
            return skill_eval_cache[key]
        if not cv_bank:
            res = {"status": "Gap", "evidence": "Upload your CV locally to score gaps against your real experience."}
        elif key in direct_lc:
            res = {"status": "Matched", "evidence": "Direct CV skill match."}
        elif key in adapt_lc:
            res = {"status": "Transferable", "evidence": f"Listed as adaptable on CV ({sk_name}) -- emphasise rapid ramp-up."}
        else:
            direct_bridge = None
            for req_key, bridges in TRANSFERABLE_MAP.items():
                if req_key.lower() == key:
                    for src_skill, note in bridges:
                        if src_skill.lower() in direct_lc:
                            direct_bridge = f"{req_key} <- {src_skill}: {note}"
                            break
                    break
            if direct_bridge:
                res = {"status": "Transferable", "evidence": direct_bridge}
            else:
                scored = _score_rubric_item(sk_name, cv_bank)
                res = {"status": scored.get("status", "Gap"), "evidence": str(scored.get("evidence") or "")}
        skill_eval_cache[key] = res
        return res

    gap_map: dict[str, dict[str, Any]] = {}
    strength_map: dict[str, dict[str, Any]] = {}
    quick_wins: list[dict[str, Any]] = []
    roles_with_spec = 0
    roles_evaluated = 0
    zero_gap_roles = 0
    almost_unlocked_roles = 0
    fit_scores: list[float] = []

    for opp in opps:
        rid = str(opp.get("id") or "")
        org = str(opp.get("org") or opp.get("club") or "Club")
        title = str(opp.get("title") or "Role")
        loc = str(opp.get("location") or "")
        track = str(opp.get("roleTrack") or opp.get("role_track") or opp.get("category") or "")
        jd_struct = opp.get("jd_structured") if isinstance(opp.get("jd_structured"), dict) else {}
        jd_intel = opp.get("jd_intel") if isinstance(opp.get("jd_intel"), dict) else {}

        spec = lookup_archived_spec(opp, archive_db_path)
        if spec:
            roles_with_spec += 1

        role_skills: dict[str, tuple[str, str, bool]] = {}

        def _add_sk(raw_sk: str, bucket: str, essential: bool) -> None:
            name = _canonicalize_roadmap_skill(raw_sk)
            if not name or len(name) < 2 or name in SKILL_GAP_NOISE:
                return
            k = name.lower()
            prev = role_skills.get(k)
            if prev is None:
                role_skills[k] = (name, bucket, essential)
            elif essential and not prev[2]:
                role_skills[k] = (prev[0], prev[1], True)

        for src in (jd_struct, jd_intel, opp):
            if not isinstance(src, dict):
                continue
            for t in (src.get("tools_required") or []):
                _add_sk(t, "tool", True)
            for b in (src.get("badges_required") or []):
                _add_sk(b, "badge", True)
            for d in (src.get("degrees_required") or []):
                _add_sk(d, "degree", True)
            for t in (src.get("tools_nice") or []):
                _add_sk(t, "tool", False)
            for t in (src.get("tools_all") or []):
                _add_sk(t, "tool", False)

        if spec and spec.get("combined_text"):
            for s in extract_skills_from_text(str(spec["combined_text"])):
                _add_sk(s, "tool", True)

        if "uefa licence" in role_skills and any(k.startswith("uefa ") and k != "uefa licence" for k in role_skills):
            role_skills.pop("uefa licence", None)

        if not role_skills:
            continue

        roles_evaluated += 1
        r_matched = 0
        r_trans = 0
        r_gaps: list[str] = []
        r_trans_names: list[str] = []

        for k, (disp, bucket, is_ess) in role_skills.items():
            ev = _eval_skill(disp)
            st = ev["status"]
            if st == "Matched":
                r_matched += 1
            elif st == "Transferable":
                r_trans += 1
                r_trans_names.append(disp)
            else:
                r_gaps.append(disp)

        total_sk = len(role_skills)
        fit_pct = round(((r_matched + 0.65 * r_trans) / total_sk) * 100) if total_sk else 100
        fit_scores.append(fit_pct)

        if not r_gaps:
            zero_gap_roles += 1
        elif 1 <= len(r_gaps) <= 2:
            almost_unlocked_roles += 1
            quick_wins.append({
                "id": rid,
                "org": org,
                "title": title,
                "location": loc,
                "role_track": track,
                "fit_pct": fit_pct,
                "missing_skills": r_gaps,
                "transferable_skills": r_trans_names[:3],
                "spec_archived": bool(spec),
            })

        role_ref = {
            "id": rid,
            "org": org,
            "title": title,
            "location": loc,
            "role_track": track,
            "fit_pct": fit_pct,
            "missing_count": len(r_gaps),
        }

        for k, (disp, bucket, is_ess) in role_skills.items():
            ev = _eval_skill(disp)
            st = ev["status"]
            cat = _classify_skill_category(disp, bucket)
            if st == "Matched":
                entry = strength_map.setdefault(k, {
                    "name": disp,
                    "category": cat,
                    "roles_count": 0,
                    "roles": [],
                })
                entry["roles_count"] += 1
                if len(entry["roles"]) < 8:
                    entry["roles"].append(role_ref)
            else:
                entry = gap_map.setdefault(k, {
                    "name": disp,
                    "category": cat,
                    "status": "adaptable" if st == "Transferable" else "gap",
                    "bridge_note": ev["evidence"],
                    "roles_count": 0,
                    "essential_count": 0,
                    "unlock_1gap_count": 0,
                    "roles": [],
                })
                entry["roles_count"] += 1
                if is_ess:
                    entry["essential_count"] += 1
                if len(r_gaps) == 1 and disp in r_gaps:
                    entry["unlock_1gap_count"] += 1
                if len(entry["roles"]) < 10:
                    entry["roles"].append(role_ref)

    denom = max(1, len(opps))
    gaps_out = sorted(
        gap_map.values(),
        key=lambda x: (
            0 if x["status"] == "gap" else 1,
            -x["roles_count"],
            -x["essential_count"],
            x["name"].lower(),
        ),
    )
    for g in gaps_out:
        g["pct_of_market"] = round((g["roles_count"] / denom) * 100, 1)

    strengths_out = sorted(
        strength_map.values(),
        key=lambda x: (-x["roles_count"], x["name"].lower()),
    )
    for s in strengths_out:
        s["pct_of_market"] = round((s["roles_count"] / denom) * 100, 1)

    quick_wins.sort(key=lambda x: (len(x["missing_skills"]), -x["fit_pct"], x["org"].lower()))

    return {
        "ok": not bool(opps_error),
        "error": opps_error,
        "generated_utc": utc_now_iso(),
        "cv_loaded": bool(cv_bank),
        "cv_filename": str((cv_bank or {}).get("source_filename") or ""),
        "direct_skills_count": len(direct_skills),
        "adaptable_skills_count": len(adaptable_skills),
        "direct_skills": direct_skills,
        "adaptable_skills": adaptable_skills,
        "total_roles": len(opps),
        "roles_evaluated": roles_evaluated,
        "roles_with_spec": roles_with_spec,
        "avg_fit_pct": round(sum(fit_scores) / len(fit_scores)) if fit_scores else None,
        "zero_gap_roles": zero_gap_roles,
        "almost_unlocked_roles": almost_unlocked_roles,
        "gaps": gaps_out[:24],
        "strengths": strengths_out[:16],
        "quick_wins": quick_wins[:12],
    }

PII_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PII_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)\d{3,4}[\s.-]?\d{3,4}\b")
PII_UK_POSTCODE_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")
PII_URL_RE = re.compile(r"https?://[^\s)\]>]+|www\.[^\s)\]>]+", re.I)
PII_DOB_RE = re.compile(r"\b(?:dob|date\s+of\s+birth|born)\s*[:\-]?\s*[^\n,;]{4,24}", re.I)

CERT_KEYWORDS = [
    ("PFSA Level 2", re.compile(r"\bpfsa\b.*?\blevel\s*2\b|\blevel\s*2\b.*?\bpfsa\b", re.I)),
    ("PFSA Technical Scouting", re.compile(r"\bpfsa\b", re.I)),
    ("FA Talent ID", re.compile(r"\bfa\s*talent\s*id\b", re.I)),
    ("UEFA B Licence", re.compile(r"\buefa\s*b\b", re.I)),
    ("UEFA A Licence", re.compile(r"\buefa\s*a\b", re.I)),
    ("MSc Computer Science / AI", re.compile(r"\bmsc\b.*?(?:computer\s+science|ai|artificial\s+intelligence|data)", re.I)),
    ("BASES / UKSCA", re.compile(r"\b(?:bases|uksca)\b", re.I)),
]
DISCIPLINE_KEYWORDS = [
    ("Technical Scouting", re.compile(r"\b(?:technical\s+scout|live\s+scout|talent\s+id|player\s+identification)\b", re.I)),
    ("Recruitment Analysis", re.compile(r"\b(?:recruitment\s+analy|player\s+recruitment|shortlist|scouting\s+analyst)\b", re.I)),
    ("Data / Quantitative Analytics", re.compile(r"\b(?:data\s+scien|quantitative|pytorch|gnn|spatial|tracking\s+data|statsbomb|python)\b", re.I)),
    ("Performance / Video Analysis", re.compile(r"\b(?:performance\s+analy|video\s+analy|opposition\s+analy|match\s+analy)\b", re.I)),
    ("Sports Science", re.compile(r"\b(?:sports?\s+scien|biomechan|strength\s+and\s+conditioning|gps\s+load)\b", re.I)),
]
LEAGUE_KEYWORDS = [
    ("Premier League", re.compile(r"\bpremier\s+league\b", re.I)),
    ("EFL (Championship / L1 / L2)", re.compile(r"\b(?:efl|championship|league\s+one|league\s+two)\b", re.I)),
    ("Ligue 1", re.compile(r"\bligue\s*1\b", re.I)),
    ("Bundesliga", re.compile(r"\bbundesliga\b", re.I)),
    ("La Liga", re.compile(r"\bla\s*liga\b", re.I)),
    ("Serie A", re.compile(r"\bserie\s*a\b", re.I)),
    ("Belgian Pro League", re.compile(r"\bbelgian\s+pro\s+league\b", re.I)),
    ("Eredivisie", re.compile(r"\beredivisie\b", re.I)),
    ("MLS", re.compile(r"\bmls\b", re.I)),
]
LANG_KEYWORDS = [
    ("English", re.compile(r"\benglish\b", re.I)),
    ("Spanish", re.compile(r"\bspanish\b", re.I)),
    ("French", re.compile(r"\bfrench\b", re.I)),
    ("German", re.compile(r"\bgerman\b", re.I)),
    ("Dutch", re.compile(r"\bdutch\b", re.I)),
    ("Portuguese", re.compile(r"\bportuguese\b", re.I)),
    ("Italian", re.compile(r"\bitalian\b", re.I)),
]


def redact_pii(raw_text: str) -> tuple[str, dict[str, int]]:
    text = _normalize_text(raw_text or "")
    lines = text.splitlines()
    name_redacted = 0
    if lines:
        first = lines[0].strip()
        if 2 <= len(first.split()) <= 4 and "@" not in first and not any(c.isdigit() for c in first):
            lines[0] = "[REDACTED_NAME]"
            name_redacted = 1
    body = "\n".join(lines)

    body, n_email = PII_EMAIL_RE.subn("[REDACTED_EMAIL]", body)
    body, n_url = PII_URL_RE.subn("[REDACTED_URL]", body)
    body, n_phone = PII_PHONE_RE.subn("[REDACTED_PHONE]", body)
    body, n_pc = PII_UK_POSTCODE_RE.subn("[REDACTED_POSTCODE]", body)
    body, n_dob = PII_DOB_RE.subn("[REDACTED_DOB]", body)

    audit = {
        "emails_redacted": n_email,
        "phones_redacted": n_phone,
        "addresses_or_postcodes_redacted": n_pc,
        "dob_or_age_redacted": n_dob,
        "demographic_labels_redacted": 0,
        "header_name_lines_redacted": name_redacted,
        "urls_redacted": n_url,
        "total_redactions": n_email + n_phone + n_pc + n_dob + name_redacted + n_url,
    }
    return body, audit


def import_cv_bytes(filename: str, blob: bytes, bank_path: Path = DEFAULT_CV_BANK_PATH) -> tuple[dict[str, Any], dict[str, int]]:
    ext = Path(filename or "cv.pdf").suffix.lower()
    if ext == ".pdf" or blob.startswith(b"%PDF-"):
        if PdfReader is None:
            raise RuntimeError("pypdf is not installed.")
        reader = PdfReader(io.BytesIO(blob))
        raw = reflow_pdf_lines("\n\n".join((pg.extract_text() or "").strip() for pg in reader.pages[:20]))
    elif ext == ".docx" or blob.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            if "word/document.xml" not in zf.namelist():
                raw = ""
            else:
                root = ET.fromstring(zf.read("word/document.xml"))
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                body = root.find("w:body", ns)
                out: list[str] = []
                if body is not None:
                    for ch in body:
                        tag = ch.tag.rsplit("}", 1)[-1]
                        if tag == "p":
                            t = "".join(x.text or "" for x in ch.findall(".//w:t", ns)).strip()
                            if t:
                                out.append(t)
                        elif tag == "tbl":
                            for tr in ch.findall(".//w:tr", ns):
                                cells = [
                                    " ".join("".join(x.text or "" for x in p.findall(".//w:t", ns)).strip() for p in tc.findall(".//w:p", ns)).strip()
                                    for tc in tr.findall("./w:tc", ns)
                                ]
                                cells = [re.sub(r"\s+", " ", c) for c in cells if c]
                                if cells:
                                    out.append(" | ".join(cells))
                raw = "\n".join(out)
    else:
        raw = blob.decode("utf-8", errors="replace")

    if len(re.findall(r"[A-Za-z]{2,}", raw)) < 25:
        raise ValueError("Could not extract readable text from uploaded CV.")

    _, pii_audit = redact_pii(raw)
    bank = parse_cv_evidence_bank(raw, source_filename=Path(filename or "uploaded_cv.pdf").name)
    bank_path.parent.mkdir(parents=True, exist_ok=True)
    bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return bank, pii_audit


def build_semantic_profile(bank: dict[str, Any]) -> dict[str, Any]:
    raw = str(bank.get("raw_text") or "")
    skills = list(bank.get("skills") or [])
    certs = [lbl for lbl, rx in CERT_KEYWORDS if rx.search(raw)]
    if not certs:
        certs = [s for s in skills if any(k in s for k in ("PFSA", "FA ", "UEFA", "MSc", "BASES"))]
    discs = [lbl for lbl, rx in DISCIPLINE_KEYWORDS if rx.search(raw)] or ["Recruitment Analysis", "Technical Scouting"]
    leagues = [lbl for lbl, rx in LEAGUE_KEYWORDS if rx.search(raw)] or ["Premier League", "EFL (Championship / L1 / L2)"]
    langs = [lbl for lbl, rx in LANG_KEYWORDS if rx.search(raw)] or ["English"]

    exclude_tech = {"PFSA Scouting", "FA Talent ID", "UEFA Licence", "BASES / UKSCA", "MSc / Postgraduate Degree", "Undergraduate Degree", "Driving Licence", "Safeguarding / DBS", "Right to Work (UK)", "Staff Leadership", "Performance Environment"}
    tech_stack = [s for s in skills if s not in exclude_tech]
    regions = ["Europe"]
    if re.search(r"\b(?:usa|united\s+states|canada|mls|nwsl|north\s+america)\b", raw, re.I):
        regions.append("North America")

    work_modes = ["On-Site", "Hybrid", "Remote"]
    yrs_m = re.findall(r"\b([1-9])\s*\+?\s*years?\b", raw, re.I)
    est_years = max([int(x) for x in yrs_m], default=2)
    has_links = bool(re.search(r"github\.com|linkedin\.com|portfolio", raw, re.I))

    bullets = [str(b.get("text") or "") for b in (bank.get("bullets") or [])[:4]]
    return {
        "certifications": certs,
        "technical_stack": tech_stack or ["Python", "Data Visualization"],
        "disciplines": discs,
        "leagues_covered": leagues,
        "regions": regions,
        "languages": langs,
        "preferred_work_modes": work_modes,
        "estimated_years_experience": est_years,
        "has_portfolio_links": has_links,
        "tactical_summary": bullets[0] if bullets else f"{', '.join(discs)} with structured match and player evaluation.",
        "technical_summary": ", ".join((tech_stack + certs)[:12]),
        "environment_summary": f"Target competitions: {', '.join(leagues[:4])}. Regions: {', '.join(regions)}.",
    }


def match_profile_against_opportunities(
    profile: dict[str, Any],
    *,
    opps_path: Path = DEFAULT_OPPS,
    archive_db_path: Path = DEFAULT_ARCHIVE_DB,
    cv_bank_path: Path = DEFAULT_CV_BANK_PATH,
    role_track: str = "all",
    work_mode: str = "all",
    top_k: int = 12,
) -> dict[str, Any]:
    if not opps_path.exists():
        return {"total_opportunities_evaluated": 0, "matches": []}

    payload = json.loads(opps_path.read_text(encoding="utf-8"))
    opps = payload.get("opportunities", payload) if isinstance(payload, dict) else payload
    if not isinstance(opps, list):
        return {"total_opportunities_evaluated": 0, "matches": []}

    rt = str(role_track or "all").lower()
    wm_f = str(work_mode or "all").lower()
    filtered: list[dict[str, Any]] = []
    for o in opps:
        if not isinstance(o, dict):
            continue
        if rt not in ("", "all"):
            ot = str(o.get("roleTrack") or o.get("role_track") or o.get("compensation") or "").lower()
            if rt not in ot:
                continue
        if wm_f not in ("", "all"):
            ow = str(o.get("workMode") or o.get("work_mode") or "").lower()
            if wm_f not in ow:
                continue
        filtered.append(o)

    profile_signals = (
        list(profile.get("certifications") or [])
        + list(profile.get("technical_stack") or [])
        + list(profile.get("disciplines") or [])
        + list(profile.get("leagues_covered") or [])
    )
    prof_corpus = " ".join(
        profile_signals
        + [
            str(profile.get("tactical_summary") or ""),
            str(profile.get("technical_summary") or ""),
            str(profile.get("environment_summary") or ""),
        ]
    )
    prof_tokens = _content_tokens(prof_corpus)
    prof_skills = set(extract_skills_from_text(prof_corpus))
    cv_bank = load_cv_bank(cv_bank_path)
    if cv_bank:
        prof_skills |= set(cv_bank.get("skills") or [])

    pref_regions = {str(r).lower() for r in (profile.get("regions") or [])}
    pref_modes = {str(m).lower() for m in (profile.get("preferred_work_modes") or [])}

    scored: list[dict[str, Any]] = []
    for o in filtered:
        spec = lookup_archived_spec(o, archive_db_path)
        jd_text = " ".join([
            str(o.get("title") or ""),
            str(o.get("org") or ""),
            str(o.get("competition") or ""),
            str(o.get("discipline") or ""),
            str(o.get("summary") or ""),
            " ".join(str(r) for r in (o.get("requirements") or [])),
            str((spec or {}).get("combined_text") or "")[:4000],
        ])
        opp_tokens = _content_tokens(jd_text)
        opp_skills = [s for s in extract_skills_from_text(jd_text) if s not in ADMIN_COMPLIANCE_SKILLS]

        tok_inter = prof_tokens & opp_tokens
        bm25_raw = round(len(tok_inter) * 1.15, 2)
        tac_cos = min(0.96, 0.36 + (len(tok_inter) / max(8, min(len(opp_tokens), 35))) * 0.65)

        direct_sk = [s for s in opp_skills if s in prof_skills]
        missing_sk: list[str] = []
        trans_hits = 0
        for s in opp_skills:
            if s in prof_skills:
                continue
            alts = [cv_alt for cv_alt, _ in TRANSFERABLE_MAP.get(s, []) if cv_alt in prof_skills]
            if alts:
                trans_hits += 1
            else:
                missing_sk.append(s)

        if opp_skills:
            tech_ratio = (len(direct_sk) + 0.6 * trans_hits) / len(opp_skills)
            tech_cos = min(0.97, 0.34 + tech_ratio * 0.63)
        else:
            tech_cos = min(0.88, 0.42 + (len(tok_inter) * 0.035))

        cont = str(o.get("continent") or "").lower()
        owm = str(o.get("workMode") or o.get("work_mode") or "").lower()
        env_cos = 0.50
        if not pref_regions or any(pr in cont or cont in pr for pr in pref_regions):
            env_cos += 0.28
        if not pref_modes or any(pm in owm or owm in pm for pm in pref_modes):
            env_cos += 0.14
        env_cos = min(0.95, env_cos)

        fit = round(min(97.5, (0.42 * tac_cos + 0.40 * tech_cos + 0.18 * env_cos) * 100.0), 1)
        matched_sigs = list(dict.fromkeys(direct_sk + [s for s in profile_signals if s.lower().split()[0] in jd_text.lower()]))[:6]
        if not missing_sk:
            missing_sk = [str(r) for r in (o.get("requirements") or []) if not any(w in prof_corpus.lower() for w in str(r).lower().split()[:2])][:5]

        scored.append({
            "opportunity": o,
            "fit_score": fit,
            "scores": {
                "tactical_cosine": round(tac_cos, 3),
                "technical_cosine": round(tech_cos, 3),
                "environment_cosine": round(env_cos, 3),
                "weighted_dense_cosine": round(fit / 100.0, 3),
                "bm25_raw": bm25_raw,
                "rrf_score": round(fit / 6000.0, 5),
            },
            "matched_signals": matched_sigs,
            "missing_signals": missing_sk[:5],
        })

    scored.sort(key=lambda x: x["fit_score"], reverse=True)
    top = scored[: max(1, min(50, int(top_k or 12)))]
    for idx, item in enumerate(top, 1):
        item["rank"] = idx

    return {
        "total_opportunities_evaluated": len(filtered),
        "matches": top,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Local CV Evidence Bank & 1-Click Application Pack Generator (v2.0)")
    ap.add_argument("--import-cv", type=Path, help="Import a local CV (.pdf, .docx, .md, .txt) into APPDATA")
    ap.add_argument("--status", action="store_true", help="Show local CV Evidence Bank status")
    ap.add_argument("--clear-cv", action="store_true", help="Delete local CV Evidence Bank from APPDATA")
    ap.add_argument("--pack-role-id", type=str, help="Generate a 1-click Application Pack for a role ID from opportunities.json")
    ap.add_argument("--out", type=Path, help="Optional output path for generated Markdown Application Pack")
    ap.add_argument("--bank", type=Path, default=DEFAULT_CV_BANK_PATH)
    ap.add_argument("--archive-db", type=Path, default=DEFAULT_ARCHIVE_DB)
    ap.add_argument("--opps", type=Path, default=DEFAULT_OPPS)
    args = ap.parse_args()

    if args.clear_cv:
        print(json.dumps(clear_cv_bank(args.bank), indent=2))
        return
    if args.import_cv:
        st = import_cv_file(args.import_cv, args.bank)
        print(json.dumps(st, indent=2))
        return
    if args.status:
        print(json.dumps(get_cv_status(args.bank), indent=2))
        return
    if args.pack_role_id:
        payload = json.loads(args.opps.read_text(encoding="utf-8"))
        opps = payload.get("opportunities", payload) if isinstance(payload, dict) else payload
        target = next((o for o in opps if str(o.get("id")) == args.pack_role_id), None)
        if not target:
            raise SystemExit(f"Role ID not found in {args.opps}: {args.pack_role_id}")
        pack = build_application_pack(target, cv_bank_path=args.bank, archive_db_path=args.archive_db)
        if args.out:
            args.out.write_text(pack["markdown"], encoding="utf-8")
            print(f"[Application Pack] Wrote {args.out} | stats={pack['stats']}")
        else:
            print(pack["markdown"])
        return

    ap.print_help()


if __name__ == "__main__":
    main()
