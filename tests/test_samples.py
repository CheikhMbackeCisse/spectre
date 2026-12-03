"""tests/test_samples.py - task 13: the three demo diaries behave as labelled."""
from __future__ import annotations

from pathlib import Path

import pytest

from engine.pipeline import analyse

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


def test_false_weekly_is_rejected_by_the_weekday_check():
    r = analyse(SAMPLES / "false_weekly.csv", rng_seed=0)
    assert r.status == "rejected"
    assert r.period_days is None and r.candidate_period_days is None
    assert next(c for c in r.referee if c.name == "weekday").verdict == "fail"
    assert "Sunday" in r.reason


def test_injected_26d_is_certified_near_26_days():
    r = analyse(SAMPLES / "injected_26d.csv", rng_seed=0)
    assert r.status == "certified"
    assert r.period_days == pytest.approx(26.0, rel=0.03)
    assert r.fap <= 0.05
    assert r.n_entries == 240


def test_no_cycle_is_not_significant():
    r = analyse(SAMPLES / "no_cycle.csv", rng_seed=0)
    assert r.status == "not_significant"
    assert r.period_days is None and r.candidate_period_days is None
    assert r.fap > 0.05


def test_building_early_is_building_with_no_period():
    r = analyse(SAMPLES / "building_early.csv", rng_seed=0)
    assert r.status == "building"
    assert r.period_days is None and r.candidate_period_days is None
    assert r.n_entries == 40
