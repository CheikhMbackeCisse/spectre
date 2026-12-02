# Signal engine — requirements

The engine recovers periodicity from a sparse, unevenly sampled symptom diary
and certifies or rejects what it finds. It is pure computation: no I/O, no
network, no UI.

## Requirement 1 — Ingest a diary

**User story:** As a patient, I want to load my diary from a plain CSV, so that
I do not have to re-enter months of records.

### Acceptance criteria
1. WHEN a CSV with columns `date` and `intensity` is loaded THEN the system
   SHALL return a `Diary` with timestamps in days since the first entry and
   intensities as floats.
2. WHEN `intensity` is absent THEN the system SHALL treat every row as a
   unit-intensity event, so that a diary of attack dates alone is valid input.
3. IF a date is unparseable or duplicated THEN the system SHALL drop the row and
   record it in `Diary.rejected`, and SHALL NOT raise.
4. WHEN the diary is loaded THEN the system SHALL compute `n_entries`,
   `span_days`, and `coverage` (fraction of weeks in the span containing at
   least one entry).

## Requirement 2 — Refuse insufficient data

**User story:** As a clinician, I want the tool to stay silent when the data
cannot support a conclusion, so that I am never shown a number I should not
trust.

### Acceptance criteria
1. IF `n_entries` is below 12 THEN the system SHALL return `InsufficientData`
   with reason `too_few_entries`.
2. IF the span is shorter than twice the shortest trial period THEN the system
   SHALL return `InsufficientData` with reason `span_too_short`.
3. IF fewer than 3 complete cycles of the recovered period fit inside the span
   THEN the system SHALL return `InsufficientData` with reason `too_few_cycles`.
4. WHEN `InsufficientData` is returned THEN the system SHALL NOT include any
   candidate period in the result.

## Requirement 3 — Remove slow drift

**User story:** As a user whose condition got gradually worse over the year, I
want the long-term trend removed, so that it does not swamp the cycle.

### Acceptance criteria
1. WHEN detrending runs THEN the system SHALL subtract a moving median whose
   window is at least three times the longest trial period.
2. WHEN detrending runs THEN the system SHALL keep the original series on the
   result so the UI can plot the diary as recorded.

## Requirement 4 — Search every period

**User story:** As a patient, I want every plausible rhythm tested, so that a
cycle is not missed because nobody thought to look for it.

### Acceptance criteria
1. WHEN a search runs THEN the system SHALL evaluate trial periods from 3 to 80
   days on a log-spaced grid of at least 2000 points.
2. WHEN the events are box-shaped THEN the system SHALL use Box Least Squares as
   the primary statistic, because an attack switches on and off rather than
   varying sinusoidally.
3. WHEN the search runs THEN the system SHALL also compute a Lomb-Scargle
   periodogram as a cross-check and SHALL record both peak periods.
4. IF the two methods disagree by more than 5% THEN the system SHALL mark the
   result `methods_disagree` and SHALL report both.
5. The system SHALL NOT resample, interpolate or bin the series onto a regular
   grid at any point. Uneven sampling is handled by the method, not removed.

## Requirement 5 — Establish significance empirically

**User story:** As a clinician, I want to know how often a diary like this one
would produce such a peak by chance.

### Acceptance criteria
1. WHEN significance is computed THEN the system SHALL build a null
   distribution by shuffling intensities against the real timestamps 10,000
   times and recording the peak power of each shuffle.
2. WHEN significance is computed THEN the system SHALL report `fap` as the
   fraction of shuffles whose peak power equals or exceeds the observed peak.
3. The system SHALL NOT use an analytic false-alarm formula, because those
   assume even sampling and white noise and neither holds here.
4. IF `fap` exceeds 0.05 THEN the system SHALL return a result with status
   `not_significant` and SHALL NOT present the candidate period as a finding.

## Requirement 6 — Fold on the recovered period

**User story:** As a patient, I want to see my scattered entries line up, so
that I can judge the result with my own eyes.

### Acceptance criteria
1. WHEN a period is certified THEN the system SHALL return each entry's phase
   in `[0, 1)` at that period.
2. WHEN folding runs THEN the system SHALL return the window bounds as the
   contiguous phase interval containing the highest binned mean intensity, and
   the count of entries falling inside it.

## Requirement 7 — The referee

**User story:** As a sceptical reader, I want something whose only job is to
destroy the finding, so that what survives is worth reading.

### Acceptance criteria
1. WHEN any result is produced THEN the referee SHALL run all four checks and
   the result SHALL carry their verdicts before it may be returned.
2. The referee SHALL run a permutation check and report the observed rank.
3. The referee SHALL run a weekday-artifact check and SHALL fail the result IF
   entry timestamps are non-uniform across weekdays AND the candidate period is
   within 5% of 7, 14 or 28 days.
4. The referee SHALL compute the periodogram of the sampling times alone and
   SHALL fail the result IF that window function peaks within 5% of the
   candidate period.
5. WHEN a secondary peak lies within 3% of P/2, P/3 or 2P THEN the referee SHALL
   label it a harmonic with verdict `note`, never as an independent cycle.
6. IF any check fails THEN the result status SHALL be `rejected` and SHALL carry
   the failing check's plain-language reason.

## Requirement 8 — Validate the pipeline against known truth

**User story:** As the author, I want proof the engine finds periods that are
really there and does not invent ones that are not.

### Acceptance criteria
1. The repository SHALL contain a synthetic generator producing diaries with an
   injected period, a chosen noise level and a chosen gap pattern.
2. WHEN the injection-recovery suite runs THEN it SHALL inject 7, 13, 15, 21,
   26.4 and 31 days at three noise levels and three gap patterns, and SHALL
   assert recovery within 3% for at least 90% of cases.
3. WHEN the suite runs on pure-noise diaries THEN the false-positive rate SHALL
   be at or below 5%.
