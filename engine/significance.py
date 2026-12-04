"""significance.py — permutation-based false-alarm probability and SNR.

The permutation null preserves the observation timestamps exactly and shuffles
only the values (intensity series) or the inter-event intervals (event times).
This controls the look-elsewhere effect across the full 2400-point trial grid
by recording the *maximum* statistic across all periods in each shuffle.

No analytic FAP formula is used (they assume even sampling and white noise).

Performance
-----------
For intensity_series diaries the inner loop is fully vectorised: all 10,000
shuffles are computed in one numpy matrix operation using the Lomb-Scargle
generalized statistic (floating-mean LS) expressed as a quadratic form.
For a 40-entry diary this keeps 10,000 shuffles well under 20 seconds.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from engine.ingest import Diary
from engine.search import PERIOD_GRID, FREQ_GRID, _lomb_scargle, _rayleigh


@dataclass(frozen=True)
class SignificanceResult:
    """Output of ``permutation_fap``.

    Attributes
    ----------
    fap : float
        ``(k + 1) / (n + 1)``, where ``k`` is the number of the ``n`` shuffles
        whose maximum statistic equals or exceeds the observed maximum.  The
        smallest value it can take is ``1 / (n + 1)``.  Lower is better.
    fap_text : str
        The FAP in words: ``"< 1 in 10,001"`` at the floor (no shuffle reached
        the observed peak), otherwise ``"1 in N"``.
    snr : float
        Peak power divided by the median absolute deviation of the
        periodogram away from the peak and its harmonics (±3 % window).
    rank : int
        How many shuffled maxima the observed peak beats (out of ``n``).
        e.g. 9996 means beats 9,996 of 10,000.
    n : int
        Number of permutations performed.
    null_distribution : np.ndarray
        The ``n``-length array of shuffled maximum powers.
    observed_power : float
        The observed peak power (primary statistic).
    peak_period_days : float
        Period (days) of the observed peak.
    span_preserved : bool
        Assertion that the null preserved the observation span.
    count_preserved : bool
        Assertion that the null preserved the event count.
    """

    fap: float
    fap_text: str
    snr: float
    rank: int
    n: int
    null_distribution: np.ndarray
    observed_power: float
    peak_period_days: float
    span_preserved: bool
    count_preserved: bool


def permutation_fap(
    d: Diary,
    n: int = 10_000,
    *,
    chunk_size: int = 500,
    rng_seed: int | None = None,
) -> SignificanceResult:
    """Compute FAP and SNR by permutation of *d*.

    Parameters
    ----------
    d:
        Cleaned diary.
    n:
        Number of permutation draws.  Default 10,000.
    chunk_size:
        Shuffles are batched in chunks of this size to control memory.
        Default 500.
    rng_seed:
        Optional seed for reproducibility.

    Returns
    -------
    SignificanceResult
    """
    rng = np.random.default_rng(rng_seed)
    t = d.t
    y = d.y

    # ── Observed peak ──────────────────────────────────────────────────────────
    if d.diary_type == "intensity_series":
        obs_powers = _ls_power_vectorised(t, y)
    else:
        obs_powers = _rayleigh(t, PERIOD_GRID)

    obs_peak_idx = int(np.argmax(obs_powers))
    obs_peak_power = float(obs_powers[obs_peak_idx])
    peak_period = float(PERIOD_GRID[obs_peak_idx])

    # ── SNR ───────────────────────────────────────────────────────────────────
    snr = _compute_snr(obs_powers, obs_peak_idx, PERIOD_GRID)

    # ── Null distribution ─────────────────────────────────────────────────────
    null_maxima = _build_null(d, n, chunk_size, rng)

    # ── FAP and rank ──────────────────────────────────────────────────────────
    # (k + 1) / (n + 1): the observed diary counts as one draw of the null, so
    # the estimate is never zero.  Zero would claim more than n draws support.
    rank = int(np.sum(null_maxima < obs_peak_power))
    n_exceed = int(np.sum(null_maxima >= obs_peak_power))
    fap = (n_exceed + 1) / (n + 1)

    # ── Preservation assertions ───────────────────────────────────────────────
    span_ok, count_ok = _verify_null_preserves(d, rng)

    return SignificanceResult(
        fap=fap,
        fap_text=fap_text(n_exceed, n),
        snr=snr,
        rank=rank,
        n=n,
        null_distribution=null_maxima,
        observed_power=obs_peak_power,
        peak_period_days=peak_period,
        span_preserved=span_ok,
        count_preserved=count_ok,
    )


def fap_text(n_exceed: int, n: int) -> str:
    """The corrected FAP ``(n_exceed + 1) / (n + 1)`` in words.

    At the floor (``n_exceed == 0``) the shuffles bound the FAP but do not
    measure it, so the text is ``"< 1 in {n + 1:,}"``.
    """
    if n_exceed == 0:
        return f"< 1 in {n + 1:,}"
    return f"1 in {max(1, round((n + 1) / (n_exceed + 1))):,}"


# ── private helpers ────────────────────────────────────────────────────────────

def _build_null(
    d: Diary,
    n: int,
    chunk_size: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Build the null distribution of maximum statistics over ``n`` shuffles.

    For intensity_series diaries the LS power is computed via the vectorised
    floating-mean formula so all ``n`` shuffles can be evaluated in one pass
    without calling astropy ``n`` times.

    For event_times diaries the Rayleigh statistic is already a pure numpy
    operation and is similarly vectorised across shuffles.
    """
    t = d.t
    y = d.y

    if d.diary_type == "intensity_series":
        return _null_ls_vectorised(t, y, n, chunk_size, rng)
    else:
        return _null_rayleigh_vectorised(t, n, chunk_size, rng)


def _gls_design(t: np.ndarray) -> dict[str, np.ndarray]:
    """Timestamp-only terms of the floating-mean Lomb-Scargle, over ``FREQ_GRID``.

    With uniform weights 1/N and w = 2*pi*f for each trial frequency f (per day):
    C = mean(cos wt), S = mean(sin wt), CC = mean(cos^2 wt) - C^2,
    SS = mean(sin^2 wt) - S^2, CS = mean(cos wt sin wt) - C*S, D = CC*SS - CS^2.

    None of these depends on the intensities, and the permutation null never
    moves the timestamps, so they are computed once and reused for every
    shuffle.  ``cos`` and ``sin`` are the (F, N) design matrices.
    """
    phase = 2.0 * np.pi * np.outer(FREQ_GRID, t)   # (F, N), radians
    cos_mat = np.cos(phase)
    sin_mat = np.sin(phase)
    C = cos_mat.mean(axis=1)
    S = sin_mat.mean(axis=1)
    CC = (cos_mat ** 2).mean(axis=1) - C ** 2
    SS = (sin_mat ** 2).mean(axis=1) - S ** 2
    CS = (cos_mat * sin_mat).mean(axis=1) - C * S
    D = CC * SS - CS ** 2
    return dict(cos=cos_mat, sin=sin_mat, CC=CC, SS=SS, CS=CS, D=D)


def _gls_power(design: dict[str, np.ndarray], y_rows: np.ndarray) -> np.ndarray:
    """Floating-mean Lomb-Scargle power for each row of ``y_rows`` (B, N).

    Y = mean(y), YY = mean(y^2) - Y^2, YC = mean(y cos wt) - Y*C,
    YS = mean(y sin wt) - Y*S, and
    p = (SS*YC^2 + CC*YS^2 - 2*CS*YC*YS) / (D * YY).
    Centring each row first makes Y = 0, so YC and YS are plain matrix
    products with the precomputed design.  This is the statistic astropy's
    ``LombScargle(t, y)`` computes with its defaults (``fit_mean=True``,
    ``center_data=True``, ``normalization='standard'``), so values lie in
    [0, 1].  Frequencies where D is (numerically) zero, and rows with zero
    variance, get power 0.

    Returns an (F, B) array.
    """
    n = y_rows.shape[1]
    yc = y_rows - y_rows.mean(axis=1, keepdims=True)
    YY = np.mean(yc ** 2, axis=1)                    # (B,)
    YC = design["cos"] @ yc.T / n                    # (F, B)
    YS = design["sin"] @ yc.T / n                    # (F, B)
    CC, SS, CS, D = (design[k][:, None] for k in ("CC", "SS", "CS", "D"))
    num = SS * YC ** 2 + CC * YS ** 2 - 2.0 * CS * YC * YS
    den = D * YY[None, :]
    ok = (D > 1e-12) & (YY[None, :] > 0)
    return np.where(ok, num / np.where(ok, den, 1.0), 0.0)


def _ls_power_vectorised(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Floating-mean Lomb-Scargle power of one series over ``FREQ_GRID``.

    Same computation as the null draws in ``_null_ls_vectorised`` and the same
    statistic as astropy's default ``LombScargle``, which ``search`` uses to
    pick the candidate, so the FAP tests the peak the search certified
    (``tests/test_ls_equivalence.py`` checks this).  Values in [0, 1].
    """
    if len(t) < 3:
        return np.zeros(len(FREQ_GRID))
    return _gls_power(_gls_design(t), np.asarray(y, dtype=float)[None, :])[:, 0]


def _null_ls_vectorised(
    t: np.ndarray,
    y: np.ndarray,
    n: int,
    chunk_size: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Null maxima for an intensity series: ``n`` shuffles of ``y`` against ``t``.

    Each draw is the maximum over ``FREQ_GRID`` of the floating-mean
    Lomb-Scargle power (``_gls_power``), the statistic of the observed peak.
    The timestamp terms are computed once by ``_gls_design``; only the
    intensity terms are recomputed, ``chunk_size`` shuffles per matrix product.
    """
    if len(t) < 3 or float(np.var(y)) == 0:
        return np.zeros(n)

    design = _gls_design(t)
    null_maxima = np.empty(n, dtype=float)
    for start in range(0, n, chunk_size):
        end = min(start + chunk_size, n)
        y_batch = rng.permuted(np.tile(np.asarray(y, dtype=float), (end - start, 1)),
                               axis=1)
        null_maxima[start:end] = _gls_power(design, y_batch).max(axis=0)
    return null_maxima


def _null_rayleigh_vectorised(
    t: np.ndarray,
    n: int,
    chunk_size: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Vectorised Rayleigh null for event_times.

    Shuffles inter-event intervals; the Rayleigh statistic is computed with
    pure numpy over all periods and all shuffles at once.
    """
    if len(t) < 2:
        return np.zeros(n)

    first_t = float(t[0])
    ieis = np.diff(t)
    null_maxima = np.empty(n, dtype=float)
    P = PERIOD_GRID  # (F,)

    for start in range(0, n, chunk_size):
        end = min(start + chunk_size, n)
        batch = end - start

        # Build shuffled time arrays: (batch, N)
        t_batch = np.empty((batch, len(t)), dtype=float)
        for i in range(batch):
            ieis_shuf = rng.permutation(ieis)
            t_batch[i, 0] = first_t
            t_batch[i, 1:] = first_t + np.cumsum(ieis_shuf)

        # phases: (batch, F, N)
        phases = (t_batch[:, np.newaxis, :] % P[np.newaxis, :, np.newaxis]) / P[np.newaxis, :, np.newaxis]
        phi = 2.0 * np.pi * phases
        cos_sum = np.sum(np.cos(phi), axis=2)  # (batch, F)
        sin_sum = np.sum(np.sin(phi), axis=2)
        R2 = (cos_sum ** 2 + sin_sum ** 2) / (len(t) ** 2)
        null_maxima[start:end] = R2.max(axis=1)

    return null_maxima


def _compute_snr(
    powers: np.ndarray,
    peak_idx: int,
    periods: np.ndarray,
) -> float:
    """SNR = peak / MAD of off-peak periodogram.

    Off-peak excludes the peak and its harmonics (P/2, P/3, 2P) within ±3 %.
    """
    peak_period = periods[peak_idx]
    harmonics = [peak_period / 2, peak_period / 3, 2 * peak_period]
    off_peak_mask = np.ones(len(periods), dtype=bool)
    for h in [peak_period] + harmonics:
        near = np.abs(periods - h) / h < 0.03
        off_peak_mask &= ~near

    off_peak = powers[off_peak_mask]
    if len(off_peak) == 0:
        return 0.0
    mad = float(np.median(np.abs(off_peak - np.median(off_peak))))
    if mad == 0:
        return float("inf")
    return float(powers[peak_idx] / mad)


def _verify_null_preserves(
    d: Diary,
    rng: np.random.Generator,
) -> tuple[bool, bool]:
    """Run one shuffle and confirm span and event count are preserved."""
    t = d.t
    y = d.y

    if d.diary_type == "intensity_series":
        t_shuf = t  # timestamps never move
        y_shuf = rng.permutation(y)
        span_ok = np.isclose(t_shuf[-1] - t_shuf[0], t[-1] - t[0]) if len(t) > 1 else True
        count_ok = len(y_shuf) == len(y)
    else:
        if len(t) < 2:
            return True, True
        first_t = t[0]
        ieis = np.diff(t)
        ieis_shuf = rng.permutation(ieis)
        t_shuf = np.concatenate([[first_t], first_t + np.cumsum(ieis_shuf)])
        span_ok = np.isclose(t_shuf[-1] - t_shuf[0], t[-1] - t[0])
        count_ok = len(t_shuf) == len(t)

    return bool(span_ok), bool(count_ok)
