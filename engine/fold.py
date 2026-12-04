"""fold.py — phase-fold a diary on a certified period.

The only public function is ``fold``.  It is pure: data in, dataclass out.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from engine.ingest import Diary


@dataclass(frozen=True)
class FoldResult:
    """Output of ``fold``.

    Attributes
    ----------
    phase : np.ndarray
        Each entry's phase in ``[0, 1)`` at the folded period.
    window : tuple[float, float] | None
        ``(phase_start, phase_end)`` of the half-maximum window: the longest
        contiguous circular run of phase bins whose profile is at or above
        ``baseline + 0.5 * (peak - baseline)``, where baseline is the median
        and peak the maximum of the per-bin profile.  Phases are fractions of
        the cycle; ``phase_start > phase_end`` means the window wraps through
        phase 0.  ``None`` when the profile is flat (peak equals baseline), so
        there is no window to locate.
    in_window : int
        Number of entries whose phase falls inside the window (0 when
        ``window`` is ``None``).
    period_days : float
        The period used for folding, in days.
    bin_means : np.ndarray
        Mean intensity in each of the 20 phase bins (0 for an empty bin).
    bin_edges : np.ndarray
        Left edges of the 20 bins (length 20, from 0 to 0.95).
    """

    phase: np.ndarray
    window: tuple[float, float] | None
    in_window: int
    period_days: float
    bin_means: np.ndarray
    bin_edges: np.ndarray


_N_BINS: int = 20
_HALF_MAX: float = 0.5


def fold(d: Diary, period_days: float) -> FoldResult:
    """Phase-fold *d* on *period_days* and locate the half-maximum window.

    The per-bin profile is the mean intensity for an ``intensity_series``
    diary.  For an ``event_times`` diary every intensity is 1, so the mean is
    1 in every occupied bin and carries no shape; the profile there is the
    number of events per bin instead.

    Parameters
    ----------
    d:
        Cleaned diary.
    period_days:
        Period to fold on, in days.  Must be > 0.

    Returns
    -------
    FoldResult
        Phase array, window bounds (or ``None``), and count of entries inside
        the window.
    """
    if period_days <= 0:
        raise ValueError(f"period_days must be positive, got {period_days}")

    t = d.t
    y = d.y

    phase = (t / period_days) % 1.0

    # ── Bin into 20 equal-width phase bins ────────────────────────────────────
    bin_edges = np.linspace(0.0, 1.0, _N_BINS + 1)
    bin_indices = np.digitize(phase, bin_edges) - 1
    bin_indices = np.clip(bin_indices, 0, _N_BINS - 1)

    counts = np.bincount(bin_indices, minlength=_N_BINS).astype(float)
    bin_means = np.zeros(_N_BINS, dtype=float)
    for b in range(_N_BINS):
        mask = bin_indices == b
        if mask.any():
            bin_means[b] = float(np.mean(y[mask]))

    if d.diary_type == "event_times":
        profile = counts
        occupied = np.ones(_N_BINS, dtype=bool)  # an empty bin is a real 0
    else:
        profile = bin_means
        occupied = counts > 0                     # an empty bin has no mean

    run = _half_max_run(profile, occupied)
    if run is None:
        return FoldResult(
            phase=phase, window=None, in_window=0, period_days=period_days,
            bin_means=bin_means, bin_edges=bin_edges[:-1],
        )

    start_bin, end_bin = run
    w_start = float(bin_edges[start_bin])
    w_end = float(bin_edges[end_bin + 1])  # exclusive edge of last bin

    if start_bin <= end_bin:
        inside = (phase >= w_start) & (phase < w_end)
    else:  # the run wraps through phase 0
        inside = (phase >= w_start) | (phase < w_end)

    return FoldResult(
        phase=phase,
        window=(w_start, w_end),
        in_window=int(np.sum(inside)),
        period_days=period_days,
        bin_means=bin_means,
        bin_edges=bin_edges[:-1],
    )


# ── helpers ────────────────────────────────────────────────────────────────────

def _half_max_run(
    profile: np.ndarray, occupied: np.ndarray
) -> tuple[int, int] | None:
    """Return (start, end) bin indices of the half-maximum window, or ``None``.

    baseline = median of the occupied bins' profile, peak = their maximum,
    threshold = baseline + 0.5 * (peak - baseline).  The window is the longest
    contiguous circular run of occupied bins at or above the threshold; among
    runs of equal length the one with the highest total profile wins.  An
    unoccupied bin breaks a run.  ``None`` when peak equals baseline: a flat
    profile has no window.
    """
    n = len(profile)
    if not occupied.any():
        return None
    values = profile[occupied]
    baseline = float(np.median(values))
    peak = float(np.max(values))
    if peak - baseline <= 1e-12 * max(1.0, abs(peak)):
        return None
    threshold = baseline + _HALF_MAX * (peak - baseline)
    above = occupied & (profile >= threshold)

    # Some bin is below the threshold (at least the median ones), so every run
    # has a well-defined start: an above bin whose predecessor is not above.
    best: tuple[int, float, int, int] | None = None  # (length, total, start, end)
    for start in range(n):
        if not above[start] or above[(start - 1) % n]:
            continue
        length = 0
        while above[(start + length) % n]:
            length += 1
        end = (start + length - 1) % n
        total = float(sum(profile[(start + k) % n] for k in range(length)))
        if best is None or (length, total) > (best[0], best[1]):
            best = (length, total, start, end)
    assert best is not None
    return best[2], best[3]
