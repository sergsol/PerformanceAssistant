"""Export envelope + comparison contracts for "compare with a previous result".

Nothing here is persisted: the user downloads the envelope, and may upload it
again next time. The server only validates it in memory. Uploaded files are
untrusted, so every field is length/size bounded.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.result import AssessResult, Band

EXPORT_SCHEMA_VERSION = 1

Short = Annotated[str, StringConstraints(max_length=300)]
Long = Annotated[str, StringConstraints(max_length=2000)]


class PreviousDimension(BaseModel):
    model_config = ConfigDict(extra="ignore")

    dimension: Short
    band: Band
    evidence: list[Long] = Field(default_factory=list, max_length=20)
    gap: Long | None = None


class PreviousResult(BaseModel):
    """Bounded, untrusted copy of a past AssessResult."""

    model_config = ConfigDict(extra="ignore")

    overall_band: Band
    overall_summary: Long
    trending: Short | None = None
    dimensions: list[PreviousDimension] = Field(max_length=20)
    recommendations: list[Long] = Field(default_factory=list, max_length=30)


class ExportEnvelope(BaseModel):
    """What the user downloads (JSON)."""

    schema_version: int = EXPORT_SCHEMA_VERSION
    exported_at: str
    scorecard_role: str | None = None
    result: AssessResult


Change = Literal["improved", "declined", "same", "new", "removed"]


class DimensionChange(BaseModel):
    dimension: str
    previous: Band | None
    current: Band | None
    change: Change


class Comparison(BaseModel):
    overall_previous: Band
    overall_current: Band
    overall_change: Literal["improved", "declined", "same"]
    dimensions: list[DimensionChange]
    new_recommendations: list[str]
    dropped_recommendations: list[str]


class AssessResponse(AssessResult):
    """AssessResult plus an optional comparison (only when a previous result was sent)."""

    comparison: Comparison | None = None
    company_context_applied: bool = False
