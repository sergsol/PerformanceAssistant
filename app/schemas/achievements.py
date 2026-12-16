"""Achievement contracts. Free text is stored only after the user accepted storage."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

EARLIEST = date(2000, 1, 1)
MAX_ENTRIES_PER_USER = 1000
PROMPT_CADENCE_DAYS = 30


def _clean(v: str | None) -> str | None:
    v = v.strip() if v else v
    return v or None


class AchievementIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    occurred_on: date | None = None
    text: str = Field(min_length=1, max_length=1000)
    dimension: str | None = Field(default=None, max_length=120)
    impact_what: str | None = Field(default=None, max_length=300)
    impact_before: str | None = Field(default=None, max_length=100)
    impact_after: str | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Text must not be empty")
        return v

    _strip = field_validator("dimension", "impact_what", "impact_before", "impact_after")(_clean)

    @field_validator("occurred_on")
    @classmethod
    def _date(cls, v: date | None) -> date | None:
        if v is not None and not (EARLIEST <= v <= date.today()):
            raise ValueError("Date must be between 2000-01-01 and today")
        return v


class AchievementOut(BaseModel):
    id: uuid.UUID
    occurred_on: date
    text: str
    dimension: str | None
    impact_what: str | None
    impact_before: str | None
    impact_after: str | None
    has_impact: bool
    created_at: datetime


class AchievementsState(BaseModel):
    consented: bool
    prompt_due: bool
