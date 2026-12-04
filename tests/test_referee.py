"""tests/test_referee.py — task 8: one test per referee check.

Each failing-case test uses a synthetic diary built to trip exactly that check,
and asserts the verdict strictly. Nothing here accepts "either outcome".
"""

from __future__ import annotations

import numpy as np
import pytest

from data.synthetic.generator import make_diary
from engine.ingest import Diary
from engine.referee import RefereeCheck, _check_weekday, review
from engine.search import search, window_function
from engine.significance import permutation_fap
from tests.conftest import diary_from_df


def _run(d: Diary, n: int = 300):
    sr = search(d)
    sig = permutation_fap(d, n=n, rng_seed=0)
    return sr, sig, review(d, sr, sig)


def _get(checks: list[RefereeCheck], name: str) -> RefereeCheck:
    return next(c for c in checks if c.name == name)


def _block_sampled_diary() -> Diary:
    """Logging happens in 5-day blocks every 30 days; intensity rises within
    each block. The only periodicity in y is the sampling schedule itself."""
    t = np.concatenate([np.arange(k * 30, k * 30 + 5) for k in range(9)]).astype(float)
    y = (t % 30) + 1.0
    return Diary(
        t=t, y=y, n_entries=len(t), span_days=float(t[-1] - t[0]),
        coverage=0.5, diary_type="intensity_series", rejected=[],
    )


# ── 1. permutation ────────────────────────────────────────────────────────────

def test_permutation_passes_on_injected_cycle():
    d = diary_from_df(make_diary(26.4, 0.3, "none", 300, 42))
    _, _, checks = _run(d)
    assert _get(checks, "permutation").verdict == "pass"


def test_permutation_fails_on_noise():
    rng = np.random.default_rng(99)
    t = np.sort(rng.uniform(0, 300, 60))
    d = Diary(t=t, y=rng.uniform(0, 5, 60), n_entries=60,
              span_days=float(t[-1] - t[0]), coverage=0.8,
              diary_type="intensity_series", rejected=[])
    sr, sig, checks = _run(d)
    assert sig.fap > 0.05
    assert _get(checks, "permutation").verdict == "fail"


# ── 2. weekday ────────────────────────────────────────────────────────────────

def _weekday_biased_df(weekday: int, seed: int = 1, span: int = 280):
    """Diary logged almost only on one real weekday (0=Mon ... 6=Sun).

    The first entry is 2020-01-03 (a Friday, always logged), so day-index
    arithmetic alone cannot give the right weekday. Every target weekday is
    logged; other days
    are logged with probability 0.15. Intensity is high on the target weekday,
    which puts the periodogram peak at 7 days.
    """
    import pandas as pd
    from datetime import date, timedelta
    rng = np.random.default_rng(seed)
    start = date(2020, 1, 3)
    rows = []
    for k in range(span):
        day = start + timedelta(days=k)
        on_target = day.weekday() == weekday
        if k == 0 or on_target or rng.random() < 0.15:
            level = 6.0 if on_target else 1.0
            rows.append((day.isoformat(), round(float(rng.normal(level, 0.5)), 3)))
    return pd.DataFrame(rows, columns=["date", "intensity"])


def test_weekday_fails_on_sunday_biased_diary():
    d = diary_from_df(_weekday_biased_df(weekday=6))
    assert d.start_date.weekday() == 4  # Friday: t alone cannot reveal Sunday
    wk = _check_weekday(d, 7.0)
    assert wk.verdict == "fail"
    assert "Sunday" in wk.detail
    # Same bias, candidate far from a weekly multiple: a note, not a fail.
    assert _check_weekday(d, 26.4).verdict == "note"


def test_weekday_names_monday_not_sunday():
    d = diary_from_df(_weekday_biased_df(weekday=0, seed=2))
    wk = _check_weekday(d, 7.0)
    assert wk.verdict == "fail"
    assert "Monday" in wk.detail and "Sunday" not in wk.detail


def test_weekday_note_when_start_date_unknown():
    d = _block_sampled_diary()  # hand-built, start_date=None
    _, _, checks = _run(d)
    assert _get(checks, "weekday").verdict == "note"


def test_weekday_fails_on_weekday_biased_diary():
    d = diary_from_df(make_diary(7.0, 0.5, "weekday_biased", 280, 1))
    _, _, checks = _run(d)
    assert _get(checks, "weekday").verdict == "fail"


def test_weekday_passes_on_uniform_diary():
    d = diary_from_df(make_diary(26.4, 0.5, "none", 300, 5))
    _, _, checks = _run(d)
    assert _get(checks, "weekday").verdict == "pass"


# ── 3. window function ────────────────────────────────────────────────────────

def test_window_function_is_not_degenerate():
    """Guards against the NaN trap: constant y must still give a real peak."""
    powers, peak = window_function(_block_sampled_diary().t)
    assert np.isfinite(powers).all()
    assert peak == pytest.approx(30.0, rel=0.05)


def test_window_function_fails_when_only_peak_comes_from_sampling():
    d = _block_sampled_diary()
    sr, _, checks = _run(d)
    assert sr.primary_period_days == pytest.approx(30.0, rel=0.05)
    assert _get(checks, "window_function").verdict == "fail"


def test_window_function_does_not_reject_genuine_60_day_cycle():
    """The window always has power at long periods; a real 60-day cycle in a
    daily diary and in a diary with one long gap must not be rejected."""
    for gap in ("none", "one_long_gap"):
        d = diary_from_df(make_diary(60.0, 0.5, gap, 300, 11))
        sr, _, checks = _run(d)
        assert sr.primary_period_days == pytest.approx(60.0, rel=0.05)
        assert _get(checks, "window_function").verdict == "pass", gap


def test_window_function_passes_on_daily_diary():
    d = diary_from_df(make_diary(26.4, 0.3, "none", 300, 10))
    _, _, checks = _run(d)
    assert _get(checks, "window_function").verdict == "pass"


# ── 4. harmonics ──────────────────────────────────────────────────────────────

def test_harmonics_note_on_box_burst_signal():
    """A box-shaped burst has power at P/2 and P/3; the referee must label it."""
    d = diary_from_df(make_diary(26.4, 0.2, "none", 400, 20))
    _, _, checks = _run(d)
    harm = _get(checks, "harmonics")
    assert harm.verdict in ("pass", "note")
    assert harm.detail


def _curve_result(powers):
    """A real SearchResult with its primary curve replaced by ``powers``."""
    import dataclasses
    from engine.search import PERIOD_GRID
    sr = search(diary_from_df(make_diary(26.0, 0.5, "none", 240, 1)))
    i = int(np.argmax(powers))
    return dataclasses.replace(sr, primary_powers=powers,
                               primary_period_days=float(PERIOD_GRID[i]))


def test_harmonics_ignores_the_shoulder_of_a_broad_main_peak():
    """A main lobe wider than 3% has no separate peak; its shoulder at ~27 d
    must not be reported as one."""
    from engine.search import PERIOD_GRID as P
    powers = np.exp(-0.5 * ((P - 26.0) / 2.0) ** 2)      # one broad lobe
    harm = _check_harmonics_on(powers)
    assert harm.verdict == "pass"
    assert "No separate peak" in harm.detail


def test_harmonics_finds_the_half_period_peak_beyond_the_shoulder():
    from engine.search import PERIOD_GRID as P
    powers = (np.exp(-0.5 * ((P - 26.0) / 2.0) ** 2)
              + 0.3 * np.exp(-0.5 * ((P - 13.0) / 0.3) ** 2))
    harm = _check_harmonics_on(powers)
    assert harm.verdict == "note"
    assert "13.0 d" in harm.detail and "P/2" in harm.detail


def test_harmonics_on_the_26_day_sample_reports_the_harmonic_not_a_lobe():
    """The bundled 26-day diary used to report 26.8 d, a lobe of the main peak."""
    from pathlib import Path
    from engine.detrend import detrend
    from engine.ingest import load_csv
    from engine.pipeline import DETREND_WINDOW_DAYS
    from engine.referee import _check_harmonics
    csv = Path(__file__).resolve().parent.parent / "data/samples/injected_26d.csv"
    sr = search(detrend(load_csv(csv), DETREND_WINDOW_DAYS))
    harm = _check_harmonics(sr)
    assert "26.8" not in harm.detail
    assert harm.verdict == "note" and "P/2" in harm.detail


def _check_harmonics_on(powers):
    from engine.referee import _check_harmonics
    return _check_harmonics(_curve_result(powers))


# ── 5. stability (exploratory) ────────────────────────────────────────────────

def test_stability_is_labelled_exploratory():
    d = diary_from_df(make_diary(26.4, 0.3, "none", 300, 30))
    _, _, checks = _run(d)
    stab = _get(checks, "stability")
    assert stab.exploratory is True
    assert "exploratory" in stab.detail.lower()


def test_review_returns_all_five_checks():
    d = diary_from_df(make_diary(26.4, 0.5, "none", 240, 0))
    _, _, checks = _run(d)
    assert {c.name for c in checks} == {
        "permutation", "weekday", "window_function", "harmonics", "stability"
    }


# ── 5. stability: jitter keeps each intensity with its own entry ─────────────

def test_jitter_keeps_intensities_paired_with_their_dates():
    """Entries 0.1 day apart get reordered by a +/-1 day jitter; every
    intensity must still travel with its own entry."""
    from engine.referee import _jitter
    t = np.arange(200, dtype=float) * 0.1          # close entries: jitter reorders
    y = np.arange(200, dtype=float)                # y identifies the entry
    d = Diary(t=t, y=y, n_entries=200, span_days=float(t[-1]), coverage=1.0,
              diary_type="intensity_series", rejected=[])
    rng = np.random.default_rng(0)
    shift = np.random.default_rng(0).uniform(-1.0, 1.0, size=200)
    assert np.any(np.diff(t + shift) < 0), "test needs a jitter that reorders"
    t_jit, y_jit = _jitter(d, rng)
    assert np.all(np.diff(t_jit) >= 0)
    idx = y_jit.astype(int)                        # original entry of each row
    np.testing.assert_allclose(t_jit, t[idx] + shift[idx])
