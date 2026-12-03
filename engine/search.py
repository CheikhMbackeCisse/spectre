"""search.py — periodogram search over a log-spaced period grid.

The primary statistic is chosen at ingestion time from the diary type:
- ``intensity_series`` → Lomb-Scargle power (astropy)
- ``event_times``      → Rayleigh circular statistic

Box Least Squares is always computed as a secondary, intensity-weighted view
and is explicitly labelled as such.  The secondary never determines status and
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

# BLS transit durations to probe (fractions of period)
_BLS_DURATIONS = np.array([0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4])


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
    secondary_period_days : float
        Period (days) of the highest peak in the BLS periodogram.
    secondary_power : float
        BLS power at that peak.
    secondary_powers : np.ndarray
        Full BLS power curve over ``PERIOD_GRID``.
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
    """

    primary_period_days: float
    primary_power: float
    primary_powers: np.ndarray
    secondary_period_days: float
    secondary_power: float
    secondary_powers: np.ndarray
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
    bls_powers, bls_peak_period = _bls(t, y, periods)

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
            "BLS secondary (intensity-weighted, labelled secondary); "
            "Lomb-Scargle shown for inspection only."
        )

    # Secondary: BLS always
    bls_peak_idx = int(np.argmax(bls_powers))
    secondary_period = float(periods[bls_peak_idx])
    secondary_power = float(bls_powers[bls_peak_idx])

    rayleigh_peak_idx = int(np.argmax(rayleigh_powers))
    rayleigh_period = float(periods[rayleigh_peak_idx])

    # Methods disagree when primary and secondary peaks differ > 5 %
    disagree = abs(primary_period - secondary_period) / primary_period > 0.05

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

    Uses ``astropy.timeseries.BoxLeastSquares``.  Duration grid is a fixed
    set of fractional widths applied to each trial period.
    """
    if len(t) < 3:
        return np.zeros(len(periods)), float(periods[len(periods) // 2])

    # BLS requires max(duration) < min(period).  The grid starts at 3 days so
    # all durations must be strictly below 3 days.  We use fractional widths
    # of the minimum period (10–40 % of 3 d = 0.3–1.2 d) to cover short and
    # long burst widths.
    min_period = float(periods.min())
    durations = np.array([0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4]) * min_period

    bls = BoxLeastSquares(t, y)
    result = bls.power(periods, durations)
    powers = np.asarray(result.power, dtype=float)
    peak_idx = int(np.argmax(powers))
    return powers, float(periods[peak_idx])
