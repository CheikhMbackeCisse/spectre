# Signal engine — tasks

Execute in order. Each task is independently testable. Stop and report if a
task's test cannot be made to pass without weakening it.

- [ ] 1. Project skeleton: `spectre/` package, `pyproject.toml` pinning numpy,
      astropy, pandas, fastapi, uvicorn, pydantic, pytest, mcp. Nothing else.
- [ ] 2. `engine/ingest.py` with the `Diary` dataclass and `load_csv`.
      Tests: happy path, missing intensity column, bad dates, duplicate dates,
      counter arithmetic.
- [ ] 3. `data/synthetic/generator.py`: `make_diary(period, noise, gap_pattern,
      span_days, seed) -> DataFrame` with box-shaped bursts at the injected
      phase. Gap patterns: `none`, `one_long_gap`, `weekday_biased`.
- [ ] 4. `engine/detrend.py` plus tests on a synthetic series with a known
      linear drift: the drift is removed, the injected cycle survives.
- [ ] 5. `engine/search.py`: BLS primary, Lomb-Scargle cross-check, log grid,
      no resampling. Test: a clean injected 26.4-day diary is recovered within
      1%.
- [ ] 6. `engine/significance.py`: permutation null, FAP, SNR. Tests: a pure
      noise diary gives FAP above 0.05; the injected diary gives FAP below 0.01.
      Keep 10,000 shuffles under roughly 20 seconds.
- [ ] 7. `engine/fold.py` plus a test that the recovered window contains the
      injected phase.
- [ ] 8. `engine/referee.py`: all four checks. Tests, one per check, each built
      from a synthetic diary designed to trip exactly that check — in
      particular a `weekday_biased` diary must fail the weekday check, and a
      `one_long_gap` diary whose only peak comes from the gap must fail the
      window-function check.
- [x] 9. `engine/pipeline.py`: `analyse(csv_path) -> Result`, wiring ingest →
      detrend → search → significance → fold → referee, applying every refusal
      rule from `steering/science.md` in order.
- [x] 9b. Status and thresholds: implement the five statuses, the `thresholds`
      list and `eta_days`. Tests: a 6-entry diary is `building`; a 20-entry
      diary with a weak candidate is `provisional` with `period_days` null and
      a non-null `eta_days`; a sparse diary returns `logging_too_sparse`.
- [x] 10. `tests/test_injection_recovery.py`: the full grid from requirement 8.
      This is the suite the hook runs.
- [ ] 11. `mcp_server/server.py`: the four MCP tools over `pipeline.analyse` and
      the generator. Register it in `.kiro/settings/mcp.json` and call
      `inject_recover` from Kiro chat once to confirm the round trip.
- [ ] 12. `api/app.py`: `POST /analyse` (multipart CSV → Result as JSON),
      `GET /sample/{id}` serving the bundled demo diaries. Pydantic models
      mirror the dataclasses exactly.

- [ ] 13. Demo fixtures, built last and filmed first:
      `data/samples/false_weekly.csv` — a diary whose only peak is a weekday
      logging habit, which the referee must reject on camera; and
      `data/samples/injected_26d.csv` — a synthetic diary with a known 26-day
      cycle over 240 days, recovered with its limits shown. Both labelled in
      the UI as synthetic demonstration data; and `data/samples/no_cycle.csv` —
      a diary with no injected cycle at all, which must come back
      `not_significant`. Film all three in that order. A tool that only ever
      shows a success looks like a tool that always finds something.
