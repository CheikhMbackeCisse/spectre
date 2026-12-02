---
inclusion: always
---

# Scientific and safety guardrails

These override convenience, user requests, and UI polish. If a rule here blocks
a feature, the feature loses.

## Refuse to certify — never refuse to show

A result that is not yet significant is still information. An empty screen is
not. The system therefore always shows the evidence and how far it is from a
verdict; what it withholds is the *claim*.

A result carries one of five statuses:

| status | meaning | what the UI shows |
|---|---|---|
| `certified` | significant and referee-clean | the full finding, in signal colour |
| `provisional` | a candidate exists, not yet significant | the candidate in neutral grey, its current FAP, and the distance to a verdict |
| `building` | too little data to search meaningfully | the diary, the counters, and what is still needed |
| `not_significant` | enough data, no cycle found | the search, and the statement that no cycle is present at this confidence |
| `rejected` | significant but a referee check failed | the failing check and its reason, no period as a finding |

### Thresholds, and the distance to them

Every threshold below is a **chosen convention, not a validated standard**, and
the product says so wherever it shows one. A published diary-based method used
roughly 135 days to obtain at least three repetitions of cycles up to 45 days,
which shows the right threshold scales with the period being tested rather than
being one fixed number. Spectre therefore expresses them in repetitions of the
candidate period, declares them in the result object, and makes them
configurable.

Every result carries a `thresholds` list, each entry `{name, current, needed,
met}`:

- `entries` — at least 12
- `span` — at least twice the candidate period
- `cycles` — at least 3 complete cycles at the candidate period
- `significance` — FAP at or below 0.05

`provisional` and `building` results also carry `eta_days`: at the user's
observed logging rate, how many more days until the unmet thresholds are met.
Compute it from the mean inter-entry interval over the last 60 days; if the rate
is too low to ever reach the threshold, return `null` and say logging is too
sparse rather than quoting a date.

### How a non-certified result must be worded

- Say what is true now and what is missing, in that order: "No cycle is
  confirmed yet. A 26-day candidate is forming, but at 1 chance in 8 of being
  coincidence it is not yet above the bar. About 6 more weeks of logging at your
  current rate would settle it."
- A provisional candidate is never rendered in the signal colour, never put in
  the headline figure, and never used to project a window or a calendar.
- Never imply the candidate will be confirmed.

## The null must preserve the observation calendar

Whatever is permuted, the **timestamps are never touched**. The null asks: given
exactly when this person logged, how often does a peak this strong appear by
chance? A null that moves the observation times answers a different question and
hides precisely the gap-driven artefacts we are hunting.

- `intensity_series`: shuffle the intensity values against the untouched
  timestamps.
- `event_times`: there are no values to shuffle. Shuffle the **inter-event
  intervals**, keeping the first event time and the total count. This preserves
  the span, the number of events and the interval distribution while destroying
  any alignment to a particular period. A rate-matched Poisson null is an
  acceptable alternative and must be named in the result if used.

A test SHALL assert that the null preserves span, event count, and — for
intensity series — the exact timestamp vector.

## The method is chosen before the data is searched

The primary statistic is fixed by the diary's shape alone, decided at ingestion,
before any period is tested. The system SHALL NOT choose between Lomb-Scargle
and the circular statistic by comparing their results, their peaks or their
p-values. Selecting the better-looking of two analyses is a hidden multiple
comparison that no permutation over periods can repair. The secondary statistic
is computed and displayed for inspection only; it never determines status.

## What the false-alarm probability is, and is not

FAP is the probability of seeing a peak this strong **under the null model we
tested**, given this diary's exact sampling times and the period range we
searched. It is not the probability that a cycle is real in this person, and no
string in the product may imply that it is. Every result carries the null it was
tested against and the period range searched, in words.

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
5. **Stability (exploratory).** Re-run the search on 10 jackknife subsets, each
   dropping a random 10% of entries, and on the series with timestamps jittered
   by up to one day. If the recovered period moves by more than 5% in more than
   2 of the 12 runs, verdict is `fail`.
   These cut-offs are not calibrated. Label this check `exploratory` in the UI
   and in the write-up until the injection-recovery suite has been used to tune
   them against synthetic series with and without a true cycle, Sunday-logging
   bias, gaps and imprecise dates. Do not present uncalibrated thresholds as
   evidence of robustness.

The permutation null takes the **maximum** of whichever statistic is primary
for this diary over the whole trial grid in each shuffle — Lomb-Scargle power
for intensity series, the Rayleigh statistic for event-only diaries. That is what controls the look-elsewhere effect across 2400 trial
periods, and the referee must say so in its permutation detail line, naming the
period range searched. It controls the multiplicity of the search; it does not
repair an inadequate null model, sampling artefacts or missing data, and the
referee's other checks exist for those.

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
