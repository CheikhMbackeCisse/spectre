# Web app — requirements

`ui-reference.html` is the approved design and the starting point. This spec
covers wiring it to the engine, not redesigning it.

## Requirement 1 — Patient view shows a certified result

### Acceptance criteria
1. WHEN a diary is analysed and the status is `certified` THEN the view SHALL
   show the period, FAP, SNR and entries-in-window in the header strip, and
   SHALL render the fold, periodogram, diary timeline and gauge from the live
   `Result`.
2. WHEN the status is `not_significant` THEN the view SHALL state that no cycle
   was found at this confidence and SHALL NOT display a candidate period.
3. WHEN the status is `provisional` or `building` THEN the view SHALL NOT go
   blank. It SHALL show the diary timeline, the periodogram in neutral grey, the
   four thresholds as a progress list with current and needed values, and the
   plain-language estimate of when a verdict becomes possible.
4. WHEN the status is `provisional` THEN the candidate period SHALL appear in
   neutral grey with its current false-alarm probability beside it, SHALL NOT
   occupy the headline figure, and SHALL NOT drive the gauge or the calendar.
5. WHEN the status is `rejected` THEN the view SHALL name the failing referee
   check and its reason, and SHALL NOT display the period as a finding.

## Requirement 2 — Upload and samples

### Acceptance criteria
1. WHEN the user drops or selects a CSV THEN the app SHALL POST it to
   `/analyse` and render the returned `Result`.
2. The app SHALL ship at least three bundled sample diaries — a strong cycle, a
   weak one, and one with insufficient data — selectable without upload, so the
   demo never depends on a file being to hand.

## Requirement 3 — The Ask bar

### Acceptance criteria
1. The Ask bar SHALL sit directly beneath the page title in both views.
2. WHEN a question is submitted THEN the app SHALL send the question together
   with the serialised `Result` only, never the raw diary.
3. The answer SHALL be rendered beneath the bar, and SHALL be accompanied by the
   FAP and entry count it is talking about.
4. IF the status is not `certified` THEN the Ask bar SHALL still answer, but the
   model SHALL be instructed to state the limitation first.

## Requirement 4 — Clinic view (data-readiness triage, not decision support)

The clinic view answers one question: **whose diary can answer the cycle
question yet.** It does not rank patients for treatment and must not be worded
as if it did. All cohort data in the demo is synthetic and every screen
carrying it shows a visible "synthetic demonstration data" marker.


### Acceptance criteria
1. The clinic view SHALL list patients in a table sorted ascending by FAP, with
   entries, span, cycles, period, FAP, SNR, referee score and a miniature fold.
   The final column SHALL be diary status, not a projected treatment window.
2. A patient with status `insufficient_data` SHALL show `needs data` and SHALL
   NOT show a period.
3. The four summary counters SHALL be computed from the rows, never hardcoded,
   and SHALL count data readiness (certified, provisional, building,
   rejected) rather than clinical eligibility.
4. WHEN a row is selected THEN its detail SHALL load into the patient view.

## Requirement 5 — Responsive and accessible

### Acceptance criteria
1. Below 760px the top nav SHALL be replaced by the bottom tab bar and all
   grids SHALL collapse to one column.
2. Every chart SHALL carry a text alternative describing what it shows.
3. No information SHALL be conveyed by colour alone: referee verdicts carry a
   word and a mark, not just a hue.
