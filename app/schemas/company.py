"""Company profile contracts (paid plan)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SizeBand = Literal["1-10", "11-50", "51-200", "201-1000", "1000+"]
Stage = Literal["startup", "scale-up", "enterprise", "agency", "public sector", "other"]


class CompanyProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    size_band: SizeBand | None = None
    stage: Stage | None = None
    team_structure: str | None = Field(default=None, max_length=300)
    evaluation: str | None = Field(
        default=None, max_length=500, description="How performance is judged there."
    )
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("team_structure", "evaluation", "description")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        v = v.strip() if v else v
        return v or None

    def is_empty(self) -> bool:
        return not any(self.model_dump().values())


class CompanyProfileOut(CompanyProfileIn):
    pass
