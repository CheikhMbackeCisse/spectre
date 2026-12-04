# Spectre

Spectre finds the hidden cycle in a symptom diary, using the signal-processing workflow astronomers use to detect planets they cannot see.

## The problem

Many chronic conditions recur in multi-day cycles rather than at random. The evidence for those cycles came from implanted devices worn by a small number of patients: invasive, expensive and out of reach for almost everyone. Anyone, on the other hand, can keep a diary. Spectre asks whether a plain symptom diary carries enough signal to reveal the same kind of rhythm, and says so plainly when it does not.

## Why astronomy

A diary is unevenly sampled: days are skipped, weeks are missed. Lomb-Scargle periodograms were built by astronomers to read exactly that kind of series, which a standard Fourier transform cannot handle.

Some diaries record only events (a seizure on this date, an attack on that one) with no intensity. Dated events are directional data: a date is a position on a circle of candidate length. For those diaries Spectre uses the circular synchronisation index with a Rayleigh test instead of a periodogram.

What Spectre borrows from astronomy is the workflow:

- a periodogram over a range of trial periods
- a permutation-based false-alarm probability
- a window-function check, to see whether the gaps in the diary could create the peak
- phase folding, to show every entry by its position in the cycle
- injection-recovery validation: plant a known cycle in a diary of the same shape, and check that the pipeline finds it

## What already exists

Diary-based cycle detection is established; the Seer app already forecasts seizure risk from a seizure diary. Spectre differs by exposing its null hypothesis, its checks and its refusals: it reports the evidence, the test it ran, the ways it tried to break its own result, and an explicit refusal when the data cannot answer.

Spectre measures when things recur. It does not diagnose, explain why, or recommend treatment.

## Known limitations

- **Event-only diaries cannot tell "nothing happened" from "nothing was logged".**
  A diary of dated events has no rows for the other days, so a day with no
  symptom and a day nobody logged look the same. The weekday check tests
  whether entries cluster on particular weekdays. In an event-only diary a
  genuine weekly rhythm produces exactly that clustering, so the check may
  reject a real cycle near 3.5, 7, 14 or 28 days as a logging habit.
- **The SNR is an internal score, not a conventional signal-to-noise ratio.**
  It is the peak power divided by the median absolute deviation of the
  periodogram away from the peak and its harmonics. On a clean diary the
  off-peak spread is close to zero and the score becomes very large (375 on
  the strongest demo diary). Use it to compare diaries analysed by Spectre,
  not as a physical quantity.
- **The stability check is exploratory.** Its thresholds (a period shift above
  5% in more than 2 of 12 jackknife and jitter runs) are not calibrated. It is
  labelled exploratory in the result and on the page.
- **The Box Least Squares result is for inspection only.** It uses a fixed grid
  of box durations, 0.5 to 15 days, each trial period using the durations up to
  half its length. It is reported as a secondary view, never decides the
  status, and is not run on event-only diaries, where every intensity is 1.
- **All validation so far uses synthetic diaries.** The injection-recovery suite
  and the four demo diaries plant clean box-shaped bursts in generated data.
  That shows how the software behaves. It says nothing about clinical
  performance on real diaries.

## Built with Kiro

Spectre was built with Kiro, spec-first. The configuration is in `.kiro/` and
is committed with the code.

**Steering as scientific guardrails.** Four always-included steering files sit
in `.kiro/steering/`. `science.md` encodes refusals rather than preferences. No
period is certified below three complete observed cycles (`MIN_CYCLES = 3`).
The false-alarm probability comes from a permutation null and never from an
analytic formula, because analytic formulas assume even sampling and a diary
has none. The permutation preserves the observation calendar exactly: for
intensity diaries it shuffles values against untouched timestamps, for
event-only diaries it shuffles inter-event intervals. The primary statistic is
fixed by the diary's shape before any period is searched, so the system cannot
pick the better-looking of two analyses. Words like "causes" and "triggered by"
are forbidden in any string the product emits. Those rules were in context at
every step, so they shaped the code at every step.

**Specs as the unit of work.** Two specs in `.kiro/specs/`, written in EARS
form, twenty-two tasks between them. The web-app spec was executed task by
task from the spec panel, one commit per task. The engine spec was driven in
larger batches, so its history is coarser.

**A hook that gates the science.** `.kiro/hooks/injection-recovery.kiro.hook`
fires on every edit under `engine/` and `mcp_server/` and re-runs the
injection-recovery suite: known periods are planted in synthetic diaries at
three noise levels and three gap patterns. If recovery falls below 90% or false
positives exceed 5%, the hook instructs the agent to stop, report which periods
were missed, and propose the smallest fix. It explicitly forbids weakening a
threshold to make the suite pass. This is how astronomers validate a detection
pipeline, turned into continuous integration.

It earned its place. The suite surfaced a real defect: a 21-day cycle in a diary logged three days a week was being certified
at 3.0 days, because the weekly sampling alias beat the true peak
(1/21 + 2/7 = 1/3). The window-function check now tests the aliases
|1/P ± k/7| when weekday logging is non-uniform; see `_weekly_alias` in
`engine/referee.py`. Those cases are now rejected.

**Specs corrected by what the code found.** The test grid required a 7-day
cycle to be recovered from a diary logged on three fixed weekdays, while
another requirement obliged the weekday check to reject exactly that case. The
spec contradicted itself. Those cells became an explicit expected-rejection
test and requirement 8.2 was rewritten. The specs here are the ones the code
was built against, not an aspirational document.

**MCP.** `.kiro/settings/mcp.json` registers `spectre-observatory`, a local MCP
server exposing `detrend`, `periodogram`, `fold` and `inject_recover`, so the
pipeline can be driven from inside the IDE without a UI.

**Where it stands.** 89 tests pass. The injection-recovery suite recovers
47 of 51 planted cycles (92.2%) and holds false positives at 2 of 60 (3.3%),
with no threshold loosened to get there.

**Disclosure.** The research, the written specs and steering files, and the UI
mockup in `ui-reference.html` were prepared with Claude before Kiro started.
Kiro wrote the application: the engine, the referee, the MCP server, the API
and the interface.
