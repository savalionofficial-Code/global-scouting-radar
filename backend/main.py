from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from pipeline import (
    HybridScoutingMatcher,
    extract_scouting_profile,
    extract_text_from_docx,
    extract_text_from_pdf,
    strip_pii,
)
from schemas import (
    MatchFilters,
    MatchResponse,
    PIIRedactionReport,
    ParseResponse,
    ScoutingProfile,
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB ceiling
CHUNK_SIZE = 64 * 1024

DEFAULT_OPPORTUNITIES_PATH = Path(__file__).resolve().parent.parent / "data" / "opportunities.json"
OPPORTUNITIES_PATH = Path(os.getenv("OPPORTUNITIES_JSON", str(DEFAULT_OPPORTUNITIES_PATH)))

AI_DISCLOSURE_NOTICE = (
    "AI Disclosure: Automated parsing, PII redaction, and semantic matching were used "
    "to suggest role fit. Review your extracted profile before submitting applications; "
    "no automated hiring or exclusion decisions are made."
)


async def read_and_validate_cv(upload: UploadFile) -> tuple[str, bytes]:
    filename = (upload.filename or "cv").strip()
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file extension. Please upload a .pdf or .docx CV.",
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds the 10 MB upload limit.")
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if ext == ".pdf" and not raw_bytes.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Invalid PDF file header.")
    if ext == ".docx" and not raw_bytes.startswith(b"PK\x03\x04"):
        raise HTTPException(status_code=400, detail="Invalid DOCX archive header.")

    return ext, raw_bytes


def parse_cv_bytes(ext: str, raw_bytes: bytes) -> tuple[str, PIIRedactionReport, ScoutingProfile]:
    raw_text = (
        extract_text_from_pdf(raw_bytes)
        if ext == ".pdf"
        else extract_text_from_docx(raw_bytes)
    )
    if len(raw_text.strip()) < 40:
        raise ValueError(
            "Could not extract readable text. If this is a scanned image PDF, OCR is required."
        )
    redacted_text, pii_audit, has_portfolio = strip_pii(raw_text)
    profile = extract_scouting_profile(redacted_text, has_portfolio)
    return redacted_text, pii_audit, profile


@asynccontextmanager
async def lifespan(app: FastAPI):
    matcher = HybridScoutingMatcher()
    loaded_count = matcher.load_opportunities(OPPORTUNITIES_PATH)
    app.state.matcher = matcher
    app.state.opportunities_loaded = loaded_count
    yield
    app.state.matcher = None
    if hasattr(matcher, "device") and matcher.device == "cuda":
        import torch

        torch.cuda.empty_cache()


app = FastAPI(
    title="Global Scouting Radar — CV Semantic Matcher API",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health(request: Request):
    matcher: HybridScoutingMatcher = request.app.state.matcher
    return {
        "status": "ok",
        "model": matcher.model_name,
        "device": matcher.device,
        "opportunities_indexed": len(matcher.opportunities),
        "opportunities_path": str(OPPORTUNITIES_PATH.resolve()),
    }


@app.post("/api/v1/opportunities/reload")
async def reload_opportunities(request: Request):
    matcher: HybridScoutingMatcher = request.app.state.matcher
    count = await run_in_threadpool(matcher.load_opportunities, OPPORTUNITIES_PATH)
    request.app.state.opportunities_loaded = count
    return {"reloaded": True, "opportunities_indexed": count}


@app.post("/api/v1/cv/parse", response_model=ParseResponse)
async def parse_cv_endpoint(file: UploadFile = File(...)):
    ext, raw_bytes = await read_and_validate_cv(file)
    try:
        redacted_text, pii_audit, profile = await run_in_threadpool(
            parse_cv_bytes, ext, raw_bytes
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return ParseResponse(
        filename=file.filename or "uploaded_cv",
        ai_disclosure=AI_DISCLOSURE_NOTICE,
        pii_audit=pii_audit,
        profile=profile,
        redacted_text_preview=redacted_text[:1200],
    )


@app.post("/api/v1/cv/match", response_model=MatchResponse)
async def match_cv_endpoint(
    request: Request,
    file: UploadFile = File(...),
    role_track: Literal["all", "paid", "volunteer", "intern"] = Query("all"),
    work_mode: Literal["all", "remote", "hybrid", "on-site"] = Query("all"),
    continent: str | None = Query(None),
    competition: str | None = Query(None),
    top_k: int = Query(10, ge=1, le=50),
):
    matcher: HybridScoutingMatcher = request.app.state.matcher
    if not matcher.opportunities:
        raise HTTPException(
            status_code=503,
            detail=f"No opportunities indexed at {OPPORTUNITIES_PATH}.",
        )

    ext, raw_bytes = await read_and_validate_cv(file)
    try:
        _, pii_audit, profile = await run_in_threadpool(parse_cv_bytes, ext, raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    filters = MatchFilters(
        role_track=role_track,
        work_mode=work_mode,
        continent=continent,
        competition=competition,
        top_k=top_k,
    )
    evaluated, matches = await run_in_threadpool(matcher.match_profile, profile, filters)

    return MatchResponse(
        ai_disclosure=AI_DISCLOSURE_NOTICE,
        pii_audit=pii_audit,
        profile=profile,
        total_opportunities_evaluated=evaluated,
        matches=matches,
    )


@app.post("/api/v1/profile/match", response_model=MatchResponse)
async def match_verified_profile_endpoint(
    request: Request,
    profile: ScoutingProfile,
    role_track: Literal["all", "paid", "volunteer", "intern"] = Query("all"),
    work_mode: Literal["all", "remote", "hybrid", "on-site"] = Query("all"),
    continent: str | None = Query(None),
    competition: str | None = Query(None),
    top_k: int = Query(10, ge=1, le=50),
):
    matcher: HybridScoutingMatcher = request.app.state.matcher
    if not matcher.opportunities:
        raise HTTPException(status_code=503, detail="No opportunities indexed.")

    filters = MatchFilters(
        role_track=role_track,
        work_mode=work_mode,
        continent=continent,
        competition=competition,
        top_k=top_k,
    )
    evaluated, matches = await run_in_threadpool(matcher.match_profile, profile, filters)

    return MatchResponse(
        ai_disclosure=AI_DISCLOSURE_NOTICE,
        pii_audit=None,
        profile=profile,
        total_opportunities_evaluated=evaluated,
        matches=matches,
    )
