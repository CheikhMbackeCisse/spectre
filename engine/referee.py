"""referee.py — four adversarial checks on a candidate period.

The referee's only job is to try to destroy the finding.  It runs after
significance and before the result is returned.  A single ``fail`` sets the
result status to ``rejected``.

Checks (science.md §referee):
1. Permutation test  — peak must beat the 95th percentile of the null.
2. Weekday artifact  — non-uniform weekday logging + period near 7/14/28 d.
3. Window function   — the sampling-time periodogram peaks near the candidate.
4. Harmonics         — a separate peak (outside the main lobe) near P/2, P/3 or 2P.
5. Stability (exploratory) — jackknife + jitter; labelled exploratory.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_CHI2_CRIT_DF6_P05: float = 12.592  # chi-square critical value, 6 dof, alpha 0.05

from engine.ingest import Diary
from engine.search import PERIOD_GRID, SearchResult, search, window_function
from engine.significance import SignificanceResult


@dataclass(frozen=True)
class RefereeCheck:
    """Result of one referee check.

    Attributes
    ----------
    name : str
        ``permutation`` | ``weekday`` | ``window_function`` | ``harmonics`` |
        ``stability``
    verdict : str
        ``pass`` | ``note`` | ``fail``
    detail : str
        One plain-language sentence.  No jargon.
    exploratory : bool
        True for the stability check, which uses uncalibrated thresholds.
    """

    name: str
    verdict: str
    detail: str
    exploratory: bool = False


def review(
    d: Diary,
    search_result: SearchResult,
    sig_result: SignificanceResult,
) -> list[RefereeCheck]:
    """Run all five referee checks and return their verdicts.

    Parameters
    ----------
    d:
        Cleaned diary.
    search_result:
        Output of ``engine.search.search``.
    sig_result:
        Output of ``engine.significance.permutation_fap``.

    Returns
    -------
    list[RefereeCheck]
        Five checks in order.  Any ``fail`` means the result must be
        ``rejected``; the first failing check's detail is the reason.
    """
    candidate = search_result.primary_period_days

    checks = [
        _check_permutation(sig_result),
        _check_weekday(d, candidate),
        _check_window_function(d, candidate, search_result),
        _check_harmonics(search_result),
        _check_stability(d, candidate),
    ]
    return checks


# ── check 1: permutation ──────────────────────────────────────────────────────

def _check_permutation(sig: SignificanceResult) -> RefereeCheck:
    """Peak must exceed the 95th percentile of the shuffled null."""
    threshold_95 = float(np.percentile(sig.null_distribution, 95))
    rank = sig.rank
    n = sig.n
    pct = int(100 * rank / n)

    if sig.observed_power > threshold_95:
        verdict = "pass"
        detail = (
            f"Peak beats {rank:,} of {n:,} shuffles "
            f"({pct}th percentile of the null distribution); false-alarm "
            f"probability {sig.fap_text}."
        )
    else:
        verdict = "fail"
        detail = (
            f"Peak does not exceed the 95th percentile of the null. "
            f"It beats only {rank:,} of {n:,} shuffles "
            f"({pct}th percentile). The pattern is consistent with chance."
        )
    return RefereeCheck(name="permutation", verdict=verdict, detail=detail)


## -- check 2: weekday artifact -------------------------------------------------

# 7, 14 and 28 days, plus 3.5 days: the first harmonic of a weekly habit.
_WEEKLY_PERIODS = (3.5, 7.0, 14.0, 28.0)

_WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                  "Saturday", "Sunday"]


def _weekday_counts(d: Diary) -> tuple[np.ndarray, float]:
    """Entries per real weekday (Monday = 0) and the chi-square vs uniform.

    Requires ``d.start_date``.  Chi-square has 6 degrees of freedom; the
    critical value at alpha 0.05 is 12.592 (no scipy: not in tech.md).
    """
    weekdays = (d.start_date.weekday() + np.floor(d.t).astype(int)) % 7
    counts = np.bincount(weekdays, minlength=7)
    expected = d.n_entries / 7.0
    return counts, float(np.sum((counts - expected) ** 2 / expected))


def _check_weekday(d: Diary, candidate_period: float) -> RefereeCheck:
    """Non-uniform weekday logging near a 7/14/28-day period is a fail."""
    if d.n_entries < 7:
        return RefereeCheck(
            name="weekday",
            verdict="pass",
            detail="Too few entries to test weekday distribution.",
        )
    if d.start_date is None:
        return RefereeCheck(
            name="weekday",
            verdict="note",
            detail=(
                "The calendar date of the first entry is unknown, so the "
                "weekday distribution could not be tested."
            ),
        )

    counts, chi2_stat = _weekday_counts(d)
    non_uniform = chi2_stat > _CHI2_CRIT_DF6_P05
    top_day = _WEEKDAY_NAMES[int(np.argmax(counts))]
    top_share = 100.0 * float(counts.max()) / d.n_entries

    near_weekly = any(
        abs(candidate_period - ref) / ref < 0.05 for ref in _WEEKLY_PERIODS
    )

    if non_uniform and near_weekly:
        verdict = "fail"
        detail = (
            f"Entries cluster on certain weekdays ({top_share:.0f}% fall on "
            f"{top_day}; chi-square {chi2_stat:.1f}, limit 12.6) and the "
            f"candidate period ({candidate_period:.1f} d) is within 5 % of a "
            "weekly period (3.5, 7, 14 or 28 d). The peak is likely a logging-habit artefact."
        )
    elif non_uniform:
        verdict = "note"
        detail = (
            f"Entries are unevenly spread across weekdays ({top_share:.0f}% "
            f"fall on {top_day}; chi-square {chi2_stat:.1f}, limit 12.6), but "
            f"the candidate period ({candidate_period:.1f} d) is not near a "
            "weekly period (3.5, 7, 14 or 28 d)."
        )
    else:
        verdict = "pass"
        detail = (
            f"Weekday distribution is uniform (chi-square {chi2_stat:.1f}, "
            "limit 12.6). No logging-habit artefact detected."
        )
    return RefereeCheck(name="weekday", verdict=verdict, detail=detail)


# -- check 3: window function ---------------------------------------------------

_WF_PERCENTILE: float = 99.0


_ALIAS_TOL: float = 0.03        # period tolerance, as for harmonics
_ALIAS_MIN_RATIO: float = 0.5   # alias peak vs candidate peak
_ALIAS_ORDERS = (1, 2, 3)


def _weekly_alias(
    d: Diary, candidate_period: float, sr: SearchResult | None
) -> str | None:
    """Detail string if the candidate is ambiguous with a weekly alias, else None.

    When entries are logged unevenly across weekdays, a true frequency f also
    shows up at |f +/- k/7|.  The candidate frequency f_c therefore cannot be
    told apart from a peak at |f_c +/- k/7| (k = 1, 2, 3) when that peak is
    present with at least half the candidate's power.  Example: a 21-day cycle
    logged on three weekdays also peaks at 3.0 d, since 1/21 + 2/7 = 1/3.
    """
    if sr is None or d.start_date is None or d.n_entries < 7:
        return None
    _, chi2_stat = _weekday_counts(d)
    if chi2_stat <= _CHI2_CRIT_DF6_P05:
        return None
    periods, powers = sr.periods, sr.primary_powers
    cand_power = float(np.max(powers[np.abs(periods - candidate_period)
                                     / candidate_period < _ALIAS_TOL]))
    if cand_power <= 0:
        return None
    f_c = 1.0 / candidate_period
    for k in _ALIAS_ORDERS:
        for sign in (+1, -1):
            f_a = abs(f_c + sign * k / 7.0)
            if f_a <= 0:
                continue
            p_a = 1.0 / f_a
            if not (periods.min() <= p_a <= periods.max()):
                continue
            if abs(p_a - candidate_period) / candidate_period < _ALIAS_TOL:
                continue  # the alias is the candidate itself
            near = np.abs(periods - p_a) / p_a < _ALIAS_TOL
            if float(np.max(powers[near])) >= _ALIAS_MIN_RATIO * cand_power:
                return (
                    f"Entries cluster on certain weekdays, and the candidate "
                    f"({candidate_period:.1f} d) is a weekly alias of a peak at "
                    f"{p_a:.1f} d (1/{candidate_period:.1f} {'+' if sign > 0 else '-'} "
                    f"{k}/7 = 1/{p_a:.1f}) of at least half its strength. The "
                    "two cannot be told apart from this logging pattern."
                )
    return None


def _check_window_function(
    d: Diary, candidate_period: float, sr: SearchResult | None = None
) -> RefereeCheck:
    """The sampling-time periodogram must not single out the candidate.

    First, when weekday logging is non-uniform, a candidate that is a weekly
    alias |1/P +/- k/7| (k = 1, 2, 3) of an equally strong peak fails.

    Only candidates shorter than span/3 are tested: the window always has power
    at the longest periods, so a long candidate cannot be separated from it.
    Within that range, the check fails when the window power at the candidate
    (largest value within 5 %) reaches the 99th percentile of the window power
    over the same restricted grid, i.e. the sampling schedule itself is
    strongly periodic at that period.
    """
    alias = _weekly_alias(d, candidate_period, sr)
    if alias is not None:
        return RefereeCheck(name="window_function", verdict="fail", detail=alias)

    limit = d.span_days / 3.0
    if candidate_period >= limit:
        return RefereeCheck(
            name="window_function",
            verdict="pass",
            detail=(
                f"The candidate ({candidate_period:.1f} d) is not shorter than "
                f"a third of the observation span ({limit:.1f} d), so the "
                "sampling-time check does not apply to it."
            ),
        )
    powers, _ = window_function(d.t)
    in_range = PERIOD_GRID < limit
    band = in_range & (
        np.abs(PERIOD_GRID - candidate_period) / candidate_period < 0.05
    )
    cand_power = float(powers[band].max())
    bar = float(np.percentile(powers[in_range], _WF_PERCENTILE))
    if cand_power >= bar:
        verdict = "fail"
        detail = (
            f"The observation times alone have strong power at "
            f"{candidate_period:.1f} d ({cand_power:.3f}, at or above the "
            f"{_WF_PERCENTILE:.0f}th percentile of {bar:.3f}). The gap "
            "structure in the diary manufactured this peak, it is not a "
            "symptom cycle."
        )
    else:
        verdict = "pass"
        detail = (
            f"The observation times alone have little power at "
            f"{candidate_period:.1f} d ({cand_power:.3f}, below the "
            f"{_WF_PERCENTILE:.0f}th percentile of {bar:.3f}). The gap "
            "structure did not produce this period."
        )
    return RefereeCheck(name="window_function", verdict=verdict, detail=detail)


# ── check 4: harmonics ────────────────────────────────────────────────────────

def _main_lobe(powers: np.ndarray, peak_idx: int) -> tuple[int, int]:
    """Grid indices ``(left, right)`` of the main lobe around ``peak_idx``.

    Walks outward from the peak while the power keeps falling, and stops at
    the first minimum on each side.  Every grid point in between belongs to
    the main peak, however far it is from the peak in percent.
    """
    left = peak_idx
    while left > 0 and powers[left - 1] <= powers[left]:
        left -= 1
    right = peak_idx
    while right < len(powers) - 1 and powers[right + 1] <= powers[right]:
        right += 1
    return left, right


def _secondary_peak(powers: np.ndarray, peak_idx: int) -> int | None:
    """Index of the strongest local maximum outside the main lobe, or ``None``.

    A local maximum is an interior grid point higher than its left neighbour
    and at least as high as its right one.  The two ends of the grid are not
    counted: the power there may still be rising beyond the searched range.
    """
    left, right = _main_lobe(powers, peak_idx)
    p = powers
    is_max = np.zeros(len(p), dtype=bool)
    is_max[1:-1] = (p[1:-1] > p[:-2]) & (p[1:-1] >= p[2:])
    is_max[left:right + 1] = False
    if not is_max.any():
        return None
    candidates = np.flatnonzero(is_max)
    return int(candidates[np.argmax(p[candidates])])


def _check_harmonics(search_result: SearchResult) -> RefereeCheck:
    """A separate peak within 3 % of P/2, P/3 or 2P is a harmonic, not independent.

    The separate peak is the strongest local maximum outside the main lobe
    (see ``_secondary_peak``), so a shoulder of the main peak is never
    reported as a second peak.
    """
    primary = search_result.primary_period_days
    powers = search_result.primary_powers
    periods = search_result.periods

    harmonics = {
        "P/2": primary / 2,
        "P/3": primary / 3,
        "2P":  2 * primary,
    }

    peak_idx = int(np.argmin(np.abs(periods - primary)))
    secondary_idx = _secondary_peak(powers, peak_idx)
    if secondary_idx is None:
        return RefereeCheck(
            name="harmonics",
            verdict="pass",
            detail="No separate peak found outside the main peak.",
        )
    secondary_period = float(periods[secondary_idx])

    for label, h_period in harmonics.items():
        if h_period < 1.0:
            continue
        if abs(secondary_period - h_period) / h_period < 0.03:
            return RefereeCheck(
                name="harmonics",
                verdict="note",
                detail=(
                    f"A separate peak at {secondary_period:.1f} d is within "
                    f"3 % of {label} ({h_period:.1f} d). This is a harmonic "
                    "of the primary — not an independent cycle."
                ),
            )

    return RefereeCheck(
        name="harmonics",
        verdict="pass",
        detail=(
            f"The strongest separate peak ({secondary_period:.1f} d, outside "
            "the main peak) is not near any harmonic of the primary period."
        ),
    )


# ── check 5: stability (exploratory) ─────────────────────────────────────────

def _jitter(d: Diary, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Shift each timestamp by up to +/-1 day and re-sort, keeping each
    intensity with its own entry (the same sort index is applied to y)."""
    t_jit = d.t + rng.uniform(-1.0, 1.0, size=d.n_entries)
    order = np.argsort(t_jit, kind="stable")
    return t_jit[order], d.y[order]


def _check_stability(d: Diary, candidate_period: float) -> RefereeCheck:
    """Jackknife + jitter stability.  Thresholds are uncalibrated — exploratory.

    Drops a random 10 % of entries in 10 jackknife runs and jitters timestamps
    by up to ±1 day in 2 runs (12 total).  If the recovered period shifts by
    more than 5 % in more than 2 of 12 runs, verdict is ``fail``.
    """
    if d.n_entries < 10:
        return RefereeCheck(
            name="stability",
            verdict="pass",
            detail="Too few entries for a stability check.",
            exploratory=True,
        )

    rng = np.random.default_rng(2024)
    instabilities = 0
    total_runs = 12

    for run in range(total_runs):
        if run < 10:
            # Jackknife: drop random 10 %
            keep_n = max(5, int(d.n_entries * 0.9))
            idx = rng.choice(d.n_entries, size=keep_n, replace=False)
            idx.sort()
            t_sub = d.t[idx]
            y_sub = d.y[idx]
        else:
            # Jitter timestamps by up to ±1 day
            t_sub, y_sub = _jitter(d, rng)

        from engine.ingest import Diary as _Diary
        sub = _Diary(
            t=t_sub,
            y=y_sub,
            n_entries=len(t_sub),
            span_days=float(t_sub[-1] - t_sub[0]) if len(t_sub) > 1 else 0.0,
            coverage=d.coverage,
            diary_type=d.diary_type,
            rejected=[],
            start_date=d.start_date,
        )
        sub_result = search(sub)
        recovered = sub_result.primary_period_days
        if abs(recovered - candidate_period) / candidate_period > 0.05:
            instabilities += 1

    if instabilities > 2:
        verdict = "fail"
        detail = (
            f"The period shifted by more than 5 % in {instabilities} of "
            f"{total_runs} stability runs (jackknife + jitter). "
            "The period estimate is not stable. "
            "[Exploratory check — thresholds are not calibrated.]"
        )
    else:
        verdict = "pass"
        detail = (
            f"Period stable in {total_runs - instabilities} of {total_runs} "
            "stability runs (jackknife + jitter). "
            "[Exploratory check — thresholds are not calibrated.]"
        )

    return RefereeCheck(
        name="stability",
        verdict=verdict,
        detail=detail,
        exploratory=True,
    )

