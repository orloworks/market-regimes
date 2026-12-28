# Do the extra rules help?

**Use the labels to describe observable conditions. Prefer the simple rule as a starting point for a forecast.** The confirmed selloff flag and a single drawdown threshold identified almost the same number of above-average stress days. In a separate replay of ten related strategy backtests, only two labels had enough distinct episodes for any formal comparison. None of the 21 eligible comparisons established a forecast advantage in either direction.

See [the display names](../README.md#legacy-classifications), [full rules](regime-rules.md), [reproduction commands](../research/README.md#single-rule-comparisons) and [implementation](../research/benchmarks.py). The detector remains at version 8. These exploratory comparisons use the development history and project-selected thresholds. They leave the prospective recorders unchanged.

## What changes when we simplify?

Each comparison drops the severity rank, entry and exit delays and all gates except the one shown. For gaps we also fix the threshold. All windows end at the decision close. We use consistently adjusted prices, lag the archived M2 values by two months and exclude 756 warm-up closes. The remaining history runs from July 29, 2005 through April 24, 2026. A missing observation removes the day from both sides. The first 131 closes lack DBC for the original TIP/TLT flag.

| Stable key | Single rule | Matched closes | Flag on | Rule on | Both on |
|---|---|---:|---:|---:|---:|
| `volatile` | Annualized sample volatility of 21 SPY returns ≥ 20% | 5,217 | 1,096 | 1,086 | 944 |
| `trendDrawdown` | SPY ≥ 10% below its 252-close high | 5,217 | 765 | 860 | 651 |
| `choppy` | At least two crossings of the 50-close SPY mean within 42 closes | 5,217 | 1,384 | 3,127 | 1,350 |
| `inflationary` | TIP/TLT ratio gain > 2% over 63 sessions | 5,086 | 1,561 | 1,802 | 1,316 |
| `qe` | SPY above its 50-close mean | 5,217 | 1,432 | 3,657 | 1,264 |
| `crisis` | SPY > 15% below its 252-close high | 5,217 | 528 | 508 | 395 |
| `newsDriven` | At least five absolute opening gaps > 1.5% on average per ETF over 21 sessions, using SPY and QQQ | 5,217 | 0 | 252 | 0 |

The output's Jaccard overlap divides days when both are on by days when either is on. Two quiet readings earn no agreement credit. For example, the two selloff rules shared 395 of 641 active dates. Confirmation can keep a label active even after the simple condition ends. This comparison bundles all differences in the rules and cannot isolate the value of an individual gate.

## How do they line up with other measures?

For each row we match the flag, simple rule and reference on the same observed closes. **Share inside** is the fraction of active dates with the reference present. **Coverage** is the fraction of reference dates captured. High share inside can coexist with many misses. The underlying counts are in the report's `agreement` tables.

| Key | Reference | Flag share inside | Rule share inside | Flag coverage | Rule coverage |
|---|---|---:|---:|---:|---:|
| `volatile` | [Cboe VIX](https://www.cboe.com/tradable_products/vix/faqs/) > 30 | 35.2% | 39.2% | 86.0% | 94.9% |
| `trendDrawdown` | [OFR global stress index](https://www.financialresearch.gov/financial-stress-index/) > 0 | 93.5% | 94.7% | 45.4% | 51.8% |
| `choppy` | 63-session SPY path efficiency ≤ 10% | 60.5% | 50.7% | 42.0% | 79.5% |
| `inflationary` | [10-year breakeven](https://fred.stlouisfed.org/series/T10YIE) higher than 63 sessions earlier | 84.1% | 82.7% | 49.1% | 55.8% |
| `qe` | [Purchase-related windows](historical-label-sources.md#quantitative-easing) with unshifted first start | 34.6% | 32.8% | 32.1% | 77.9% |
| `crisis` | OFR global stress index > 0 | 96.2% | 99.8% | 32.3% | 32.3% |
| `newsDriven` | No matched event archive | — | — | — | — |

- **Volatility and stress.** VIX reflects option prices. The 30 cutoff is ours. OFR defines positive values as above-average stress. We use OFR observation dates retrospectively, excluding two absent dates. Of 1,571 positive dates, the confirmed selloff flag caught 508 and the drawdown rule caught 507. Neither identifies all forms of financial stress.
- **Reversals.** Path efficiency is absolute net price change divided by the sum of absolute daily price changes over the same 63 intervals. A flat path with zero denominator is unknown. We chose 10% as a transparent check on limited net movement. This uses the same prices, so it offers no independent evidence of public agreement. The extra gates concentrate alerts but miss more low-efficiency paths.
- **Relative strength.** We compare the direction of lagged breakevens, using each close's latest strictly earlier observation. Duration differences between TIP and TLT can also drive the ratio. For realized inflation or [press attention to inflation](public-discourse.md), use a separate series.
- **Equity conditions.** The policy check tests the old name. We use November 25, 2008 through March 31, 2010 for the first window and retain the three later [project windows](../tests/testdata/targets/qe-regime-dates.json). These are approximate spans around [Fed purchases](https://www.newyorkfed.org/markets/programs-archive/large-scale-asset-purchases). A user who needs a policy date should consult the policy record directly. Lagging M2 cannot remove revisions to published history.
- **Gaps.** The simple rule found large gaps on a rolling basis. The stricter confirmed detector had zero activations after correcting opening prices. Its forecast performance and news attribution remain unmeasured. [Timestamped news](public-discourse.md#where-a-news-service-belongs) would be a separate input.

## Do the flags forecast individual strategy risk better?

For each of ten archived simulations, estimate two expanding ridge models with identical [risk controls and continuous VIX](forecast-math.md#what-the-competing-models-know). Give one model the simple binary rule and the other the confirmed binary flag. Also retain each model's gain relative to controls alone. Neither model uses the reference categories above. All three are scored on the same observed decision dates for that pair, including days when both are off. This measures the effect of replacing a rule across the calendar. It can dilute effects confined to rare active days. The [conditional study](risk-study.md) addresses that separate question.

Predict downside deviation, maximum drawdown and realized volatility over five returns after entry at the next close. For the two- and five-close sensitivities, retain the same decision dates. At each decision use only settled training outcomes, with at least 504 available even for the longest delay. Keep observations when a signal ends before entry. [Timing, targets, penalty and confidence intervals](forecast-math.md) follow the risk replay.

The primary comparison is the percentage reduction in mean squared error, $100(1-\mathrm{MSE}_{flag}/\mathrm{MSE}_{rule})$. Positive favors the flag. Require variation in both signals, at least 100 active test closes, at least 20 observed flag starts from off and nonzero rule error. Draw 2,000 shared resamples of 63-session circular calendar blocks for simultaneous 95% intervals over all eligible next-close comparisons. The other delays and controls-only comparisons are diagnostics.

| Key | Most observed starts in any strategy's test period | Eligible strategies | Eligible risk comparisons |
|---|---:|---:|---:|
| `volatile` | 18 | 0 | 0 |
| `trendDrawdown` | 9 | 0 | 0 |
| `choppy` | 35 | 6 | 18 |
| `inflationary` | 17 | 0 | 0 |
| `qe` | 24 | 1 | 3 |
| `crisis` | 10 | 0 | 0 |
| `newsDriven` | 0 | 0 | 0 |

For the six eligible reversal comparisons per target, the median change was **+0.01%** for downside, **+0.12%** for drawdown and **−0.28%** for volatility. All 21 simultaneous intervals included zero. A lack of eligible runs leaves five labels unresolved. These are related simulations with overlapping outcomes and possible strategy selection and revision effects. No return or allocation advantage follows from this test.
