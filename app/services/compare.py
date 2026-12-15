"""Pure comparison of two assessment results (no I/O, nothing stored)."""

from __future__ import annotations

from app.schemas.compare import Change, Comparison, DimensionChange, PreviousResult
from app.schemas.result import AssessResult, Band

_RANK = {Band.below: 0, Band.meets: 1, Band.exceeds: 2}


def _delta(prev: Band, cur: Band) -> Change:
    d = _RANK[cur] - _RANK[prev]
    return "improved" if d > 0 else "declined" if d < 0 else "same"


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def compare_results(previous: PreviousResult, current: AssessResult) -> Comparison:
    prev = {d.dimension: d.band for d in previous.dimensions}
    cur = {d.dimension: d.band for d in current.dimensions}
    dims: list[DimensionChange] = []
    for name, band in cur.items():
        if name in prev:
            dims.append(
                DimensionChange(
                    dimension=name,
                    previous=prev[name],
                    current=band,
                    change=_delta(prev[name], band),
                )
            )
        else:
            dims.append(DimensionChange(dimension=name, previous=None, current=band, change="new"))
    for name, band in prev.items():
        if name not in cur:
            dims.append(
                DimensionChange(dimension=name, previous=band, current=None, change="removed")
            )
    prev_recs = {_norm(r) for r in previous.recommendations}
    cur_recs = {_norm(r) for r in current.recommendations}
    return Comparison(
        overall_previous=previous.overall_band,
        overall_current=current.overall_band,
        overall_change=_delta(previous.overall_band, current.overall_band),
        dimensions=dims,
        new_recommendations=[r for r in current.recommendations if _norm(r) not in prev_recs],
        dropped_recommendations=[r for r in previous.recommendations if _norm(r) not in cur_recs],
    )
