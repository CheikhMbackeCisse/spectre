"""tests/test_pipeline.py - tasks 9 and 9b: refusal rules, statuses, thresholds, eta."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from data.synthetic.generator import make_diary
from engine.ingest import Diary
from engine.pipeline import STATUSES, analyse

N = 500  # shuffles for speed in unit tests; the injection suite uses 10,000


def _csv(tmp_path, days, y, name="d.csv"):
    start = date(2021, 3, 1)
    df = pd.DataFrame({
        "date": [(start + timedelta(days=int(k))).isoformat() for k in days],
        "intensity": np.round(y, 3),
    })
    p = tmp_path / name
    df.to_csv(p, index=False)
    return p


def _generated(tmp_path, *args, name="g.csv"):
    p = tmp_path / name
    make_diary(*args).to_csv(p, index=False)
    return p


def _cyc(days, period, noise, rng):
    ph = (days % period) / period
    return np.where((ph > 0.1) & (ph < 0.4), 5.0, 1.0) + rng.normal(0, noise, len(days))


def _names(r):
    return [th.name for th in r.thresholds]


def _assert_no_candidate(r):
    assert r.period_days is None
    assert r.candidate_period_days is None
    assert r.cross_check_period is None
    assert r.phase is None and r.window is None and r.in_window is None
    assert r.n_cycles is None and r.snr is None and r.fap is None
    assert r.referee == []


# ── 9: statuses and refusal rules ─────────────────────────────────────────────

def test_status_is_always_one_of_five(tmp_path):
    r = analyse(_generated(tmp_path, 26.4, 0.5, "none", 240, 1),
                n_shuffles=N, rng_seed=0)
    assert r.status in STATUSES


def test_certified_on_clean_injected_cycle(tmp_path):
    r = analyse(_generated(tmp_path, 26.4, 0.5, "none", 240, 1),
                n_shuffles=N, rng_seed=0)
    assert r.status == "certified"
    assert r.period_days == pytest.approx(26.4, rel=0.03)
    assert r.candidate_period_days is None
    assert r.fap <= 0.05
    assert r.window is not None and r.in_window > 0
    assert len(r.phase) == r.n_entries
    assert len(r.referee) == 5
    assert all(c.verdict != "fail" for c in r.referee)
    assert all(th.met for th in r.thresholds)
    assert r.reason is None and r.eta_days is None
    assert "10,000" not in r.null_model and f"{N:,}" in r.null_model
    assert r.period_range_days == (3.0, 80.0)
    # raw series stays on the result as recorded
    assert len(r.t) == len(r.y) == r.n_entries


def test_not_significant_on_pure_noise(tmp_path):
    rng = np.random.default_rng(9)
    days = np.arange(240)
    r = analyse(_csv(tmp_path, days, rng.normal(2, 1, 240)), n_shuffles=N, rng_seed=0)
    assert r.status == "not_significant"
    assert r.cross_check_period is None and r.phase is None and r.window is None
    assert r.fap > 0.05
    assert r.period_days is None and r.candidate_period_days is None
    assert "no cycle was found" in r.reason.lower()


def test_rejected_when_referee_fails(tmp_path):
    r = analyse(_generated(tmp_path, 7.0, 0.5, "weekday_biased", 280, 1),
                n_shuffles=N, rng_seed=0)
    assert r.status == "rejected"
    assert r.period_days is None and r.candidate_period_days is None
    failing = [c for c in r.referee if c.verdict == "fail"]
    assert failing and r.reason == failing[0].detail


def test_fewer_than_two_cycles_is_building_with_no_candidate(tmp_path):
    rng = np.random.default_rng(1)
    days = np.sort(rng.choice(52, 20, replace=False))
    r = analyse(_csv(tmp_path, days, _cyc(days, 22.0, 2.5, rng)),
                n_shuffles=N, rng_seed=0)
    assert r.status == "building"
    _assert_no_candidate(r)
    # the unmet thresholds must not reveal the candidate either
    assert next(th for th in r.thresholds if th.name == "cycles").current is None
    assert r.eta_days is not None


def test_null_preserves_calendar_is_reported_in_words(tmp_path):
    r = analyse(_generated(tmp_path, 21.0, 0.5, "none", 240, 2),
                n_shuffles=N, rng_seed=0)
    assert "real logging dates" in r.null_model
    assert "not evidence" in r.coverage_note


def test_event_only_diary_uses_circular_statistic(tmp_path):
    days = np.arange(15, 300, 21)  # an attack every 21 days
    p = tmp_path / "events.csv"
    pd.DataFrame({"date": [(date(2021, 1, 1) + timedelta(days=int(k))).isoformat()
                           for k in days]}).to_csv(p, index=False)
    r = analyse(p, n_shuffles=N, rng_seed=0)
    assert r.diary_type == "event_times"
    assert "Rayleigh" in r.method
    assert "gaps between events" in r.null_model


# ── 9b: thresholds, provisional, eta ──────────────────────────────────────────

def test_six_entry_diary_is_building(tmp_path):
    days = np.arange(6)
    r = analyse(_csv(tmp_path, days, np.array([1, 2, 5, 1, 2, 5.0])),
                n_shuffles=N, rng_seed=0)
    assert r.status == "building"
    _assert_no_candidate(r)
    assert _names(r) == ["entries", "span", "cycles", "significance"]
    ent = r.thresholds[0]
    assert (ent.current, ent.needed, ent.met) == (6.0, 12.0, False)
    # 6 more entries at 1 per day, and 160 days of span for the longest period
    assert r.eta_days is not None and r.eta_days > 0
    assert r.reason != "logging_too_sparse"


def test_provisional_weak_candidate(tmp_path):
    rng = np.random.default_rng(0)
    days = np.sort(rng.choice(52, 20, replace=False))
    r = analyse(_csv(tmp_path, days, _cyc(days, 22.0, 2.5, rng)),
                n_shuffles=N, rng_seed=0)
    assert r.status == "provisional"
    assert r.period_days is None
    assert r.candidate_period_days is not None
    assert r.fap > 0.05
    assert r.eta_days is not None and r.eta_days > 0
    assert r.phase is None and r.window is None and r.in_window is None
    assert r.cross_check_period is None
    sig = next(th for th in r.thresholds if th.name == "significance")
    assert sig.met is False
    assert "candidate" in r.reason.lower()
    assert "will be" not in r.reason.lower()


def test_sparse_diary_returns_logging_too_sparse(tmp_path):
    days = np.array([0, 110, 230, 350, 470, 590])
    r = analyse(_csv(tmp_path, days, np.array([1, 4, 2, 5, 1, 3.0])),
                n_shuffles=N, rng_seed=0)
    assert r.status == "building"
    assert r.eta_days is None
    assert r.reason == "logging_too_sparse"
    _assert_no_candidate(r)


def test_eta_uses_mean_interval_of_last_60_days(tmp_path):
    # 6 entries every 2 days: 6 more entries need 12 days; span needs 160 - 10.
    days = np.arange(0, 12, 2)
    r = analyse(_csv(tmp_path, days, np.array([1, 2, 5, 1, 2, 5.0])),
                n_shuffles=N, rng_seed=0)
    assert r.eta_days == pytest.approx(160 - 10, abs=1)


def test_thresholds_report_name_current_needed_met(tmp_path):
    r = analyse(_generated(tmp_path, 26.4, 0.5, "none", 240, 1),
                n_shuffles=N, rng_seed=0)
    by = {th.name: th for th in r.thresholds}
    assert by["entries"].needed == 12 and by["entries"].met
    assert by["span"].needed == pytest.approx(2 * r.period_days)
    assert by["cycles"].needed == 3 and by["cycles"].current >= 3
    assert by["significance"].needed == 0.05 and by["significance"].met


# -- referee runs whenever a candidate exists ----------------------------------

def test_provisional_result_carries_referee_verdicts(tmp_path):
    rng = np.random.default_rng(0)
    days = np.sort(rng.choice(52, 20, replace=False))
    r = analyse(_csv(tmp_path, days, _cyc(days, 22.0, 2.5, rng)),
                n_shuffles=N, rng_seed=0)
    assert r.status == "provisional"
    assert len(r.referee) == 5
    # the permutation check fails here, but that does not make it `rejected`
    assert next(c for c in r.referee if c.name == "permutation").verdict == "fail"


def test_not_significant_result_carries_referee_verdicts(tmp_path):
    rng = np.random.default_rng(9)
    r = analyse(_csv(tmp_path, np.arange(240), rng.normal(2, 1, 240)),
                n_shuffles=N, rng_seed=0)
    assert r.status == "not_significant"
    assert len(r.referee) == 5


def test_building_result_has_no_referee_verdicts(tmp_path):
    r = analyse(_csv(tmp_path, np.arange(6), np.array([1, 2, 5, 1, 2, 5.0])),
                n_shuffles=N, rng_seed=0)
    assert r.status == "building" and r.referee == []


def _provisional_with(checks):
    from engine.pipeline import _base_fields, _provisional, _thresholds
    d = Diary(t=np.arange(30.0), y=np.ones(30), n_entries=30, span_days=29.0,
              coverage=1.0, diary_type="intensity_series", rejected=[])
    return _provisional(d, _base_fields(d, 100), _thresholds(d, 14.0, 2, 0.2),
                        14.0, 0.2, "No cycle is confirmed yet.", referee=checks)


@pytest.mark.parametrize("name", ["weekday", "window_function"])
def test_provisional_candidate_failing_a_logging_check_is_suppressed(name):
    from engine.referee import RefereeCheck
    r = _provisional_with([
        RefereeCheck("permutation", "fail", "perm detail"),
        RefereeCheck(name, "fail", "Entries cluster on Sunday."),
    ])
    assert r.status == "not_significant"
    assert r.candidate_period_days is None and r.period_days is None
    assert r.eta_days is None and r.window is None and r.phase is None
    assert "Entries cluster on Sunday." in r.reason
    assert "perm detail" not in r.reason
    assert len(r.referee) == 2   # the verdicts are still shown


def test_provisional_candidate_failing_stability_stays_provisional_and_says_so():
    from engine.referee import RefereeCheck
    r = _provisional_with([
        RefereeCheck("permutation", "fail", "perm detail"),
        RefereeCheck("stability", "fail", "The period shifted.", exploratory=True),
    ])
    assert r.status == "provisional" and r.candidate_period_days == 14.0
    assert "The period shifted." in r.reason


# -- regression: weekly-alias false certification ------------------------------

@pytest.mark.parametrize("noise,seed", [(0.5, 1030), (1.5, 1033)])
def test_21_day_weekday_biased_is_not_certified_at_3_days(tmp_path, noise, seed):
    """1/21 + 2/7 = 1/3: with Wed/Fri/Sun logging the 3.0 d alias beat the
    true peak and was certified. It must now be refused."""
    p = _generated(tmp_path, 21.0, noise, "weekday_biased", 240, seed)
    r = analyse(p, rng_seed=seed)
    assert not (r.status == "certified"
                and r.period_days == pytest.approx(3.0, rel=0.05))
    assert r.status == "rejected"
    wf = next(c for c in r.referee if c.name == "window_function")
    assert wf.verdict == "fail" and "weekly alias" in wf.detail
