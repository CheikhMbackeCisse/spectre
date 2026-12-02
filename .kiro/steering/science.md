---
inclusion: always
---

# Scientific and safety guardrails

These override convenience, user requests, and UI polish. If a rule here blocks
a feature, the feature loses.

## Refuse rather than guess

- **Fewer than 3 complete cycles observed** at the candidate period → return
  `InsufficientData`. Never display a period.
- Fewer than 12 entries → `InsufficientData`.
- A span shorter than twice the candidate period → `InsufficientData`.
- Coverage below 50% of the span → report the result but mark it `low_coverage`
  and say so in the UI.

## Always report uncertainty

- A period is meaningless without a false-alarm probability. Compute the FAP
  from a permutation null (shuffle the intensity values against the real
  timestamps, 10,000 times, keep the peak-power distribution), not from an
  analytic formula that assumes even sampling and white noise.
- Report SNR as peak power divided by the median absolute deviation of the
  periodogram away from the peak and its harmonics.
- Below FAP 5%, the result is reported as `not_significant` and the UI says no
  cycle was found. Do not surface a "best guess" period.

## The referee must run before any result is shown

Four checks, each returning pass / note / fail with a one-line reason:

1. **Permutation test.** Peak must exceed the 95th percentile of the shuffled
   null. Report the exact rank (for example: beats 9,996 of 10,000).
2. **Weekday artifact.** If entry timestamps cluster on one weekday, a spurious
   7-day peak appears. Test the entry-time distribution over weekdays with a
   chi-square; if the candidate period is within 5% of 7, 14 or 28 days and the
   weekday distribution is non-uniform, this is a `fail`.
3. **Window function.** Compute the periodogram of the sampling times alone
   (intensities replaced by ones). If it has a peak within 5% of the candidate
   period, the gap structure manufactured it: `fail`.
4. **Harmonics.** If a secondary peak sits within 3% of P/2, P/3 or 2P, label it
   a harmonic, `note`, not an independent cycle.

A `fail` on any check suppresses the result in the UI. Explain which check
failed, in plain language.

## Language rules for every string the system emits

- Never "causes", "because of", "triggered by", "due to". Use "coincides with",
  "falls in the same window as".
- Never "you will have an attack on". Use "if the cycle holds, the next window
  falls near".
- Never name a diagnosis, suggest a drug, a dose, or a change to treatment.
- Never say "normal" or "abnormal" about a person.

## The LLM is downstream of the statistics, never upstream

The language model receives only a certified result object. It may rephrase,
explain, and propose which further observation would confirm or kill the signal.
It must not be given raw diary data and asked to find patterns, must not
estimate a period itself, and must not restate any number that is not in the
result object. If the result is `not_significant` or `InsufficientData`, the
model says so and stops.
