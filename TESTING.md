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

## The three demo diaries

<!-- TODO: fill in when task 13 lands: file paths, what each diary contains,
     how to run Spectre on it, and the result a judge should expect to see. -->

_To be added._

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