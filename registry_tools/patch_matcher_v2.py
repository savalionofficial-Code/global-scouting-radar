#!/usr/bin/env python3
"""
Surgical patcher for backend/pipeline.py (CV Matcher Calibration v2.0)
======================================================================
Applies 5 targeted fixes to backend/pipeline.py while preserving all existing
PII redaction, CV parsing, taxonomies, and BAAI/bge-m3 setup intact:

  1. Zero-BM25 Phantom Rank Fix: documents with bm25_raw <= 0 contribute 0.0
     to RRF instead of receiving arbitrary array-order ranks 1..N.
  2. Monotonic Sort Alignment: final_order sorts by calibrated fit_score so
     Rank 1 >= Rank 2 >= Rank 3 always matches the displayed percentage.
  3. Cross-Lingual Football Synonym Expansion (BM25): appends English football
     equivalents for DE/NL/FR terms (Spielanalyse, Videoanalist, Jeugdscout,
     Stage, Werkstudent, Recrutement, Screener, etc.) to bm25_doc without
     altering BAAI/bge-m3 dense vectors.
  4. Live-Opening vs. Evergreen Calibration: applies a transparent 0.88x
     evergreen factor to non-live curated pathways ("Ongoing Pathway",
     "Benchmark / Target") so genuine "Open Now" club roles surface above
     generic global directories.
  5. Per-Club Diversity Dampening: lightly dampens (-3.0 pts per extra slot)
     near-duplicate roles from the same club so one club cannot sweep Top 3.

Creates backend/pipeline.py.bak before modifying anything.
"""

from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PIPELINE_PATH = PROJECT_ROOT / "backend" / "pipeline.py"

NEW_FACETS_BLOCK = r"""    _CROSS_LINGUAL_BM25_EXPANSIONS: tuple[tuple[str, str], ...] = (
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
        return tactical_txt, technical_txt, env_txt, bm25_doc"""

OLD_FACETS_START = "    @staticmethod\n    def _opportunity_facets(opp: OpportunityRecord) -> tuple[str, str, str, str]:"
OLD_FACETS_END = "        return tactical_txt, technical_txt, env_txt, bm25_doc"

NEW_MATCH_TAIL = r"""        dense_order = np.argsort(-dense_scores)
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
            opp_c = self.opportunities[global_i]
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
            org_key = (self.opportunities[candidate_indices[int(local_i)]].org or "").strip().lower()
            seen = club_seen_counts.get(org_key, 0)
            if seen > 0:
                adjusted_fit[local_i] = max(0.0, adjusted_fit[local_i] - (3.0 * seen))
            club_seen_counts[org_key] = seen + 1

        fit_scores = np.round(np.clip(adjusted_fit, 0.0, 100.0), 1)

        # Fix 4: Sort monotonically by calibrated fit_score (tie-break by rrf_scores)
        final_order = np.lexsort((-rrf_scores, -fit_scores))[: filters.top_k]"""

OLD_MATCH_TAIL_START = "        dense_order = np.argsort(-dense_scores)"
OLD_MATCH_TAIL_END = "        final_order = np.argsort(-rrf_scores)[: filters.top_k]"


def patch_pipeline(target: Path) -> None:
    if not target.exists():
        print(f"[Error] Could not find {target}", file=sys.stderr)
        sys.exit(1)

    src = target.read_text(encoding="utf-8")
    norm = src.replace("\r\n", "\n")

    if "_CROSS_LINGUAL_BM25_EXPANSIONS" in norm and "evergreen_mult" in norm:
        print(f"Already patched: {target} already has CV Matcher Calibration v2.0.")
        return

    i1 = norm.find(OLD_FACETS_START)
    i2 = norm.find(OLD_FACETS_END, i1) if i1 != -1 else -1
    if i1 == -1 or i2 == -1:
        print("[Error] Could not locate _opportunity_facets anchor in backend/pipeline.py.", file=sys.stderr)
        sys.exit(2)
    patched = norm[:i1] + NEW_FACETS_BLOCK + norm[i2 + len(OLD_FACETS_END):]

    j1 = patched.find(OLD_MATCH_TAIL_START)
    j2 = patched.find(OLD_MATCH_TAIL_END, j1) if j1 != -1 else -1
    if j1 == -1 or j2 == -1:
        print("[Error] Could not locate RRF ranking anchor in backend/pipeline.py.", file=sys.stderr)
        sys.exit(2)
    patched = patched[:j1] + NEW_MATCH_TAIL + patched[j2 + len(OLD_MATCH_TAIL_END):]

    backup = target.with_suffix(".py.bak")
    if not backup.exists():
        shutil.copyfile(target, backup)
        print(f"Created backup: {backup}")

    target.write_text(patched, encoding="utf-8")
    py_compile.compile(str(target), doraise=True)
    print(f"Successfully patched and syntax-verified: {target}")


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else PIPELINE_PATH
    patch_pipeline(p)
