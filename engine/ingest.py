"""ingest.py — parse a symptom diary CSV into a Diary dataclass.

The only public entry point is ``load_csv``.  Everything in this module is
pure: no network, no print, no side-effects.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Diary:
    """Parsed, cleaned symptom diary ready for the signal-processing pipeline.

    Attributes
    ----------
    t : np.ndarray
        Days since the first entry (float, ascending, length == n_entries).
    y : np.ndarray
        Intensity at each time-point (float, same length as *t*).
    n_entries : int
        Number of valid rows kept after cleaning.
    span_days : float
        ``t[-1] - t[0]`` in days.
    coverage : float
        Fraction of calendar weeks in the span that contain at least one entry
        (0 to 1).  A week with zero entries is a gap.
    diary_type : str
        ``"intensity_series"`` when at least one row had a numeric intensity
        column; ``"event_times"`` when the intensity column was absent and
        every row was assigned 1.0.
    start_date : datetime.date | None
        Real calendar date of the first entry (``t == 0``), used to derive true
        weekdays.  ``None`` for empty or hand-built diaries.
    rejected : list[str]
        Human-readable descriptions of rows that were dropped (unparseable
        dates, missing or non-finite intensities, duplicate dates in an
        intensity series).
    """

    t: np.ndarray
    y: np.ndarray
    n_entries: int
    span_days: float
    coverage: float
    diary_type: str
    rejected: list[str]
    start_date: date | None = None


def load_csv(path: str | Path) -> Diary:
    """Parse *path* (a CSV file) and return a cleaned :class:`Diary`.

    Expected columns
    ----------------
    ``date``
        Any format ``pandas.to_datetime`` can parse (ISO 8601 preferred).
    ``intensity`` *(optional)*
        Numeric symptom severity.  When absent every row is treated as a
        unit-intensity event and ``diary_type`` is set to ``"event_times"``.

    Rows with an unparseable date, a missing, non-numeric or non-finite (NaN,
    inf) intensity, or (for an intensity series) a duplicate date are dropped;
    the reason is recorded in ``Diary.rejected``.  In an ``event_times`` diary
    each row is one event, so several events on the same date are all kept and
    counted.  The function never raises for data-quality problems.

    Parameters
    ----------
    path:
        Path to the CSV file on disk.

    Returns
    -------
    Diary
        Cleaned diary.  May have ``n_entries == 0`` if every row was rejected.
    """
    path = Path(path)
    raw: pd.DataFrame = pd.read_csv(path)

    rejected: list[str] = []

    # ── 1. Parse dates ────────────────────────────────────────────────────────
    if "date" not in raw.columns:
        # No date column at all — the whole file is unusable.
        return Diary(
            t=np.array([], dtype=float),
            y=np.array([], dtype=float),
            n_entries=0,
            span_days=0.0,
            coverage=0.0,
            diary_type="event_times",
            rejected=["No 'date' column found — entire file rejected."],
        )

    dates_raw = pd.to_datetime(raw["date"], errors="coerce")
    bad_date_mask = dates_raw.isna()
    if bad_date_mask.any():
        for idx in raw.index[bad_date_mask]:
            rejected.append(
                f"Row {idx}: unparseable date '{raw.loc[idx, 'date']}' — dropped."
            )
    df = raw.loc[~bad_date_mask].copy()
    df["_date"] = dates_raw[~bad_date_mask]

    # ── 2. Intensity column ───────────────────────────────────────────────────
    has_intensity = "intensity" in df.columns
    if has_intensity:
        df["_y"] = pd.to_numeric(df["intensity"], errors="coerce")
        missing = df["intensity"].isna()          # empty cell, or NaN / NA text
        not_numeric = df["_y"].isna() & ~missing
        infinite = df["_y"].isin([np.inf, -np.inf])
        for idx in df.index[missing]:
            rejected.append(
                f"Row {idx}: missing or NaN intensity — dropped. Each intensity "
                "must be a finite number."
            )
        for idx in df.index[not_numeric]:
            rejected.append(
                f"Row {idx}: non-numeric intensity '{df.loc[idx, 'intensity']}' — dropped."
            )
        for idx in df.index[infinite]:
            rejected.append(
                f"Row {idx}: infinite intensity '{df.loc[idx, 'intensity']}' — "
                "dropped. Each intensity must be a finite number."
            )
        df = df.loc[np.isfinite(df["_y"].to_numpy(dtype=float))].copy()
        diary_type = "intensity_series"
    else:
        df["_y"] = 1.0
        diary_type = "event_times"

    # ── 3. Sort by date ───────────────────────────────────────────────────────
    df = df.sort_values("_date").reset_index(drop=True)

    # ── 4. Duplicate dates ────────────────────────────────────────────────────
    # An intensity series has one value per date: keep the first.  An event
    # list has one row per event: two events on a date are two events, and
    # dropping one would lose it, so all are kept.
    if diary_type == "intensity_series":
        dup_mask = df["_date"].duplicated(keep="first")
    else:
        dup_mask = pd.Series(False, index=df.index)
    if dup_mask.any():
        for idx in df.index[dup_mask]:
            rejected.append(
                f"Row {idx}: duplicate date '{df.loc[idx, '_date'].date()}' — dropped."
            )
        df = df.loc[~dup_mask].copy()

    # ── 5. Build arrays ───────────────────────────────────────────────────────
    if df.empty:
        return Diary(
            t=np.array([], dtype=float),
            y=np.array([], dtype=float),
            n_entries=0,
            span_days=0.0,
            coverage=0.0,
            diary_type=diary_type,
            rejected=rejected,
        )

    t0 = df["_date"].iloc[0]
    t = (df["_date"] - t0).dt.total_seconds() / 86_400.0  # days
    t_arr = t.to_numpy(dtype=float)
    y_arr = df["_y"].to_numpy(dtype=float)

    span_days = float(t_arr[-1] - t_arr[0]) if len(t_arr) > 1 else 0.0

    # ── 6. Coverage ───────────────────────────────────────────────────────────
    # Whole calendar days since the first entry's date, so a time of day on the
    # first entry cannot shift later entries into the wrong week.
    cal_days = (df["_date"].dt.normalize() - t0.normalize()).dt.days.to_numpy(dtype=float)
    coverage = _compute_coverage(cal_days, span_days, t0.date().weekday())

    return Diary(
        t=t_arr,
        y=y_arr,
        n_entries=len(t_arr),
        span_days=span_days,
        coverage=coverage,
        diary_type=diary_type,
        rejected=rejected,
        start_date=t0.date(),
    )


# ── helpers ────────────────────────────────────────────────────────────────────

def _compute_coverage(t: np.ndarray, span_days: float, start_weekday: int) -> float:
    """Fraction of calendar weeks (Monday to Sunday) in the span that contain
    at least one entry.

    Parameters
    ----------
    t:
        Whole calendar days since the first entry's date.
    span_days:
        ``t[-1] - t[0]`` of the diary, in days.
    start_weekday:
        Weekday of the first entry, Monday = 0 (``date.weekday()``).  Shifting
        by it aligns week boundaries to Mondays rather than to the first entry.

    Returns
    -------
    float
        0.0 if span is 0 or t is empty; otherwise ∈ (0, 1].
    """
    if len(t) == 0 or span_days <= 0:
        return 0.0

    week_indices = ((t + start_weekday) // 7).astype(int)
    min_w = int(week_indices.min())
    max_w = int(week_indices.max())
    n_weeks = max_w - min_w + 1  # total calendar weeks from first to last entry
    occupied = len(set(week_indices))
    return occupied / n_weeks
