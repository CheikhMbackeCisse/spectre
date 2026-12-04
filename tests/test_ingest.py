"""tests/test_ingest.py — task 2 acceptance tests for engine/ingest.py."""

import io
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from engine.ingest import Diary, load_csv


# ── helpers ────────────────────────────────────────────────────────────────────

def _write_csv(tmp_path: Path, content: str, name: str = "diary.csv") -> Path:
    p = tmp_path / name
    p.write_text(textwrap.dedent(content).strip())
    return p


# ── happy path ─────────────────────────────────────────────────────────────────

def test_happy_path_returns_diary(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,3.0
        2024-01-05,2.0
        2024-01-12,4.5
        2024-01-20,1.0
    """)
    d = load_csv(p)
    assert isinstance(d, Diary)
    assert d.n_entries == 4
    assert d.diary_type == "intensity_series"
    assert d.rejected == []


def test_start_date_is_first_entry_calendar_date(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-07,3.0
        2024-01-01,2.0
        2024-01-12,4.5
    """)
    d = load_csv(p)
    assert d.start_date.isoformat() == "2024-01-01"
    assert d.start_date.weekday() == 0  # Monday


def test_happy_path_t_starts_at_zero(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-03-01,1.0
        2024-03-08,2.0
        2024-03-15,3.0
    """)
    d = load_csv(p)
    assert d.t[0] == pytest.approx(0.0)


def test_happy_path_t_ascending(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-01-10,2.0
        2024-01-20,3.0
    """)
    d = load_csv(p)
    assert np.all(np.diff(d.t) > 0)


def test_happy_path_span_days(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-02-01,2.0
    """)
    d = load_csv(p)
    assert d.span_days == pytest.approx(31.0)


def test_happy_path_intensities(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,5.0
        2024-01-02,3.0
    """)
    d = load_csv(p)
    assert d.y[0] == pytest.approx(5.0)
    assert d.y[1] == pytest.approx(3.0)


# ── missing intensity column → event_times ─────────────────────────────────────

def test_missing_intensity_column_gives_event_times(tmp_path):
    p = _write_csv(tmp_path, """
        date
        2024-01-01
        2024-01-10
        2024-01-20
    """)
    d = load_csv(p)
    assert d.diary_type == "event_times"
    assert np.all(d.y == 1.0)
    assert d.n_entries == 3
    assert d.rejected == []


# ── bad / unparseable dates ────────────────────────────────────────────────────

def test_bad_date_rows_are_dropped(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        not-a-date,2.0
        2024-01-20,3.0
    """)
    d = load_csv(p)
    assert d.n_entries == 2
    assert len(d.rejected) == 1
    assert "unparseable date" in d.rejected[0].lower()


def test_all_bad_dates_returns_empty_diary(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        bad,1.0
        also-bad,2.0
    """)
    d = load_csv(p)
    assert d.n_entries == 0
    assert len(d.rejected) == 2


def test_no_date_column_returns_empty(tmp_path):
    p = _write_csv(tmp_path, """
        symptom,intensity
        headache,3.0
        migraine,5.0
    """)
    d = load_csv(p)
    assert d.n_entries == 0
    assert len(d.rejected) == 1
    assert "no 'date' column" in d.rejected[0].lower()


# ── duplicate dates ────────────────────────────────────────────────────────────

def test_duplicate_dates_keep_first(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-01-01,9.0
        2024-01-10,2.0
    """)
    d = load_csv(p)
    assert d.n_entries == 2
    # first occurrence kept → intensity 1.0 at t=0
    assert d.y[0] == pytest.approx(1.0)
    assert len(d.rejected) == 1
    assert "duplicate date" in d.rejected[0].lower()


def test_event_diary_counts_events_on_the_same_date(tmp_path):
    p = _write_csv(tmp_path, """
        date
        2024-01-01
        2024-01-05
        2024-01-05
        2024-01-09
    """)
    d = load_csv(p)
    assert d.diary_type == "event_times"
    assert d.n_entries == 4
    assert list(d.t) == [0.0, 4.0, 4.0, 8.0]
    assert d.rejected == []


# ── non-finite intensities ────────────────────────────────────────────────────

def test_non_finite_intensities_are_rejected_with_a_reason(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-01-02,nan
        2024-01-03,inf
        2024-01-04,-inf
        2024-01-05,
        2024-01-06,abc
        2024-01-07,2.0
    """)
    d = load_csv(p)
    assert d.n_entries == 2
    assert np.all(np.isfinite(d.y))
    assert list(d.y) == [1.0, 2.0]
    assert len(d.rejected) == 5
    text = " ".join(d.rejected).lower()
    assert text.count("finite number") == 4      # nan, inf, -inf, empty
    assert "non-numeric intensity 'abc'" in text


# ── counter arithmetic ─────────────────────────────────────────────────────────

def test_n_entries_matches_array_length(tmp_path):
    rows = "\n".join(
        f"2024-01-{i+1:02d},{float(i)}" for i in range(15)
    )
    p = _write_csv(tmp_path, "date,intensity\n" + rows)
    d = load_csv(p)
    assert d.n_entries == 15
    assert len(d.t) == d.n_entries
    assert len(d.y) == d.n_entries


def test_coverage_full_weekly_logging(tmp_path):
    # One entry per week for 4 weeks → coverage == 1.0
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-01-08,1.0
        2024-01-15,1.0
        2024-01-22,1.0
    """)
    d = load_csv(p)
    assert d.coverage == pytest.approx(1.0)


def test_coverage_sparse_logging(tmp_path):
    # Entries only in weeks 0 and 3 out of 4 weeks → coverage < 1
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-01,1.0
        2024-01-22,1.0
    """)
    d = load_csv(p)
    assert d.coverage < 1.0
    assert d.coverage > 0.0


def test_coverage_counts_calendar_weeks_not_blocks_from_first_entry(tmp_path):
    # Sun 7 Jan and Mon 15 Jan 2024 touch three Monday-to-Sunday weeks (1-7,
    # 8-14, 15-21), the middle one empty: 2/3.  Seven-day blocks starting on
    # the first entry would give 2/2.
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-07,1.0
        2024-01-15,1.0
    """)
    d = load_csv(p)
    assert d.coverage == pytest.approx(2 / 3)


def test_coverage_sunday_then_monday_is_two_full_weeks(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-07,1.0
        2024-01-08,1.0
    """)
    assert load_csv(p).coverage == pytest.approx(1.0)


def test_single_entry_span_is_zero(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-06-15,2.0
    """)
    d = load_csv(p)
    assert d.n_entries == 1
    assert d.span_days == pytest.approx(0.0)


def test_unsorted_input_sorted_on_output(tmp_path):
    p = _write_csv(tmp_path, """
        date,intensity
        2024-01-20,3.0
        2024-01-05,1.0
        2024-01-15,2.0
    """)
    d = load_csv(p)
    assert d.t[0] == pytest.approx(0.0)
    assert d.t[1] == pytest.approx(10.0)
    assert d.t[2] == pytest.approx(15.0)
