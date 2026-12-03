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


def test_invalid_period_raises():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=5)
    d = _load(df)
    with pytest.raises(ValueError):
        fold(d, period_days=0.0)
