# Replaying the research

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
