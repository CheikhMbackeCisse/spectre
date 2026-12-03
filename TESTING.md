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

```ash
pytest -m slow
```

## What you should see

`pytest -q` collects the tests under `tests/` and finishes with a line such as `NN passed in X.XXs`. Any `failed` or `error` in that line is a bug; please report it with the full output.

The suite covers ingestion, detrending, the period search, phase folding, significance and the referee checks. It uses synthetic diaries with a known planted cycle, so it needs no network access and no data downloads.

## The three demo diaries

<!-- TODO: fill in when task 13 lands: file paths, what each diary contains,
     how to run Spectre on it, and the result a judge should expect to see. -->

_To be added._