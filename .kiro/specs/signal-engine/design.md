# Signal engine — design

## Data contracts

    @dataclass(frozen=True)
    class Diary:
        t: np.ndarray            # days since first entry, float, ascending
        y: np.ndarray            # intensity, float
        n_entries: int
        span_days: float
        coverage: float          # 0..1, weeks containing >= 1 entry
        rejected: list[str]

    @dataclass(frozen=True)
    class RefereeCheck:
        name: str                # permutation | weekday | window_function | harmonics
        verdict: str             # pass | note | fail
        detail: str              # one plain-language sentence, no jargon

    @dataclass(frozen=True)
    class Result:
        status: str              # certified | not_significant | rejected | insufficient_data
        period_days: float | None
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

Only a `Result` leaves the engine. Nothing downstream — API, UI or LLM — ever
sees the raw arrays except through it.

## Modules

**ingest.py** — `load_csv(path) -> Diary`. Parses dates, sorts, de-duplicates,
computes the counters. Missing `intensity` column means every event gets 1.0.

**detrend.py** — `detrend(d: Diary, window_days: float) -> Diary`. Moving median
on the irregular grid: for each point, the median of all points within
±window/2. No interpolation.

**search.py** — `search(d: Diary) -> SearchResult`.
Grid: `np.geomspace(3, 80, 2400)`.
Primary: `astropy.timeseries.BoxLeastSquares(d.t, d.y).power(periods, durations)`
with durations spanning 0.04 to 0.25 of each trial period — an attack occupies a
small fraction of its cycle, exactly as a transit does.
Cross-check: `astropy.timeseries.LombScargle(d.t, d.y).power(1/periods)`.
Returns both power curves and both peak periods. No resampling anywhere.

**significance.py** — `permutation_fap(d, n=10_000) -> (fap, snr, rank)`.
Shuffle `d.y` against the untouched `d.t`, recompute the peak BLS power, build
the null. `fap = (#null >= observed) / n`. `snr = (peak - median(off_peak)) /
MAD(off_peak)` where off-peak excludes the peak and its harmonics. Vectorise the
shuffles in chunks; 10,000 BLS runs is the heaviest operation in the project and
must stay under about 20 seconds for a 40-entry diary.

**fold.py** — `fold(d, period) -> (phase, window, in_window)`. Phase is
`(t / period) % 1`. Bin into 20 phase bins, find the contiguous run of bins with
the highest mean, return its bounds.

**referee.py** — `review(d, search_result, fap) -> list[RefereeCheck]`.
The four checks from `steering/science.md`. The window-function check reuses
`search.py` with `y` replaced by ones — the same code path, so it cannot drift
from the real search.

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

Box Least Squares is the standard transit-detection statistic because it fits a
box: a flat baseline interrupted by a short dip of fixed depth and duration. A
symptom attack has the same shape — quiescence interrupted by a short burst.
Sinusoid-fitting methods, Lomb-Scargle included, bias the period estimate for
box-shaped events, which is why Lomb-Scargle is the cross-check and not the
primary. Lomb-Scargle remains essential because it was designed for unevenly
sampled series: a diary with holes cannot be read by a classical Fourier
periodogram at all. Both are in `astropy.timeseries`, both are tested against
decades of survey data, and neither is reimplemented here.
