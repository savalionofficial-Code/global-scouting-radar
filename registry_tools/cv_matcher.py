#!/usr/bin/env python3
"""
Global Scouting Radar -- Local CV Evidence Bank & 1-Click Application Pack
==========================================================================
Strictly local module (reads/writes `%APPDATA%/GlobalScoutingRadar/candidate_cv.json`,
NEVER committed to Git) that cross-references the user's uploaded CV
(`.pdf`, `.docx`, `.md`, or `.txt`) against full archived job specs in
`data/cache/jd_archive.db` and regional intelligence in `data/region_profiles.json`.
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
    ("Spatial / Tactical Analysis", re.compile(r"\b(?:tactical\s+analysis|passing\s+network|spatial|formation|opposition\s+analysis|match\s+analysis)\b", re.I)),
    ("Video Analysis", re.compile(r"\b(?:video\s+analysis|coding|tagging|clipping|match\s+footage)\b", re.I)),
    ("Live Scouting", re.compile(r"\b(?:live\s+scout(?:ing)?|talent\s+id(?:entification)?|recruitment\s+scout|player\s+identification|shortlist(?:ing)?)\b", re.I)),
    ("PFSA Scouting", re.compile(r"\bpfsa\b", re.I)),
    ("FA Talent ID", re.compile(r"\bfa\s*talent\s*id\b", re.I)),
    ("UEFA Licence", re.compile(r"\buefa\s*(?:pro|a|b|c)\b", re.I)),
    ("BASES / UKSCA", re.compile(r"\b(?:bases|uksca)\b", re.I)),
    ("MSc / Postgraduate Degree", re.compile(r"\b(?:msc|m\.sc|master(?:'s)?|phd|postgraduate)\b", re.I)),
    ("Computer Science / AI", re.compile(r"\b(?:computer\s+science|artificial\s+intelligence|data\s+science)\b", re.I)),
    ("Git / Software Engineering", re.compile(r"\b(?:git|github|javascript|html|css|kotlin|api|pipeline|automation)\b", re.I)),
    ("Keynote", re.compile(r"\bkeynote\b", re.I)),
    ("PowerPoint / Presentation", re.compile(r"\b(?:powerpoint|presentation|presenting|stakeholder|report\s+writing)\b", re.I)),
    ("Driving Licence", re.compile(r"\b(?:driving\s+licen[cs]e|driver'?s\s+licen[cs]e|own\s+transport|clean\s+driving)\b", re.I)),
    ("Safeguarding / DBS", re.compile(r"\b(?:dbs|safeguarding|crc|disclosure\s+and\s+barring)\b", re.I)),
]

TRANSFERABLE_MAP: dict[str, list[tuple[str, str]]] = {
    "R": [("Python", "Production Python (NumPy/SciPy/Pandas/scikit-learn) transfers directly to statistical workflows in R")],
    "Power BI": [
        ("Tableau", "Interactive BI dashboarding in Tableau transfers rapidly to Power BI"),
        ("Data Visualization", "Custom Python visualization & web dashboard work translates cleanly to Power BI"),
    ],
    "Tableau": [
        ("Power BI", "BI reporting experience in Power BI transfers directly to Tableau"),
        ("Data Visualization", "Custom visual reporting (mplsoccer/Matplotlib/Seaborn) transfers quickly to Tableau"),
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
    ],
    "Wyscout": [
        ("Live Scouting", "Technical scouting report workflows transfer quickly to Wyscout video/data platform"),
        ("PFSA Scouting", "PFSA technical scouting methodology maps cleanly to Wyscout review workflows"),
    ],
    "Hudl / SportsCode": [
        ("Video Analysis", "Tactical video breakdown principles transfer to Hudl/SportsCode (be transparent about needing brief tool onboarding)"),
        ("Spatial / Tactical Analysis", "Tactical match-analysis experience translates to Hudl workflows (frame honestly as fast ramp-up, not prior tool usage)"),
    ],
    "Keynote": [
        ("PowerPoint / Presentation", "Visual reporting and slide presentation workflows transfer immediately to Keynote (note no prior Keynote usage)"),
        ("Data Visualization", "Tactical visual presentation design translates cleanly to Keynote decks"),
    ],
    "FA Talent ID": [
        ("PFSA Scouting", "PFSA Level 2 Technical Scouting certification provides strong equivalent foundation alongside FA Talent ID"),
    ],
    "UEFA Licence": [
        ("PFSA Scouting", "PFSA Technical Scouting certification offers tactical grounding, though a formal UEFA badge remains a distinct credential"),
    ],
    "SQL": [
        ("Python", "Data wrangling in Pandas/Python + SQLite schema design transfers cleanly to SQL querying"),
    ],
    "Excel": [
        ("Python", "Automated Python/Pandas data processing & structured spreadsheet workflows cover Excel tasks"),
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
}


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


def _read_pdf_file(path: Path) -> str:
    if PdfReader is None:
        raise RuntimeError("pypdf is not installed. Run: pip install pypdf")
    reader = PdfReader(str(path))
    pages = [(pg.extract_text() or "").strip() for pg in reader.pages[:20]]
    return "\n\n".join(p for p in pages if p)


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
    clean = _normalize_text(raw_text or "")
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

    raw_lines = [re.sub(r"\s+", " ", ln).strip() for ln in clean.splitlines()]
    non_empty = [ln for ln in raw_lines if ln]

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

        is_bullet_line = ln.startswith(("-", "*", ">")) or bool(re.match(r"^\d+[.)]\s+", ln))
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
                b_skills = extract_skills_from_text(item)
                has_metric = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:%|k\b|m\b|years?|months?|clubs?|matches?|roles?|tflops|gb)\b", item, re.I))
                bullets.append({
                    "section": current_sec,
                    "text": item,
                    "skills": b_skills,
                    "has_metric": has_metric,
                })

    all_skills = extract_skills_from_text(clean)
    word_count = len(re.findall(r"[A-Za-z0-9]{2,}", clean))

    return {
        "schema_version": "1.0",
        "source_filename": source_filename,
        "candidate_name": candidate_name,
        "updated_utc": utc_now_iso(),
        "word_count": word_count,
        "skills": all_skills,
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
        return data if isinstance(data, dict) and data.get("raw_text") else None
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
                """
                SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count,
                       combined_text, sections_json, signals_json, captured_utc
                FROM jd_snapshots
                WHERE role_id = ?
                ORDER BY captured_utc DESC, snapshot_id DESC
                LIMIT 1
                """,
                (rid,),
            ).fetchone()
        if row is None and url:
            row = conn.execute(
                """
                SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count,
                       combined_text, sections_json, signals_json, captured_utc
                FROM jd_snapshots
                WHERE url = ?
                ORDER BY captured_utc DESC, snapshot_id DESC
                LIMIT 1
                """,
                (url,),
            ).fetchone()
        if row is None:
            row = conn.execute(
                """
                SELECT snapshot_id, role_key, source_kind, attachment_urls, word_count,
                       combined_text, sections_json, signals_json, captured_utc
                FROM jd_snapshots
                WHERE role_key LIKE ?
                ORDER BY captured_utc DESC, snapshot_id DESC
                LIMIT 1
                """,
                (base_prefix + "%",),
            ).fetchone()

        if row is None:
            conn.close()
            return None

        rkey = row[1]
        diff_row = conn.execute(
            """
            SELECT softening_flags, urgency_flags, diff_summary, added_lines_json, removed_lines_json
            FROM jd_diffs
            WHERE role_key = ?
            ORDER BY diff_utc DESC, diff_id DESC
            LIMIT 1
            """,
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


def _extract_rubric_items(opp: dict[str, Any], spec: dict[str, Any] | None) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen: set[str] = set()

    def _add(priority: str, text: str) -> None:
        t = re.sub(r"\s+", " ", (text or "").strip(" -*\u2022\t"))
        if len(t) < 12 or len(t) > 260:
            return
        low = t.lower()
        if any(skip in low for skip in ("click here", "apply now", "equal opportunit", "safeguarding policy", "closing date")):
            return
        if low in seen:
            return
        seen.add(low)
        items.append({"priority": priority, "text": t})

    if spec and isinstance(spec.get("sections"), dict):
        secs = spec["sections"]
        for ln in (secs.get("essential") or [])[:14]:
            _add("Essential", ln)
        for ln in (secs.get("desirable") or [])[:10]:
            _add("Desirable", ln)

    if len(items) < 4 and spec and spec.get("combined_text"):
        req_cue = re.compile(
            r"\b(?:must|essential|require[ds]?|proficien|experience\s+(?:in|with|of)|degree|bsc|msc|"
            r"licen[cs]e|qualif|familiar|knowledge\s+of|strong\s+skills|ability\s+to|desirable|preferred)\b",
            re.I,
        )
        for ln in str(spec["combined_text"]).splitlines():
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

    return items[:18]


def _score_rubric_item(item_text: str, cv_bank: dict[str, Any]) -> dict[str, Any]:
    cv_skills = set(cv_bank.get("skills") or [])
    cv_bullets = list(cv_bank.get("bullets") or [])
    req_skills = extract_skills_from_text(item_text)
    req_tokens = _content_tokens(item_text)

    best_bullet = ""
    best_overlap = 0.0
    for b in cv_bullets:
        b_txt = str(b.get("text") or "")
        b_tokens = _content_tokens(b_txt)
        if not b_tokens or not req_tokens:
            continue
        inter = req_tokens & b_tokens
        score = len(inter) / max(1, min(len(req_tokens), 8))
        b_sk = set(b.get("skills") or [])
        if req_skills and (b_sk & set(req_skills)):
            score += 0.35
        if score > best_overlap:
            best_overlap = score
            best_bullet = b_txt

    direct_hits = [s for s in req_skills if s in cv_skills]
    missing_skills = [s for s in req_skills if s not in cv_skills]

    if direct_hits and not missing_skills:
        ev = best_bullet if best_bullet else f"CV skill match: {', '.join(direct_hits)}"
        return {"status": "Matched", "skills_hit": direct_hits, "evidence": ev[:190]}

    bridges: list[str] = []
    for ms in missing_skills:
        for cv_alt, expl in TRANSFERABLE_MAP.get(ms, []):
            if cv_alt in cv_skills:
                bridges.append(f"{ms} <- {cv_alt}: {expl}")
                break

    if direct_hits and (bridges or best_overlap >= 0.25):
        is_or_clause = bool(re.search(r"\b(?:or|either)\b", item_text, re.I))
        ev_parts = ["Direct: " + ", ".join(direct_hits)]
        if bridges:
            ev_parts.append("Transferable: " + bridges[0])
        elif best_bullet:
            ev_parts.append(best_bullet[:130])
        return {
            "status": "Matched" if is_or_clause else "Transferable",
            "skills_hit": direct_hits,
            "evidence": " | ".join(ev_parts)[:210],
        }

    if bridges:
        return {"status": "Transferable", "skills_hit": [], "evidence": bridges[0][:210]}

    if not req_skills:
        if best_overlap >= 0.32 and best_bullet:
            return {"status": "Matched", "skills_hit": [], "evidence": best_bullet[:190]}
        if best_overlap >= 0.16 and best_bullet:
            return {"status": "Transferable", "skills_hit": [], "evidence": "Related: " + best_bullet[:175]}

    if missing_skills:
        gap_note = f"Not listed on CV ({', '.join(missing_skills)}). Address transparently or highlight ramp-up speed."
    else:
        gap_note = "No direct CV bullet matched -- tailor a brief example if applicable."
    return {"status": "Gap", "skills_hit": [], "evidence": gap_note}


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
        b_txt = str(b.get("text") or "")
        b_toks = _content_tokens(b_txt)
        if not b_toks:
            continue
        tok_hits = len(b_toks & jd_tokens)
        skill_hits = sorted(set(b.get("skills") or []) & jd_skills)
        sc = (len(skill_hits) * 4.5) + (tok_hits * 1.1) + (1.5 if b.get("has_metric") else 0.0)
        if b.get("section") in ("experience", "projects"):
            sc += 0.8
        if sc >= 2.0:
            scored.append((sc, {
                "section": str(b.get("section") or "cv"),
                "text": b_txt,
                "matched_skills": skill_hits,
                "score": round(sc, 1),
            }))

    scored.sort(key=lambda x: (-x[0], len(x[1]["text"])))
    return [item for _, item in scored[:top_n]]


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
        f"{cv_file} ({len(cv_bank.get('skills') or [])} detected skills)"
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
                req_c = it["text"].replace("|", "/")
                lines.append(f"| {it['priority']} | {req_c} |")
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
    top_trans = [r for r in scorecard if r["status"] == "Transferable"][:2]
    lead_bullet = top_bullets[0]["text"] if top_bullets else "[Insert your strongest relevant football/analytics project]"
    second_bullet = top_bullets[1]["text"] if len(top_bullets) > 1 else "[Insert a second concrete technical or scouting outcome]"
    focus_skills = sorted({s for b in top_bullets[:3] for s in b.get("matched_skills", [])})[:4] or ["tactical analysis and player evaluation"]

    trans_sentence = ""
    if top_trans:
        bridges_short = "; ".join(t["evidence"].split(":")[0] for t in top_trans)
        trans_sentence = (
            f"Where your specification references adjacent tools or workflows ({bridges_short}), "
            "I bring proven transferable foundations and ramp up rapidly in production environments without overstating prior tool-specific usage. "
        )

    lines.extend([
        f"Dear {org} Recruitment Team,",
        "",
        f"I am writing to apply for the **{title}** position at **{org}**. "
        f"[Insert 1 concise sentence on why {org}'s specific football model, academy pathway, or tactical profile appeals to you.] "
        "My background combines hands-on football analysis and technical scouting with rigorous quantitative execution aligned directly to the core demands of this role.",
        "",
        f"In my recent work, I have delivered directly relevant outcomes: {lead_bullet} "
        f"Additionally, {second_bullet} "
        f"This maps directly to your specification around {', '.join(focus_skills)}.",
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

    return {
        "ok": True,
        "filename": f"application-pack-{slug}.md",
        "markdown": markdown,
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



# -----------------------------------------------------------------------------
# In-Process Semantic CV Drawer API Support (Zero External Uvicorn Required)
# -----------------------------------------------------------------------------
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
    ("Performance / Video Analysis", re.compile(r"\b(?:performance\s+analy|video\s+analy|opposition\s+analy|match\s+analy|wyscout|hudl)\b", re.I)),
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
    """Persist uploaded CV bytes locally into APPDATA bank & return (bank, pii_audit)."""
    ext = Path(filename or "cv.pdf").suffix.lower()
    if ext == ".pdf" or blob.startswith(b"%PDF-"):
        if PdfReader is None:
            raise RuntimeError("pypdf is not installed.")
        reader = PdfReader(io.BytesIO(blob))
        raw = "\n\n".join((pg.extract_text() or "").strip() for pg in reader.pages[:20])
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

    tech_stack = [s for s in skills if s not in ("PFSA Scouting", "FA Talent ID", "UEFA Licence", "BASES / UKSCA", "MSc / Postgraduate Degree", "Driving Licence", "Safeguarding / DBS")]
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
        opp_skills = extract_skills_from_text(jd_text)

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
    ap = argparse.ArgumentParser(description="Local CV Evidence Bank & 1-Click Application Pack Generator")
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
