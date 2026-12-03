"""tests/test_api.py - HTTP layer: upload, sample lookup, static page."""
from __future__ import annotations

from fastapi.testclient import TestClient

from api.app import app

client = TestClient(app)

SHORT_DIARY = "date,intensity\n" + "\n".join(
    f"2024-01-{d:02d},{d % 5 + 1}" for d in range(1, 9)
)


def test_analyse_short_upload_is_building_without_candidate():
    r = client.post("/analyse", files={"file": ("mine.csv", SHORT_DIARY, "text/csv")})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "building"
    assert body["period_days"] is None and body["candidate_period_days"] is None
    assert body["power_curve"] is None  # a readable peak would leak a candidate
    assert body["label"] == "mine"
    assert body["start_date"] == "2024-01-01"
    assert body["n_entries"] == 8


def test_analyse_bad_file_is_422():
    r = client.post("/analyse", files={"file": ("x.csv", "", "text/csv")})
    assert r.status_code == 422


def test_unknown_sample_is_404():
    assert client.get("/sample/nope").status_code == 404


def test_page_is_served_from_the_root():
    r = client.get("/")
    assert r.status_code == 200 and "Spectre" in r.text
