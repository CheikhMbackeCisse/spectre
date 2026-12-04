# Signal engine — design

## Data contracts

    @dataclass(frozen=True)
    class Diary:
        t: np.ndarray            # days since first entry, float, ascending
        y: np.ndarray            # intensity, float
        n_entries: int
        span_days: float
        coverage: float          # 0..1, weeks containing >= 1 entry
        diary_type: str          # intensity_series | event_times, fixed at ingestion
        rejected: list[str]
        start_date: date | None = None   # real calendar date of the first entry (t == 0);
                                         # None only for empty or hand-built diaries

    @dataclass(frozen=True)
    class Threshold:
        name: str                # entries | span | cycles | significance
        current: float
        needed: float
        met: bool

    @dataclass(frozen=True)
    class RefereeCheck:
        name: str                # permutation | weekday | window_function | harmonics | stability
        verdict: str             # pass | note | fail
        detail: str              # one plain-language sentence, no jargon
        exploratory: bool = False   # True for `stability`: thresholds are uncalibrated

    @dataclass(frozen=True)
    class Result:
        status: str              # certified | provisional | building | not_significant | rejected
        period_days: float | None        # only ever set when status is `certified`
        candidate_period_days: float | None   # set when `provisional`
        thresholds: list[Threshold]      # name, current, needed, met
        eta_days: float | None           # days until the unmet thresholds are met
        fap: float | None
        snr: float | None
        n_entries: int
        span_days: float
        n_cycles: float | None
        phase: np.ndarray | None
        window: tuple[float, float] | None
        in_window: int | None
        method: str              # "BLS primary, Lomb-Scargle cross-check"
        cross_check_period: float | None
        referee: list[RefereeCheck]
        reason: str | None       # set when status is not `certified`
        diary_type: str          # intensity_series | event_times
        methods_disagree: bool   # only ever true on a certified result
        coverage: float
        coverage_note: str       # states that no entry is not evidence of no symptoms
        null_model: str          # the null tested against, in words
        period_range_days: tuple[float, float]   # (3, 80)
        t: np.ndarray            # the diary as recorded
        y: np.ndarray

`Threshold.current` and `Threshold.needed` are `None` when they depend on a
candidate period the result may not carry (`building`). With no candidate the
`span` threshold needs 160 days, the span at which the longest trial period
(80 days) can repeat twice.

Only a `Result` leaves the engine. Nothing downstream — API, UI or LLM — ever
sees the raw arrays except through it.

## Modules

**ingest.py** — `load_csv(path) -> Diary`. Parses dates, sorts, drops
non-finite intensities, de-duplicates dates of an intensity series (an event
list keeps every event, including several on one date), computes the counters.
Coverage counts Monday-to-Sunday calendar weeks. Missing `intensity` column means every event gets 1.0.

**detrend.py** — `detrend(d: Diary, window_days: float) -> Diary`. Moving median
on the irregular grid: for each point, the median of all points within
±window/2. No interpolation.

**search.py** — `search(d: Diary) -> SearchResult`.
Grid: `np.geomspace(3, 80, 2400)`.
Primary: `astropy.timeseries.LombScargle(d.t, d.y).power(1/periods)`.
Event-phase statistic: for each trial period, the resultant vector length of the
event phases plus a Rayleigh p-value.
Secondary: `astropy.timeseries.BoxLeastSquares(d.t, d.y).power(periods, durations)`,
labelled `secondary_intensity_weighted`. Durations are a fixed grid of 12
log-spaced values from 0.5 to 15 days, not fractions of the period; each trial
period uses the durations up to half its length. BLS is skipped, and its fields
are null, for an `event_times` diary whose every intensity is 1.
Returns all three curves and their peak periods. No resampling anywhere.

**significance.py** — `permutation_fap(d, n=10_000) -> (fap, snr, rank)`.
Each draw recomputes the maximum, over the whole trial grid, of whichever
statistic is primary for `d.diary_type`: Lomb-Scargle power for an
`intensity_series` (shuffle `d.y` against the untouched `d.t`), the Rayleigh
statistic for `event_times` (shuffle the inter-event intervals, keeping the first
event time and the count). The Lomb-Scargle power in the null is the
floating-mean statistic astropy computes by default, so the FAP tests the peak
the search picked; the timestamp-only terms (C, S, CC, SS, CS, D) are computed
once per diary and reused for every shuffle. `tests/test_ls_equivalence.py`
checks that both select the same peak. BLS is never the permuted statistic. `fap = (#null >=
observed + 1) / (n + 1)`, never zero; the floor `1 / (n + 1)` is reported as
"< 1 in 10,001". `snr = (peak - median(off_peak)) /
MAD(off_peak)` where off-peak excludes the peak and its harmonics. Vectorise the
shuffles in chunks; 10,000 shuffles is the heaviest operation in the project and
must stay under about 20 seconds for a 40-entry diary.

**fold.py** — `fold(d, period) -> (phase, window, in_window)`. Phase is
`(t / period) % 1`. Bin into 20 phase bins. The profile is the mean intensity per
bin (event count per bin for `event_times`, whose intensities are all 1). With
baseline = median and peak = max of the profile, the window is the longest
contiguous circular run at or above `baseline + 0.5 * (peak - baseline)`
(half-maximum); `start > end` means it wraps through phase 0, and a flat profile
gives no window. Maximising the mean over a run would always pick one bin, since
a run's mean never exceeds its best bin.

**referee.py** — `review(d, search_result, sig_result) -> list[RefereeCheck]`.
Five checks from `steering/science.md`, in this order:

1. `permutation` — observed peak must exceed the 95th percentile of the null;
   reports the exact rank.
2. `weekday` — derives real weekdays from `Diary.start_date` plus `floor(t)`,
   chi-square against uniform (6 dof, 12.592). `fail` when non-uniform and the
   candidate is within 5% of 7, 14 or 28 days; `note` when non-uniform only; a
   `note` saying the test could not run when `start_date` is `None`.
3. `window_function` — periodogram of the sampling times alone (`y` replaced by
   ones, the same code path as the real search, so it cannot drift). Applies only
   to candidates shorter than span/3, because the window always has power at the
   longest periods. Compares the window power at the candidate (maximum within
   5%) with the window power distribution over the same restricted grid: `fail`
   when it reaches the 99th percentile.
4. `harmonics` — the strongest local maximum outside the main lobe (walked out
   from the peak to the first minimum on each side) within 3% of P/2, P/3 or 2P
   is a `note`. Points on the main lobe are never a separate peak.
5. `stability` (exploratory) — 10 jackknife runs dropping 10% of entries plus 2
   timestamp-jitter runs; `fail` if the period moves by more than 5% in more than
   2 of 12 runs. Thresholds are uncalibrated and the check is labelled
   `exploratory`.

The weekday check treats 3.5 d as a weekly period alongside 7, 14 and 28: a
7-day habit shows up as a 3.5-day candidate in diaries logged on three weekdays.

The window-function check also tests weekly aliases. When weekday logging is
non-uniform, a candidate fails if a peak of at least half its power lies within 3%
of `|1/P ± k/7|` for k = 1, 2, 3 (a 21-day cycle logged Wed/Fri/Sun also peaks at
3.0 d, since 1/21 + 2/7 = 1/3). Measured on the weekday-biased cells of the
injection grid, the aliases of correctly recovered peaks reached at most 0.19 of
the candidate's power, one candidate that was itself a harmonic reached 0.45, and
the ambiguous 21-day cases reached 0.74 to 0.83. The 0.5 cut-off is a chosen
convention that sits between them, not a calibrated value. The two peaks cannot be told apart, so the check fails both.

Known behaviour at high noise: at noise 2.5 (burst amplitude 5.0) the `stability`
check fails 15-day, weekday-biased diaries (the candidate falls to 7.5 d and moves
under jackknife and jitter) and also fails the 21-day, weekday-biased diary. The
stability check is correct to refuse these. Its thresholds are not weakened to
recover them, and they are reported as misses in the recovery rate.

**pipeline.py** — `analyse(csv_path) -> Result`. Applies the refusal rules in
this order, stopping at the first that fires:

1. fewer than 12 entries: `building`, no candidate;
2. fewer than 2 complete cycles of the candidate in the span: `building`, no
   candidate in any field;
3. FAP above 0.05: `not_significant` when at least 3 cycles fit, otherwise
   `provisional` (candidate in `candidate_period_days`, `period_days` null),
   unless the weekday or window-function check fails, which suppresses the
   candidate and returns `not_significant`;
4. any referee `fail`: `rejected`, with the failing check's detail as `reason`;
5. significant and referee-clean but fewer than 3 cycles: `provisional`;
6. otherwise `certified`, folded on the period.

The referee runs whenever a candidate exists, that is, on every result except
`building` (rules 1 and 2). It runs before the status is decided, so `provisional`
and `not_significant` results carry its verdicts too. A failing check turns a
result into `rejected` only at step 4, for a significant result. A `provisional`
candidate that fails the weekday or window-function check is almost certainly
made by the logging pattern, so it is suppressed: the status becomes
`not_significant`, no candidate is returned, and `reason` is the failing check's
detail. A failing stability check on a `provisional` result is appended to
`reason` instead.

Detrending is skipped for `event_times` diaries, whose intensities are all 1.0.
`eta_days` is the largest of the days needed for the unmet entries, span and
cycles thresholds, using the mean inter-entry interval over the last 60 days; it
does not promise that significance will be reached. It is `null`, with `reason`
`logging_too_sparse`, when the recent rate cannot reach the thresholds within 365
days or fewer than 2 entries fall in the last 60 days.

## MCP server — `spectre-observatory`

Exposes the engine so any agent, Kiro included, can drive the pipeline. Four
tools, each taking and returning JSON:

| tool | input | output |
|---|---|---|
| `detrend` | `{csv_path, window_days}` | counters + the detrended series |
| `periodogram` | `{csv_path, min_period, max_period}` | peak period, power curve, both methods |
| `fold` | `{csv_path, period}` | phases, window bounds, entries inside |
| `inject_recover` | `{period, noise, gap_pattern, n_trials}` | recovery rate, recovered periods |

`inject_recover` is the point of the server: it lets the agent test the science
during development, from inside the IDE, without a UI.

## Why these algorithms

What Spectre borrows from astronomy is not a transit model. It is the way
astronomy reasons about sparse, gap-ridden, noisy observations: a periodogram
built for uneven sampling, a permutation-based false-alarm probability taking
the maximum over the searched grid, a window-function check on the sampling
times alone, phase folding as the visual proof, and injection-recovery as the
validation method. That workflow is what self-tracked health data has never had.

Lomb-Scargle is primary because it was designed for unevenly sampled series and
a diary is nothing else; a classical Fourier periodogram cannot read a record
with holes. For diaries that are event lists rather than intensity series, the
circular synchronisation index with a Rayleigh test is the correct statistic and
the one the epilepsy cycle literature uses — event times are directional data.
Box Least Squares is kept as a secondary, intensity-weighted view because
attacks arrive in bursts, but it is labelled a secondary and the product never
claims an attack is physically a transit: a transit is a shaped dip in a
continuously sampled brightness curve, and a diary entry is an event whose
absence does not prove absence of symptoms.

