"""analysis.py - run the engine and attach what the page needs to draw.

The engine's ``Result`` carries no periodogram curve, no calendar start date
and no display label.  This module adds them around the engine without
modifying it: it re-runs the (cheap) period search to read the power curve and
takes the start date from the parsed diary.

The power curve is withheld for ``building`` results, because a curve whose
peak is readable would leak the candidate period that the result is not
allowed to carry.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from api.models import AnalysisModel, PowerCurveModel, result_to_model
from engine.detrend import detrend
from engine.ingest import Diary, load_csv
from engine.pipeline import DETREND_WINDOW_DAYS, analyse_diary
from engine.search import search

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"
SAMPLE_IDS = ("false_weekly", "injected_26d", "building_early", "no_cycle")
CURVE_POINTS = 320


def _power_curve(d: Diary) -> PowerCurveModel:
    """Primary periodogram, max-pooled to ``CURVE_POINTS``.

    Power is kept on the engine's own 0..1 scale so a noise-only diary stays
    flat beside a diary with a cycle.  It is rescaled only if it exceeds 1.
    """
    work = detrend(d, DETREND_WINDOW_DAYS) if d.diary_type == "intensity_series" else d
    sr = search(work)
    periods, power = np.asarray(sr.periods), np.asarray(sr.primary_powers)
    top = max(1.0, float(power.max())) if power.size else 1.0
    idx = np.array_split(np.arange(len(periods)), CURVE_POINTS)
    return PowerCurveModel(
        periods=[float(np.exp(np.log(periods[i]).mean())) for i in idx],
        power=[float(power[i].max() / top) for i in idx],
    )


def analyse_diary_file(
    path: Path,
    *,
    label: str | None = None,
    rng_seed: int | None = None,
    with_start_date: bool = False,
) -> AnalysisModel:
    """Analyse one CSV and return the page-ready payload."""
    d = load_csv(path)
    res = analyse_diary(d, rng_seed=rng_seed)
    base = result_to_model(res)
    curve = None if res.status == "building" else _power_curve(d)
    start = d.start_date.isoformat() if (with_start_date and d.start_date) else None
    return AnalysisModel(
        **base.model_dump(), power_curve=curve, start_date=start, label=label
    )


@lru_cache(maxsize=None)
def sample_result(sample_id: str) -> AnalysisModel:
    """A bundled synthetic diary, analysed once with a fixed seed."""
    if sample_id not in SAMPLE_IDS:
        raise KeyError(sample_id)
    return analyse_diary_file(
        SAMPLES_DIR / f"{sample_id}.csv", label=sample_id, rng_seed=0
    )
