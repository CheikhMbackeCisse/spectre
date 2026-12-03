"""ask.py - the Ask bar's backend: ``POST /ask {question, result} -> {answer}``.

Rules that shape this module (``.kiro/steering/science.md``):

* The model receives the serialised ``Result`` only. ``AskResult`` has no field
  for the diary (``t``, ``y``) or the fold (``phase``); pydantic drops them if a
  client sends them anyway.
* The model is downstream of the statistics. It is called only for a
  ``certified`` result. For every other status the answer is a fixed statement
  of the limitation and the model is not called.
* Without ``ANTHROPIC_API_KEY`` in the environment, or if the call fails or the
  reply breaks a language rule, the answer is a deterministic summary built from
  the result fields. It is labelled ``source: "offline"`` so the page can say so.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from pydantic import BaseModel, Field

from api.models import RefereeCheckModel, ThresholdModel

SCIENCE_MD = Path(__file__).resolve().parent.parent / ".kiro" / "steering" / "science.md"
RULES_HEADING = "## Language rules for every string the system emits"
MODEL_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-3-5-haiku-latest"

# Words the language rules forbid. A model reply containing one is discarded.
FORBIDDEN = re.compile(
    r"\b(causes?|caused|because of|triggered by|due to|abnormal|normal)\b", re.I
)


class AskResult(BaseModel):
    """The serialised ``Result`` as the Ask bar sends it: no diary, no fold."""

    status: str
    period_days: float | None = None
    candidate_period_days: float | None = None
    thresholds: list[ThresholdModel] = []
    eta_days: float | None = None
    fap: float | None = None
    snr: float | None = None
    n_entries: int
    span_days: float
    n_cycles: float | None = None
    in_window: int | None = None
    method: str = ""
    referee: list[RefereeCheckModel] = []
    reason: str | None = None
    diary_type: str = ""
    coverage: float = 0.0
    null_model: str = ""
    period_range_days: tuple[float, float] | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    result: AskResult


class AskResponse(BaseModel):
    answer: str
    source: str            # "model" | "offline"
    fap: float | None      # the result this answer is talking about
    n_entries: int
    notice: str | None = None


# ── wording helpers ─────────────────────────────────────────────────────────
def _fap(f: float | None) -> str:
    if f is None:
        return "not measured"
    p = f * 100
    return "under 0.01%" if p < 0.01 else f"{p:.2f}%" if p < 1 else f"{p:.1f}%"


def _limitation(r: AskResult) -> str:
    """What is true now and what is missing, for every non-certified status."""
    if r.status == "not_significant":
        return (
            "No cycle was found at this confidence. The diary is long enough to "
            "test, and its strongest peak is no stronger than shuffled diaries "
            "with the same logging dates produce. There is no period to report."
        )
    if r.status == "rejected":
        return (
            "The referee rejected this result, so no period is shown as a "
            f"finding. {r.reason or ''}".strip()
        )
    head = (r.reason or "").strip()
    if r.status == "building" and head == "logging_too_sparse":
        head = "No cycle is confirmed yet. Logging is too sparse to estimate a date."
    eta = ""
    if r.eta_days is not None:
        eta = (
            f" At the logging rate of the last 60 days, about {round(r.eta_days)} "
            "more days of logging would let the test run. That does not mean a "
            "cycle will be found."
        )
    return head + eta


def _topic(question: str, r: AskResult) -> str:
    q = question.lower()
    if re.search(r"coincid|chance|sure|certain|reliab", q):
        return (
            f"On chance: the false-alarm probability is {_fap(r.fap)} against "
            f"{r.null_model or 'the null that was tested'}. That is the chance of "
            "a peak this strong under that null. It is not the chance that a "
            "cycle is real."
        )
    if re.search(r"confirm|rule out|kill|next|window", q):
        return (
            "What would settle it: more complete cycles of logging. If the "
            "cycle holds, new entries keep falling in the same window of the "
            "folded cycle. If the window drifts or empties, the cycle does not hold."
        )
    if re.search(r"doctor|clinician|tell|report", q):
        return (
            "For a clinician: this is a statement about when entries recur in a "
            "self-reported diary. It says nothing about why, and it is not a diagnosis."
        )
    return ""


def offline_summary(question: str, r: AskResult) -> str:
    """Deterministic answer built only from the result fields."""
    tail = f"False-alarm probability {_fap(r.fap)}, from {r.n_entries} entries."
    if r.status != "certified":
        return f"{_limitation(r)} {tail}".strip()
    passed = sum(c.verdict == "pass" for c in r.referee)
    notes = [c for c in r.referee if c.verdict == "note"]
    parts = [
        f"A cycle of {r.period_days:.1f} days was found.",
        f"{r.in_window} of {r.n_entries} entries fall inside one window of the folded cycle."
        if r.in_window is not None else "",
        f"Signal-to-noise {r.snr:.1f}." if r.snr is not None else "",
        f"The referee passed {passed} of {len(r.referee)} checks"
        + (f" and noted {len(notes)}." if notes else "."),
        _topic(question, r),
        "A recovered period is a timing pattern, not a cause.",
        tail,
    ]
    return " ".join(p for p in parts if p)


# ── model call ──────────────────────────────────────────────────────────────
def _rules() -> str:
    text = SCIENCE_MD.read_text(encoding="utf-8")
    i = text.index(RULES_HEADING)
    return text[i:]


def _system_prompt() -> str:
    return (
        "You explain one Spectre result to its owner. Use only the JSON result "
        "you are given. Do not estimate a period, do not restate any number that "
        "is not in the JSON, and do not look for patterns of your own. If the "
        "question cannot be answered from the result, say so. Reply in at most "
        "five sentences.\n\n" + _rules()
    )


def _call_model(question: str, r: AskResult, key: str) -> str:
    body = {
        "model": os.environ.get("SPECTRE_MODEL", DEFAULT_MODEL),
        "max_tokens": 400,
        "system": _system_prompt(),
        "messages": [{
            "role": "user",
            "content": f"Question: {question}\n\nResult:\n{r.model_dump_json()}",
        }],
    }
    req = urllib.request.Request(
        MODEL_URL, data=json.dumps(body).encode(), method="POST",
        headers={"content-type": "application/json", "x-api-key": key,
                 "anthropic-version": "2023-06-01"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    return "".join(b.get("text", "") for b in data.get("content", [])).strip()


def answer(req: AskRequest) -> AskResponse:
    r = req.result
    base = dict(fap=r.fap, n_entries=r.n_entries)
    if r.status != "certified":
        return AskResponse(answer=offline_summary(req.question, r), source="offline", **base)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return AskResponse(answer=offline_summary(req.question, r), source="offline",
                           notice="No model key is configured.", **base)
    try:
        text = _call_model(req.question, r, key)
        if not text:
            raise ValueError("empty reply")
        if FORBIDDEN.search(text):
            raise ValueError("reply broke a language rule")
        return AskResponse(answer=text, source="model", **base)
    except Exception as e:  # network, auth, rate limit, bad reply: never fail the page
        return AskResponse(answer=offline_summary(req.question, r), source="offline",
                           notice=f"The model could not be used ({e or type(e).__name__}).", **base)
