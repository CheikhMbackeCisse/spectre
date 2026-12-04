"""search.py — periodogram search over a log-spaced period grid.

The primary statistic is chosen at ingestion time from the diary type:
- ``intensity_series`` → Lomb-Scargle power (astropy)
- ``event_times``      → Rayleigh circular statistic

Box Least Squares is computed as a secondary, intensity-weighted view and is
explicitly labelled as such.  It is skipped for an event-only diary whose every
intensity is 1, where a box fit has nothing to fit.  The secondary never determines status and
is never chosen by comparing results.

No resampling, interpolation or binning anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from astropy.timeseries import LombScargle, BoxLeastSquares

from engine.ingest import Diary

# Period grid: 3–80 days, 2400 log-spaced points (requirement 4.1)
PERIOD_GRID: np.ndarray = np.geomspace(3.0, 80.0, 2400)
FREQ_GRID: np.ndarray = 1.0 / PERIOD_GRID  # frequencies (day⁻¹), descending

# BLS box durations to probe: a fixed grid in days, not fractions of the trial
# period.  0.5 to 15 days covers a half-day attack up to an 8-day burst in a
# 26-day cycle and beyond.  Each trial period only uses durations up to
# BLS_MAX_DUTY of it.  A chosen convention for a secondary view that never
# decides status, not a validated value.
BLS_DURATIONS_DAYS: np.ndarray = np.geomspace(0.5, 15.0, 12)
BLS_MAX_DUTY: float = 0.5


@dataclass(frozen=True)
class SearchResult:
    """Output of a period search.

    Attributes
    ----------
    primary_period_days : float
        Period (days) of the highest peak in the primary periodogram.
    primary_power : float
        Power at the primary peak.
    primary_powers : np.ndarray
        Full primary power curve over ``PERIOD_GRID``.
    secondary_period_days : float | None
        Period (days) of the highest peak in the BLS periodogram.  `None`
        when BLS was skipped (event-only diary, every intensity 1).
    secondary_power : float | None
        BLS power at that peak, or `None` when skipped.
    secondary_powers : np.ndarray | None
        Full BLS power curve over `PERIOD_GRID`, or `None` when skipped.
    rayleigh_period_days : float
        Period (days) of the highest Rayleigh statistic (event-only metric).
    rayleigh_powers : np.ndarray
        Full Rayleigh R² curve over ``PERIOD_GRID``.
    method : str
        Human-readable description of which statistic is primary and why.
    diary_type : str
        ``"intensity_series"`` or ``"event_times"``.
    periods : np.ndarray
        The trial period grid in days (copy of ``PERIOD_GRID``).
    methods_disagree : bool
        True when the primary and secondary peak periods differ by > 5 %.
        Always False when BLS was skipped.
    """

    primary_period_days: float
    primary_power: float
    primary_powers: np.ndarray
    secondary_period_days: float | None
    secondary_power: float | None
    secondary_powers: np.ndarray | None
    rayleigh_period_days: float
    rayleigh_powers: np.ndarray
    method: str
    diary_type: str
    periods: np.ndarray
    methods_disagree: bool


def search(d: Diary) -> SearchResult:
    """Search for periodicity in *d* using the statistic appropriate to its type.

    Parameters
    ----------
    d:
        Cleaned diary.  ``d.diary_type`` determines the primary statistic.

    Returns
    -------
    SearchResult
        All three power curves plus peak periods.
    """
    t = d.t
    y = d.y
    periods = PERIOD_GRID.copy()

    # ── Primary: Lomb-Scargle (intensity) or Rayleigh (event) ─────────────────
    ls_powers = _lomb_scargle(t, y)
    rayleigh_powers = _rayleigh(t, periods)
    # An event-only diary has intensity 1 everywhere: a box fit to a constant
    # has nothing to fit, so BLS is skipped rather than reported as noise.
    run_bls = not (d.diary_type == "event_times" and bool(np.all(y == 1.0)))

    if d.diary_type == "intensity_series":
        primary_powers = ls_powers
        primary_peak_idx = int(np.argmax(primary_powers))
        primary_period = float(periods[primary_peak_idx])
        primary_power = float(primary_powers[primary_peak_idx])
        method = (
            "Lomb-Scargle primary (intensity series: sinusoid fit to measured "
            "values at unevenly spaced times); "
            "BLS secondary (intensity-weighted box fit, labelled secondary); "
            "Rayleigh shown for inspection only."
        )
    else:
        # event_times: Rayleigh is primary
        primary_powers = rayleigh_powers
        primary_peak_idx = int(np.argmax(primary_powers))
        primary_period = float(periods[primary_peak_idx])
        primary_power = float(primary_powers[primary_peak_idx])
        method = (
            "Rayleigh circular statistic primary (event-only diary: event "
            "times are directional data, no measured values to fit); "
            + ("BLS secondary (intensity-weighted, labelled secondary); "
               if run_bls else
               "BLS not run (every intensity is 1, so there is no box to fit); ")
            + "Lomb-Scargle shown for inspection only."
        )

    # Secondary: BLS, unless skipped above
    if run_bls:
        bls_powers, _ = _bls(t, y, periods)
        bls_peak_idx = int(np.argmax(bls_powers))
        secondary_period = float(periods[bls_peak_idx])
        secondary_power = float(bls_powers[bls_peak_idx])
    else:
        bls_powers, secondary_period, secondary_power = None, None, None

    rayleigh_peak_idx = int(np.argmax(rayleigh_powers))
    rayleigh_period = float(periods[rayleigh_peak_idx])

    # Methods disagree when primary and secondary peaks differ > 5 %
    disagree = (
        secondary_period is not None
        and abs(primary_period - secondary_period) / primary_period > 0.05
    )

    return SearchResult(
        primary_period_days=primary_period,
        primary_power=primary_power,
        primary_powers=primary_powers,
        secondary_period_days=secondary_period,
        secondary_power=secondary_power,
        secondary_powers=bls_powers,
        rayleigh_period_days=rayleigh_period,
        rayleigh_powers=rayleigh_powers,
        method=method,
        diary_type=d.diary_type,
        periods=periods,
        methods_disagree=disagree,
    )


# ── private helpers ────────────────────────────────────────────────────────────

def _lomb_scargle(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Return LS power at each frequency in ``FREQ_GRID``."""
    if len(t) < 3:
        return np.zeros(len(FREQ_GRID))
    ls = LombScargle(t, y)
    return np.asarray(ls.power(FREQ_GRID), dtype=float)


def window_function(t: np.ndarray) -> tuple[np.ndarray, float]:
    """Periodogram of the sampling times alone (intensities replaced by ones).

    Same Lomb-Scargle code path and frequency grid as the real search, but with
    ``fit_mean=False, center_data=False``. With the defaults, a constant series
    is centred to zero variance and the power is NaN everywhere, which would
    make the referee's window-function check silently vacuous.

    Returns
    -------
    (powers, peak_period_days)
    """
    if len(t) < 3:
        return np.zeros(len(FREQ_GRID)), float(PERIOD_GRID[0])
    ls = LombScargle(t, np.ones_like(t), fit_mean=False, center_data=False)
    powers = np.asarray(ls.power(FREQ_GRID), dtype=float)
    return powers, float(PERIOD_GRID[int(np.argmax(powers))])


def _rayleigh(t: np.ndarray, periods: np.ndarray) -> np.ndarray:
    """Return R² (squared resultant vector length) for each trial period.

    R² = (Σcos(2πφ))² + (Σsin(2πφ))²) / n²
    where φ = (t mod P) / P.  This is the Rayleigh statistic normalised to
    [0, 1].  It measures how tightly the event times cluster at a fixed phase
    of the trial period.
    """
    n = len(t)
    if n < 2:
        return np.zeros(len(periods))
    # phases: shape (n_periods, n_events)
    phases = (t[np.newaxis, :] % periods[:, np.newaxis]) / periods[:, np.newaxis]
    phi = 2.0 * np.pi * phases
    cos_sum = np.sum(np.cos(phi), axis=1)
    sin_sum = np.sum(np.sin(phi), axis=1)
    return (cos_sum ** 2 + sin_sum ** 2) / (n ** 2)


def _bls(
    t: np.ndarray, y: np.ndarray, periods: np.ndarray
) -> tuple[np.ndarray, float]:
    """Return BLS power curve and peak period (days).

    Uses ``astropy.timeseries.BoxLeastSquares`` with the fixed duration grid
    ``BLS_DURATIONS_DAYS`` (0.5 to 15 days).  The durations are absolute, in
    days, not fractions of each trial period.  Each trial period is tested
    with the grid durations up to half of it (a 3-day period sees 0.5 to
    1.26 days, a period of 30 days or more the whole grid): a box covering
    most of the cycle is a degenerate fit that otherwise dominates the short
    periods.  astropy requires every duration in a call to be shorter than
    every period, so periods sharing the same set of durations are searched
    together.  The power at a period is the best over its durations.
    """
    if len(t) < 3:
        return np.zeros(len(periods)), float(periods[len(periods) // 2])

    bls = BoxLeastSquares(t, y)
    powers = np.zeros(len(periods), dtype=float)
    n_allowed = np.searchsorted(BLS_DURATIONS_DAYS, periods * BLS_MAX_DUTY, side="right")
    for k in np.unique(n_allowed):
        if k == 0:
            continue  # no grid duration fits these periods
        mask = n_allowed == k
        result = bls.power(periods[mask], BLS_DURATIONS_DAYS[:k])
        powers[mask] = np.asarray(result.power, dtype=float)
    peak_idx = int(np.argmax(powers))
    return powers, float(periods[peak_idx])
