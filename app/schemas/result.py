"""The AI output contract. Every LLM response is parsed and validated into
AssessResult; anything that doesn't fit is a failure the tests will catch.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Band(str, Enum):
    below = "Below"
    meets = "Meets"
    exceeds = "Exceeds"


class DimensionScore(BaseModel):
    dimension: str = Field(description="Scorecard dimension name")
    band: Band
    evidence: list[str] = Field(
        default_factory=list,
        description="Quotes/paraphrases from the user's input that justify the band. "
        "Must be grounded in what the user actually wrote.",
    )
    gap: str | None = Field(
        default=None,
        description="What is missing to reach the next band, if not already Exceeds.",
    )
    insufficient_evidence: bool = Field(
        default=False,
        description="True when the self-report says too little about this dimension to "
        "grade it. The band is then only a placeholder and the UI shows 'not enough "
        "evidence' instead of a rating.",
    )


class AssessResult(BaseModel):
    overall_band: Band
    overall_summary: str = Field(description="1-3 sentence rationale for the overall verdict")
    trending: str | None = Field(
        default=None,
        description="Optional nuance, e.g. 'trending Below' when execution is strong "
        "but higher-order dimensions are empty.",
    )
    dimensions: list[DimensionScore]
    recommendations: list[str] = Field(
        default_factory=list,
        description="Concrete actions to move up a band.",
    )
    evidence_level: Literal["low", "adequate"] = Field(
        default="adequate",
        description="'low' when the self-report is too thin for a reliable verdict.",
    )
    evidence_note: str | None = Field(
        default=None,
        description="When evidence_level is 'low': one or two sentences saying what kind "
        "of detail is missing, in the language of the self-report.",
    )
    input_words: int | None = Field(
        default=None, description="Word count of the self-report (set by the server)."
    )
    input_too_short: bool = Field(
        default=False,
        description="Set by the server's length heuristic, independent of the LLM.",
    )
