# Web app — design

## Structure

    web/index.html     the reference markup, unchanged in structure
    web/app.js         fetch, state, render, chart drawing (already written in the reference)
    web/styles.css     the reference CSS, extracted from the <style> block

One global state object: `{ view, result, cohort, asking }`. Render is a single
`render(state)` that rewrites the dynamic nodes. No framework, no virtual DOM,
no router — the view switch is a `hidden` attribute toggle, as in the reference.

## Wiring the charts

The reference already draws all five visuals from an `entries` array and a few
constants. Replace those constants with fields from `Result`:

| reference constant | becomes |
|---|---|
| `PERIOD = 26.4` | `result.period_days` |
| `PHASE`, `HALF` | derived from `result.window` |
| `entries[]` | `result.phase` zipped with the diary intensities |
| periodogram synthetic curve | `result.power_curve` from `/analyse` |
| cohort rows | `/cohort` response |

Nothing else in the drawing code changes. The hover tooltips, the hatch
pattern, the sequential calendar ramp and the gauge all keep working.

## States

Four render states, all designed before they are needed: `certified`,
`not_significant`, `insufficient_data`, `rejected`. Each replaces the header
strip's contents and shows or hides charts per the requirements. Build the empty
and refused states at the same time as the happy path, not after — a demo that
only has a happy path looks like a demo.

## The Ask endpoint

`POST /ask {question, result}` → `{answer}`. The server prompt embeds
`steering/science.md`'s language rules verbatim and passes the serialised
`Result`. The raw diary is never sent. If `result.status != "certified"`, the
prompt instructs the model to open with the limitation.
