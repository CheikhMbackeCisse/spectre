"""pipeline.py - ingest -> detrend -> search -> significance -> fold -> referee.

``analyse`` is the only way a result leaves the engine.  It applies the refusal
rules of ``steering/science.md`` in a fixed order and stops at the first that
fires:

1. fewer than 12 entries                       -> ``building``, no candidate
2. fewer than 2 complete cycles of the candidate -> ``building``, no candidate
   in any field
3. FAP above 0.05                              -> ``not_significant`` (3+ cycles
   fit) or ``provisional`` (2 to 3 cycles), never a finding.  A provisional
   candidate that fails the weekday or window-function check is suppressed:
   ``not_significant``, no candidate, the failing check as the reason
4. any referee ``fail``                        -> ``rejected`` (significant
   results only: the referee can only reject what was significant)
5. significant, referee-clean, under 3 cycles  -> ``provisional``
6. otherwise                                   -> ``certified``

Every threshold is a chosen convention, not a validated standard.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from engine.detrend import detrend
from engine.fold import fold
from engine.ingest import Diary, load_csv
from engine.referee import RefereeCheck, review
from engine.search import PERIOD_GRID, search
from engine.significance import permutation_fap

# ── thresholds (conventions, configurable by argument) ───────────────────────

MIN_ENTRIES: int = 12
MIN_SPAN_CYCLES: float = 2.0     # span >= twice the candidate period
MIN_CYCLES: int = 3              # complete cycles at the candidate period
MAX_FAP: float = 0.05
ETA_HORIZON_DAYS: float = 365.0
ETA_RATE_WINDOW_DAYS: float = 60.0
DETREND_WINDOW_DAYS: float = 3.0 * float(PERIOD_GRID.max())  # 3x longest trial

STATUSES = ("certified", "provisional", "building", "not_significant", "rejected")
# A provisional candidate failing one of these is a logging-pattern artefact
# and is suppressed (status `not_significant`, no candidate returned).
SUPPRESSING_CHECKS = ("weekday", "window_function")
REASON_TOO_SPARSE = "logging_too_sparse"


@dataclass(frozen=True)
class Threshold:
    """One entry of ``Result.thresholds``.

    ``current`` and ``needed`` are ``None`` when they depend on a candidate
    period that the result is not allowed to carry.
    """

    name: str                    # entries | span | cycles | significance
    current: float | None
    needed: float | None
    met: bool


@dataclass(frozen=True)
class Result:
    status: str                              # one of STATUSES
    period_days: float | None                # only when `certified`
    candidate_period_days: float | None      # only when `provisional`
    thresholds: list[Threshold]
    eta_days: float | None
    fap: float | None
    snr: float | None
    n_entries: int
    span_days: float
    n_cycles: float | None
    phase: np.ndarray | None
    window: tuple[float, float] | None
    in_window: int | None
    method: str
    cross_check_period: float | None
    referee: list[RefereeCheck]
    reason: str | None
    diary_type: str = "event_times"
    methods_disagree: bool = False
    coverage: float = 0.0
    coverage_note: str = ""
    null_model: str = ""
    period_range_days: tuple[float, float] = (
        float(PERIOD_GRID.min()), float(PERIOD_GRID.max())
    )
    t: np.ndarray = field(default_factory=lambda: np.array([], dtype=float))
    y: np.ndarray = field(default_factory=lambda: np.array([], dtype=float))


# ── public API ───────────────────────────────────────────────────────────────

def analyse(
    csv_path: str | Path,
    *,
    n_shuffles: int = 10_000,
    rng_seed: int | None = None,
) -> Result:
    """Run the full pipeline on a diary CSV and return exactly one ``Result``."""
    d = load_csv(csv_path)
    return analyse_diary(d, n_shuffles=n_shuffles, rng_seed=rng_seed)


def analyse_diary(
    d: Diary,
    *,
    n_shuffles: int = 10_000,
    rng_seed: int | None = None,
) -> Result:
    """Same as :func:`analyse` for an already-loaded :class:`Diary`."""
    base = _base_fields(d, n_shuffles)

    # Rule 1: too few entries to search meaningfully.
    if d.n_entries < MIN_ENTRIES:
        return _building(
            d, base,
            "No cycle is confirmed yet. The diary has "
            f"{d.n_entries} of the {MIN_ENTRIES} entries needed before a "
            "search is meaningful.",
        )

    # Detrend intensity series only: an event list has constant intensity.
    work = detrend(d, DETREND_WINDOW_DAYS) if d.diary_type == "intensity_series" else d
    sr = search(work)
    base["method"] = sr.method
    candidate = sr.primary_period_days
    complete_cycles = math.floor(d.span_days / candidate)

    # Rule 2: fewer than 2 complete cycles. One repetition cannot distinguish a
    # cycle from a coincidence, so nothing derived from the candidate leaves.
    if complete_cycles < MIN_SPAN_CYCLES:
        return _building(
            d, base,
            "No cycle is confirmed yet. The diary is still too short to "
            "repeat any trial period at least twice.",
        )

    sig = permutation_fap(work, n=n_shuffles, rng_seed=rng_seed)
    significant = sig.fap <= MAX_FAP
    thresholds = _thresholds(d, candidate, complete_cycles, sig.fap)

    # The referee runs whenever a candidate exists (everything but `building`),
    # so that even a provisional candidate carries its verdicts.  A failing
    # check changes the status only for a significant result (rule 4).
    checks = review(work, sr, sig)

    # Rule 3: not significant.
    if not significant:
        if complete_cycles >= MIN_CYCLES:
            return Result(
                status="not_significant",
                period_days=None, candidate_period_days=None,
                thresholds=thresholds, eta_days=None,
                fap=sig.fap, snr=None,
                n_cycles=None, phase=None, window=None, in_window=None,
                cross_check_period=None, referee=checks,
                reason=(
                    "No cycle was found at this confidence: "
                    f"{sig.fap:.3f} of shuffled diaries with the same logging "
                    "dates showed a peak at least as strong somewhere in the "
                    "searched range."
                ),
                **base,
            )
        return _provisional(
            d, base, thresholds, candidate, sig.fap,
            "No cycle is confirmed yet. A candidate is forming, but at "
            f"{_one_in(sig.fap)} it is not yet above the bar.",
            referee=checks,
        )

    # Rule 4: the referee tries to destroy the finding.
    failing = next((c for c in checks if c.verdict == "fail"), None)
    if failing is not None:
        return Result(
            status="rejected",
            period_days=None, candidate_period_days=None,
            thresholds=thresholds, eta_days=None,
            fap=sig.fap, snr=sig.snr,
            n_cycles=None, phase=None, window=None, in_window=None,
            cross_check_period=None, referee=checks,
            reason=failing.detail,
            **base,
        )

    # Rule 5: significant and clean, but fewer than 3 complete cycles.
    if complete_cycles < MIN_CYCLES:
        return _provisional(
            d, base, thresholds, candidate, sig.fap,
            "No cycle is confirmed yet. The candidate passed the checks, but "
            f"only {complete_cycles} complete cycles fit in the diary and "
            f"{MIN_CYCLES} are needed.",
            referee=checks,
            snr=sig.snr,
        )

    # Rule 6: certified.
    fr = fold(work, candidate)
    return Result(
        status="certified",
        period_days=candidate, candidate_period_days=None,
        thresholds=thresholds, eta_days=None,
        fap=sig.fap, snr=sig.snr,
        n_cycles=d.span_days / candidate,
        phase=fr.phase, window=fr.window, in_window=fr.in_window,
        cross_check_period=sr.secondary_period_days,
        referee=checks, reason=None,
        **{**base, "methods_disagree": sr.methods_disagree},
    )


# ── helpers ──────────────────────────────────────────────────────────────────

def _base_fields(d: Diary, n_shuffles: int) -> dict:
    """Fields shared by every result, none of which depends on a candidate."""
    if d.diary_type == "intensity_series":
        null = (
            f"{n_shuffles:,} shuffles of the intensity values against the "
            "real logging dates, keeping the strongest Lomb-Scargle peak of "
            "each shuffle"
        )
        method = "Lomb-Scargle primary (intensity series)"
    else:
        null = (
            f"{n_shuffles:,} shuffles of the gaps between events, keeping the "
            "first event and the event count, and taking the strongest "
            "circular-statistic peak of each shuffle"
        )
        method = "Rayleigh circular statistic primary (event times)"
    lo, hi = float(PERIOD_GRID.min()), float(PERIOD_GRID.max())
    return dict(
        n_entries=d.n_entries,
        span_days=d.span_days,
        method=method,
        diary_type=d.diary_type,
        methods_disagree=False,
        coverage=d.coverage,
        coverage_note=(
            f"{d.coverage:.0%} of the weeks in the diary contain at least one "
            "entry. A day without an entry is not evidence of a day without "
            "symptoms."
        ),
        null_model=null,
        period_range_days=(lo, hi),
        t=d.t.copy(),
        y=d.y.copy(),
    )


def _thresholds(
    d: Diary,
    candidate: float | None,
    complete_cycles: int | None,
    fap: float | None,
) -> list[Threshold]:
    """Build the four-entry thresholds list.

    With no candidate, the span needed is the one that lets the longest trial
    period repeat twice, and the candidate-dependent entries carry ``None``.
    """
    if candidate is None:
        span_needed = MIN_SPAN_CYCLES * float(PERIOD_GRID.max())
    else:
        span_needed = MIN_SPAN_CYCLES * candidate
    return [
        Threshold("entries", float(d.n_entries), float(MIN_ENTRIES),
                  d.n_entries >= MIN_ENTRIES),
        Threshold("span", float(d.span_days), float(span_needed),
                  candidate is not None and d.span_days >= span_needed),
        Threshold("cycles",
                  None if complete_cycles is None else float(complete_cycles),
                  float(MIN_CYCLES),
                  complete_cycles is not None and complete_cycles >= MIN_CYCLES),
        Threshold("significance", fap, MAX_FAP,
                  fap is not None and fap <= MAX_FAP),
    ]


def _recent_interval(d: Diary) -> float | None:
    """Mean inter-entry interval over the last 60 days, or ``None``."""
    if d.n_entries < 2:
        return None
    recent = d.t[d.t >= d.t[-1] - ETA_RATE_WINDOW_DAYS]
    if len(recent) < 2:
        return None
    return float((recent[-1] - recent[0]) / (len(recent) - 1))


def _eta(d: Diary, thresholds: list[Threshold]) -> float | None:
    """Days until the unmet entries, span and cycles thresholds are met.

    Significance is excluded: it cannot be forecast, and nothing here implies
    the candidate will be confirmed.  ``None`` when logging is too sparse.
    """
    interval = _recent_interval(d)
    if interval is None or interval <= 0:
        return None
    by_name = {th.name: th for th in thresholds}
    needs = [0.0]
    ent = by_name["entries"]
    if not ent.met:
        needs.append((MIN_ENTRIES - d.n_entries) * interval)
    span = by_name["span"]
    if not span.met and span.needed is not None:
        needs.append(span.needed - d.span_days)
    cyc = by_name["cycles"]
    if not cyc.met and cyc.current is not None:
        # 3 complete cycles of the candidate need span >= 3 * candidate.
        candidate = (span.needed or 0.0) / MIN_SPAN_CYCLES
        needs.append(MIN_CYCLES * candidate - d.span_days)
    eta = math.ceil(max(needs))
    if eta > ETA_HORIZON_DAYS:
        return None
    return float(eta)


def _building(d: Diary, base: dict, reason: str) -> Result:
    thresholds = _thresholds(d, None, None, None)
    eta = _eta(d, thresholds)
    return Result(
        status="building",
        period_days=None, candidate_period_days=None,
        thresholds=thresholds, eta_days=eta,
        fap=None, snr=None, n_cycles=None,
        phase=None, window=None, in_window=None,
        cross_check_period=None, referee=[],
        reason=REASON_TOO_SPARSE if eta is None else reason,
        **base,
    )


def _provisional(
    d: Diary,
    base: dict,
    thresholds: list[Threshold],
    candidate: float,
    fap: float,
    reason: str,
    *,
    referee: list[RefereeCheck],
    snr: float | None = None,
) -> Result:
    # A candidate the weekday or window-function check fails is almost
    # certainly made by the logging pattern: it is suppressed, not shown.
    artefact = next(
        (c for c in referee if c.verdict == "fail" and c.name in SUPPRESSING_CHECKS),
        None,
    )
    if artefact is not None:
        return Result(
            status="not_significant",
            period_days=None, candidate_period_days=None,
            thresholds=thresholds, eta_days=None,
            fap=fap, snr=None,
            n_cycles=None, phase=None, window=None, in_window=None,
            cross_check_period=None, referee=referee,
            reason=(
                "No cycle was found at this confidence, and the forming "
                f"candidate was set aside: {artefact.detail}"
            ),
            **base,
        )

    eta = _eta(d, thresholds)
    # Any other failing check (stability) is named, not hidden.
    flag = next(
        (c for c in referee if c.verdict == "fail" and c.name != "permutation"),
        None,
    )
    if flag is not None:
        reason = f"{reason} A check also flags this candidate: {flag.detail}"
    return Result(
        status="provisional",
        period_days=None, candidate_period_days=candidate,
        thresholds=thresholds, eta_days=eta,
        fap=fap, snr=snr, n_cycles=None,
        phase=None, window=None, in_window=None,
        cross_check_period=None, referee=referee,
        reason=REASON_TOO_SPARSE if eta is None else reason,
        **base,
    )


def _one_in(p: float) -> str:
    """Plain-language odds for a probability, e.g. 0.125 -> '1 chance in 8'."""
    if p <= 0:
        return "a very small chance of being coincidence"
    return f"1 chance in {max(1, round(1.0 / p))} of being coincidence"
