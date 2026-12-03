"""build_samples.py - regenerate the four synthetic demonstration diaries.

Run from the repository root:  python -m data.synthetic.build_samples

All three files are SYNTHETIC DEMONSTRATION DATA. They are not records of any
person. Filming order for the demo: false_weekly, injected_26d, no_cycle.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from data.synthetic.generator import make_diary

OUT = Path(__file__).resolve().parents[1] / "samples"


def false_weekly() -> pd.DataFrame:
    """A diary whose only structure is a Sunday logging habit.

    Every Sunday is logged with a high score; other days are logged now and then
    with a low one. The periodogram peaks at the weekly period, which is the
    habit and not a symptom cycle, so the referee must reject it.
    """
    rng = np.random.default_rng(13)
    start = date(2023, 1, 1)           # a Sunday
    rows = []
    for k in range(240):
        day = start + timedelta(days=k)
        sunday = day.weekday() == 6
        if sunday or rng.random() < 0.12:
            level = 5.0 if sunday else 1.0
            rows.append((day.isoformat(), round(float(rng.normal(level, 0.8)), 3)))
    return pd.DataFrame(rows, columns=["date", "intensity"])


def injected_26d() -> pd.DataFrame:
    """A known 26-day cycle over 240 days, daily entries, moderate noise."""
    return make_diary(26.0, 0.8, "none", 240, 26)


def building_early() -> pd.DataFrame:
    """The first 40 days of ``injected_26d``: a real cycle, too little data.

    Fewer than two repetitions fit, so the engine must answer ``building``.
    """
    full = injected_26d()
    return full.iloc[:40].reset_index(drop=True)


def no_cycle() -> pd.DataFrame:
    """240 daily entries of noise around a constant level: nothing injected."""
    rng = np.random.default_rng(9)
    start = date(2023, 1, 1)
    rows = [((start + timedelta(days=k)).isoformat(),
             round(float(np.clip(rng.normal(2.0, 1.0), 0, 10)), 3))
            for k in range(240)]
    return pd.DataFrame(rows, columns=["date", "intensity"])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    false_weekly().to_csv(OUT / "false_weekly.csv", index=False)
    injected_26d().to_csv(OUT / "injected_26d.csv", index=False)
    building_early().to_csv(OUT / "building_early.csv", index=False)
    no_cycle().to_csv(OUT / "no_cycle.csv", index=False)


if __name__ == "__main__":
    main()
