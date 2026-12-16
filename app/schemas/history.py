"""Saved-result contracts. We store the result, never the self-assessment text, and the
`evidence` quotes are dropped because they are excerpts of that text."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.compare import PreviousResult

MAX_RESULT_BYTES = 32 * 1024
MAX_RECORDS_PER_USER = 200
EARLIEST = date(2000, 1, 1)


def _check_date(v: date | None) -> date | None:
    if v is not None and not (EARLIEST <= v <= date.today()):
        raise ValueError("Date must be between 2000-01-01 and today")
    return v


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    result: PreviousResult
    scorecard_role: str = Field(min_length=1, max_length=64)
    taken_at: date | None = None
    label: str | None = Field(default=None, max_length=120)

    _date = field_validator("taken_at")(_check_date)


class UpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, max_length=120)
    taken_at: date | None = None

    _date = field_validator("taken_at")(_check_date)


class SavedAssessment(BaseModel):
    id: uuid.UUID
    taken_at: date
    scorecard_role: str
    overall_band: str
    label: str | None
    source: str
    created_at: datetime
    result: dict


def storable(result: PreviousResult) -> dict:
    """The JSON we keep: no evidence quotes."""
    data = result.model_dump(mode="json")
    for d in data["dimensions"]:
        d["evidence"] = []
    return data
