---
inclusion: always
---

# Stack and conventions

## Stack — deliberately small

- Python 3.11. `numpy`, `astropy` (BoxLeastSquares, LombScargle), `pandas`.
- `fastapi` + `uvicorn` for the HTTP layer. `pydantic` models for every payload.
- Frontend: **plain HTML, CSS and vanilla JS. No framework, no build step.**
  The approved mockup at `ui-reference.html` is the design; adapt it, do not
  redesign it.
- `pytest` for tests. `mcp` (Python SDK) for the MCP server.

Rationale: every dependency here is already mature. The only code worth writing
is the glue and the referee. Do not add a framework, a database, an ORM, a
bundler, Docker, or an auth system. Data lives in CSV and JSON on disk.

## Layout

    spectre/
      engine/      ingest.py detrend.py search.py fold.py significance.py referee.py
      api/         app.py models.py
      mcp_server/  server.py
      web/         index.html app.js styles.css
      data/        samples/*.csv  synthetic/
      tests/

## Conventions

- Every engine function is pure: data in, dataclass out. No I/O inside `engine/`.
- Every returned result object carries `n_entries`, `span_days`, `n_cycles`,
  `fap`, `snr`, `method`, `referee` — never a bare number.
- Type hints everywhere. Docstrings state units (days, not "time").
- Errors are explicit values, not exceptions, when the cause is insufficient
  data: return `InsufficientData(reason=...)`.
