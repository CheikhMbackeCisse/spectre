"""tests/test_cohort.py - clinic table rules (fast: no full cohort build)."""
from __future__ import annotations

from api.analysis import SAMPLES_DIR, analyse_diary_file
from api.cohort import MEMBERS, CohortRow, row_from_result, sort_rows


def _row(fap):
    base = row_from_result(
        "X", "Test", analyse_diary_file(SAMPLES_DIR / "building_early.csv", rng_seed=0)
    )
    return base.model_copy(update={"fap": fap})


def test_building_row_has_no_period_and_no_referee_score():
    row = row_from_result(
        "MIG-22", "Migraine",
        analyse_diary_file(SAMPLES_DIR / "building_early.csv", rng_seed=0),
    )
    assert row.status == "building"
    assert row.period_days is None and row.snr is None
    assert row.referee_pass is None and row.referee_total is None
    assert row.result.label == "MIG-22 Migraine"


def test_rows_sort_ascending_by_fap_with_missing_last():
    rows = sort_rows([_row(None), _row(0.04), _row(0.0001), _row(0.3)])
    assert [r.fap for r in rows] == [0.0001, 0.04, 0.3, None]


def test_members_have_unique_ids_and_exactly_one_source():
    ids = [m.id for m in MEMBERS]
    assert len(ids) == len(set(ids))
    assert all((m.sample is None) != (m.gen is None) for m in MEMBERS)
    assert isinstance(_row(0.1), CohortRow)
