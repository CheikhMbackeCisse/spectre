"""tests/test_detrend.py — task 4 tests for engine/detrend.py.

Verifies:
- A known linear drift is removed.
- An injected cycle in the residuals survives detrending.
- Zero-entry diary is returned unchanged.
- Original diary object is not mutated (frozen dataclass).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.ingest import Diary
from engine.detrend import detrend


def _make_diary(t: np.ndarray, y: np.ndarray, diary_type: str = "intensity_series") -> Diary:
    span = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    return Diary(
        t=t,
        y=y,
        n_entries=len(t),
        span_days=span,
        coverage=1.0,
        diary_type=diary_type,
        rejected=[],
    )


# ── drift removal ──────────────────────────────────────────────────────────────

def test_linear_drift_removed():
    """Moving-median removes linear drift in the interior of a long series.

    The window is 241 days.  On a 600-day series the edge contamination covers
    ~120 days on each side, leaving a clean central ~360-day interior.  We
    verify the residuals in the central third are near zero, confirming the
    drift is removed where the full window is populated.
    """
    t = np.linspace(0, 600, 300)      # 300 points over 600 days
    drift = 0.05 * t                   # slope 0.05, peak value 30
    d = _make_diary(t, drift)
    r = detrend(d, window_days=241.0)

    # Central third: t in [200, 400] — well inside the full window coverage
    lo = int(np.searchsorted(t, 200.0))
    hi = int(np.searchsorted(t, 400.0))
    assert np.abs(r.y[lo:hi]).max() < 0.5


def test_injected_cycle_survives_detrending():
    """After drift removal the injected 26-day sinusoid should still be visible.

    We inject a cycle with amplitude 3 on top of a large linear drift (slope 5
    over 300 days).  After detrending the residuals should correlate strongly
    with the pure cycle (r > 0.7).
    """
    rng = np.random.default_rng(1)
    t = np.linspace(0, 300, 150)
    period = 26.0
    cycle = 3.0 * np.sin(2 * np.pi * t / period)
    drift = 5.0 * (t / 300.0)
    noise = rng.normal(0, 0.3, size=len(t))
    d = _make_diary(t, cycle + drift + noise)
    r = detrend(d, window_days=241.0)

    corr = float(np.corrcoef(r.y, cycle)[0, 1])
    assert corr > 0.7, f"Cycle-residual correlation too low: {corr:.3f}"


def test_empty_diary_returned_unchanged():
    empty = Diary(
        t=np.array([], dtype=float),
        y=np.array([], dtype=float),
        n_entries=0,
        span_days=0.0,
        coverage=0.0,
        diary_type="event_times",
        rejected=[],
    )
    result = detrend(empty)
    assert result.n_entries == 0
    assert len(result.t) == 0


def test_original_diary_not_mutated():
    t = np.linspace(0, 300, 60)
    y_orig = np.ones(60) * 3.0
    y_copy = y_orig.copy()
    d = _make_diary(t, y_orig)
    _ = detrend(d)
    np.testing.assert_array_equal(d.y, y_copy)


def test_detrend_preserves_metadata():
    t = np.linspace(0, 300, 80)
    y = np.ones(80)
    d = _make_diary(t, y, diary_type="event_times")
    r = detrend(d)
    assert r.n_entries == d.n_entries
    assert r.span_days == pytest.approx(d.span_days)
    assert r.diary_type == d.diary_type
    assert r.coverage == pytest.approx(d.coverage)
    np.testing.assert_array_equal(r.t, d.t)
