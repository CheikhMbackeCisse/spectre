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

## Status

The engine is built. The interface is being wired to it.

## Built with Kiro

<!-- TODO: describe how Kiro specs, steering, hooks and MCP were used to build Spectre. -->