"""tests/test_ls_equivalence.py - the search and the FAP must agree on the peak.

``search`` picks the candidate period with astropy's ``LombScargle``.
``permutation_fap`` measures the observed peak, and every null draw, with
``_ls_power_vectorised`` / ``_null_ls_vectorised``.  The FAP is only the FAP of
the candidate if both select the same peak.  This test checks that on 30
irregular diaries with varied gaps, lengths and noise, after the same detrending
the pipeline applies.
"""

from __future__ import annotations

import numpy as np
import pytest

from data.synthetic.generator import make_diary
from engine.detrend import detrend
from pathlib import Path

from engine.ingest import Diary, load_csv
from engine.pipeline import DETREND_WINDOW_DAYS
from engine.search import PERIOD_GRID, _lomb_scargle
from engine.significance import _ls_power_vectorised

N_DIARIES = 30
TOLERANCE = 0.01
SAMPLES = Path(__file__).resolve().parent.parent / "data" / "samples"


def _irregular_diary(i: int) -> Diary:
    """Diary ``i``: random period, noise, length, drop rate and gaps."""
    rng = np.random.default_rng(9000 + i)
    period = float(rng.uniform(5.0, 40.0))
    noise = float(rng.uniform(0.5, 3.0))
    span = int(rng.integers(90, 400))
    gap = ["none", "one_long_gap", "weekday_biased"][i % 3]
    df = make_diary(period, noise, gap, span, seed=9000 + i)
    day = (np.array(df["date"], dtype="datetime64[D]")
           - np.datetime64("2020-01-01", "D")).astype(float)
    y = df["intensity"].to_numpy(dtype=float)
    keep = rng.uniform(size=len(day)) > rng.uniform(0.0, 0.6)   # random dropout
    for _ in range(int(rng.integers(0, 4))):                     # extra holes
        a = float(rng.integers(0, span))
        keep &= ~((day >= a) & (day < a + float(rng.integers(3, 30))))
    days, y = day[keep] - day[keep][0], y[keep]
    d = Diary(t=days, y=y, n_entries=len(days), span_days=float(days[-1]),
              coverage=1.0, diary_type="intensity_series", rejected=[])
    return detrend(d, DETREND_WINDOW_DAYS)


def _peaks(d: Diary) -> tuple[float, float]:
    p_astropy = float(PERIOD_GRID[int(np.argmax(_lomb_scargle(d.t, d.y)))])
    p_vector = float(PERIOD_GRID[int(np.argmax(_ls_power_vectorised(d.t, d.y)))])
    return p_astropy, p_vector


def test_building_early_sample_selects_the_same_peak():
    """The bundled sample where the old unnormalised power differed by 4.3%."""
    d = detrend(load_csv(SAMPLES / "building_early.csv"), DETREND_WINDOW_DAYS)
    a, v = _peaks(d)
    assert abs(a - v) / a <= TOLERANCE, (a, v)


def test_vectorised_power_equals_astropy_power():
    """Not only the peak: the whole curve is astropy's default statistic."""
    for i in range(N_DIARIES):
        d = _irregular_diary(i)
        np.testing.assert_allclose(_ls_power_vectorised(d.t, d.y),
                                   _lomb_scargle(d.t, d.y), rtol=0, atol=1e-9)


def test_search_and_fap_select_the_same_peak():
    rows = []
    for i in range(N_DIARIES):
        d = _irregular_diary(i)
        a, v = _peaks(d)
        rows.append((i, d.n_entries, d.span_days, a, v, abs(a - v) / a))
    bad = [r for r in rows if r[5] > TOLERANCE]
    assert not bad, "peaks disagree by more than 1%:\n" + "\n".join(
        f"  diary {i}: {n} entries over {s:.0f} d, astropy {a:.2f} d, "
        f"vectorised {v:.2f} d ({e:.1%})" for i, n, s, a, v, e in bad
    )
