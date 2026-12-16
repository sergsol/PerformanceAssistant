from __future__ import annotations

import hmac
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.auth.entitlements import can_use_company_profile, optional_user
from app.db.models import CompanyProfile, User
from app.observability import metrics
from app.schemas.compare import AssessResponse, PreviousResult
from app.schemas.request import AssessRequest
from app.scorecard.loader import dimension_names, load_scorecard
from app.services.assessor import assess
from app.services.compare import compare_results
from app.services.llm import get_llm_client
from app.services.ratelimit import DailyCap, RateLimiter
from app.settings import get_settings

logger = logging.getLogger("assess")
router = APIRouter(prefix="/api", tags=["assess"])


@router.get("/health")
def health() -> dict[str, str]:
    """Cheap liveness probe; the frontend uses it to detect a cold-starting server."""
    return {"status": "ok"}


@router.get("/health/db")
def health_db() -> dict[str, str]:
    """Database reachability, for monitoring and the post-deploy smoke test. Kept apart from
    /api/health so the platform's frequent liveness probe never wakes the database."""
    if not get_settings().enable_accounts:
        return {"status": "ok", "database": "not used"}
    from sqlalchemy import text

    from app.db.session import engine

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    return {"status": "ok", "database": "ok"}


@router.get("/scorecards/{role}/dimensions")
def scorecard_dimensions(role: str) -> list[str]:
    """Public, static scorecard data (used to tag achievements)."""
    try:
        return dimension_names(role)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown role/level") from None


@router.get("/metrics", include_in_schema=False)
def get_metrics(request: Request) -> dict:
    """Aggregate, PII-free counters. Disabled unless METRICS_TOKEN is set."""
    token = get_settings().metrics_token
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not token or not hmac.compare_digest(supplied, token):
        raise HTTPException(status_code=404, detail="Not found")
    cap: DailyCap | None = getattr(request.app.state, "daily_cap", None)
    snap = metrics.snapshot()
    snap["daily_cap"] = {"cap": cap.cap, "used_today": cap.used()} if cap else None
    return snap


class AssessInput(BaseModel):
    """Anonymous assessment request: pick a role/level, describe your cycle."""

    self_report: str = Field(min_length=1)
    scorecard_role: str | None = Field(
        default=None,
        description="Scorecard key such as 'senior_qa' or 'mid_devops'. Defaults to 'senior_qa'.",
    )
    company: str | None = Field(default=None, max_length=200)
    tech_context: str | None = Field(default=None, max_length=300)
    previous_result: PreviousResult | None = Field(
        default=None,
        description="Optional earlier result (from a user-downloaded export). Validated and "
        "used in memory only; never stored or logged.",
    )


def client_ip(request: Request) -> str:
    # The first entries are client-controlled (spoofable). The reverse proxy appends
    # the real peer, so count from the right.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        hops = [h.strip() for h in forwarded.split(",") if h.strip()]
        n = max(get_settings().trusted_proxy_hops, 1)
        if hops:
            return hops[-n] if len(hops) >= n else hops[0]
    return request.client.host if request.client else "unknown"


def _check_rate_limit(request: Request) -> None:
    limiter: RateLimiter | None = getattr(request.app.state, "assess_limiter", None)
    if limiter is not None and not limiter.allow(client_ip(request)):
        raise HTTPException(
            status_code=429, detail="Too many assessments from your network. Try again later."
        )
    cap: DailyCap | None = getattr(request.app.state, "daily_cap", None)
    if cap is not None and not cap.allow():
        raise HTTPException(
            status_code=503,
            detail="The assistant has reached its daily limit. Please come back tomorrow.",
        )


def _company_profile_for(user: User | None) -> dict[str, str] | None:
    """Read-only lookup for signed-in paid users; anonymous requests never touch the database."""
    if user is None or not can_use_company_profile(user):
        return None
    from sqlmodel import Session

    from app.db.session import engine

    try:
        with Session(engine) as session:
            row = session.get(CompanyProfile, user.id)
            if row is None:
                return None
            data = {
                k: v
                for k in ("size_band", "stage", "team_structure", "evaluation", "description")
                if (v := getattr(row, k))
            }
            return data or None
    except Exception as exc:  # never fail an assessment because of the profile
        logger.warning("Company profile lookup failed: %s", type(exc).__name__)
        return None


@router.post("/assess", response_model=AssessResponse)
def api_assess(
    body: AssessInput,
    request: Request,
    user: User | None = Depends(optional_user),
):
    """No account required, and nothing is ever written: the result is returned and forgotten.
    Saving to history is a separate, explicit call for paid accounts."""
    settings = get_settings()
    if len(body.self_report) > settings.assess_max_self_report_chars:
        raise HTTPException(
            status_code=422,
            detail="Self-assessment is too long "
            f"(max {settings.assess_max_self_report_chars} characters).",
        )
    if len(body.self_report.strip()) < settings.assess_min_self_report_chars:
        raise HTTPException(
            status_code=422,
            detail="Self-assessment is too short to assess "
            f"(min {settings.assess_min_self_report_chars} characters). "
            "Describe your work in a few sentences with examples and outcomes.",
        )
    _check_rate_limit(request)

    role = body.scorecard_role or "senior_qa"
    try:
        card = load_scorecard(role)
    except KeyError:
        raise HTTPException(status_code=422, detail=f"Unknown role/level: {role!r}") from None

    req = AssessRequest(
        scorecard_role=role,
        title=card["role"],
        level=card["level"],
        company=body.company,
        tech_context=body.tech_context,
        self_report=body.self_report,
        previous=body.previous_result,
        company_profile=_company_profile_for(user),
    )
    client = get_llm_client()
    try:
        result = assess(req, client, role=role, temperature=settings.llm_temperature)
    except httpx.HTTPStatusError as exc:
        # Log only the status code: never the user's text or the provider's raw body.
        logger.warning("LLM provider returned HTTP %s", exc.response.status_code)
        raise HTTPException(
            status_code=502,
            detail="The AI service is busy right now. Please try again in a minute.",
        ) from None
    except Exception as exc:
        logger.warning("Assessment failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while generating your assessment. Please try again.",
        ) from None

    response = AssessResponse(**result.model_dump())
    response.company_context_applied = bool(req.company_profile)
    if body.previous_result is not None:
        response.comparison = compare_results(body.previous_result, result)
    return response
