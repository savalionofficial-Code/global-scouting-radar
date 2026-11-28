from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class PIIRedactionReport(BaseModel):
    emails_redacted: int = 0
    phones_redacted: int = 0
    addresses_or_postcodes_redacted: int = 0
    dob_or_age_redacted: int = 0
    demographic_labels_redacted: int = 0
    header_name_lines_redacted: int = 0
    urls_redacted: int = 0
    total_redactions: int = 0


class ScoutingProfile(BaseModel):
    """Canonical PII-free scouting profile extracted from a CV."""

    certifications: list[str] = Field(default_factory=list)
    technical_stack: list[str] = Field(default_factory=list)
    disciplines: list[str] = Field(default_factory=list)
    leagues_covered: list[str] = Field(default_factory=list)
    regions: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    preferred_work_modes: list[str] = Field(default_factory=list)
    estimated_years_experience: float | None = None
    has_portfolio_links: bool = False
    tactical_summary: str = ""
    technical_summary: str = ""
    environment_summary: str = ""


class OpportunityRecord(BaseModel):
    """Normalized representation of a row in opportunities.json."""

    id: str
    title: str
    org: str
    location: str = "Global"
    continent: str = "Global"
    competition: str = "Multi-League"
    role_track: str = "paid"
    work_mode: str = "Remote"
    discipline: str = "Scouting / Talent ID"
    status: str = "Open Now"
    deadline: str | None = None
    summary: str = ""
    requirements: list[str] = Field(default_factory=list)
    url: str | None = None


class FacetScores(BaseModel):
    tactical_cosine: float
    technical_cosine: float
    environment_cosine: float
    weighted_dense_cosine: float
    bm25_raw: float
    rrf_score: float


class MatchResult(BaseModel):
    rank: int
    fit_score: float = Field(ge=0.0, le=100.0)
    opportunity: OpportunityRecord
    scores: FacetScores
    matched_signals: list[str] = Field(default_factory=list)
    missing_signals: list[str] = Field(default_factory=list)


class ParseResponse(BaseModel):
    filename: str
    ai_disclosure: str
    pii_audit: PIIRedactionReport
    profile: ScoutingProfile
    redacted_text_preview: str


class MatchResponse(BaseModel):
    ai_disclosure: str
    pii_audit: PIIRedactionReport | None = None
    profile: ScoutingProfile
    total_opportunities_evaluated: int
    matches: list[MatchResult]


class MatchFilters(BaseModel):
    role_track: Literal["all", "paid", "volunteer", "intern"] = "all"
    work_mode: Literal["all", "remote", "hybrid", "on-site"] = "all"
    continent: str | None = None
    competition: str | None = None
    top_k: int = Field(default=10, ge=1, le=50)
