# Audit of v7 regime claims and the original weekly pilot

This records the original checkout at [7bba3d7](https://github.com/orloworks/market-regimes/tree/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9). References to the former README, timing bug and unadjusted opens below describe that version. Version 8 corrects the timing and opening-price code. The [expanded study](strategy-results.md) reruns the corrected pilot and compares alternatives. The [paper checks](../research/papers.py) now use the compiled package.

**No reliable improvement emerged in this pilot.** On ten cached Composer backtests, adding five flags to strategy and market data reduced next-week return prediction error for two strategies. Neither gain held up across both halves of the evaluation period. None improved the volatility forecast with the primary model. The historical rules and strategies could both have been fitted to these years.

The [repo tests](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/tests/convergence.test.ts#L158-L196) check whether the detectors fire during historical events. The [forecast comparison](#weekly-forecast-comparison) below scores later outcomes. The [paper checks](#two-partial-replications) reproduce selected historical results from the source PDFs. Each exercise answers a different question. Page references are printed journal pages.

## What has been reproduced?

| Evidence | Scope | Check |
|---|---|---|
| Historical result | Giot's 15 rank-21 events and four horizon means, Whaley's four sustained runs | [Archive replay](../research/papers.py) |
| Worked example | Both directions in Kinlaw and Turkington's two-asset illustration | [Normalization and sample moments](measurement-sources.md#stockbond-turbulence-and-its-two-components) |
| Independent arithmetic | Variance ratios, modified R/S, forward filtering, shock ranks and realized risk | [Estimator tests](../tests/measurements.test.ts), [shock comparison](../research/label_audit.py), [risk parity](../research/test_monitor.py) |
| Definition and adaptation | Seven labels, 23 state thresholds and the forecast design | [Rule book](regime-rules.md), [mathematics](forecast-math.md), [forecast papers](forecast-sources.md) |
| External comparisons | Selected dated windows, OFR stress and US newspaper coverage | [Historical audit](historical-labels.md), [language and attention](public-discourse.md) |

The first two rows address specific published results. Correct arithmetic alone does not validate a name, activation threshold or trading decision.

## Check the forecast date first

The [fetcher](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/fetch.ts#L278-L288) produces *N* prices and *N − 1* returns. Return `i` ends on date `i + 1`. For [date `i`](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/classify.ts#L94-L100), the [classifier takes `i + 1` entries](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/classify.ts#L40-L55) from both arrays, exposing tomorrow's return. I classified the first 25 and then 26 dates of the local benchmark fixture, keeping one fewer return than prices. Adding September 4, 2002 changed September 3's volatile label from severe to off.

Align inputs by return end date and check that appending future data leaves every prior signal unchanged. [Segmentation](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/classify.ts#L210-L230) pairs equal array indices. For each strategy, pair the confirmed state with returns starting at the next executable price. Compare forecasts with and without the state on untouched later periods, account for overlapping returns and report how many distinct episodes support the estimate.

## Weekly forecast comparison

Use ten private historical Composer NAV series, each with 3 basis points of modeled slippage. The sample was selected before this pilot and contains related variants. All held periods end by April 20, 2026, the last complete holding period available in the benchmark snapshot.

1. For a week’s final session, use prices through that close and returns **ending** by that close. The replay corrects the seven return slices in memory, leaving the checkout unchanged. It verifies SPY volatility against a direct trailing calculation. Use [v7](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/types.ts#L30) confirmed volatile, trend drawdown, choppy, inflationary and crisis flags. Omit QE because [M2](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/fetch.ts#L118-L143) has observation dates without publication vintages. Omit news-driven because the [gap measure](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L630-L645) mixes [unadjusted opens and adjusted closes](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/fetch.ts#L169-L187).
2. Start at the **next session’s close**. End at the first close after the following weekly signal. These holding periods share endpoints without sharing daily returns. Predict percentage NAV return and, separately, annualized sample standard deviation of the period’s daily returns. The NAV series already reflect internal costs. No additional allocation trades are simulated.
3. Fit separate models for each strategy and target. Both use 21-session strategy return and volatility, drawdown from the strategy’s 63-session high, SPY 21-session volatility, 252-session drawdown and 63-session return, and 21-session SPY–TLT correlation. Add the five binary flags together to the second model. Also score the expanding historical mean.
4. Train on at least 104 **completed** weeks. Skip the immediately preceding outcome, which still needs one more close. Refit expanding ridge regressions weekly with training-only standardization and an unpenalized intercept. The objective is mean squared error plus 0.1 times the squared slope norm. Floor volatility forecasts at zero.
5. Score each strategy on exactly the same weeks for both models. Gain equals `100 × (1 − MSE with flags / MSE without flags)`. Positive means smaller forecast errors. The comparison does not correct for strategy selection or multiple testing.

Individual strategies and their results are private, so only medians and counts across them appear here.

The median changes in mean squared error were **3.12% worse for returns and 3.91% worse for volatility**. In comparison, the baseline using continuous features beat the historical mean on volatility for 9 of 10 strategies.

Changing the ridge penalty to 0.01 or 1 kept both median gains negative. At higher slippage, only nine strategies had matching cached versions and histories. At 10 and 25 basis points respectively, two and one of those nine had lower return error with flags. No volatility forecast improved at either cost in that check.

**Limits.** Seven versions had no scored weeks after their recorded last semantic update. The other three still share history with detector development. The benchmark ends April 24, before the April 26 detector commit. Weekly refits keep later outcomes out of the regressions, but this entire pilot is retrospective. It measures the extra value of these five labels in one model. It cannot rule out a useful particular signal, a change in downside risk, or a different horizon.

## A decisive test

Freeze the strategy universe, strategy versions, detector code, model, horizon and primary loss before collecting the holdout. Log the forecast and the data available at every decision, including any strategy branch and holdings known before execution. Keep revisions as new versions. Include failed or retired strategies under a prespecified inclusion rule. Never backfill today’s winning variants as though they existed throughout history.

For each strategy, compare the same forecasts with and without the flags. Report the direct gain and the count of separate activations. Compare with the underlying continuous signals to see whether thresholds improve forecasts. Use a joint resampling procedure such as [Romano and Wolf](https://users.ssc.wisc.edu/~behansen/718/RomanoWolf2005.pdf) for any claims across many strategies or outcomes. For an unpenalized nested linear model, [Clark and West, section 2](https://www.kansascityfed.org/documents/5368/pdf-RWP05-05.pdf) describe an adjusted test of incremental predictive content. The raw loss comparison here instead evaluates actual forecast accuracy.

If the intended decision is to reduce exposure, define an adverse event in advance, such as a breach of a fixed loss budget from entry over the next week. Compare event probabilities with Brier scores and calibration. Test a fixed exposure rule against both normal exposure and a constant reduction with the same average exposure. Charge overlay trading costs and measure missed rebounds. Treat this as a separate test.

## Two partial replications

**[Giot, Exhibit 6, rank 21](https://doi.org/10.3905/jpm.2005.500363).** From [Cboe’s old VIX archive](https://www.cboe.com/tradable-products/vix/vix-historical-data/) and [OEX closes](https://cdn.cboe.com/api/global/us_indices/daily_prices/OEX_History.csv), align dates, use the preceding 504 common sessions for two years, and identify strict new highs in the original implied volatility index. The 15 signals from August 1994 through January 2003 yield the following mean forward log returns. The paper’s 60-day result differs by 0.00546 percentage point. This is one row, with overlapping outcomes. The other ranks and Newey–West standard errors remain unverified.

| Sessions | Paper | Recalculated |
|---:|---:|---:|
| 1 | 1.06% | 1.0645% |
| 5 | 2.85% | 2.8541% |
| 20 | 6.02% | 6.0222% |
| 60 | 10.65% | 10.6555% |

**[Whaley, pp. 102–104, note 9](https://www.whaley.info/_files/ugd/1362e1_436ab1bb3c504593afa818c471e08668.pdf).** Use the paper’s published 0.9727 multiplier on pre-September 22, 2003 VXO, then [Cboe VIX](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv) through October 31, 2008. Using the paper’s threshold of 34.22 for more than 20 consecutive observations reproduces all four episodes exactly. The current archive’s empirical 95th percentile using this multiplier is 34.2293. The [repo targets](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/scripts/generate-episode-targets.ts#L32-L33) use 30 for at least 10 sessions. The two rules define different events.

| Start | End | Observations |
|---|---|---:|
| 1987-10-16 | 1987-12-22 | 47 |
| 1988-01-08 | 1988-02-08 | 22 |
| 2002-08-28 | 2002-10-31 | 46 |
| 2008-09-26 | 2008-10-31 | 26 |

## Pagan & Sossounov · Bull and bear markets

[Journal article](https://doi.org/10.1002/jae.664), online 2002, issue 2003, pp. 24–29 and Appendices A–B, pp. 44–45. Use monthly US prices from Schwert and the S&P series, January 1835–May 1997. Find extrema over eight months on each side, alternate turns, censor endpoints and require 16-month cycles. A four-month minimum phase has an exception. Page 26 specifies a 20% one-month fall. Appendix B says a rise or fall exceeding 20%. Document the interpretation and check both against Table I, p. 29. Completed bears average 15 months and only 60% meet the paper's large-decline criterion.

The [README](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/README.md#L424) makes both duration and depth mandatory and claims the same algorithm. [Crisis](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L79-L86) and [trend drawdown](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L255-L295) scale daily SPY drawdown from a trailing 252-day high by 20%. The paper's retrospective turns require future prices.

## Ang & Chen · Equity correlations

[Journal article](https://doi.org/10.1016/S0304-405X%2802%2900068-5), 2002, pp. 453–457, 464–469. Use 1,852 Wednesday-to-Wednesday observations from July 1963 through December 1998. Compute correlations when standardized excess returns of a US equity portfolio and the CRSP value-weighted market both exceed the same upside or downside threshold (0, 0.5, 1 or 1.5 standard deviations in magnitude). Measure the weighted root mean square distance from bivariate-normal conditional correlations. Table 4, panel B, p. 468, gives observation-weighted H of 0.147 for the smallest size quintile and 0.010 for the largest.

The [README](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/README.md#L425) attributes a stock–bond result to this equity study. The [21-day SPY–TLT correlation, 0.50 scaling and +0.30 override threshold](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L102-L158) are project choices.

## Lo & MacKinlay · Variance ratios

The [1988 journal article](https://doi.org/10.1093/rfs/1.1.41), pp. 44–53, reports only heteroskedasticity-robust test statistics in Table 1a. The 1987 Wharton working paper also reports conventional statistics (p. 51, note 15 and p. 66). Use 1,216 weekly CRSP NYSE–AMEX observations from September 6, 1962 through December 26, 1985, overlapping log returns and bias-adjusted variance estimators. For aggregation periods of 2, 4, 8 and 16 weeks, equal-weighted ratios are 1.30, 1.64, 1.94 and 2.05. Table 1b changes the base interval to four weeks.

The [README](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/README.md#L222-L226) overinterprets the sign. A ratio below one suggests negative weighted serial correlation. It cannot establish price mean reversion (pp. 41, 48, 60–61). [Choppy](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L308-L388) takes the minimum capped at one over 2, 5 and 10 days from 63 SPY returns, uses [uncorrected variances](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/helpers.ts#L64-L67) and adds a 0.85 cutoff, crossovers, volatility and direction filters.

## Giot · Forward index returns

[Journal article](https://doi.org/10.3905/jpm.2005.500363), 2005, pp. 97–99, Exhibits 6–7 and notes 2, 6–7. Use the original S&P 100 VIX from August 1, 1994 and Nasdaq 100 VXN from June 2, 1997 through January 31, 2003. Today's S&P 500 VIX changes the underlying. Rank implied volatility against the preceding two years through yesterday in five-percentile steps. Rank 21 exceeds the prior maximum. Estimate mean forward index log returns over 1, 5, 20 and 60 days by rank with Newey–West standard errors. The Nasdaq rank-21 mean at 60 days was 27.19% from only 11 observations.

The [README](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/README.md#L198) claims superiority over levels and [attributes 60/75/90 cutoffs to Giot](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/README.md#L437). The exhibits establish neither claim. [Volatile](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L198-L231) ranks 21-day realized SPY volatility and requires at least 20% annualized volatility. [Classification](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/classify.ts#L127-L154) ranks that score again against up to 504 prior scores and applies [project-wide severity cutoffs](https://github.com/orloworks/market-regimes/blob/7bba3d7676b98c9e888cc6e096cc4c2cf11c48a9/src/detectors.ts#L35-L45).
