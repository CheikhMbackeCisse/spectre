"""tests/test_injection_recovery.py - task 10, requirement 8.

Hide known periods in synthetic diaries and check the full pipeline finds them,
then run it on diaries with nothing hidden and check it does not invent one.
Thresholds come from requirement 8 and are not to be tuned to make this pass:

* recovery within 3% for at least 90% of the grid (6 periods x 3 noise levels
  x 3 gap patterns, one diary per cell);
* false-positive rate on pure-noise diaries at or below 5%.

"Recovered" means the pipeline returned status ``certified`` with a
``period_days`` within 3% of the injected one.  A diary the referee rejects, or
one left provisional, counts as a miss.  A "false positive" is a pure-noise
diary the pipeline certified.

Each case runs the real 10,000-shuffle permutation null.
"""
from __future__ import annotations

import pytest

from data.synthetic.generator import make_diary
from engine.pipeline import analyse

pytestmark = pytest.mark.slow

PERIODS = [7.0, 13.0, 15.0, 21.0, 26.4, 31.0]
NOISES = [0.5, 1.5, 2.5]          # burst amplitude is 5.0
GAP_PATTERNS = ["none", "one_long_gap", "weekday_biased"]
SPAN_DAYS = 240
TOLERANCE = 0.03
MIN_RECOVERY = 0.90
MAX_FALSE_POSITIVE = 0.05
N_NOISE_DIARIES_PER_PATTERN = 20
# A 7-day cycle logged on only three fixed weekdays is indistinguishable from the
# logging habit, and requirement 7.3 requires the weekday check to reject it.
# These cells are tested for rejection instead (requirement 8.2).
EXCLUDED_CELLS = {(7.0, "weekday_biased")}


def _write(tmp_path, df, name):
    p = tmp_path / name
    df.to_csv(p, index=False)
    return p


@pytest.fixture(scope="module")
def recovery_runs(tmp_path_factory, request):
    tmp = tmp_path_factory.mktemp("injection")
    rows = []
    seed = 1000
    for period in PERIODS:
        for noise in NOISES:
            for gap in GAP_PATTERNS:
                seed += 1  # advance for every cell so seeds stay stable
                if (period, gap) in EXCLUDED_CELLS:
                    continue
                p = _write(tmp, make_diary(period, noise, gap, SPAN_DAYS, seed),
                           f"inj_{seed}.csv")
                r = analyse(p, rng_seed=seed)
                ok = (
                    r.status == "certified"
                    and abs(r.period_days - period) / period <= TOLERANCE
                )
                failed = ",".join(c.name for c in r.referee if c.verdict == "fail")
                rows.append((period, noise, gap, r.status, r.period_days, ok, failed))
    rate = sum(row[5] for row in rows) / len(rows)
    tr = request.config.pluginmanager.get_plugin("terminalreporter")
    if tr is not None:
        tr.write_line(f"\ninjection-recovery: {sum(r[5] for r in rows)}/{len(rows)} "
                      f"recovered = {rate:.1%} (floor {MIN_RECOVERY:.0%})")
        for p, nz, g, st, per, ok, fc in rows:
            if not ok:
                tr.write_line(f"  miss: P={p} noise={nz} gap={g} -> {st} "
                              f"period={per} failed checks: {fc or '-'}")
    return rows


@pytest.fixture(scope="module")
def noise_runs(tmp_path_factory, request):
    tmp = tmp_path_factory.mktemp("noise")
    rows = []
    seed = 5000
    for gap in GAP_PATTERNS:
        for _ in range(N_NOISE_DIARIES_PER_PATTERN):
            seed += 1
            # burst_mean == baseline: no cycle is injected at all
            df = make_diary(21.0, 1.0, gap, SPAN_DAYS, seed,
                            burst_mean=1.0, baseline=1.0)
            r = analyse(_write(tmp, df, f"noise_{seed}.csv"), rng_seed=seed)
            rows.append((gap, seed, r.status, r.period_days))
    fp = sum(row[2] == "certified" for row in rows)
    tr = request.config.pluginmanager.get_plugin("terminalreporter")
    if tr is not None:
        tr.write_line(f"\npure-noise false positives: {fp}/{len(rows)} "
                      f"= {fp / len(rows):.1%} (ceiling {MAX_FALSE_POSITIVE:.0%})")
    return rows


def test_recovery_rate_at_least_90_percent(recovery_runs):
    n = len(recovery_runs)
    assert n == len(PERIODS) * len(NOISES) * len(GAP_PATTERNS) - (
        len(NOISES) * len(EXCLUDED_CELLS)
    )
    rate = sum(r[5] for r in recovery_runs) / n
    misses = [
        f"P={p} noise={nz} gap={g}: {st}, period={per}, failed checks: {fc or '-'}"
        for p, nz, g, st, per, ok, fc in recovery_runs if not ok
    ]
    assert rate >= MIN_RECOVERY, (
        f"recovery {rate:.1%} below {MIN_RECOVERY:.0%}; missed:\n" + "\n".join(misses)
    )


@pytest.mark.parametrize("noise", NOISES)
def test_7_day_cycle_with_weekday_biased_logging_is_rejected(tmp_path, noise):
    """Expected rejection: the weekday check must fail these diaries."""
    seed = 7000 + int(noise * 10)
    p = _write(tmp_path, make_diary(7.0, noise, "weekday_biased", SPAN_DAYS, seed),
               "wk7.csv")
    r = analyse(p, rng_seed=seed)
    weekday = next(c for c in r.referee if c.name == "weekday")
    assert weekday.verdict == "fail", weekday.detail
    assert r.status == "rejected"
    assert r.period_days is None


def test_false_positive_rate_at_most_5_percent(noise_runs):
    fp_rows = [r for r in noise_runs if r[2] == "certified"]
    rate = len(fp_rows) / len(noise_runs)
    assert rate <= MAX_FALSE_POSITIVE, (
        f"false-positive rate {rate:.1%} above {MAX_FALSE_POSITIVE:.0%}; "
        f"certified noise diaries: {fp_rows}"
    )
