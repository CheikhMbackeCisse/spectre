"""conftest.py — shared pytest fixtures and helpers."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

# Make project root importable without install
sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.ingest import load_csv, Diary


def diary_from_df(df: pd.DataFrame) -> Diary:
    """Write *df* to a temp CSV, parse with load_csv, and return the Diary.

    Safe on Windows: the file handle is closed before load_csv opens it.
    """
    with tempfile.NamedTemporaryFile(
        suffix=".csv", mode="w", delete=False, encoding="utf-8"
    ) as f:
        path = f.name
        df.to_csv(f, index=False)
    return load_csv(path)
