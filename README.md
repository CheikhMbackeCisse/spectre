# Spectre

Finds the hidden cycle in a symptom diary, using the signal-processing pipeline astronomers use to detect exoplanets.

## The problem

Many chronic conditions recur in multi-day cycles rather than at random. But the evidence for those cycles came from implanted devices worn by a few dozen patients — expensive, invasive, and out of reach for almost everyone. Anyone, on the other hand, can keep a diary. Spectre asks whether a plain symptom diary carries enough signal to reveal the same kind of hidden rhythm.

## Why astronomy

Diaries are messy: entries are skipped, days are missed, and the samples are unevenly spaced. Lomb-Scargle periodograms were built by astronomers to read exactly that kind of unevenly sampled series, which a standard Fourier transform cannot handle. And Box Least Squares was designed to find box-shaped events — a planet dimming its star for a few hours, then nothing. A symptom attack has the same shape: it is a box, not a sine wave.

## Status

The application is under construction. Nothing here is finished yet.

## Built with Kiro

<!-- TODO: describe how Kiro specs, steering, hooks and MCP were used to build Spectre. -->
