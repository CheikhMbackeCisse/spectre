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
3. IF a date is unparseable, an intensity is missing, non-numeric or
   non-finite (NaN, inf), or an `intensity_series` date is duplicated THEN the
   system SHALL drop the row and record the reason in `Diary.rejected`, and
   SHALL NOT raise. In an `event_times` diary every row is an event, so several
   events on one date SHALL all be kept and counted.
4. WHEN the diary is loaded THEN the system SHALL compute `n_entries`,
   `span_days`, and `coverage` (fraction of Monday-to-Sunday calendar weeks in
   the span containing at least one entry).

## Requirement 2 — Report progress toward a verdict, never a blank page

**User story:** As a patient three weeks into logging, I want to see what my
data says so far and how much more is needed, so that I keep going instead of
facing an empty screen.

### Acceptance criteria
1. WHEN a diary is analysed THEN the system SHALL return exactly one status of
   `certified`, `provisional`, `building`, `not_significant` or `rejected`.
2. WHEN any threshold is unmet THEN the system SHALL return a `thresholds` list
   where each entry carries `name`, `current`, `needed` and `met`, covering
   entries (>= 12), span (>= twice the candidate period), cycles (>= 3) and
   significance (FAP <= 0.05).
3. IF a candidate period exists, FAP exceeds 0.05, AND at least 2 complete
   cycles of that candidate fit inside the span THEN the status SHALL be
   `provisional` and the candidate SHALL be returned in
   `candidate_period_days`, with `period_days` null, unless requirement 7.1
   suppresses it.
3c. IF fewer than 2 complete cycles of the candidate fit inside the span THEN
   the status SHALL be `building` and NO candidate period SHALL be returned at
   all, in any field. One repetition cannot distinguish a cycle from a
   coincidence.
4. IF there are fewer than 12 entries THEN the status SHALL be `building` and
   no candidate SHALL be returned.
5. WHEN the status is `provisional` or `building` THEN the system SHALL return
   `eta_days`, computed from the mean inter-entry interval over the last 60
   days, estimating when the unmet thresholds will be met.
6. IF the observed logging rate is too low to reach the thresholds within 365
   days THEN `eta_days` SHALL be null and `reason` SHALL be `logging_too_sparse`.
7. The system SHALL NOT place a `provisional` candidate in `period_days`, SHALL
   NOT fold on it, and SHALL NOT project a window from it.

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
2. WHEN the diary is loaded THEN the system SHALL classify it as
   `intensity_series` or `event_times` and SHALL choose the primary statistic
   from that classification, recording the choice and the reason in
   `Result.method`. There is no globally primary method.
3. IF the diary is an `intensity_series` THEN the primary statistic SHALL be
   the Lomb-Scargle periodogram, which fits sinusoids to measured values at
   unevenly spaced times.
3b. IF the diary is `event_times` THEN the primary statistic SHALL be the
   circular synchronisation index of the event phases with a Rayleigh test,
   because dated events are directional data and no measured value exists to
   fit. The grid search SHALL be corrected by the same permutation-maximum
   procedure applied to this statistic, not only to Lomb-Scargle power.
4. WHEN the search runs THEN the system SHALL also compute a Box Least Squares
   power curve as a secondary, intensity-weighted view, labelled as such. It
   SHALL NOT be presented as modelling a transit, and the product SHALL NOT
   claim an attack and a planetary transit have the same physical shape.
5. IF the primary and the secondary statistics disagree by more than 5% THEN
   the system SHALL mark the result `methods_disagree` and SHALL report both.
   The secondary SHALL NOT change the status, and the system SHALL NOT select
   between methods by comparing their results.
6. The absence of an entry SHALL NOT be treated as evidence of absence of
   symptoms; the system SHALL state this wherever coverage is reported.
7. The system SHALL NOT resample, interpolate or bin the series onto a regular
   grid at any point. Uneven sampling is handled by the method, not removed.

## Requirement 5 — Establish significance empirically

**User story:** As a clinician, I want to know how often a diary like this one
would produce such a peak by chance.

### Acceptance criteria
1. WHEN significance is computed THEN the system SHALL build a null
   distribution of 10,000 draws, recording in each draw the maximum of the
   primary statistic over the whole trial grid. For an `intensity_series` the
   draw shuffles intensities against the untouched timestamps; for
   `event_times` it shuffles the inter-event intervals, keeping the first event
   time and the event count.
1b. The system SHALL NOT alter the observation span or the event count in any
   draw, and a test SHALL assert this.
2. WHEN significance is computed THEN the system SHALL report `fap` as
   (k + 1) / (n + 1), where k of the n shuffles have a peak power equal to or
   above the observed peak. `fap` SHALL never be zero; at the floor (k = 0)
   it SHALL be reported as "< 1 in 10,001" for 10,000 shuffles.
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
2. WHEN folding runs THEN the system SHALL bin the phases into 20 bins, take
   baseline = median and peak = maximum of the per-bin profile (mean intensity,
   or event count for `event_times`), and return as the window the longest
   contiguous circular run of bins at or above baseline + 0.5 × (peak −
   baseline), with the count of entries falling inside it. IF the profile is
   flat THEN the window SHALL be null.

## Requirement 7 — The referee

**User story:** As a sceptical reader, I want something whose only job is to
destroy the finding, so that what survives is worth reading.

### Acceptance criteria
1. WHEN a candidate period exists, including a `provisional` or `not_significant`
   one, THEN the referee SHALL run all of its checks and the result SHALL carry
   their verdicts before it may be returned. The referee SHALL be skipped only
   for `building`, where no candidate may be returned. Significance SHALL be
   evaluated first, and the referee SHALL only reject what was significant: a
   failing check SHALL change the status to `rejected` only for a significant
   result. IF a `provisional` candidate fails the weekday or window-function
   check THEN the candidate SHALL be suppressed: the status SHALL be
   `not_significant`, no candidate SHALL be returned in any field, and `reason`
   SHALL carry the failing check's plain-language detail. A failing stability
   check on a `provisional` candidate SHALL be named in `reason`.
2. The referee SHALL run a permutation check and report the observed rank.
3. The referee SHALL run a weekday-artifact check and SHALL fail the result IF
   entry timestamps are non-uniform across weekdays AND the candidate period is
   within 5% of 3.5, 7, 14 or 28 days (3.5 is the first harmonic of a weekly
   habit). Weekdays SHALL be derived from the real calendar date of the first
   entry.
4. The referee SHALL compute the periodogram of the sampling times alone and
   SHALL fail the result IF that window function peaks within 5% of the
   candidate period. This check SHALL apply only to candidates shorter than a
   third of the span. In addition, WHEN weekday logging is non-uniform AND a peak
   of at least half the candidate's power lies within 3% of |1/P ± k/7| for
   k = 1, 2 or 3, the referee SHALL fail the candidate as a weekly alias.
5. WHEN the strongest separate peak (a local maximum outside the main lobe,
   which runs from the primary peak to the first minimum on each side) lies
   within 3% of P/2, P/3 or 2P THEN the referee SHALL label it a harmonic with
   verdict `note`, never as an independent cycle. A point on the main lobe SHALL
   NOT be reported as a separate peak.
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
   assert recovery within 3% for at least 90% of cases. The 7-day period with
   the `weekday_biased` gap pattern SHALL be excluded from the recovery grid,
   because a 7-day cycle logged on three fixed weekdays cannot be told from the
   logging habit and requirement 7.3 requires the weekday check to reject it.
   Those three cells (one per noise level) SHALL instead be asserted as expected
   rejections: the weekday check must fail them and the status must be `rejected`.
3. WHEN the suite runs on pure-noise diaries THEN the false-positive rate SHALL
   be at or below 5%.
