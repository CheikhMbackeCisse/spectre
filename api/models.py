"""models.py - pydantic mirrors of the engine dataclasses.

Field names, order and optionality match ``engine.pipeline.Result``,
``Threshold`` and ``engine.referee.RefereeCheck`` exactly. Arrays become lists
of floats; tuples become two-item lists.
"""

from __future__ import annotations

from dataclasses import fields
from typing import Any

import numpy as np
from pydantic import BaseModel

from engine.pipeline import Result
from engine.referee import RefereeCheck
from engine.pipeline import Threshold


class ThresholdModel(BaseModel):
    name: str
    current: float | None
    needed: float | None
    met: bool


class RefereeCheckModel(BaseModel):
    name: str
    verdict: str
    detail: str
    exploratory: bool = False


class ResultModel(BaseModel):
    status: str
    period_days: float | None
    candidate_period_days: float | None
    thresholds: list[ThresholdModel]
    eta_days: float | None
    fap: float | None
    snr: float | None
    n_entries: int
    span_days: float
    n_cycles: float | None
    phase: list[float] | None
    window: tuple[float, float] | None
    in_window: int | None
    method: str
    cross_check_period: float | None
    referee: list[RefereeCheckModel]
    reason: str | None
    diary_type: str
    methods_disagree: bool
    coverage: float
    coverage_note: str
    null_model: str
    period_range_days: tuple[float, float]
    t: list[float]
    y: list[float]


class PowerCurveModel(BaseModel):
    """Periodogram for drawing: trial periods (days) and power on a 0..1 scale."""

    periods: list[float]
    power: list[float]


class AnalysisModel(ResultModel):
    """``ResultModel`` plus the drawing aids the page needs (not engine fields)."""

    power_curve: PowerCurveModel | None = None
    start_date: str | None = None
    label: str | None = None


def _plain(v: Any) -> Any:
    if isinstance(v, np.ndarray):
        return [float(x) for x in v]
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    return v


def result_to_model(r: Result) -> ResultModel:
    """Convert an engine ``Result`` to its pydantic mirror."""
    data = {f.name: _plain(getattr(r, f.name)) for f in fields(Result)}
    data["thresholds"] = [
        ThresholdModel(**{f.name: _plain(getattr(t, f.name)) for f in fields(Threshold)})
        for t in r.thresholds
    ]
    data["referee"] = [
        RefereeCheckModel(**{f.name: getattr(c, f.name) for f in fields(RefereeCheck)})
        for c in r.referee
    ]
    return ResultModel(**data)
