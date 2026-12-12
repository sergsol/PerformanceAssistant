"""Input contract for an assessment request."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# UI languages the assessment text can be written in (ISO 639-1).
Language = Literal["en", "pl", "uk", "de", "ru"]


class AssessRequest(BaseModel):
    # These come from the stored profile at assess time, but the API also
    # accepts them directly for programmatic use / testing.
    scorecard_role: str = Field(default="senior_qa", examples=["senior_qa", "po", "mid_dev"])
    title: str = Field(examples=["Senior QA Engineer"])
    level: str = Field(examples=["Senior"])
    company: str | None = Field(default=None, examples=["Digital Turbine"])
    tech_context: str | None = Field(default=None, examples=["ad-tech / Creative Engine"])
    language: Language = Field(
        default="en",
        description="Language the assessment text must be written in.",
        examples=["en", "pl", "uk", "de", "ru"],
    )
    self_report: str = Field(
        min_length=1,
        description="What the person has been doing this cycle.",
        examples=["I write automated UI and API tests and report bugs."],
    )
