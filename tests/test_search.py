"""tests/test_search.py — task 5: a clean injected 26.4-day diary is recovered within 1 %."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from data.synthetic.generator import make_diary
from engine.ingest import load_csv
from engine.search import search, SearchResult


def _diary_from_generator(period, noise, gap_pattern="none", span_days=240, seed=0):
    df = make_diary(period, noise, gap_pattern, span_days, seed)
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    return load_csv(path)


def test_26d_period_recovered_within_1_percent():
    """Core requirement: clean 26.4-day injected diary recovered within 1 %."""
    injected = 26.4
    d = _diary_from_generator(injected, noise=0.5, span_days=240, seed=42)
    result = search(d)
    assert isinstance(result, SearchResult)
    pct_error = abs(result.primary_period_days - injected) / injected
    assert pct_error < 0.01, (
        f"Recovered {result.primary_period_days:.3f} d, injected {injected} d "
        f"({pct_error*100:.2f}% error)"
    )


def test_search_returns_all_curves():
    d = _diary_from_generator(21.0, noise=0.5, span_days=200, seed=1)
    r = search(d)
    assert len(r.primary_powers) == 2400
    assert len(r.secondary_powers) == 2400
    assert len(r.rayleigh_powers) == 2400
    assert len(r.periods) == 2400


def test_intensity_series_uses_ls_primary():
    d = _diary_from_generator(26.4, noise=0.5, span_days=240, seed=2)
    assert d.diary_type == "intensity_series"
    r = search(d)
    assert "Lomb-Scargle primary" in r.method


def test_event_times_uses_rayleigh_primary():
    """A diary with no intensity column is event_times; Rayleigh must be primary."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=240, seed=3)
    df = df.drop(columns=["intensity"])
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    d = load_csv(path)
    assert d.diary_type == "event_times"
    r = search(d)
    assert "Rayleigh" in r.method
    assert "primary" in r.method


def test_methods_disagree_flag():
    """methods_disagree is set when LS and BLS peaks differ by > 5 %."""
    d = _diary_from_generator(26.4, noise=0.5, span_days=240, seed=99)
    r = search(d)
    computed = abs(r.primary_period_days - r.secondary_period_days) / r.primary_period_days > 0.05
    assert r.methods_disagree == computed


def test_bls_duration_grid_spans_half_a_day_to_15_days():
    from engine.search import BLS_DURATIONS_DAYS
    assert BLS_DURATIONS_DAYS.min() == pytest.approx(0.5)
    assert BLS_DURATIONS_DAYS.max() == pytest.approx(15.0)


def test_bls_finds_a_long_burst():
    """An 8-day burst in a 26-day cycle (burst_width 8/26) is within the BLS
    duration grid, so the BLS peak lands on the cycle."""
    df = make_diary(26.0, noise=0.5, gap_pattern="none", span_days=260, seed=8,
                    burst_width=8 / 26)
    r = search(_diary_from_csv(df))
    assert abs(r.secondary_period_days - 26.0) / 26.0 < 0.03, r.secondary_period_days


def test_bls_skipped_for_event_only_diary():
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=240, seed=3)
    d = _diary_from_csv(df.drop(columns=["intensity"]))
    assert d.diary_type == "event_times" and np.all(d.y == 1.0)
    r = search(d)
    assert r.secondary_powers is None
    assert r.secondary_period_days is None and r.secondary_power is None
    assert r.methods_disagree is False
    assert "BLS not run" in r.method


def _diary_from_csv(df):
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    return load_csv(path)


def test_period_grid_range():
    d = _diary_from_generator(26.4, noise=0.5, span_days=240, seed=5)
    r = search(d)
    assert r.periods[0] == pytest.approx(3.0, rel=1e-3)
    assert r.periods[-1] == pytest.approx(80.0, rel=1e-3)
