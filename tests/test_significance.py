"""tests/test_significance.py — task 6 tests for engine/significance.py.

Acceptance criteria:
- Pure noise diary gives FAP > 0.05.
- Injected diary gives FAP < 0.01.
- Null preserves span and event count.
- 10,000 shuffles of a 40-entry diary run in < ~20 s.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from data.synthetic.generator import make_diary
from engine.ingest import load_csv, Diary
from engine.significance import permutation_fap, SignificanceResult


def _load(df):
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    # File is closed here; safe to re-open on Windows
    return load_csv(path)


def _noise_diary(n_entries=60, seed=7):
    """Diary with no injected signal — pure random intensities."""
    rng = np.random.default_rng(seed)
    t = np.sort(rng.uniform(0, 300, n_entries))
    span = float(t[-1] - t[0])
    return Diary(
        t=t,
        y=rng.uniform(0, 5, n_entries),
        n_entries=n_entries,
        span_days=span,
        coverage=0.8,
        diary_type="intensity_series",
        rejected=[],
    )


# ── FAP on pure noise ──────────────────────────────────────────────────────────

def test_pure_noise_fap_above_threshold():
    """Pure-noise diary must give FAP > 0.05."""
    d = _noise_diary(seed=7)
    result = permutation_fap(d, n=1000, rng_seed=42)
    assert result.fap > 0.05, f"FAP={result.fap:.4f} unexpectedly low for pure noise"


# ── FAP on injected signal ─────────────────────────────────────────────────────

def test_injected_signal_fap_below_001():
    """Clean injected 26.4-day diary must give FAP < 0.01."""
    df = make_diary(26.4, noise=0.3, gap_pattern="none", span_days=300, seed=42)
    d = _load(df)
    result = permutation_fap(d, n=1000, rng_seed=0)
    assert result.fap < 0.01, f"FAP={result.fap:.4f} unexpectedly high for injected signal"


# ── preservation assertions ────────────────────────────────────────────────────

def test_fap_is_never_zero_and_floors_at_one_in_n_plus_one():
    """No shuffle reaches a clean injected peak: FAP is 1/(n+1), not 0."""
    df = make_diary(26.4, noise=0.3, gap_pattern="none", span_days=300, seed=42)
    result = permutation_fap(_load(df), n=1000, rng_seed=0)
    assert result.rank == 1000
    assert result.fap == pytest.approx(1 / 1001)
    assert result.fap_text == "< 1 in 1,001"


def test_fap_text():
    from engine.significance import fap_text
    assert fap_text(0, 10_000) == "< 1 in 10,001"
    assert fap_text(1, 10_000) == "1 in 5,000"
    assert fap_text(10_000, 10_000) == "1 in 1"


def test_fap_counts_the_observed_diary_as_a_draw():
    d = _noise_diary(seed=10)
    result = permutation_fap(d, n=200, rng_seed=5)
    k = int(np.sum(result.null_distribution >= result.observed_power))
    assert result.fap == pytest.approx((k + 1) / 201)


def test_null_preserves_span_and_count_intensity():
    """For intensity_series the null must preserve span and count."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=1)
    d = _load(df)
    result = permutation_fap(d, n=100, rng_seed=1)
    assert result.span_preserved
    assert result.count_preserved


def test_null_preserves_span_and_count_events():
    """For event_times the null must preserve span and count."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=2)
    df = df.drop(columns=["intensity"])
    d = _load(df)
    result = permutation_fap(d, n=100, rng_seed=2)
    assert result.span_preserved
    assert result.count_preserved


# ── result structure ───────────────────────────────────────────────────────────

def test_result_fields_populated():
    d = _noise_diary(seed=10)
    result = permutation_fap(d, n=200, rng_seed=5)
    assert isinstance(result, SignificanceResult)
    assert 0.0 <= result.fap <= 1.0
    assert result.snr >= 0.0
    assert result.rank >= 0
    assert result.n == 200
    assert len(result.null_distribution) == 200
    assert result.observed_power >= 0.0
    assert result.peak_period_days > 0.0


# ── performance ────────────────────────────────────────────────────────────────

def test_10k_shuffles_under_20_seconds():
    """10,000 shuffles on a 40-entry diary must complete in under 20 seconds."""
    df = make_diary(26.4, noise=0.5, gap_pattern="none", span_days=200, seed=3)
    # Trim to exactly 40 entries
    df = df.iloc[:40].copy()
    d = _load(df)
    t0 = time.monotonic()
    result = permutation_fap(d, n=10_000, rng_seed=99)
    elapsed = time.monotonic() - t0
    assert elapsed < 20.0, f"10k shuffles took {elapsed:.1f}s (limit 20s)"
