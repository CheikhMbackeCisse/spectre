"""server.py - the ``spectre-observatory`` MCP server.

Four JSON tools over the signal engine so an agent can drive the pipeline:
``detrend``, ``periodogram``, ``fold`` and ``inject_recover``.

Run directly (stdio transport)::

    python path/to/spectre/mcp_server/server.py

All periods are in days. Tools return plain dicts; a bad input yields
``{"error": ...}`` rather than an exception.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# Make ``engine`` and ``data`` importable whatever the working directory is.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import numpy as np  # noqa: E402

from data.synthetic.generator import make_diary  # noqa: E402
from engine.detrend import detrend as _detrend  # noqa: E402
from engine.fold import fold as _fold  # noqa: E402
from engine.ingest import load_csv  # noqa: E402
from engine.pipeline import DETREND_WINDOW_DAYS, analyse  # noqa: E402
from engine.search import search as _search  # noqa: E402

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

mcp = _Server("spectre-observatory")

GAP_PATTERNS = ("none", "one_long_gap", "weekday_biased")
RECOVERY_TOLERANCE = 0.03       # fraction of the injected period
INJECT_SPAN_DAYS = 240
INJECT_SHUFFLES = 1_000         # per trial; the full suite uses 10,000
MAX_TRIALS = 50


def _list(a: np.ndarray, digits: int = 6) -> list[float]:
    return [round(float(x), digits) for x in a]


def _counters(d) -> dict:
    return {
        "n_entries": d.n_entries,
        "span_days": round(float(d.span_days), 3),
        "coverage": round(float(d.coverage), 3),
        "diary_type": d.diary_type,
        "rejected": list(d.rejected),
    }


def _load(csv_path: str):
    p = Path(csv_path)
    if not p.is_file():
        raise ValueError(f"file not found: {csv_path}")
    return load_csv(p)


@mcp.tool()
def detrend(csv_path: str, window_days: float = DETREND_WINDOW_DAYS) -> dict:
    """Remove slow drift from a diary with a moving median (no interpolation).

    Args:
        csv_path: path to a diary CSV (date, optional intensity).
        window_days: median window in days.
    """
    try:
        if window_days <= 0:
            raise ValueError("window_days must be positive")
        d = _load(csv_path)
        out = _detrend(d, window_days)
        return {
            **_counters(d),
            "window_days": window_days,
            "t": _list(out.t),
            "y": _list(out.y),
        }
    except Exception as e:  # noqa: BLE001 - tool boundary
        return {"error": str(e)}


@mcp.tool()
def periodogram(
    csv_path: str, min_period: float = 3.0, max_period: float = 80.0
) -> dict:
    """Search a diary for periodicity over a range of trial periods (days).

    Returns the peak period and the power curves of the primary and secondary
    methods. A peak here is not a finding: significance is decided by
    the full pipeline, not by this tool.

    Args:
        csv_path: path to a diary CSV.
        min_period: shortest trial period in days (grid starts at 3).
        max_period: longest trial period in days (grid ends at 80).
    """
    try:
        if not 0 < min_period < max_period:
            raise ValueError("need 0 < min_period < max_period")
        d = _load(csv_path)
        sr = _search(d)
        mask = (sr.periods >= min_period) & (sr.periods <= max_period)
        if not mask.any():
            raise ValueError("no trial periods inside the requested range")
        p = sr.periods[mask]
        prim = sr.primary_powers[mask]
        # BLS is skipped for an event-only diary (every intensity is 1).
        sec = None if sr.secondary_powers is None else sr.secondary_powers[mask]
        return {
            **_counters(d),
            "method": sr.method,
            "peak_period_days": round(float(p[np.argmax(prim)]), 4),
            "secondary_peak_period_days": (
                None if sec is None else round(float(p[np.argmax(sec)]), 4)
            ),
            "secondary_label": "secondary_intensity_weighted",
            "periods": _list(p, 4),
            "primary_power": _list(prim),
            "secondary_power": None if sec is None else _list(sec),
        }
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


@mcp.tool()
def fold(csv_path: str, period: float) -> dict:
    """Fold a diary on a given period (days) and report the best phase window.

    Folding on a period you chose is a view of the data, not a detection.

    Args:
        csv_path: path to a diary CSV.
        period: folding period in days.
    """
    try:
        if period <= 0:
            raise ValueError("period must be positive")
        d = _load(csv_path)
        r = _fold(d, period)
        return {
            **_counters(d),
            "period_days": period,
            "phase": _list(r.phase),
            # None when the folded profile is flat; start > end means it wraps.
            "window": (
                None if r.window is None
                else [round(float(r.window[0]), 4), round(float(r.window[1]), 4)]
            ),
            "in_window": int(r.in_window),
        }
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


@mcp.tool()
def inject_recover(
    period: float, noise: float, gap_pattern: str = "none", n_trials: int = 5
) -> dict:
    """Inject a known period into synthetic diaries and test whether it is recovered.

    Each trial builds a 240-day synthetic diary with a different seed, runs the
    full pipeline, and counts the trial as recovered when the reported period
    (certified period, or provisional candidate) is within 3% of the injected
    one. Trials the pipeline refuses to call (rejected, not_significant,
    building) count as not recovered.

    Args:
        period: injected period in days.
        noise: Gaussian noise SD on the 0-10 intensity scale.
        gap_pattern: none | one_long_gap | weekday_biased.
        n_trials: number of seeds to try (1-50).
    """
    try:
        if period <= 0 or noise < 0:
            raise ValueError("period must be positive and noise non-negative")
        if gap_pattern not in GAP_PATTERNS:
            raise ValueError(f"gap_pattern must be one of {GAP_PATTERNS}")
        if not 1 <= n_trials <= MAX_TRIALS:
            raise ValueError(f"n_trials must be between 1 and {MAX_TRIALS}")

        trials = []
        with tempfile.TemporaryDirectory() as tmp:
            csv = Path(tmp) / "diary.csv"
            for seed in range(n_trials):
                make_diary(period, noise, gap_pattern, INJECT_SPAN_DAYS, seed).to_csv(
                    csv, index=False
                )
                r = analyse(csv, n_shuffles=INJECT_SHUFFLES, rng_seed=seed)
                found = r.period_days if r.period_days is not None else r.candidate_period_days
                ok = found is not None and abs(found - period) / period <= RECOVERY_TOLERANCE
                trials.append({
                    "seed": seed,
                    "status": r.status,
                    "recovered_period_days": None if found is None else round(float(found), 3),
                    "recovered": bool(ok),
                    "fap": r.fap,
                })
        n_ok = sum(t["recovered"] for t in trials)
        return {
            "injected_period_days": period,
            "noise": noise,
            "gap_pattern": gap_pattern,
            "span_days": INJECT_SPAN_DAYS,
            "n_trials": n_trials,
            "tolerance": RECOVERY_TOLERANCE,
            "n_shuffles_per_trial": INJECT_SHUFFLES,
            "recovery_rate": round(n_ok / n_trials, 3),
            "recovered_periods": [t["recovered_period_days"] for t in trials],
            "trials": trials,
        }
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
