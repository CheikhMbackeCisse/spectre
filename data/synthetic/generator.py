"""generator.py — synthetic symptom diary factory for injection-recovery tests.

Public entry point
------------------
``make_diary(period, noise, gap_pattern, span_days, seed) -> pd.DataFrame``

The returned DataFrame has two columns: ``date`` (ISO 8601 string) and
``intensity`` (float).  It is ready to be passed directly to
``engine.ingest.load_csv`` after writing to a temporary CSV, or consumed
inline by the test suite.

Box-shaped bursts
-----------------
Each repetition of the injected period places a burst whose phase onset is
at ``phase_start`` (default 0.1) and whose duration is ``burst_width``
(default 0.3) of the period.  Intensity during the burst is drawn from
``N(burst_mean, noise)``, outside from ``N(baseline, noise)``, clipped to
[0, 10].  This mimics a planetary transit: a box-shaped signal atop a flat
continuum.

Gap patterns
------------
``none``              — entries every day, no gaps.
``one_long_gap``      — a contiguous block of ~25 % of span_days is removed,
                        placed in the middle third of the series.
``weekday_biased``    — entries are only generated on day-indices 0, 2, 4 of
                        each week (real weekdays Wed, Fri, Sun, since day 0 is
                        2020-01-01), introducing a ~3.5-day quasi-periodicity in
                        the sampling that the referee's weekday check targets.

All patterns produce at least one entry.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from datetime import date, timedelta
from typing import Literal

GapPattern = Literal["none", "one_long_gap", "weekday_biased"]


def make_diary(
    period: float,
    noise: float,
    gap_pattern: GapPattern,
    span_days: int = 240,
    seed: int = 42,
    *,
    burst_width: float = 0.3,
    phase_start: float = 0.1,
    burst_mean: float = 6.0,
    baseline: float = 1.0,
) -> pd.DataFrame:
    """Generate a synthetic symptom diary with a known injected period.

    Parameters
    ----------
    period:
        Injected periodicity in days.
    noise:
        Standard deviation of Gaussian noise added to both burst and baseline
        intensities (days are the implicit unit of the cycle, intensities are
        dimensionless 0–10 scores).
    gap_pattern:
        One of ``"none"``, ``"one_long_gap"``, ``"weekday_biased"``.
    span_days:
        Total diary length in days.
    seed:
        Random seed for reproducibility.
    burst_width:
        Fraction of *period* occupied by the high-intensity burst (0 < x < 1).
    phase_start:
        Phase (0–1) at which the burst begins.
    burst_mean:
        Mean intensity during a burst.
    baseline:
        Mean intensity outside a burst.

    Returns
    -------
    pd.DataFrame
        Columns: ``date`` (str, ISO 8601), ``intensity`` (float).
    """
    rng = np.random.default_rng(seed)

    # ── 1. Candidate day indices ──────────────────────────────────────────────
    all_days = np.arange(span_days, dtype=float)  # 0 … span_days-1

    days = _apply_gap_pattern(all_days, gap_pattern, span_days, rng)

    # ── 2. Inject signal ──────────────────────────────────────────────────────
    phase = (days % period) / period  # ∈ [0, 1)
    phase_end = phase_start + burst_width
    if phase_end <= 1.0:
        in_burst = (phase >= phase_start) & (phase < phase_end)
    else:
        # burst wraps around phase 1
        in_burst = (phase >= phase_start) | (phase < (phase_end - 1.0))

    intensity = np.where(
        in_burst,
        rng.normal(burst_mean, noise, size=len(days)),
        rng.normal(baseline, noise, size=len(days)),
    )
    intensity = np.clip(intensity, 0.0, 10.0)

    # ── 3. Build DataFrame ────────────────────────────────────────────────────
    start = date(2020, 1, 1)
    dates = [(start + timedelta(days=int(d))).isoformat() for d in days]

    return pd.DataFrame({"date": dates, "intensity": intensity.round(3)})


# ── gap pattern helpers ────────────────────────────────────────────────────────

def _apply_gap_pattern(
    all_days: np.ndarray,
    gap_pattern: GapPattern,
    span_days: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Return the subset of day-indices that survive the gap pattern."""
    if gap_pattern == "none":
        return all_days

    if gap_pattern == "one_long_gap":
        gap_len = int(span_days * 0.25)
        gap_start = span_days // 3
        gap_end = gap_start + gap_len
        mask = (all_days < gap_start) | (all_days >= gap_end)
        return all_days[mask]

    if gap_pattern == "weekday_biased":
        # Keep day-indices 0, 2, 4 of each week. Day 0 is 2020-01-01, a
        # Wednesday, so the real weekdays kept are Wed, Fri and Sun.
        start_dow = 0
        dow = (all_days.astype(int) + start_dow) % 7
        mask = np.isin(dow, [0, 2, 4])
        return all_days[mask]

    raise ValueError(f"Unknown gap_pattern: {gap_pattern!r}")
