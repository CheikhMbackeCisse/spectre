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
    window : tuple[float, float]
        ``(phase_start, phase_end)`` of the contiguous phase bin run with the
        highest mean intensity.  Both values are in ``[0, 1)``.
    in_window : int
        Number of entries whose phase falls inside the window.
    period_days : float
        The period used for folding, in days.
    bin_means : np.ndarray
        Mean intensity in each of the 20 phase bins.
    bin_edges : np.ndarray
        Left edges of the 20 bins (length 20, from 0 to 0.95).
    """

    phase: np.ndarray
    window: tuple[float, float]
    in_window: int
    period_days: float
    bin_means: np.ndarray
    bin_edges: np.ndarray


_N_BINS: int = 20


def fold(d: Diary, period_days: float) -> FoldResult:
    """Phase-fold *d* on *period_days* and locate the highest-intensity window.

    Parameters
    ----------
    d:
        Cleaned diary.
    period_days:
        Period to fold on, in days.  Must be > 0.

    Returns
    -------
    FoldResult
        Phase array, window bounds, and count of entries inside the window.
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

    bin_means = np.zeros(_N_BINS, dtype=float)
    for b in range(_N_BINS):
        mask = bin_indices == b
        if mask.any():
            bin_means[b] = float(np.mean(y[mask]))

    # ── Find contiguous run of bins with the highest mean ─────────────────────
    window_start_bin, window_end_bin = _best_contiguous_run(bin_means)

    w_start = float(bin_edges[window_start_bin])
    w_end = float(bin_edges[window_end_bin + 1])  # exclusive edge of last bin

    # Count entries in window
    in_window = int(np.sum((phase >= w_start) & (phase < w_end)))

    return FoldResult(
        phase=phase,
        window=(w_start, w_end),
        in_window=in_window,
        period_days=period_days,
        bin_means=bin_means,
        bin_edges=bin_edges[:-1],
    )


# ── helpers ────────────────────────────────────────────────────────────────────

def _best_contiguous_run(bin_means: np.ndarray) -> tuple[int, int]:
    """Return (start, end) bin indices of the highest-mean contiguous run.

    Tries all possible window widths (1 to N_BINS) and all starting bins.
    Returns the (start, end) pair that maximises the mean over the run.
    The run is contiguous within the circular array (wraps allowed for width < N).
    """
    n = len(bin_means)
    best_mean = -np.inf
    best_start = 0
    best_end = 0

    doubled = np.concatenate([bin_means, bin_means])
    cum = np.concatenate([[0.0], np.cumsum(doubled)])

    for width in range(1, n + 1):
        for start in range(n):
            end = start + width - 1
            window_sum = cum[end + 1] - cum[start]
            window_mean = window_sum / width
            if window_mean > best_mean:
                best_mean = window_mean
                best_start = start % n
                best_end = end % n

    return best_start, best_end
