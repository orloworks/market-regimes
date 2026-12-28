# Replaying the research

Start with the [30 state rules](../docs/regime-rules.md), [forecast math](../docs/forecast-math.md) and [paper support](../docs/forecast-sources.md). Replays use past data. Only the two optional local recorders write dated prospective calls.

| Command | Required inputs | Purpose |
|---|---|---|
| `npm run research:papers` | Public Cboe archives | Recheck selected Giot and Whaley findings |
| `npm run research:labels` | Benchmark and public series | Audit target windows, stress agreement and time to act |
| `npm run research:benchmarks` | Benchmark and public series, optional NAV directory | Compare each flag with one simpler rule, then test delayed strategy risk if NAVs are supplied |
| `npm run research:discourse` | Benchmark, public series and EMV workbook | Compare monthly labels with US newspaper coverage |
| `npm run research:news` | Benchmark, VIX, announcement archives or a local event file, optional strategy NAVs | Check large technical forecast misses and the timing of warnings |
| `npm run research:strategies -- "$NAV_DIR"` | Benchmark and private NAVs | Weekly forecast and sizing comparisons |
| `npm run research:reaction -- "$NAV_DIR"` | Same inputs | Daily episodes, delayed execution and exits |
| `npm run research:risk -- "$NAV_DIR"` | Same inputs | Five- and 21-session strategy risk |
| [Return recorder](#prospective-study) | Matched archived public definitions and backtests | One prospective return review |
| [Risk monitor](#market-descriptions-and-risk-monitor) | Initialized return study | Confirmed descriptions and exploratory risk forecasts |

Run from the repository root. Use Node 18+, Python 3.10–3.13, curl and the pinned Python dependencies. The production TypeScript build supplies the measurements and confirmed flags for all experiments.

```sh
npm ci
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r research/requirements.txt
npm run research:test
npm run research:papers
```

The paper command downloads the [Cboe archives](inputs.py) into `research/.cache/`, prints SHA-256 hashes, verifies the Giot rank-21 count and four mean returns within 0.01 percentage point, and verifies all four Whaley runs. It requires no strategy files. Run `npm test` for the Kinlaw–Turkington example, independent numerical checks and timing tests. The [original-paper audit](../docs/paper-audit.md#two-partial-replications) explains the limits of the reproduced results.

## Historical label audit

Run `npm run research:labels` with the historical benchmark at `tests/testdata/benchmark-data-full.json` described below. This needs no strategy histories. It uses the daily study’s archive corrections, public Cboe and FRED data and the same 756-session warm-up. The archived fixture ends April 24, 2026. Keep the tracked windows fixed for this comparison. To regenerate them, `bun run scripts/generate-episode-targets.ts 2026-04-26` rewrites the target files with the original weekend cutoff and new retrieval timestamps. Compare dates before accepting a new data vintage.

The [audit](label_audit.py) writes `research/output/labels.json`. It checks the two reconstructed reference series and both independently computed shock flags, then reports each calibration check, same-close overlap, next-interval overlap at 1/2/5 closes, time remaining for all 30 states and the exploratory 21-return volatility diagnostic. The delay counts both entries and exits. A window with missing decisions fails the audit. Outside windows, unavailable readings drop out of the denominator. It also downloads the [OFR global financial stress index](https://www.financialresearch.gov/financial-stress-index/) and compares each flag against strictly positive readings on matched observation dates. This series is used only for retrospective agreement. See the [results and evaluation scope](../docs/historical-labels.md) and [primary sources](../docs/historical-label-sources.md).

## Single-rule comparisons

Use the historical label archive and its corrections. Run from the project root after activating the research environment. The first command needs no strategy data. The second accepts the same [strategy inputs](#strategy-inputs) as the risk study.

```sh
npm run research:benchmarks -- --output research/output/market-only.json
OPENBLAS_NUM_THREADS=1 npm run research:benchmarks -- "$NAV_DIR"
```

The [script](benchmarks.py) writes `research/output/benchmarks.json` by default. `agreement` contains matched counts and separate reference tables. With NAVs, `strategies` holds private per-strategy results, `aggregate` summarizes eligible comparisons, and `settings` records file hashes, delay and bootstrap settings. An empty target map means the test lacked mature observations or one input was constant. A null gain means the baseline had zero squared error. Keep these files local. Repeating the command replaces its output, so choose a distinct `--output` to preserve a run.

The [design and findings](../docs/label-benchmarks.md) explain why this test scores every matched decision, even when both signals are off. It compares separate models with the same number of inputs. The [risk study](#strategy-risk-forecasts) instead asks what a flag adds to the controls during selected periods. Their uncertainty intervals cover separate families of comparisons.

## Newspaper agreement

Use the same benchmark as the historical label audit. After activating the environment, run the following commands from the repo root.

```sh
python3 -m pip install -r research/discourse_requirements.txt
npm run research:discourse
```

The [comparison](discourse.py) downloads the [Baker, Bloom, Davis and Kost US newspaper EMV workbook](https://www.policyuncertainty.com/EMV_monthly.html) into the public cache. It drops the two boundary months after market warm-up, excludes months with any missing reading for that flag and pairs each remaining month's active share with one monthly index observation. Topic shares divide the category tracker by overall EMV. The SPY benchmark is the annualized sample standard deviation of returns ending in the month. The report in `research/output/discourse.json` includes the monthly observations, Spearman correlations with average ranks for ties and separate chronological halves. The halves use topic share when available and overall coverage otherwise. Constant series return null. [Interpretation and source limitations](../docs/public-discourse.md) explain why newspaper attention is a retrospective comparison only. No newspaper variable enters a forecast.

## News and forecast misses

Use the historical benchmark described under [strategy inputs](#strategy-inputs). The [replay](news.py) uses only adjusted SPY and TLT closes, Cboe VIX and calendar information as common market inputs. It reads daily technical controls directly from these data. It requires a complete XNYS calendar. Install the additional calendar and spreadsheet dependencies first.

```sh
python3 -m pip install -r research/news_requirements.txt
npm run research:news -- --output research/output/news-spy.json
OPENBLAS_NUM_THREADS=1 npm run research:news -- "$NAV_DIR"
# Optional private provider export, in place of the public event archives
npm run research:news -- "$NAV_DIR" --feed /path/to/events.json --output research/output/news-provider.json
```

The default run caches the [SF Fed event workbook](https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/) and ALFRED [CPI](https://alfred.stlouisfed.org/release/downloaddates?rid=10) and [jobs](https://alfred.stlouisfed.org/release/downloaddates?rid=50) release dates. It uses the checked-in [first annual Fed schedules](fomc-plans.csv). Keep the cached originals with the report. Archives may be revised and the ALFRED exports include a retrieval timestamp. The default output `research/output/news.json` includes source hashes, SPY comparisons, aggregate results and private strategy details. Repeating the command replaces its output. The [study design](../docs/news-study.md) explains the separate same-day, advance and post-release tests.

### Input from a separate news service

Pass a local JSON snapshot with one record per revision. Here is a synthetic example.

```json
{
  "schema": 1,
  "coverage": {
    "2025-01-28": "complete",
    "2025-01-29": "complete",
    "2025-01-30": "partial"
  },
  "observations": [{
    "eventId": "example-1",
    "source": "example",
    "scope": "US",
    "topic": "policy",
    "score": 0.85,
    "eventAt": "2025-01-29T14:00:00-05:00",
    "firstPublishedAt": "2025-01-29T14:00:02-05:00",
    "revisionAt": "2025-01-29T14:00:02-05:00",
    "receivedAt": "2025-01-29T14:00:11-05:00",
    "scoredAt": "2025-01-29T14:01:03-05:00"
  }]
}
```

- Supply a prefiltered market universe and one consistent scoring policy. Scope and topic are metadata. The reader pools the selected events into one binary input. A relevance score of at least 0.5 on a zero-to-one scale qualifies. This cutoff is a project choice. The reader does no text classification.
- A complete session means the feed was operational from the previous close through that close. Complete with no qualifying events means zero. Missing or partial coverage stays unknown. A short file can demonstrate parsing, but training requires at least 504 complete, settled observations after warm-up.
- Give every timestamp a UTC offset. For each source and event ID, preserve the original event and first publication times. The first eligible close follows or coincides with occurrence, publication, revision, receipt and scoring. At that close the latest eligible revision determines inclusion. Later edits cannot change that decision or count as fresh events. Deduplicate syndicated stories upstream.
- Only retrospective attribution uses the later of occurrence and first publication. Predictors use actual availability. External files supply no tentative schedules, so the advance tests are omitted. Keep articles, credentials and exports outside Git. The [adapter](news_inputs.py) runs locally and requires no live news process.

## Strategy inputs

Pass a directory containing one file per strategy, with unique stems. Each CSV needs columns `date,nav` with ISO dates and finite positive closing equity after the strategy's own trading costs. A Composer JSON export may instead have one `dvm_capital` series keyed by integer days from 1970-01-01 and an optional `last_semantic_update_at`. Every benchmark session from the first to last overlapping NAV is required. Do not interpolate missing performance. Keep different versions in separate files.

The benchmark is a local `BenchmarkDataWithDates` JSON file at `tests/testdata/benchmark-data-full.json` or a path supplied via `--benchmark`. The repository excludes the large file and all private strategy histories. Keep your existing archive for replication. On a fresh checkout, `bun run scripts/fetch-testdata.ts` writes a replacement from Yahoo and FRED through April 24, 2026. Vendor revisions and opening-price adjustments can change its hash. The historical comparison uses only the five flags independent of opens and M2.

```sh
NAV_DIR=/path/to/strategy_files
npm run research:strategies -- "$NAV_DIR"
# After building, the Python entry point can reuse the measurement cache.
python3 research/evaluate.py "$NAV_DIR" --shock-control
python3 research/evaluate.py "$NAV_DIR" --bound-inputs
for h in 1 5 21 63; do python3 research/evaluate.py "$NAV_DIR" --horizon "$h"; done
python3 research/evaluate.py "$NAV_DIR" --prices-only
python3 research/rescore.py research/output/weekly --after-edit
python3 research/rescore.py research/output/weekly --omit 2020-03 2020-04 2025-04
```

The default run fetches VIX and FRED T10YIE. The latter download is bounded to the archived benchmark end date. Use `--prices-only` for later fixtures or offline experiments. This removes the implied and breakeven groups and their data requirements. Cache keys include the benchmark, compiled library, input loader, bridge and any public input hashes. The public files stay fixed until removed from the cache. New downloads can change with revisions. Save the files alongside the results for exact replay.

Each run writes `forecasts.csv` and `results.json` under `research/output/<horizon>/` with subdirectories for optional switches. Use `--output` to keep multiple data vintages separate. Runs with identical output paths replace earlier results. Both files can contain private strategy information. The CSV includes signal, entry and exit dates, completed training size, outcomes and every forecast. The JSON includes scores, uncertainty, event frequency and calibration, sizing results when applicable, settings and input hashes. Raw returns and volatilities are decimal fractions. Gains are percentages of baseline error. Undefined comparisons are null. The rescore tool selects existing signal rows without changing the original fits.

## Forecast design

1. Use the last market close of each ISO week after market warm-up and 63 NAV intervals. This assumes the session calendar is known at the decision close. Compute the state using data through close $t$. Enter at the next close, $t+1$. Exit at the first close following the next weekly signal. Optional fixed horizons count sessions from entry, retaining weekly signals. Skip incomplete feature rows for **every** competitor. Skip unfinished terminal outcomes. The run records missing-feature skips.
2. Predict simple NAV return, annualized sample standard deviation of daily NAV returns during the holding period and whether **any** closing NAV at or after the first held return is at least 5% below entry. Omit standard deviation at one session. The downside target measures loss from entry, with no intraday or running-peak drawdown information.
3. Fit each strategy separately. Use the expanding historical mean, then controls, then controls plus each individual feature group. Controls include trailing 21-session NAV return and daily volatility, drawdown from the highest of 63 closes, 21-session SPY volatility, drawdown from 252 SPY closes, 63-session SPY return and 21-session SPY–TLT return correlation. The [exact groups](evaluate.py) include the original five confirmed flags together and a combined model containing the initial alternative measures. The follow-up magnitude and correlation decompositions stay separate. `--shock-control` includes magnitude in every regression. `--bound-inputs` clips each new predictor to the observed training range.
4. At every signal, retain training rows whose exits have already occurred, including exits at the signal close. Require 104 completed outcomes. This excludes the preceding weekly outcome and purges all unfinished fixed-horizon labels. Standardize using training moments only and minimize mean squared loss plus 0.1 times the squared slope norm, with a free intercept. Floor forecast volatility at zero and clip the linear event probability to [0, 1]. The model, penalty, lag, thresholds and horizons are research choices.
5. For each strategy calculate $100(1-\mathrm{MSE}_{model}/\mathrm{MSE}_{controls})$. The event loss is the Brier score. Also report gain over the historical mean, absolute-error gain, first and second chronological halves, counts of weekly flag runs and weeks strictly after each recorded edit. The main summary uses the median across defined strategies. A zero control loss makes relative gain undefined.
6. Resample paired realized losses with shared circular blocks on the union of signal weeks, preserving each strategy's availability. Use 5,000 draws with seed 4921 and 13-week blocks, extended to 26 weeks at 63 sessions. Report 2.5th and 97.5th percentiles. For each median, require all originally defined strategies in each retained draw. Suppress intervals with fewer than 95% usable draws. For the primary return comparison, also form approximate simultaneous bands using the 95th percentile of the maximum absolute centered bootstrap error divided by its bootstrap standard deviation across eligible strategy/group pairs within that run. This is a descriptive single-step calculation. It conditions on the forecasts, ignores selection of the strategy universe, and provides no correction across reruns, secondary targets or follow-up ideas. Short samples and rare events limit inference.

## Separate sizing experiment

For consecutive weekly positions set the invested fraction to $\min(1,0.15/\hat\sigma)$, using full exposure at zero forecast volatility. Leave the rest in zero-yield cash. Trade only at the designated closes. Charge three basis points per dollar changed, including initial entry and final liquidation, using the drifted pre-trade holding and accounting for costs in the new weight. A single strategy NAV is assumed tradable at the close. Additional portfolio-level slippage and taxes are unmodeled.

Compare each rule with full exposure, controls-based sizing, and a fixed target equal to that rule's average target. The last comparator is an ex-post exposure diagnostic. Report annualized growth over 252 sessions, daily realized volatility, maximum close-to-close drawdown and annual one-way turnover. The exercise is omitted for overlapping, fixed or discontinuous holdings.

Read the [historical results](../docs/strategy-results.md) before interpreting any rankings. For a prospective test, record the universe and hashes before the first forecast, save each original close and as-of input as received, and evaluate only outcomes realized after the freeze.

## Daily reaction and exit study

This companion to the weekly experiment uses the same NAV format and benchmark. It investigates forecasts made during an episode, execution delays and trading through the observed exit. Run from the root after installing the dependencies above.

```sh
npm run research:reaction -- "$NAV_DIR"
# Optional offline run using prices only
python3 research/reaction.py "$NAV_DIR" --prices-only
```

The archived run used the same ten private backtests as the weekly replay. Supply `--benchmark` for a different JSON input or `--output` for another destination. `--draws` sets the bootstrap count. The full historical download of T10YIE is bounded to April 24, 2026. The offline mode excludes VIX, breakevens and M2, and uses the price-only branch of the QE detector.

The loader recognizes the original fixture by SHA-256. For that exact archive, it checks every raw SPY and QQQ open and date against Yahoo's matching quotes, scales opens by adjusted close divided by raw close, and shifts the observation-month M2 series by two months. Offline mode marks the archived gap signal unavailable. For other fixtures supply the package's current data contract, including consistently adjusted opens and publication-lagged M2. Revisions to downloaded series remain possible.

### Signals and chronology

The [TypeScript rules](../src/states.ts) cover all 23 measurement fields plus seven existing confirmed flags. A tail reading must exceed (or fall below) at least 80% of 252 complete preceding observations. Ties count toward neither tail. The other rules use explicit levels or signs. They are operational hypotheses. The [measurement papers](../docs/measurement-sources.md) support the estimators, and do not establish these cutoffs for strategy trading. The market warm-up is 756 sessions. The Whaley threshold is tested only from 2010, after the sample used to derive it.

- An episode starts on the first active close $s$. The first off close $u$ establishes the exit. Missing observations break runs. Runs without both an observed preceding off and a subsequent off are censored and excluded from completed duration summaries. The remaining **full active** intervals after a delay $d$ are $\max(0,u-1-s-d)$. For seven active closes and a one-close delay, five full intervals remain.
- To predict continuation at $t$, use prior active decisions for the same state with $j+6\le t$. Success means activity continued uninterrupted through $j+6$, allowing one close for entry and five more held intervals. Require complete observations over the horizon. Compare the pooled frequency with frequencies for ages 1, 2–5, 6–20 and 21 or more. Each estimate needs 30 resolved observations and uses $(wins+1)/(n+2)$. Compare Brier losses on identical dates. A state with persistent output may be predictable purely because of its confirmation rule.
- Score **active** decisions, **established** decisions (age at least two), and **likelyToLast** decisions (age-based continuation probability at least 50%) separately. The latter is an exploratory follow-up. Membership is known at the signal close. All three include wrong calls. An episode ending during the delay still contributes to forecast loss.
- For a second timing check, measure actual delayed position coverage from the first to last close in each stored [reference window](../tests/testdata/targets). Save first entry lag, intervals held, extra intervals still held after its end and the fraction held outside targets. A position already open at the reference start has zero entry lag. A miss has null lag and zero held intervals. Missing coverage and partial windows are excluded. These labels are used only for evaluation.

### Conditional forecasts and interpretation

The design follows the conditional comparison idea in [Giacomini and White (2006), sections 3.2–3.3](https://economia.uc3m.es/jgonzalo/teaching/PhdTimeSeries/GiacominiWhite.pdf). We use an expanding ridge fit and a paired block bootstrap instead of their formal test. [Chauvet and Hamilton](https://www.nber.org/papers/w11422) motivate distinguishing real-time recognition from retrospectively dated turning points. Our latest-vintage archive cannot reproduce historical data releases.

At each close, refit the seven weekly controls on **daily** data and compare with controls plus one on/off indicator. Fit on all available on and off observations, scoring only the specified decision set. Use identical test dates for each delay of 1, 2 or 5 sessions. Require 504 completed training labels even for the longest delay. For each delay train through the latest label ending by the decision close. Predict the simple return $P_{t+d+1}/P_{t+d}-1$ and separately its absolute value, floored at zero for the move-size forecast. Ridge scaling and penalty match the weekly design. [The implementation](daily.py) factors the shared control regression and adds one indicator at a time. Tests compare it with separate direct matrix solves.

Gain is percentage reduction in mean squared error versus controls. To attribute gains after evaluation, sum control minus augmented squared errors by interval type and divide by the total control loss across the entire decision set. **Inside** means the run survives both held closes. **Exit** means it survives entry, then ends at the next close. **After** means the original run ended by entry. The JSON includes unknown endpoints separately. No future state enters the regression, qualification or forecast selection.

Evidence levels are project screening choices. The unit of comparison is one state, strategy, decision set and target.

| Label | Rule |
|---|---|
| Insufficient | Fewer than 100 scored active decisions, 20 distinct observed starts, or 95% usable bootstrap draws, or an undefined gain |
| Descriptive | Enough observations, with no stable incremental gain under the remaining criteria |
| Candidate | Positive 95% pointwise lower bound, positive gains in both calendar halves and at a two-close delay, and lower error than the expanding mean |
| Supported | Candidate whose simultaneous 95% lower bound also exceeds zero |

Use 2,000 draws of shared circular 63-session calendar blocks, seed 4921. Cases use the same sampled calendar positions, assigning zero weight to unavailable dates. Intervals are conditional on fitted forecasts. The simultaneous band uses the maximum absolute centered gain divided by each comparison's bootstrap standard deviation across eligible strategy, state, decision set and target comparisons. This is a single-step approximation. Neither selection of the strategies nor prior experimentation is corrected. A descriptive result is specific to this binary representation, horizon and baseline. Sparse runs do not justify conclusions about the underlying estimator.

### Execution and outputs

Separately simulate holding the strategy when the signal is on, and the inverse policy of avoiding it. Start on the next close after the initial trigger, the second active close, or the first qualifying duration estimate. Once triggered, exit the close **after** the first off close, even if the duration estimate drops earlier. Charge 3 bp one way on drift-adjusted changes, including entry and liquidation. Cash earns zero. The ex-post comparison rebalances daily to the same mean exposure. Keep censored final positions in portfolio results and charge terminal liquidation. The complete-trade ledger excludes boundary runs. These timing diagnostics use the available portfolio path through the archive end, while the forecast test reserves the last six closes to compare delays.

The default destination is `research/output/reaction/`. The offline run writes into its `prices-only/` subdirectory. These local files can contain private strategy information.

| File | Contents |
|---|---|
| `evidence.csv` | One row per comparison, including status, sample size, gains, intervals and attribution |
| `forecasts.csv` | Every active decision with age, estimated survival, training size, actual outcome and predictions at a one-close delay |
| `continuation.csv` | Historical continuation estimates and eventual outcomes, including unresolved dates |
| `trades.csv` | Signal, execution, first off, liquidation, strictly inside return and full round-trip gain |
| `results.json` | Full details, matched-exposure comparisons, hashes and settings |

See [the archived findings](../docs/reaction-study.md) for interpretation.

## Strategy risk forecasts

Run `npm run research:risk -- "$NAV_DIR"` with the daily study archive, public data cache and one NAV file per strategy as above. The [risk replay](risk.py) accepts `--benchmark`, `--output` and `--draws`. Read the [archived results](../docs/risk-study.md). The default directory `research/output/risk/` is separate from the frozen prospective study.

1. Decide at close $t$ and enter at $t+d$ for $d=1,2,5$. Predict the next $h=5$ or $21$ daily simple NAV returns as a group through $t+d+h$. Let $P_0$ be the entry NAV and $r_j=P_j/P_{j-1}-1$. Downside deviation is $\sqrt{252\sum_j\min(0,r_j)^2/h}$. This daily adaptation uses the sign split in [downside variation](../docs/measurement-sources.md#downside-variation). Maximum drawdown is the largest $1-P_j/\max_{0\le i\le j}P_i$ in the window. Volatility is the sample standard deviation of the returns times $\sqrt{252}$. A separate indicator checks whether any subsequent close is at least 5% below entry. No intraday observations enter any label.
2. Start with the daily study's seven controls plus the same horizon's trailing downside deviation, maximum drawdown and volatility through $t$. Include 21-session volatility only once. Compare adding the original [five flags](evaluate.py) together and adding the continuous VIX level separately. Then use the controls including VIX as the stronger baseline and add the five flags, continuous magnitude surprise or continuous turbulence separately. Score these five comparisons on all available dates.
3. Against that stronger baseline also add each of [30 binary states](../src/states.ts) separately. Fit using on and off observations. Score active dates and day-two-or-later dates, retaining signals ending before or during the holding period. Use the [daily timing](#signals-and-chronology) and warm-up, including the post-2009 restriction on the Whaley threshold. Match all three delays within each comparison. The last eligible decision leaves room for five closes plus the horizon. Unknown states drop out of both sides. Five-flag models use the intersection of all five observation calendars. Continuous comparisons can still run on a date with missing flags.
4. Use the daily expanding ridge estimator and penalty. Require 504 settled training outcomes even at the longest delay. At delay $d$, only train on decisions $s$ with $s+d+h\le t$. Floor predictions at zero and cap drawdown and probability at one. Reduce paired squared errors against the relevant control, or Brier loss for the diagnostic 5% breach. Undefined relative improvements remain blank. Evaluate first and second halves, dates strictly after the last strategy edit, and separately omit decisions touching March–April 2020 or April 2025 through the primary exit. This last sensitivity leaves fitting unchanged.
5. Use [the daily evidence rules](#conditional-forecasts-and-interpretation) and one simultaneous screen across strategies, both horizons, all three continuous targets and both full-calendar and conditional comparisons at the one-close delay. All require at least 100 decisions. Conditional comparisons also need 20 observed starts. Share 2,000 draws of 63-session calendar blocks. The 5% event is descriptive only. Overlapping outcomes, related strategies and repeated research on this history limit inference.

`forecasts.csv` contains the full-calendar one-close forecasts and outcomes in decimal units. `evidence.csv` covers full-calendar and conditional comparisons, including delay sensitivities, interval bounds and counts. `results.json` includes those rows, settings and hashes. Positive gain measures a percentage reduction in forecast error. The replay does not simulate a change in exposure.

## Prospective study

Does the second or a later consecutive day of a stock–bond shock improve the next tradable return forecast for a particular strategy? The historical search selected two hypotheses. Only newly recorded forecasts count toward the test.

### Freeze and run

Use a persistent local checkout on Linux or macOS with Node, the built package and a dedicated Python environment. Install the forward dependencies even if the historical tests already pass. The pinned pandas release supplies the timestamp units expected by the exchange calendar.

```sh
npm ci
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r research/forward_requirements.txt
npm run research:test

# Initialize once with your own paired public definitions and backtests.
PILOT=/path/to/your/archive
npm run research:forward -- init "$PILOT/bt"
# To require an exact match to a prior weekly run, append
# --weekly research/output/weekly/results.json to the init command.

# Use the frozen copy from here on, including after a branch change.
RUN=research/output/forward/runtime/research/forward.py
.venv/bin/python3 "$RUN" record
.venv/bin/python3 "$RUN" report
```

The November 2026 pilot uses ten locally archived Composer JSON backtests of public definitions through November 16. These files are excluded from the repository. Every `bt/name.json` needs its original `sources/name.json` with matching root ID. Extra source files are ignored. The optional `--weekly` guard checks the full set of backtest hashes against the historical weekly run. Omit it only for a separate cohort. Public IDs can change meaning after edits. Preserve every archived source definition. Use only public definitions here. Recording submits their contents to [Composer's public backtest endpoint](https://backtest-api.composer.trade/api/v1/public/backtest). No account, order or allocation calls are made.

`init` refuses an existing store. For a separate trial, put `--store /absolute/new/directory` before `init` and run that directory's `runtime/research/forward.py`. The default private, Git-ignored store is `research/output/forward/`. Back up the whole directory locally. Its manifest pins strategy and input hashes, model settings, Python package versions, copied scripts, the built JS bundle and its library. The calendar and Python interpreter still depend on the host. After a move, recreate the environment from `runtime/research/forward_requirements.txt`, restore Node on PATH and run the frozen `report` before resuming. Avoid reinitializing or merging two recording histories.

### What gets recorded

- Use the latest [NYSE core session](https://www.nyse.com/trade/hours-calendars) from one hour after its scheduled close until strictly before the next core open, including early closes and holidays. Check the deadline again immediately before publishing the file. There is no historical date override. The machine clock and exchange calendar must be correct.
- Retrieve daily adjusted SPY and TLT closes from Yahoo Finance starting July 30, 2002. Simulate the frozen public scores through the same close with initial capital 100,000, slippage parameter 0.0003, regulatory and TAF fees on, no subscription or added spread. These are vendor simulations. Data revisions and changes in simulation behavior remain possible.
- Require contiguous positive marks through the decision date for the entire cohort. The first recording saves full histories for training. Later files save additional marks and the vendor's overlapping anchor. Chain returns using adjacent marks from the same download to keep revisions from creating jumps. Intervening prices can restore training history after an outage. Missed forecasts stay missing.
- The recorder locks the store, retries transient download failures, and adds at most one hash-linked gzip file per close under `sessions/`. A stale feed or missed deadline leaves no partial forecast. Rerunning `record` is safe. `report` checks the local files and rebuilds `report.json` offline. The chain checks for corruption and internal gaps. It has no external timestamp witness or independent protection against deleting its tail.

### One primary review

1. Compute turbulence and magnitude surprise from the current SPY and TLT log returns relative to the previous 252 pairs. A reading must strictly exceed at least 202 of the preceding 252 readings. Qualify a decision at age two or later. Use the [daily controls and ridge fit](#conditional-forecasts-and-interpretation) on all available days after 756 market sessions and 63 strategy intervals. Add one on/off flag at a time. Each delay needs 504 completed training outcomes ending by the decision close.
2. The primary target is the simple return from close $t+1$ to $t+2$. Record the prediction at $t$. Score it whenever both endpoint sessions were recorded, even if the state turned off by entry. Absolute moves and two- or five-session entry delays are diagnostics. The report distinguishes qualified, pending, missing and settled decisions. It attributes one-session-delay gains to intervals inside the original run, crossing its exit or after it ended.
3. Freeze each signal's primary sample at the first prefix with at least 100 settled qualifying decisions spanning at least 20 observed starts. Count a start only with a recorded preceding off day and first active day. Wait for both signals before computing any intervals. Use the shared 2,000-draw, 63-session circular block procedure above across the 20 strategy–signal return comparisons. A supported result needs a positive simultaneous 95% lower bound and lower error than the expanding mean. Undefined or degenerate family inference is inconclusive. Daily point estimates and secondary results are exploratory. Rebuilding a completed review uses the identical fixed prefixes.
4. Separately simulate entry at the next close after confirmation, then liquidation one close after the first off indication. Include immediate reversals and charge 3 bp each way in addition to simulated strategy costs. Complete trades require observed boundaries and fills. Check `remaining`, `insideReturn` and `net` in the strategy ledger to see what was still tradable. An error reduction alone does not establish profitable execution.

### Local scheduling on Linux

After initialization, install the unprivileged user timer once on the recording host. It uses absolute Python and Node paths. It checks at 17:30, 19:30 and 22:30 New York time on weekdays, with a final pre-open attempt at 08:15. It can catch up after a restart within the current window only. Keep the user manager active between logins. Verify the timer and logs after a move or interpreter change.

If the original November archive is still in transit, use `bash research/install_forward_timer.sh --await-pilot` in place of the normal installer command. This stages the runtime and matching weekly and reaction hashes in `research/output/forward-setup/`. Attempts skip collection until the ten original backtests and their matching definitions are in `research/.cache/november-pilot/{bt,sources}/`. The first successful check initializes the store and runs the frozen recorder. The timer can be active while the study is still waiting for files. Check the journal for this distinction. Once initialized the startup check refuses to recreate a lost study.

```sh
bash research/install_forward_timer.sh
systemctl --user start market-regimes-forward.service
systemctl --user list-timers market-regimes-forward.timer
journalctl --user -u market-regimes-forward.service -n 30 --no-pager

# Stop future collection and preserve all files
systemctl --user disable --now market-regimes-forward.timer
# Resume with the same frozen study
systemctl --user enable --now market-regimes-forward.timer
```

## Market descriptions and risk monitor

Use the [monitor](monitor.py) alongside an initialized [prospective study](#prospective-study). The two outputs answer different questions.

- **What conditions were visible at the close?** The [description](../src/profile.ts) reports the seven confirmed, potentially overlapping labels, their severity, the underlying readings and consecutive active days. It replays Yahoo adjusted ETF prices and adjusted SPY/QQQ opens from July 30, 2002 through the target NYSE session, plus lagged FRED M2. Each ETF must have a quote on the target date. Vendor revisions can change the replay, including ages. Each saved snapshot preserves what the monitor actually reported. Optional VIX and breakeven measurements in this output remain null without those inputs.
- **How risky might each simulated strategy be after entry?** On every available decision close, use the original study's recorded SPY, TLT and simulated NAV histories and add [Cboe VIX closes](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv). Extend VIX only with new, strictly positive observations. The first download supplies the training history. Future revisions to old VIX observations leave that history intact. The risk models use continuous measurements, with no label or age filter.

The monitor reads the original study without changing its runtime, sessions or primary return test. Each output can succeed independently. Compare the dates under `description`, `risk` and `latestSource` before reading them together. The two market histories can differ slightly as the descriptive feed refreshes adjusted prices while the return study chains overlapping marks. The local monitor sends no NAVs or forecasts to any vendor.

### Forecasts and scoring

For each strategy and each of 5 and 21 sessions, predict the [four risk outcomes](#strategy-risk-forecasts) from the entry close at $t+1$ through $t+1+h$. Use only training decisions $s$ with $s+1+h\le t$ and at least 504 completed outcomes. The expanding ridge fit uses the historical replay's controls, warm-up and prediction bounds. The models in `risk.forecasts` are the expanding mean, controls, controls plus VIX, then that VIX model augmented separately with magnitude surprise or turbulence. Each entry records its training count. Risk estimates use decimals. Downside deviation and sample volatility are annualized. Maximum drawdown is a positive loss fraction and `breach5` estimates the probability of a close at least 5% below entry.

`scores` counts pending, missing and settled decision dates per horizon. Require a recorded return-study close for entry and every subsequent close through exit. A gap remains missing even when a later download restores the historical price. `missedRiskOnRecordedCloses` lists source dates whose recording windows expired after monitor initialization without a risk forecast. No predictions are backfilled. The monitor compares mean squared errors per strategy, using Brier loss for the breach event. A positive gain is a percentage reduction in error versus the named baseline. A zero baseline error yields null. These overlapping windows provide **exploratory point estimates**. The monitor makes no statistical promotion or allocation decision.

The realized-window calculation uses [NanuQuant through a small TypeScript interface](../src/profile.ts). Published `nanuquant-ts@1.0.0` starts the drawdown peak after the first return. The tested workspace package `nanuquant@0.1.0` includes initial capital. The adapter prepends a zero return only for drawdown so both count an initial loss. Downside deviation uses a zero target and all actual returns. Volatility uses one degree of freedom for the sample correction. [Offline tests](test_monitor.py) compare the resulting windows with NumPy and the truncated forecasts with the walk-forward replay. Shared math can evolve in NanuQuant while this repo retains its research assumptions and archives.

### Run and check the monitor

From the persistent checkout with the forward dependencies installed and `research/output/forward/manifest.json` already present, initialize once. The Git-ignored `research/output/monitor/` pins the return manifest, copied engine and Python package versions. Preserve both stores. The original recording window and deadline apply to both outputs. Only a complete risk forecast links to the previous risk record and that day's return-study file. Description files carry individual checksums.

```sh
. .venv/bin/activate
npm run research:monitor -- init
MONITOR=research/output/monitor/runtime/research/monitor.py
python3 "$MONITOR" record
python3 "$MONITOR" report   # offline, writes research/output/monitor/report.json
```

On Linux, install this separate user timer once on the same host as the return timer. It checks weekdays at 18:15, 20:15 and 23:15 New York time and retries before the open at 08:55. A missing return session or stale VIX leaves risk pending until a successful retry within the window. The next attempt skips any output already saved.

```sh
bash research/install_monitor_timer.sh
systemctl --user list-timers 'market-regimes-*'
journalctl --user -u market-regimes-monitor.service -n 30 --no-pager
# Stop or resume this monitor independently
systemctl --user disable --now market-regimes-monitor.timer
systemctl --user enable --now market-regimes-monitor.timer
```
