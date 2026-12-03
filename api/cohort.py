"""cohort.py - the clinic view's table, built by running the engine.

Every patient here is SYNTHETIC. Four rows reuse the bundled sample diaries;
the rest are generated with ``data.synthetic.generator`` at fixed seeds. Every
row is analysed with ``rng_seed=0`` so the table is reproducible.

The table answers one question: whose diary can answer the cycle question yet.
It is data-readiness triage, not a ranking for treatment.
"""

from __future__ import annotations

import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from api.analysis import analyse_diary_file, sample_result
from api.models import AnalysisModel
from data.synthetic.generator import make_diary

MARKER = "Synthetic demonstration data. These patients do not exist."


@dataclass(frozen=True)
class Member:
    id: str
    condition: str
    sample: str | None = None            # bundled sample id, or
    gen: tuple | None = None             # (period, noise, gap_pattern, span_days, seed)


MEMBERS: tuple[Member, ...] = (
    Member("MIG-04", "Migraine", sample="injected_26d"),
    Member("SZR-11", "Focal epilepsy", gen=(29.8, 1.2, "one_long_gap", 330, 3)),
    Member("CLH-02", "Cluster headache", gen=(21.0, 1.0, "none", 200, 4)),
    Member("END-07", "Endometriosis", gen=(28.2, 4.5, "none", 208, 5)),
    Member("SZR-19", "Focal epilepsy", gen=(29.8, 5.5, "one_long_gap", 330, 3)),
    Member("MIG-18", "Migraine", gen=(26.0, 0.8, "none", 66, 6)),
    Member("MIG-22", "Migraine", sample="building_early"),
    Member("SZR-23", "Focal epilepsy", gen=(28.2, 3.6, "weekday_biased", 208, 11)),
    Member("MIG-31", "Migraine", sample="false_weekly"),
    Member("END-12", "Endometriosis", sample="no_cycle"),
)


class CohortRow(BaseModel):
    id: str
    condition: str
    status: str
    n_entries: int
    span_days: float
    n_cycles: float | None
    period_days: float | None      # certified only; never a candidate
    fap: float | None
    snr: float | None
    referee_pass: int | None       # None when the referee has nothing to say
    referee_total: int | None
    result: AnalysisModel


class CohortModel(BaseModel):
    synthetic: bool = True
    marker: str = MARKER
    rows: list[CohortRow]


def row_from_result(m_id: str, condition: str, res: AnalysisModel) -> CohortRow:
    """One table row. Period and referee score follow the status rules."""
    show_ref = res.status not in ("not_significant", "building") and res.referee
    return CohortRow(
        id=m_id,
        condition=condition,
        status=res.status,
        n_entries=res.n_entries,
        span_days=res.span_days,
        n_cycles=res.n_cycles if res.status == "certified" else None,
        period_days=res.period_days if res.status == "certified" else None,
        fap=res.fap,
        snr=res.snr if res.status in ("certified", "provisional") else None,
        referee_pass=sum(c.verdict == "pass" for c in res.referee) if show_ref else None,
        referee_total=len(res.referee) if show_ref else None,
        result=res.model_copy(update={"label": f"{m_id} {condition}"}),
    )


def sort_rows(rows: list[CohortRow]) -> list[CohortRow]:
    """Ascending by FAP; rows with no FAP come last, in their original order."""
    return sorted(rows, key=lambda r: (r.fap is None, r.fap if r.fap is not None else 0.0))


def _analyse_member(m: Member) -> AnalysisModel:
    if m.sample:
        return sample_result(m.sample)
    period, noise, gap, span, seed = m.gen
    fd, name = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        make_diary(period, noise, gap, span, seed).to_csv(name, index=False)
        return analyse_diary_file(Path(name), label=m.id, rng_seed=0)
    finally:
        os.unlink(name)


def build_cohort() -> CohortModel:
    rows = [row_from_result(m.id, m.condition, _analyse_member(m)) for m in MEMBERS]
    return CohortModel(rows=sort_rows(rows))


_lock = threading.Lock()
_cached: CohortModel | None = None


def get_cohort() -> CohortModel:
    """Build once, then serve from memory. Blocks while the first build runs."""
    global _cached
    with _lock:
        if _cached is None:
            _cached = build_cohort()
        return _cached


def warm_in_background() -> None:
    threading.Thread(target=get_cohort, name="cohort-warm", daemon=True).start()
