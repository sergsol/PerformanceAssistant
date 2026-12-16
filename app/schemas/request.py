"""Input contract for an assessment request."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.compare import PreviousResult


class AssessRequest(BaseModel):
    # These come from the stored profile at assess time, but the API also
    # accepts them directly for programmatic use / testing.
    scorecard_role: str = Field(default="senior_qa", examples=["senior_qa", "po", "mid_dev"])
    title: str = Field(examples=["Senior QA Engineer"])
    level: str = Field(examples=["Senior"])
    company: str | None = Field(default=None, examples=["Digital Turbine"])
    tech_context: str | None = Field(default=None, examples=["ad-tech / Creative Engine"])
    self_report: str = Field(
        min_length=1,
        description="What the person has been doing this cycle.",
        examples=["I write automated UI and API tests and report bugs."],
    )
    company_profile: dict[str, str] | None = Field(
        default=None,
        description="Saved company profile of a paid user, read server-side. Context only.",
    )
    previous: PreviousResult | None = Field(
        default=None,
        description="Optional result the user uploaded from an earlier run. In memory only.",
    )
