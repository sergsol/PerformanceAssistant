"""Growth plan contracts: target level, goals and the computed gap view."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_GOALS_PER_USER = 50
MAX_SUGGEST_ENTRIES = 10


class TargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_role: str | None = Field(default=None, max_length=64)


class GoalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=300)
    period: Literal["month", "quarter"] = "month"  # the goal is due at the end of this period

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Text must not be empty")
        return v


class GoalPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, min_length=1, max_length=300)
    status: Literal["open", "done"] | None = None


class GoalOut(BaseModel):
    id: uuid.UUID
    dimension: str
    text: str
    status: str
    created_at: datetime
    period: str | None = None
    due_on: date | None = None
    progress_entries: int = 0


class EntryBrief(BaseModel):
    id: uuid.UUID
    occurred_on: date
    text: str
    has_impact: bool


class DimensionView(BaseModel):
    name: str
    current_band: str | None
    target_expectation: str
    evidence_missing: bool
    entries_90d: int
    entries_without_impact_90d: int
    entries: list[EntryBrief]
    goals: list[GoalOut]


class GrowthView(BaseModel):
    target_role: str | None
    target_title: str | None
    assessment_date: date | None
    consented: bool
    dimensions: list[DimensionView]


class SuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: str = Field(min_length=1, max_length=120)
    entry_ids: list[uuid.UUID] = Field(default_factory=list, max_length=MAX_SUGGEST_ENTRIES)


class Suggestions(BaseModel):
    steps: list[str]
