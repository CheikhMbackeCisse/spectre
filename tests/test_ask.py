"""tests/test_ask.py - the Ask bar: no diary in, no model for uncertified results."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import api.ask as ask
from api.app import app

client = TestClient(app)

CERT = dict(
    status="certified", period_days=26.0, fap=0.0004, snr=7.1, n_entries=240,
    span_days=239.0, n_cycles=9.2, in_window=180, method="Lomb-Scargle",
    referee=[{"name": "permutation", "verdict": "pass", "detail": "x"},
             {"name": "harmonics", "verdict": "note", "detail": "y"}],
    null_model="10,000 shuffles", period_range_days=[3, 80],
)
NOT_SIG = dict(status="not_significant", fap=0.62, n_entries=240, span_days=239.0,
               reason="No cycle was found at this confidence: ...")


def post(result, question="Why is this not a coincidence?"):
    return client.post("/ask", json={"question": question, "result": result})


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_offline_summary_carries_fap_and_entry_count():
    r = post(CERT).json()
    assert r["source"] == "offline"
    assert r["fap"] == 0.0004 and r["n_entries"] == 240
    assert "26.0 days" in r["answer"] and "0.04%" in r["answer"]
    assert "not the chance that a cycle is real" in r["answer"]


def test_raw_diary_fields_are_dropped_at_the_boundary():
    req = ask.AskRequest.model_validate(
        {"question": "q", "result": {**CERT, "t": [1.0, 2.0], "y": [3.0, 4.0], "phase": [0.1]}}
    )
    keys = set(req.result.model_dump())
    assert not keys & {"t", "y", "phase", "power_curve"}


def test_uncertified_result_never_reaches_the_model(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(ask, "_call_model", lambda *a: pytest.fail("model was called"))
    r = post(NOT_SIG).json()
    assert r["source"] == "offline"
    assert r["answer"].startswith("No cycle was found at this confidence")
    assert "26" not in r["answer"]


def test_model_is_used_when_a_key_is_present(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(ask, "_call_model", lambda q, r, k: "A 26.0-day cycle coincides with the window.")
    r = post(CERT).json()
    assert r["source"] == "model" and r["fap"] == 0.0004


def test_model_reply_that_breaks_a_language_rule_falls_back(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(ask, "_call_model", lambda q, r, k: "The cycle is due to stress.")
    r = post(CERT).json()
    assert r["source"] == "offline" and "language rule" in r["notice"]


def test_prompt_embeds_the_language_rules_verbatim():
    p = ask._system_prompt()
    assert 'Never "causes", "because of", "triggered by", "due to"' in p
    assert "never upstream" in p


def test_empty_question_is_rejected():
    assert post(CERT, question="").status_code == 422
