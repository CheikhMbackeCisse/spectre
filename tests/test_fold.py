"""tests/test_fold.py — task 7: recovered window contains the injected phase."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from data.synthetic.generator import make_diary
from engine.ingest import load_csv
from engine.fold import fold, FoldResult


def _load(df):
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    return load_csv(path)


def test_recovered_window_contains_injected_phase():
    """The fold window must include the injected burst phase_start (0.1–0.4)."""
    # generator uses phase_start=0.1, burst_width=0.3 → burst ∈ [0.10, 0.40)
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=300, seed=42)
    d = _load(df)
    result = fold(d, period_days=26.4)
    w_start, w_end = result.window
    # The window (or its wrap-around) must overlap [0.10, 0.40)
    injected_start = 0.1
    injected_end = 0.4
    overlap = min(w_end, injected_end) - max(w_start, injected_start)
    assert overlap > 0, (
        f"Window [{w_start:.2f}, {w_end:.2f}) does not overlap "
        f"injected burst [{injected_start}, {injected_end})"
    )


def test_phase_range():
    df = make_diary(21.0, noise=0.5, gap_pattern="none", span_days=250, seed=1)
    d = _load(df)
    result = fold(d, period_days=21.0)
    assert result.phase.min() >= 0.0
    assert result.phase.max() < 1.0


def test_phase_length_matches_entries():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=2)
    d = _load(df)
    result = fold(d, period_days=26.4)
    assert len(result.phase) == d.n_entries


def test_in_window_count_consistent():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=240, seed=3)
    d = _load(df)
    result = fold(d, period_days=26.4)
    w_start, w_end = result.window
    expected = int(np.sum((result.phase >= w_start) & (result.phase < w_end)))
    assert result.in_window == expected


def test_bin_means_shape():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=4)
    d = _load(df)
    result = fold(d, period_days=26.4)
    assert len(result.bin_means) == 20
    assert len(result.bin_edges) == 20


def _width(window):
    w_start, w_end = window
    return (w_end - w_start) % 1.0


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_half_max_window_matches_injected_burst_width(seed):
    """A 0.3-wide burst must yield a window 0.3 +/- 0.1 wide, not one bin."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=300,
                    seed=seed, burst_width=0.3)
    result = fold(_load(df), period_days=26.4)
    assert result.window is not None
    assert abs(_width(result.window) - 0.3) <= 0.1, result.window


def test_wrapping_window_is_counted():
    """A burst straddling phase 0 gives a wrapped window, and its entries count."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=300,
                    seed=21, burst_width=0.3, phase_start=0.85)
    result = fold(_load(df), period_days=26.4)
    w_start, w_end = result.window
    assert w_start > w_end, result.window
    assert abs(_width(result.window) - 0.3) <= 0.1
    expected = int(np.sum((result.phase >= w_start) | (result.phase < w_end)))
    assert result.in_window == expected > 0


def test_flat_diary_has_no_window():
    df = make_diary(26.4, noise=0.0, gap_pattern="none", span_days=300, seed=7,
                    burst_mean=3.0, baseline=3.0)
    result = fold(_load(df), period_days=26.4)
    assert result.window is None
    assert result.in_window == 0


def test_event_diary_window_uses_event_counts():
    """With every intensity 1, the window must follow where events cluster."""
    from engine.ingest import Diary
    rng = np.random.default_rng(3)
    cycles = 26.0 * np.arange(10)
    t = np.sort(np.concatenate([
        [0.0],                                               # t = 0 by definition
        (cycles[:, None] + np.array([6.0, 7.5, 9.0])).ravel(),  # phase 0.23-0.35
        rng.uniform(0.0, 260.0, 8),                          # scattered events
    ]))
    d = Diary(t=t, y=np.ones_like(t), n_entries=len(t), span_days=float(t[-1]),
              coverage=1.0, diary_type="event_times", rejected=[])
    result = fold(d, period_days=26.0)
    assert result.window is not None
    w_start, w_end = result.window
    assert w_start <= 0.23 and w_end >= 0.35, result.window
    assert result.in_window >= 30


def test_invalid_period_raises():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=5)
    d = _load(df)
    with pytest.raises(ValueError):
        fold(d, period_days=0.0)
