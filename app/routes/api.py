from __future__ import annotations

import hmac
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth.deps import get_current_user
from app.db.models import Assessment, Profile, User
from app.db.session import get_session
from app.observability import metrics
from app.schemas.compare import AssessResponse, PreviousResult
from app.schemas.request import AssessRequest
from app.scorecard.loader import load_scorecard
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
        description="Scorecard key such as 'senior_qa' or 'mid_devops'. Defaults to the "
        "signed-in user's profile role if there is one, otherwise 'senior_qa'.",
    )
    company: str | None = Field(default=None, max_length=200)
    tech_context: str | None = Field(default=None, max_length=300)
    previous_result: PreviousResult | None = Field(
        default=None,
        description="Optional earlier result (from a user-downloaded export). Validated and "
        "used in memory only; never stored or logged.",
    )


def _client_ip(request: Request) -> str:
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
    if limiter is not None and not limiter.allow(_client_ip(request)):
        raise HTTPException(
            status_code=429, detail="Too many assessments from your network. Try again later."
        )
    cap: DailyCap | None = getattr(request.app.state, "daily_cap", None)
    if cap is not None and not cap.allow():
        raise HTTPException(
            status_code=503,
            detail="The assistant has reached its daily limit. Please come back tomorrow.",
        )


@router.post("/assess", response_model=AssessResponse)
def api_assess(
    body: AssessInput,
    request: Request,
    user: User | None = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """No account required. If a (legacy) signed-in user calls this, the result is
    also saved to their history, as before."""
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

    profile = None
    if user is not None:
        profile = session.exec(select(Profile).where(Profile.user_id == user.id)).first()
    role = body.scorecard_role or (profile.scorecard_role if profile else "senior_qa")
    try:
        card = load_scorecard(role)
    except KeyError:
        raise HTTPException(status_code=422, detail=f"Unknown role/level: {role!r}") from None

    req = AssessRequest(
        scorecard_role=role,
        title=card["role"],
        level=card["level"],
        company=body.company or (profile.company if profile else None),
        tech_context=body.tech_context or (profile.tech_context if profile else None),
        self_report=body.self_report,
        previous=body.previous_result,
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

    if user is not None:
        session.add(
            Assessment(
                user_id=user.id,
                self_report=body.self_report,
                result_json=result.model_dump_json(),
                overall_band=result.overall_band.value,
            )
        )
        session.commit()
    response = AssessResponse(**result.model_dump())
    if body.previous_result is not None:
        response.comparison = compare_results(body.previous_result, result)
    return response
