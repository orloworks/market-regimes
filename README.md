# market-regimes

Measure market conditions at each close and test whether they help forecast an individual strategy after a realistic execution delay. The TypeScript package exposes **23 measurements and seven confirmed labels**. The Python research tools turn them into 30 separate state histories, replay dated decisions and record new forecasts locally.

**What we found.** The seven labels can overlap. They describe different market conditions, each with a project-defined threshold and confirmation rule. On ten related strategy backtests through April 24, 2026, continuous stock–bond turbulence reduced median five-session volatility forecast error by **2.80% beyond a model that already had VIX**. This is a reduction in mean squared error. No result cleared the simultaneous uncertainty screen across 1,971 eligible risk comparisons or across 696 daily return and move-size comparisons. The prospective studies evaluate new decisions separately.

| Start with a question | Read |
|---|---|
| How is each state defined? | [All 30 rules, weights and confirmation](docs/regime-rules.md) · [Estimator formulas and papers](docs/measurement-sources.md) |
| Which claims have been checked against papers? | [Partial replications and earlier claims](docs/paper-audit.md) · [Forecast sources](docs/forecast-sources.md) |
| Do labels match outside evidence? | [Historical reference sources](docs/historical-label-sources.md) · [Episode and financial stress comparisons](docs/historical-labels.md) |
| Does each label earn its extra complexity? | [Seven single-rule benchmarks and delayed risk tests](docs/label-benchmarks.md) |
| Do these words match public discussion? | [US newspaper comparison and tests of what the labels mean](docs/public-discourse.md) |
| Do announcements disrupt technical forecasts? | [Large forecast misses, advance schedules and post-release risk](docs/news-study.md) · [Replay a timestamped feed](research/README.md#news-and-forecast-misses) |
| Is there time to act after detection? | [Daily delays, exits and costs](docs/reaction-study.md) · [Weekly results](docs/strategy-results.md) |
| Can we anticipate strategy losses or volatility? | [Risk results](docs/risk-study.md) · [Timing, math and inference](docs/forecast-math.md) |
| How can I reproduce the studies? | [Data and commands](research/README.md) · [Record returns](research/README.md#prospective-study) · [Record descriptions and risk](research/README.md#market-descriptions-and-risk-monitor) |

**How to read a label.** Use `REGIME_LABELS[key]` for display and the original key for storage. For example, `inflationary` measures TIP strength relative to TLT. It showed almost no correspondence with the share of volatility articles about inflation. See [the newspaper evidence](docs/public-discourse.md). In a [separate comparison](docs/label-benchmarks.md), none of 21 eligible strategy risk tests established an advantage over a simpler rule. Five labels lacked enough episodes for any eligible test.

## Quick start

From the checkout, run `npm ci` with Node 18 or newer. The package builds CommonJS, ESM and declaration files. This example runs from an ES module in the project.

```js
import { fetchBenchmarkData } from "market-regimes/fetch";
import { measureRegimeSeries, classifyRegimeSeries, regimeStateSeries } from "market-regimes";

const market = await fetchBenchmarkData({ lookbackDays: 1500, fetchM2: false });
const readings = measureRegimeSeries(market);
const flags = classifyRegimeSeries(market);
const states = regimeStateSeries(readings, flags);
console.log(readings.at(-1), flags.at(-1)?.volatile, states.at(-1)?.ages.turbulence);
```

`fetchBenchmarkData` requests seven ETFs from Yahoo Finance. The common SPY/TLT calendar anchors all series. Other ETFs can lack early history and missing observations after inception are carried forward. The optional M2 download uses each month from the 1st of the month two later, by which time it is published. The values are the latest vintage, so later revisions still leak into history. The call rejects if any requested download fails, or if a ticker's prices stop before the last shared date, because a missing or frozen series would still produce normal-looking labels. Pass `fetchM2: false` to do without FRED. Always verify the last complete close before using a reading.

## Market descriptions and NanuQuant

`describeMarket(market)` returns the latest date, detector version, M2 availability, seven confirmed flags with severity and signals, their display names in `labels`, the latest measurements and all 30 state ages. It uses the same confirmation rules as the historical replay. Supply at least 757 aligned closes and keep the start date fixed. Use `requiredLastDate` when fetching a specific close to reject stale ETF quotes before alignment.

The library uses `nanuquant-ts` for reusable statistics. This project owns input timing, classification rules, episode tracking and strategy forecast evaluation. That separation lets a caller use the measurements without adopting a trading policy or the research recorder.

```js
import { describeMarket, measureStrategyRisk } from "market-regimes";
import * as math from "nanuquant-ts";

const snapshot = describeMarket(market); // market from Quick start
console.log(snapshot.date, snapshot.labels.volatile, snapshot.flags.volatile.severity, snapshot.ages.volatile);
console.log(measureStrategyRisk([100, 90, 99], math)); // 10% maximum drawdown
```

`measureStrategyRisk` measures a **realized** window of positive closing NAVs including the entry close. The optional second argument accepts a compatible NanuQuant implementation. The [monitor](research/README.md#market-descriptions-and-risk-monitor) compares these outcomes with predictions saved before entry.

## Measurements

`measureRegimeSeries` only needs strictly increasing ISO dates and matching positive adjusted SPY and TLT closes. Pass optional VIX closes by date in `vix` and as-of breakeven rates in `breakeven10y`. Each output row includes the date. A missing value, insufficient history or undefined statistic gives `null`. Returns are log changes in decimal units. A horizon of 252 returns needs 253 closes.

| Question | Fields | Interpretation |
|---|---|---|
| How large are recent moves? | `meanSquare1`, `meanSquare5`, `meanSquare22`, `downsideMeanSquare22` | Daily squared returns and the downside contribution |
| Is volatility persistent? | `highVolProbability` | Filtered probability of the higher-variance state of a two-state Gaussian model |
| Do returns show serial dependence? | `vr2`, `vr5`, `vr10`, corresponding `Z` suffixes, `modifiedRange` | Overlapping variance ratios, robust statistics and Lo’s normalized modified R/S |
| What is the direction? | `maGap200`, `logReturn252` | Distance from the 200-close mean and trailing log return |
| How unusual is today's stock–bond move? | `turbulence`, `magnitudeSurprise`, `correlationSurprise` | Squared distance, average squared standardized move and the contribution of co-movement |
| What do option prices imply? | `vix`, `vixRank504`, `vixRecord504`, `vixRunAbove3422` | Level, preceding-window rank, strict record and consecutive closes over 34.22 |
| How has inflation compensation changed? | `breakeven10y`, `breakevenChange63` | Level and 63-session change in percentage points |

The [source guide](docs/measurement-sources.md) distinguishes estimator formulas from project choices. For example, 1, 5 and 22 sessions follow Corsi's horizons. Daily squared ETF returns are a proxy for the intraday data used in his paper. A variance ratio below one alone cannot establish price mean reversion.

For direct use, the package exports `varianceRatio`, `modifiedRescaledRange`, `financialTurbulence`, `turbulenceComponents`, `impliedVolatilitySeries` and `filteredHighVolatility`. Keep a fixed start date when replaying the Markov model because refits are anchored to that date.

## Tracking active episodes

`regimeStateSeries(readings, flags)` tracks each measurement and confirmed label independently. It returns `{date, ages}` per session. Zero means off, a positive integer counts consecutive active closes through today and `null` means unavailable. Supply both series on the same calendar. If you omit the flags, their ages are unknown. An unreadable detector also gives a null age and breaks the streak, even if the prior confirmed label persists. The [state rules](src/states.ts) are research hypotheses separate from the published statistics.

Use [the daily replay](research/README.md#daily-reaction-and-exit-study) to compare a forecast on every active close, after confirmation by a second active close, or when an estimate from past runs suggests five tradable intervals remain. It includes exit delays and failed signals.

## Legacy classifications

`classifyRegimeSeries(data)` returns one record per date with `active`, `severity`, `score` and component `signals` for each flag. It ranks each raw score against up to 504 preceding scores, and needs at least 11 of them. The project cutoffs for mild, moderate and severe are 60%, 75% and 90%. Gates can veto a label and an extreme crisis can override the rank. Entering a label takes the same severity for the number of days in a row shown below, so a change of level restarts the count. Leaving takes that many days in a row of "off". An active label can change severity immediately. `signals` also holds the raw score and percentile.

A day a detector could not read, for example before it has enough history, has `unavailable: true`. The field is absent on every other day. An unread day has a score of 0 and counts as "off" for ranking and confirmation, so without this field it looks the same as a calm one. A label that was already confirmed can stay active through it.

| Stable key | Display name | Main inputs | Days to enter / exit |
|---|---|---|---:|
| `volatile` | Elevated SPY volatility | Trailing volatility and historical rank | 2 / 7 |
| `trendDrawdown` | Sustained SPY drawdown | Depth, duration, moving averages | 3 / 10 |
| `choppy` | Range-bound reversals | Crossovers, streaks, variance ratios and direction filters | 3 / 5 |
| `inflationary` | TIP strength relative to TLT | TIP/TLT, DBC, gold and bond returns | 5 / 10 |
| `qe` | SPY above trend with low volatility or negative bond correlation | SPY vs. 50-day mean, equity and bond returns, volatility, correlation and optional M2 | 7 / 10 |
| `crisis` | Equity selloff stress | Drawdowns, correlations and extreme losses | 1 / 10 |
| `newsDriven` | Frequent gaps and outsized moves | Gaps, outliers and kurtosis | 3 / 5 |

The exported `REGIME_LABELS` map also works with saved version 8 records that lack `labels`. The new names leave all gates, severity levels and confirmation periods unchanged. An active flag can persist after the original condition ends. See the [exact rules](docs/regime-rules.md) and [simple benchmarks](docs/label-benchmarks.md).

**`newsDriven` never activated in the corrected historical sample.** Its gate was set on mismatched opening prices. With both prices adjusted the gate stayed closed from July 2002 through April 2026 ([#13](https://github.com/orloworks/market-regimes/issues/13)).

The [news study](docs/news-study.md) uses separate public announcement records. Seven of nine strategies with enough matched dates had more large forecast misses on those days. None of 39 eligible forward-looking comparisons established a reliable predictive advantage. The library works without a news service.

The `qe` and `newsDriven` labels describe market and money-supply proxies. They do not establish a central bank action or news event. `detectAllRegimes` grades the last day by the same rule as the series, without the confirmation days. Give it at least 757 closes so that it can rank against 504 complete readings. `volatile` also ranks volatility within all the history supplied, so its label can still depend on the start date. `detectAllRegimesRaw` and the individual detectors return the ungraded score and gate. See [types and confirmation rules](src/types.ts), [detector logic](src/detectors.ts), [grading](src/grade.ts) and [series logic](src/classify.ts).

**Timing in detector version 8.** Supply $N$ dates, $N$ consistently adjusted closes, $N$ opens where required, and $N-1$ simple returns per ETF. The classifiers reject any other lengths, because arrays that end on different days would leak later data into earlier labels. Return at index $i$ runs from close $i$ to $i+1$. Historical classification now stops at the last completed return. Refresh old cached classifications, and re-fetch old data before relying on gaps or M2. M2 still requires point-in-time vintages for forecasting. `segmentReturnsByRegime` pairs equal array indices and truncates to the shorter input. Align the forward return interval yourself if using it for attribution.

**Upgrading to version 8.** Labels change, so reclassify any stored history.

- `fetchBenchmarkData` rejects instead of returning a series of `NaN` when a download fails, or repeating the last price when a ticker stops early.
- `shouldTransition` is no longer exported. `classifyRegimeSeries` applies the confirmation days.
- `detectAllRegimesRaw` and the individual detectors return `RawReading`, without `severity`. The gate is `active` and the crisis override is `override`, instead of the `_gateActive` and `_crisisOverride` signals.
- `signals` in `classifyRegimeSeries` and `detectAllRegimes` results no longer include `_gateActive` or `_crisisOverride`. Read the gate from `detectAllRegimesRaw`.
- `classifyRegimeSeries` and `detectAllRegimes` throw a `RangeError` when array lengths do not match, including missing `opens`.
- `detectAllRegimes` ranks against every earlier day supplied, up to 504, where it used to skip the first 200.

## Verification

```sh
npm run typecheck
test -f tests/testdata/benchmark-data-full.json || bun run scripts/fetch-testdata.ts
npm test
npm run build
```

The script downloads market history to `tests/testdata/benchmark-data-full.json`, which is not in the repository, and **overwrites any copy already there**. Without that file `npm test` skips the tests that check labels against dated recessions, volatility spikes, inflation and Fed programmes, and prints a warning.

The default tests cover formula checks, deterministic fitting, date alignment and invariance to future data. Event coverage measures how classifications describe selected historical windows. Use the [walk-forward comparison](research/README.md) to evaluate forecast error, downside calibration and a costed sizing rule.

To reproduce the published VIX checks and run the research tests, install [the research dependencies](research/README.md#replaying-the-research), then run `npm run research:papers` and `npm run research:test`. The historical label audit needs the benchmark file. Forecast replays also require your own strategy NAVs. Private strategy definitions, individual results and live recording stores remain outside Git. Installing the package starts no recording jobs and places no orders.

[MIT license](LICENSE)
