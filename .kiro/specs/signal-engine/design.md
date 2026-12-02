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
    class Threshold:
        name: str                # entries | span | cycles | significance
        current: float
        needed: float
        met: bool

    @dataclass(frozen=True)
    class RefereeCheck:
        name: str                # permutation | weekday | window_function | harmonics
        verdict: str             # pass | note | fail
        detail: str              # one plain-language sentence, no jargon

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
Primary: `astropy.timeseries.LombScargle(d.t, d.y).power(1/periods)`.
Event-phase statistic: for each trial period, the resultant vector length of the
event phases plus a Rayleigh p-value.
Secondary: `astropy.timeseries.BoxLeastSquares(d.t, d.y).power(periods, durations)`,
labelled `secondary_intensity_weighted`.
Returns all three curves and their peak periods. No resampling anywhere.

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

