# market-regimes

A TypeScript library for measuring market conditions at each close, plus a research harness for testing whether a measurement helps forecast an individual strategy.

**The seven legacy flags are heuristics.** They can overlap. Their weights, thresholds and confirmation periods were chosen in this project. The research API exposes alternative measurements separately so you can examine the underlying quantities before making a classification.

- [Measurement formulas, original papers and adaptations](docs/measurement-sources.md)
- [Strategy results for ten historical backtests](docs/strategy-results.md)
- [Reproduce the studies or evaluate your own NAVs](research/README.md)
- [Audit of the earlier academic claims and timing bug](docs/paper-audit.md)

## Quick start

From the checkout, run `npm ci` with Node 18 or newer. The package builds CommonJS, ESM and declaration files. This example runs from an ES module in the project.

```js
import { fetchBenchmarkData } from "market-regimes/fetch";
import { measureRegimeSeries, classifyRegimeSeries } from "market-regimes";

const market = await fetchBenchmarkData({ lookbackDays: 1500, fetchM2: false });
const readings = measureRegimeSeries(market);
const flags = classifyRegimeSeries(market);
console.log(readings.at(-1), flags.at(-1)?.volatile);
```

`fetchBenchmarkData` requests seven ETFs from Yahoo Finance. The common SPY/TLT calendar anchors all series. Other ETFs can lack early history and missing observations after inception are carried forward. The optional M2 download uses each month from the 1st of the month two later, by which time it is published. The values are the latest vintage, so later revisions still leak into history. The call rejects if any requested download fails, or if a ticker's prices stop before the last shared date, because a missing or frozen series would still produce normal-looking labels. Pass `fetchM2: false` to do without FRED. Always verify the last complete close before using a reading.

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

## Legacy classifications

`classifyRegimeSeries(data)` returns one record per date with `active`, `severity`, `score` and component `signals` for each flag. It ranks each raw score against up to 504 preceding scores, and needs at least 11 of them. The project cutoffs for mild, moderate and severe are 60%, 75% and 90%. Gates can veto a label and an extreme crisis can override the rank. Entering a label takes the same severity for the number of days in a row shown below, so a change of level restarts the count. Leaving takes that many days in a row of "off". An active label can change severity immediately. `signals` also holds the raw score and percentile.

A day a detector could not read, for example before it has enough history, has `unavailable: true`. The field is absent on every other day. An unread day has a score of 0 and counts as "off" for ranking and confirmation, so without this field it looks the same as a calm one. A label that was already confirmed can stay active through it.

| Flag | Main inputs | Days to enter / exit |
|---|---|---:|
| `volatile` | Trailing SPY volatility and its historical rank | 2 / 7 |
| `trendDrawdown` | Drawdown, duration, moving averages | 3 / 10 |
| `choppy` | Crossovers, streaks, a heuristic variance ratio and direction filters | 3 / 5 |
| `inflationary` | TIP relative to TLT, DBC, gold and bond returns | 5 / 10 |
| `qe` | Market proxies and optional M2 growth | 7 / 10 |
| `crisis` | Drawdowns, correlations and extreme losses | 1 / 10 |
| `newsDriven` | Gaps, outliers and kurtosis | 3 / 5 |

**`newsDriven` is currently always off.** Its gate was set on mismatched opening prices. With both prices adjusted it stays closed on every day from 2002 to April 2026 ([#13](https://github.com/orloworks/market-regimes/issues/13)).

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
bun run scripts/fetch-testdata.ts   # once, for the real-history tests
npm test
npm run build
```

The script downloads market history to `tests/testdata/benchmark-data-full.json`, which is not in the repository, and **overwrites any copy already there**. Without that file `npm test` skips the tests that check labels against dated recessions, volatility spikes, inflation and Fed programmes, and prints a warning.

The default tests cover formula checks, deterministic fitting, date alignment and invariance to future data. Event coverage measures how classifications describe selected historical windows. Use the [walk-forward comparison](research/README.md) to evaluate forecast error, downside calibration and a costed sizing rule.

[MIT license](LICENSE)
