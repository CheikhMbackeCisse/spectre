# Testing

How to check that the engine works, starting from a clean machine.

## Requirements

- Python 3.11 or newer
- git

## Steps

```bash
git clone <repository-url> spectre
cd spectre
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

The default run is the fast suite. The injection-recovery validation is marked `slow` and takes about 10 minutes:

```bash
pytest -m slow
```

## What you should see

`pytest -q` collects the tests under `tests/` and finishes with a line such as `NN passed in X.XXs`. Any `failed` or `error` in that line is a bug; please report it with the full output.

The suite covers ingestion, detrending, the period search, phase folding, significance and the referee checks. It uses synthetic diaries with a known planted cycle, so it needs no network access and no data downloads.

## The four demo diaries

Four synthetic diaries ship with the project, in `data/samples/`. They are
synthetic by design: they demonstrate how the software behaves, not that it
works clinically. Each one lands in a different state, so the four possible
outcomes can be seen without uploading anything.

| File | What it contains | Expected result |
|---|---|---|
| `injected_26d.csv` | a planted 26-day cycle over 240 days | **certified**, period 26.0 d |
| `false_weekly.csv` | no real cycle, 58% of entries logged on Sundays | **rejected** by the weekday check |
| `no_cycle.csv` | noise only | **not_significant**, FAP 0.89 |
| `building_early.csv` | the first 40 days of `injected_26d` | **building**: a real cycle is there, but one repetition cannot distinguish it from coincidence |

Open `web/index.html` and pick each from the sample selector, or run them
through the API with `GET /sample/{id}`. `tests/test_samples.py` asserts these
four outcomes.

The order worth looking at is `false_weekly`, then `no_cycle`, then
`injected_26d`. A tool that only ever shows a success is a tool that always
finds something.

To regenerate them: `python -m data.synthetic.build_samples`.

## Try the web page: two routes

### Route 1: static demo (quick look, nothing to install)
Open `web/index.html` in a browser, by double-clicking it or from a static server. No Python and no backend are needed. The four sample diaries (strong 26-day cycle, too little data, noise only, weekly logging habit) and the clinic view load from pre-computed results in `web/data/`. Uploading your own CSV does not work on this route, and the Ask bar needs the API.

The files in `web/data/` are the engine's own output. To regenerate them after an engine change, run `python scripts/export_static.py` from the repository root (about two minutes, mostly the cohort).

### Route 2: local API (upload your own CSV)
```bash
pip install -e ".[dev]"
python -m api.app          # or, equivalently: uvicorn api.app:app
```
Run either command from the repository root. Then open http://127.0.0.1:8000/. The API serves the page, runs the engine live, and accepts a CSV through the upload box (`POST /analyse`). When the API is running the page uses it. When it is not reachable the page falls back to `web/data/`.