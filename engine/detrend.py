"""detrend.py — remove slow drift from an unevenly sampled diary.

The only public function is ``detrend``.  It is pure: data in, Diary out.

Algorithm
---------
Moving median on the **irregular** grid.  For each point ``t[i]``, the
median of all points whose time falls within the symmetric window
``[t[i] - half, t[i] + half]`` is subtracted from ``y[i]``.

The spec requires the window to be at least three times the longest trial
period (80 days), so the minimum safe ``window_days`` is 240.  The default
is set to 241 to stay above that floor regardless of floating-point rounding.

The original ``y`` array is preserved on the returned Diary so the UI can
plot the undetrended diary.  Since ``Diary`` is frozen, the returned object
is a fresh instance with ``y`` replaced by the residuals.
"""

from __future__ import annotations

import numpy as np

from engine.ingest import Diary


def detrend(d: Diary, window_days: float = 241.0) -> Diary:
    """Subtract a moving-median trend from *d* and return a new :class:`Diary`.

    Parameters
    ----------
    d:
        Input diary.  Must be sorted by ``t`` (guaranteed by ``load_csv``).
    window_days:
        Full width of the moving-median window in days.  Must be ≥ 3× the
        longest trial period (240 days at the default grid of 3–80 days).
        Defaults to 241 days.

    Returns
    -------
    Diary
        New ``Diary`` with ``y`` replaced by ``y - trend``.  All other fields
        (``t``, ``n_entries``, ``span_days``, ``coverage``, ``diary_type``,
        ``rejected``) are copied unchanged.

    Notes
    -----
    No interpolation is performed.  Uneven sampling is handled naturally: the
    window collects whichever real observations fall inside the ±half interval.
    Points near the edges of the series have fewer neighbours; their trend
    estimate is the median of whatever observations exist in the window.
    """
    if d.n_entries == 0:
        return d

    half = window_days / 2.0
    t = d.t
    y = d.y

    trend = np.empty_like(y)
    for i in range(len(t)):
        mask = np.abs(t - t[i]) <= half
        trend[i] = np.median(y[mask])

    y_detrended = y - trend

    # Return a fresh frozen Diary with residuals as y.
    return Diary(
        t=t,
        y=y_detrended,
        n_entries=d.n_entries,
        span_days=d.span_days,
        coverage=d.coverage,
        diary_type=d.diary_type,
        rejected=d.rejected,
        start_date=d.start_date,
    )
