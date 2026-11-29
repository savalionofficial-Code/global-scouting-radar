from __future__ import annotations

import io
import json
import os
import re
from pathlib import Path
from typing import Any

import docx
import fitz  # PyMuPDF
import numpy as np
import torch
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from schemas import (
    FacetScores,
    MatchFilters,
    MatchResult,
    OpportunityRecord,
    PIIRedactionReport,
    ScoutingProfile,
)

CERTIFICATIONS_TAXONOMY: dict[str, str] = {
    "PFSA Level 3": r"\bpfsa\b.{0,20}\blevel\s*3\b",
    "PFSA Level 2": r"\bpfsa\b.{0,20}\blevel\s*2\b",
    "PFSA Level 1": r"\bpfsa\b.{0,20}\blevel\s*1\b",
    "PFSA Technical Scouting": r"\bpfsa\b.{0,30}\btechnical\s+scout",
    "PFSA Opposition Analysis": r"\bpfsa\b.{0,30}\bopposition\s+analysis",
    "FA Talent ID Level 1": r"\bfa\b.{0,25}\btalent\s+id(?:entification)?\b.{0,15}\blevel\s*1\b",
    "FA Talent ID Level 2": r"\bfa\b.{0,25}\btalent\s+id(?:entification)?\b.{0,15}\blevel\s*2\b",
    "FA Talent ID Level 3": r"\bfa\b.{0,25}\btalent\s+id(?:entification)?\b.{0,15}\blevel\s*3\b",
    "UEFA Pro Licence": r"\buefa\s+pro\b",
    "UEFA A Licence": r"\buefa\s+a\b(?:\s+licen[cs]e|\s+diploma)?",
    "UEFA B Licence": r"\buefa\s+b\b(?:\s+licen[cs]e|\s+diploma)?",
    "UEFA C Licence": r"\buefa\s+c\b(?:\s+licen[cs]e|\s+diploma)?",
    "IPSO Scouting": r"\bipso\b",
    "Hudl Academy": r"\bhudl\s+academy\b",
    "MSc Sports / Data / AI": r"\bmsc\b.{0,35}\b(computer\s+science|artificial\s+intelligence|data\s+science|sports?\s+analytics|performance\s+analysis)\b",
}

TECH_STACK_TAXONOMY: dict[str, str] = {
    "Python": r"\bpython\b",
    "PyTorch": r"\bpytorch\b",
    "scikit-learn": r"\bscikit-?learn\b|\bsklearn\b",
    "Pandas": r"\bpandas\b",
    "SQL": r"\bsql\b|\bpostgresql\b|\bbigquery\b",
    "R": r"(?<![a-zA-Z0-9])R(?:\s+studio|\s+programming|\s*[,/])",
    "Wyscout": r"\bwyscout\b",
    "Hudl / Sportscode": r"\bhudl\b|\bsportscode\b|\binstat\b",
    "StatsBomb": r"\bstatsbomb\b|\bstatsbombpy\b",
    "Opta / Stats Perform": r"\bopta\b|\bstats\s+perform\b",
    "SkillCorner": r"\bskillcorner\b",
    "Metrica Sports": r"\bmetrica\b",
    "Impect": r"\bimpect\b",
    "Transfermarkt": r"\btransfermarkt\b",
    "Nacsport": r"\bnacsport\b",
    "LongoMatch": r"\blongomatch\b",
    "Tableau": r"\btableau\b",
    "Power BI": r"\bpower\s*bi\b",
    "Excel / VBA": r"\bexcel\b|\bvba\b|\bpower\s*query\b",
    "mplsoccer": r"\bmplsoccer\b",
    "Tracking / Spatio-Temporal Data": r"\btracking\s+data\b|\bspatio-?temporal\b|\bgraph\s+neural\b|\bpitch\s+control\b",
}

DISCIPLINES_TAXONOMY: dict[str, str] = {
    "Technical Scouting": r"\btechnical\s+scout",
    "Recruitment Analysis": r"\brecruitment\s+analy|\bplayer\s+recruitment\b|\bdata\s+scout",
    "Video Analysis": r"\bvideo\s+analy|\bvideo\s+scout|\bmatch\s+tagging\b|\bclip\s+coding\b",
    "Opposition Analysis": r"\bopposition\s+analy|\bpre-?match\s+report|\bset-?piece\s+analy",
    "Data / Quantitative Analytics": r"\bdata\s+analy|\bexpected\s+goals\b|\bxg\b|\bmachine\s+learning\b|\bstatistical\s+model",
    "Academy / Youth Talent ID": r"\bacademy\s+scout|\byouth\s+scout|\btalent\s+id|\bu1[5-9]\b|\bu2[13]\b",
    "Live Scouting": r"\blive\s+scout|\bmatchday\s+scout|\bin-?stadium\s+scout",
}

LEAGUES_TAXONOMY: dict[str, str] = {
    "Premier League": r"\bpremier\s+league\b|\bepl\b",
    "EFL (Championship / L1 / L2)": r"\befl\b|\bchampionship\b|\bleague\s+one\b|\bleague\s+two\b",
    "Bundesliga": r"\bbundesliga\b|\b2\.\s*bundesliga\b",
    "Eredivisie": r"\beredivisie\b|\bkeuken\s+kampioen\b",
    "Belgian Pro League": r"\bbelgian\s+pro\s+league\b|\bjupiler\s+pro\b",
    "La Liga": r"\bla\s+liga\b|\bsegunda\s+divisi",
    "Serie A": r"\bserie\s+[ab]\b",
    "Ligue 1": r"\bligue\s+[12]\b",
    "Swiss Super League": r"\bswiss\s+super\s+league\b",
    "Allsvenskan / Nordic": r"\ballsvenskan\b|\beliteserien\b|\bsuperligaen\b|\bnordic\b",
    "MLS / USL": r"\bmls\b|\bmajor\s+league\s+soccer\b|\busl\b|\bmls\s+next\b",
    "NWSL / WSL": r"\bnwsl\b|\bwsl\b|\bwomen'?s\s+super\s+league\b",
    "Liga MX": r"\bliga\s+mx\b",
    "Brasileirão / CONMEBOL": r"\bbrasileir|\blibertadores\b|\bprimera\s+divisi",
    "J-League / K-League / AFC": r"\bj-?league\b|\bk-?league\b|\ba-?league\b|\bisl\b",
    "CAF / South African PSL": r"\bcaf\b|\bpremier\s+soccer\s+league\b|\bafcon\b",
}

LANGUAGES_TAXONOMY: dict[str, str] = {
    "English": r"\benglish\b",
    "Spanish": r"\bspanish\b|\bespañol\b",
    "French": r"\bfrench\b|\bfrançais\b",
    "German": r"\bgerman\b|\bdeutsch\b",
    "Dutch": r"\bdutch\b|\bnederlands\b",
    "Portuguese": r"\bportuguese\b|\bportuguês\b",
    "Italian": r"\bitalian\b|\bitaliano\b",
    "Arabic": r"\barabic\b",
    "Japanese": r"\bjapanese\b",
    "Swedish / Scandinavian": r"\bswedish\b|\bnorwegian\b|\bdanish\b",
}

REGIONS_TAXONOMY: dict[str, str] = {
    "Europe": r"\beurope|\buk\b|\bunited\s+kingdom|\bengland|\bgermany|\bnetherlands|\bbelgium|\bspain|\bfrance|\bitaly|\bswitzerland|\bsweden|\bgreece",
    "North America": r"\bnorth\s+america|\busa\b|\bunited\s+states|\bcanada|\bmexico|\bmls\b",
    "South America": r"\bsouth\s+america|\blatam\b|\bbrazil|\bargentina|\bcolombia|\bchile|\buruguay",
    "Asia": r"\basia|\bjapan|\bkorea|\bindia|\baustralia|\bsaudi|\bqatar|\buae\b",
    "Africa": r"\bafrica|\bsouth\s+africa|\bnigeria|\bghana|\bmorocco|\begypt|\bsenegal",
}

PORTFOLIO_DOMAINS = (
    "github.com",
    "gitlab.com",
    "substack.com",
    "medium.com",
    "tableau.com",
    "youtube.com",
    "youtu.be",
    "vimeo.com",
    "notion.site",
    "totalfootballanalysis.com",
    "breakingthelines.com",
)


def extract_text_from_pdf(file_bytes: bytes) -> str:
    pages_text: list[str] = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            pages_text.append(page.get_text("text", sort=True))
    return "\n".join(pages_text).strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    document = docx.Document(io.BytesIO(file_bytes))
    chunks: list[str] = []
    for para in document.paragraphs:
        txt = para.text.strip()
        if txt:
            chunks.append(txt)
    for table in document.tables:
        for row in table.rows:
            seen_cells: set[int] = set()
            row_values: list[str] = []
            for cell in row.cells:
                if id(cell._tc) in seen_cells:
                    continue
                seen_cells.add(id(cell._tc))
                txt = cell.text.strip()
                if txt:
                    row_values.append(txt)
            if row_values:
                chunks.append(" | ".join(row_values))
    return "\n".join(chunks).strip()


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)\d{3,4}[\s.-]?\d{3,4}(?!\d)"
)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>()]+", re.IGNORECASE)
UK_POSTCODE_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", re.IGNORECASE)
STREET_ADDR_RE = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9.'-]+\s+(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Close|Way|Court|Ct|Terrace|Crescent|Boulevard|Blvd)\b\.?",
    re.IGNORECASE,
)
DOB_AGE_RE = re.compile(
    r"\b(?:date\s+of\s+birth|d\.?o\.?b\.?|born|age)\s*[:\-]?\s*(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}[/.-]\d{1,2}|\d{2}\s*(?:years?\s*old)?)",
    re.IGNORECASE,
)
DEMOGRAPHIC_RE = re.compile(
    r"\b(?:nationality|citizenship|gender|sex|marital\s+status|religion|ethnicity)\s*[:\-]\s*[^\n|,;]+",
    re.IGNORECASE,
)
NAME_LINE_RE = re.compile(r"^[A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){1,3}$")


def strip_pii(raw_text: str) -> tuple[str, PIIRedactionReport, bool]:
    audit = PIIRedactionReport()
    text = raw_text

    found_urls = URL_RE.findall(text)
    has_portfolio = any(
        domain in u.lower() for u in found_urls for domain in PORTFOLIO_DOMAINS
    )

    text, audit.emails_redacted = EMAIL_RE.subn("[REDACTED_EMAIL]", text)
    text, audit.urls_redacted = URL_RE.subn("[REDACTED_URL]", text)
    text, audit.phones_redacted = PHONE_RE.subn("[REDACTED_PHONE]", text)

    text, c_post = UK_POSTCODE_RE.subn("[REDACTED_POSTCODE]", text)
    text, c_addr = STREET_ADDR_RE.subn("[REDACTED_ADDRESS]", text)
    audit.addresses_or_postcodes_redacted = c_post + c_addr

    text, audit.dob_or_age_redacted = DOB_AGE_RE.subn("[REDACTED_DOB]", text)
    text, audit.demographic_labels_redacted = DEMOGRAPHIC_RE.subn(
        "[REDACTED_DEMOGRAPHIC]", text
    )

    lines = text.splitlines()
    for idx in range(min(5, len(lines))):
        stripped = lines[idx].strip()
        if NAME_LINE_RE.match(stripped) and not any(
            kw in stripped.lower()
            for kw in ("curriculum", "resume", "scout", "analyst", "football", "profile")
        ):
            lines[idx] = "[REDACTED_NAME]"
            audit.header_name_lines_redacted += 1

    redacted_text = "\n".join(lines)
    audit.total_redactions = (
        audit.emails_redacted
        + audit.phones_redacted
        + audit.addresses_or_postcodes_redacted
        + audit.dob_or_age_redacted
        + audit.demographic_labels_redacted
        + audit.header_name_lines_redacted
        + audit.urls_redacted
    )
    return redacted_text, audit, has_portfolio


def _match_taxonomy(text: str, taxonomy: dict[str, str]) -> list[str]:
    hits: list[str] = []
    for label, pattern in taxonomy.items():
        flags = 0 if label == "R" else re.IGNORECASE
        if re.search(pattern, text, flags=flags):
            hits.append(label)
    return hits


def _estimate_years_experience(text: str) -> float | None:
    explicit = re.findall(
        r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|scouting|analysis)",
        text,
        re.IGNORECASE,
    )
    if explicit:
        return float(max(int(x) for x in explicit))
    years = [int(y) for y in re.findall(r"\b(20\d{2})\b", text) if 2005 <= int(y) <= 2026]
    if len(years) >= 2:
        span = max(years) - min(years)
        if 0 < span <= 25:
            return float(span)
    return None


def _extract_relevant_sentences(text: str, keywords: tuple[str, ...], limit: int = 8) -> str:
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    selected: list[str] = []
    for sent in sentences:
        clean = " ".join(sent.split())
        if len(clean) < 25:
            continue
        low = clean.lower()
        if any(kw in low for kw in keywords):
            selected.append(clean)
        if len(selected) >= limit:
            break
    return " ".join(selected)


def extract_scouting_profile(redacted_text: str, has_portfolio: bool) -> ScoutingProfile:
    certs = _match_taxonomy(redacted_text, CERTIFICATIONS_TAXONOMY)
    tech = _match_taxonomy(redacted_text, TECH_STACK_TAXONOMY)
    disciplines = _match_taxonomy(redacted_text, DISCIPLINES_TAXONOMY)
    leagues = _match_taxonomy(redacted_text, LEAGUES_TAXONOMY)
    regions = _match_taxonomy(redacted_text, REGIONS_TAXONOMY)
    languages = _match_taxonomy(redacted_text, LANGUAGES_TAXONOMY) or ["English"]

    work_modes: list[str] = []
    for mode in ("Remote", "Hybrid", "On-Site"):
        if re.search(rf"\b{mode.replace('-', '[- ]?')}\b", redacted_text, re.IGNORECASE):
            work_modes.append(mode)

    tactical_excerpt = _extract_relevant_sentences(
        redacted_text,
        ("scout", "tactical", "player", "recruitment", "opposition", "report", "match", "video", "talent"),
    )
    technical_excerpt = _extract_relevant_sentences(
        redacted_text,
        ("python", "data", "model", "sql", "wyscout", "hudl", "statsbomb", "visual", "pipeline", "tracking", "excel"),
    )

    tactical_summary = (
        f"Disciplines: {', '.join(disciplines) or 'General Football Scouting'}. "
        f"{tactical_excerpt or redacted_text[:800]}"
    ).strip()

    technical_summary = (
        f"Tools & Stack: {', '.join(tech) or 'Standard video/office tools'}. "
        f"Certifications: {', '.join(certs) or 'None listed'}. "
        f"{technical_excerpt}"
    ).strip()

    environment_summary = (
        f"Leagues: {', '.join(leagues) or 'Cross-league / Emerging markets'}. "
        f"Regions: {', '.join(regions) or 'Global'}. "
        f"Languages: {', '.join(languages)}. "
        f"Work modes: {', '.join(work_modes) or 'Flexible'}."
    ).strip()

    return ScoutingProfile(
        certifications=certs,
        technical_stack=tech,
        disciplines=disciplines,
        leagues_covered=leagues,
        regions=regions,
        languages=languages,
        preferred_work_modes=work_modes,
        estimated_years_experience=_estimate_years_experience(redacted_text),
        has_portfolio_links=has_portfolio,
        tactical_summary=tactical_summary,
        technical_summary=technical_summary,
        environment_summary=environment_summary,
    )


TOKEN_RE = re.compile(r"[a-zA-Z0-9+#.-]+")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text) if len(t) > 1]


def normalize_opportunity(raw: dict[str, Any], fallback_idx: int) -> OpportunityRecord:
    raw_reqs = raw.get("requirements") or raw.get("tags") or []
    if isinstance(raw_reqs, str):
        raw_reqs = [x.strip() for x in raw_reqs.split(",") if x.strip()]

    raw_comp = raw.get("competition") or raw.get("league") or raw.get("leagues") or "Multi-League"
    if isinstance(raw_comp, list):
        raw_comp = ", ".join(str(x) for x in raw_comp)

    raw_disc = raw.get("discipline") or raw.get("disciplines") or "Scouting / Talent ID"
    if isinstance(raw_disc, list):
        raw_disc = ", ".join(str(x) for x in raw_disc)

    role_track = str(
        raw.get("roleTrack")
        or raw.get("role_track")
        or raw.get("compensation")
        or "paid"
    ).lower()
    if "intern" in role_track:
        role_track = "intern"
    elif "volunt" in role_track or "unpaid" in role_track:
        role_track = "volunteer"
    else:
        role_track = "paid"

    return OpportunityRecord(
        id=str(raw.get("id") or f"opp-{fallback_idx}"),
        title=str(raw.get("title") or "Football Scouting Role"),
        org=str(raw.get("org") or raw.get("organization") or "Football Club"),
        location=str(raw.get("location") or raw.get("city") or "Global"),
        continent=str(raw.get("continent") or "Global"),
        competition=str(raw_comp),
        role_track=role_track,
        work_mode=str(raw.get("workMode") or raw.get("work_mode") or "Remote"),
        discipline=str(raw_disc),
        status=str(raw.get("status") or "Open Now"),
        deadline=raw.get("deadline"),
        summary=str(raw.get("summary") or raw.get("description") or raw.get("notes") or ""),
        requirements=[str(r) for r in raw_reqs],
        url=raw.get("url") or raw.get("applyUrl"),
    )


class HybridScoutingMatcher:
    W_TACTICAL = 0.45
    W_TECHNICAL = 0.35
    W_ENVIRONMENT = 0.20

    RRF_K = 60
    W_DENSE_RRF = 0.65
    W_BM25_RRF = 0.35

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        model_kwargs: dict[str, Any] = {}
        if self.device == "cuda":
            model_kwargs["torch_dtype"] = (
                torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
            )

        self.model = SentenceTransformer(
            self.model_name,
            device=self.device,
            model_kwargs=model_kwargs,
        )

        self.opportunities: list[OpportunityRecord] = []
        self.opp_tactical_vecs: np.ndarray = np.empty((0, 1), dtype=np.float32)
        self.opp_technical_vecs: np.ndarray = np.empty((0, 1), dtype=np.float32)
        self.opp_env_vecs: np.ndarray = np.empty((0, 1), dtype=np.float32)
        self.opp_extracted_signals: list[set[str]] = []
        self.bm25: BM25Okapi | None = None

    def _encode(self, texts: list[str]) -> np.ndarray:
        vecs = self.model.encode(
            texts,
            batch_size=16,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vecs, dtype=np.float32)

    _CROSS_LINGUAL_BM25_EXPANSIONS: tuple[tuple[str, str], ...] = (
        (r"\bspielanaly\w*|leistungsanaly\w*|gegneranaly\w*", "match performance video tactical opposition analysis analyst"),
        (r"\bvideo-?analist\w*|wedstrijdanaly\w*|prestatieanalist\w*", "video match performance tactical analysis analyst"),
        (r"\banalyste\s+vid[eé]o|analyste\s+(?:de\s+)?performance|analyste\s+tactique", "video performance tactical match analysis analyst"),
        (r"\bjeugdscout\w*|nachwuchsscout\w*|\bnlz\b|nachwuchsleistungszentrum", "academy youth talent identification scout scouting"),
        (r"\bchefscout\w*|hoofdscout\w*|koordinator\*?in\s+scouting|kaderplanung", "head coordinator recruitment scouting talent identification"),
        (r"\bwerkstudent\w*|praktik\w*|\bstage\b|stagiair\w*", "intern internship placement student"),
        (r"\bdatenanaly\w*|data-?analist\w*", "data analyst analytics quantitative python"),
        (r"\brecruteur|cellule\s+de\s+recrutement|d[eé]pistage", "recruitment talent identification scout scouting"),
        (r"\bscreener\b", "video recruitment scout talent identification screening"),
        (r"\bdames|meisjesvoetbal", "women girls football scouting"),
        (r"\bopleiding\b", "academy youth development"),
    )

    @classmethod
    def _expand_cross_lingual_bm25(cls, text: str) -> str:
        import re as _re
        extras: list[str] = []
        for pat, gloss in cls._CROSS_LINGUAL_BM25_EXPANSIONS:
            if _re.search(pat, text, _re.IGNORECASE):
                extras.append(gloss)
        return f"{text} {' '.join(extras)}" if extras else text

    @classmethod
    def _opportunity_facets(cls, opp: OpportunityRecord) -> tuple[str, str, str, str]:
        req_str = ", ".join(opp.requirements)
        tactical_txt = f"Role: {opp.title}. Discipline: {opp.discipline}. Summary: {opp.summary}"
        technical_txt = f"Role: {opp.title}. Requirements and skills: {req_str}. Details: {opp.summary}"
        env_txt = (
            f"Organization: {opp.org}. Competition: {opp.competition}. "
            f"Location: {opp.location}, {opp.continent}. "
            f"Work Mode: {opp.work_mode}. Track: {opp.role_track}."
        )
        raw_bm25 = (
            f"{opp.title} {opp.org} {opp.discipline} {opp.competition} "
            f"{opp.location} {opp.continent} {opp.work_mode} {opp.role_track} "
            f"{req_str} {opp.summary}"
        )
        bm25_doc = cls._expand_cross_lingual_bm25(raw_bm25)
        return tactical_txt, technical_txt, env_txt, bm25_doc

    def _get_index_lock(self):
        import threading as _threading
        lock = getattr(self, "_index_lock", None)
        if lock is None:
            lock = _threading.RLock()
            self._index_lock = lock
        return lock

    def _load_embedding_cache(self, cache_path: Path) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
        if not cache_path.exists():
            return {}
        try:
            with np.load(str(cache_path), allow_pickle=False) as data:
                keys = data["keys"]
                tac = data["tac"]
                tech = data["tech"]
                env = data["env"]
            if len(keys) != len(tac) or len(keys) != len(tech) or len(keys) != len(env):
                return {}
            return {
                str(keys[i]): (tac[i], tech[i], env[i])
                for i in range(len(keys))
            }
        except Exception:
            return {}

    def _save_embedding_cache(
        self,
        cache_path: Path,
        cache_map: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]],
    ) -> None:
        if not cache_map:
            return
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            keys_arr = np.array(list(cache_map.keys()), dtype="<U64")
            tac_arr = np.stack([v[0] for v in cache_map.values()]).astype(np.float32)
            tech_arr = np.stack([v[1] for v in cache_map.values()]).astype(np.float32)
            env_arr = np.stack([v[2] for v in cache_map.values()]).astype(np.float32)
            tmp_path = cache_path.with_name(cache_path.stem + ".tmp.npz")
            np.savez(str(tmp_path), keys=keys_arr, tac=tac_arr, tech=tech_arr, env=env_arr)
            os.replace(str(tmp_path), str(cache_path))
        except Exception as exc:
            print(f"[Cache Warn] Could not save embedding cache {cache_path}: {exc}")

    def load_opportunities(self, json_path: Path) -> int:
        import hashlib as _hashlib
        import time as _time

        t0 = _time.perf_counter()
        if not json_path.exists():
            with self._get_index_lock():
                self.opportunities = []
                self.opp_extracted_signals = []
                self.bm25 = None
            return 0

        payload = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw_list = payload.get("opportunities") or payload.get("items") or payload.get("data") or []
        elif isinstance(payload, list):
            raw_list = payload
        else:
            raw_list = []

        new_opportunities = [
            normalize_opportunity(item, idx)
            for idx, item in enumerate(raw_list)
            if isinstance(item, dict)
        ]

        if not new_opportunities:
            with self._get_index_lock():
                self.opportunities = []
                self.opp_extracted_signals = []
                self.bm25 = None
            return 0

        tactical_texts, technical_texts, env_texts, bm25_tokens = [], [], [], []
        new_signals: list[set[str]] = []
        cache_keys: list[str] = []
        model_id = getattr(self, "model_name", "BAAI/bge-m3")

        for opp in new_opportunities:
            tac, tech, env, full_doc = self._opportunity_facets(opp)
            tactical_texts.append(tac)
            technical_texts.append(tech)
            env_texts.append(env)
            bm25_tokens.append(tokenize(full_doc))

            h = _hashlib.sha256(f"{model_id}|{tac}|{tech}|{env}".encode("utf-8")).hexdigest()[:24]
            cache_keys.append(h)

            signals = set(
                _match_taxonomy(full_doc, TECH_STACK_TAXONOMY)
                + _match_taxonomy(full_doc, CERTIFICATIONS_TAXONOMY)
                + _match_taxonomy(full_doc, DISCIPLINES_TAXONOMY)
                + _match_taxonomy(full_doc, LEAGUES_TAXONOMY)
            )
            new_signals.append(signals)

        # Load persistent .npz cache and delta-encode only missing/changed roles
        cache_path = json_path.parent / "opp_embeddings_cache.npz"
        cache_map = self._load_embedding_cache(cache_path)

        miss_indices = [i for i, k in enumerate(cache_keys) if k not in cache_map]
        hits = len(cache_keys) - len(miss_indices)

        if miss_indices:
            miss_tac = self._encode([tactical_texts[i] for i in miss_indices])
            miss_tech = self._encode([technical_texts[i] for i in miss_indices])
            miss_env = self._encode([env_texts[i] for i in miss_indices])
            for pos, orig_i in enumerate(miss_indices):
                cache_map[cache_keys[orig_i]] = (miss_tac[pos], miss_tech[pos], miss_env[pos])
            # Keep cache bounded to active keys so deleted roles don't bloat disk
            active_cache = {k: cache_map[k] for k in dict.fromkeys(cache_keys)}
            self._save_embedding_cache(cache_path, active_cache)

        new_tac_vecs = np.stack([cache_map[k][0] for k in cache_keys]).astype(np.float32)
        new_tech_vecs = np.stack([cache_map[k][1] for k in cache_keys]).astype(np.float32)
        new_env_vecs = np.stack([cache_map[k][2] for k in cache_keys]).astype(np.float32)
        new_bm25 = BM25Okapi(bm25_tokens)

        # Atomic swap under lock so concurrent /match requests never see mismatched arrays
        with self._get_index_lock():
            self.opportunities = new_opportunities
            self.opp_extracted_signals = new_signals
            self.opp_tactical_vecs = new_tac_vecs
            self.opp_technical_vecs = new_tech_vecs
            self.opp_env_vecs = new_env_vecs
            self.bm25 = new_bm25

        elapsed_ms = int((_time.perf_counter() - t0) * 1000)
        print(
            f"[Index Cache] {len(new_opportunities)} opportunities ready in {elapsed_ms} ms "
            f"(cache_hits={hits}, encoded={len(miss_indices)}, file={cache_path.name})"
        )
        return len(new_opportunities)

    def _passes_hard_filters(self, opp: OpportunityRecord, filters: MatchFilters) -> bool:
        if filters.role_track != "all" and opp.role_track != filters.role_track:
            return False
        if filters.work_mode != "all" and filters.work_mode not in opp.work_mode.lower():
            return False
        if filters.continent and filters.continent.lower() not in opp.continent.lower():
            return False
        if filters.competition and filters.competition.lower() not in opp.competition.lower():
            return False
        return True

    def match_profile(
        self, profile: ScoutingProfile, filters: MatchFilters
    ) -> tuple[int, list[MatchResult]]:
        # Snapshot index atomically so concurrent reloads cannot cause IndexError
        with self._get_index_lock():
            opportunities = self.opportunities
            bm25 = self.bm25
            opp_tactical_vecs = getattr(self, "opp_tactical_vecs", None)
            opp_technical_vecs = getattr(self, "opp_technical_vecs", None)
            opp_env_vecs = getattr(self, "opp_env_vecs", None)
            opp_extracted_signals = getattr(self, "opp_extracted_signals", [])

        if not opportunities or bm25 is None or opp_tactical_vecs is None:
            return 0, []

        candidate_indices = [
            i for i, opp in enumerate(opportunities)
            if self._passes_hard_filters(opp, filters)
        ]
        if not candidate_indices:
            return 0, []

        cv_vecs = self._encode([
            profile.tactical_summary,
            profile.technical_summary,
            profile.environment_summary,
        ])
        cv_tac, cv_tech, cv_env = cv_vecs[0], cv_vecs[1], cv_vecs[2]
        idx_arr = np.array(candidate_indices, dtype=np.int64)

        tac_sims = opp_tactical_vecs[idx_arr] @ cv_tac
        tech_sims = opp_technical_vecs[idx_arr] @ cv_tech
        env_sims = opp_env_vecs[idx_arr] @ cv_env

        dense_scores = (
            self.W_TACTICAL * tac_sims
            + self.W_TECHNICAL * tech_sims
            + self.W_ENVIRONMENT * env_sims
        )

        bm25_query = tokenize(
            " ".join(
                profile.certifications
                + profile.technical_stack
                + profile.disciplines
                + profile.leagues_covered
                + profile.regions
                + profile.languages
                + [profile.tactical_summary]
            )
        )
        all_bm25 = np.asarray(bm25.get_scores(bm25_query), dtype=np.float32)
        bm25_scores = all_bm25[idx_arr]

        dense_order = np.argsort(-dense_scores)
        dense_ranks = np.empty(len(candidate_indices), dtype=np.int64)
        dense_ranks[dense_order] = np.arange(1, len(candidate_indices) + 1)

        # Fix 1: Only award BM25 RRF credit when bm25_scores > 0 (eliminates zero-BM25 phantom ranks)
        bm25_rrf = np.zeros(len(candidate_indices), dtype=np.float32)
        pos_mask = bm25_scores > 0.0
        if np.any(pos_mask):
            pos_indices = np.where(pos_mask)[0]
            pos_order = pos_indices[np.argsort(-bm25_scores[pos_indices])]
            pos_ranks = np.arange(1, len(pos_order) + 1, dtype=np.float32)
            bm25_rrf[pos_order] = self.W_BM25_RRF / (self.RRF_K + pos_ranks)

        rrf_scores = (self.W_DENSE_RRF / (self.RRF_K + dense_ranks)) + bm25_rrf

        max_possible_rrf = (self.W_DENSE_RRF + self.W_BM25_RRF) / (self.RRF_K + 1)
        rrf_norm = np.clip(rrf_scores / max_possible_rrf, 0.0, 1.0)
        dense_norm = np.clip((dense_scores - 0.25) / 0.55, 0.0, 1.0)

        # Fix 2: Live Open Now club vacancies get full weight; evergreen directories (Ongoing Pathway /
        # Benchmark / Target) get a transparent 0.88x calibration so live openings surface first.
        evergreen_mult = np.ones(len(candidate_indices), dtype=np.float32)
        for local_i, global_i in enumerate(candidate_indices):
            opp_c = opportunities[global_i]
            status_low = (opp_c.status or "").lower()
            is_direct = opp_c.id.startswith("dir-")
            if not is_direct and any(k in status_low for k in ("ongoing", "benchmark", "target", "evergreen")):
                evergreen_mult[local_i] = 0.88

        raw_fit = (0.68 * dense_norm + 0.32 * rrf_norm) * 100.0 * evergreen_mult

        # Fix 3: Light per-club diversity dampening (-3.0 pts for 2nd/3rd near-identical role at same club)
        prelim_order = np.argsort(-raw_fit)
        adjusted_fit = raw_fit.copy()
        club_seen_counts: dict[str, int] = {}
        for local_i in prelim_order:
            org_key = (opportunities[candidate_indices[int(local_i)]].org or "").strip().lower()
            seen = club_seen_counts.get(org_key, 0)
            if seen > 0:
                adjusted_fit[local_i] = max(0.0, adjusted_fit[local_i] - (3.0 * seen))
            club_seen_counts[org_key] = seen + 1

        fit_scores = np.round(np.clip(adjusted_fit, 0.0, 100.0), 1)

        # Fix 4: Sort monotonically by calibrated fit_score (tie-break by rrf_scores)
        final_order = np.lexsort((-rrf_scores, -fit_scores))[: filters.top_k]

        cv_signals = set(
            profile.certifications
            + profile.technical_stack
            + profile.disciplines
            + profile.leagues_covered
        )

        results: list[MatchResult] = []
        for rank_pos, local_i in enumerate(final_order, start=1):
            global_i = candidate_indices[int(local_i)]
            opp = opportunities[global_i]
            opp_signals = opp_extracted_signals[global_i]

            matched = sorted(cv_signals & opp_signals)
            missing = sorted(opp_signals - cv_signals)

            results.append(
                MatchResult(
                    rank=rank_pos,
                    fit_score=float(fit_scores[local_i]),
                    opportunity=opp,
                    scores=FacetScores(
                        tactical_cosine=round(float(tac_sims[local_i]), 4),
                        technical_cosine=round(float(tech_sims[local_i]), 4),
                        environment_cosine=round(float(env_sims[local_i]), 4),
                        weighted_dense_cosine=round(float(dense_scores[local_i]), 4),
                        bm25_raw=round(float(bm25_scores[local_i]), 4),
                        rrf_score=round(float(rrf_scores[local_i]), 6),
                    ),
                    matched_signals=matched,
                    missing_signals=missing[:8],
                )
            )

        return len(candidate_indices), results
