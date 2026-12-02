---
inclusion: always
---

# Spectre — product truth

Spectre recovers hidden periodicity in self-reported symptom diaries using the
signal-processing pipeline astronomers use to find planets they cannot see.

## The problem, in one paragraph

Many chronic conditions recur in multi-day cycles. In epilepsy, chronic
intracranial recordings have shown subject-specific cycles, most often 20–30
days, stable for up to ten years, in men and women alike; seizures cluster on
the rising phase. Cluster headache shows a circadian pattern in roughly 70% of
patients. Migraine shows circadian and monthly rhythmicity. Knowing the cycle
changes treatment: preventive medication concentrated on the vulnerable days
reduces attack days without daily dosing.

## What already exists — state this honestly, always

Diary-based cycle detection is not new and must never be claimed as new.
The Seer app (Seer Medical, Australia) is a free, publicly available mobile app
that detects multiday cycles from a seizure diary and shows a risk forecast.
Published work establishes that cycles found in diaries match those found by
intracranial EEG with good accuracy, and that under-reporting degrades that
accuracy. Do not quote Seer's funding, regulatory class or any "world first"
claim: none of it is needed, and none of it is evidence of clinical efficacy.

Spectre's claim is narrower and defensible: **it shows its work and it
abstains.** Never claim to be the first at anything — that primacy is not
established and cannot be checked in the time available.

The field's own reviews say cycles are described with circular statistics and
frequency analysis in a way that is technically complex, that this is a barrier
between data scientists and clinicians, and that it remains undetermined at
what strength a cycle is clinically relevant. Existing tools output a risk
level you must trust. Spectre outputs the evidence, the null hypothesis it
tested, the checks it ran to try to destroy its own finding, and an explicit
refusal when the data cannot answer.

Two further differences, stated as differences and not as breakthroughs:
Spectre is condition-agnostic — any dated diary with optional intensity, not
epilepsy alone — and it is open source.

## Why ordinary tools fail here, and astronomy's do not

1. Health apps average by week or month. An average destroys the cycle.
2. Diaries have gaps. A single missing point makes a series unevenly sampled,
   and classical Fourier analysis cannot read unevenly sampled data.
   Lomb-Scargle was designed in 1976–1982 for exactly this, because the sky is
   clouded over half the time.
3. An attack is a box, not a sine wave: it switches on and off. Box Least
   Squares was built for box-shaped dips — planetary transits. Sinusoid-fitting
   methods mis-estimate box-shaped events.

The chimera: a transit-photometry pipeline, a symptom diary, and an LLM that is
only allowed to speak about signals the pipeline certified.

## Two audiences, two views

- **Patient view** — one target. Is there a cycle, how sure are we, where am I
  in it now, when is the next window.
- **Clinic view** — a cohort table sorted by signal strength. Which of my 42
  patients have an exploitable cycle, which have a window in the next fortnight,
  which need more diary data.

## Non-negotiable product rules

- Spectre never diagnoses, never names a condition it was not told, never
  recommends or changes treatment, never infers cause.
- A period is never displayed without its false-alarm probability, its
  signal-to-noise ratio, and the number of entries behind it.
- Forward projection is labelled a hypothesis, never a forecast. The literature
  is actively contested on whether projecting multiday cycles beats a simple
  long-run average.
- No result is shown until the referee has run.
