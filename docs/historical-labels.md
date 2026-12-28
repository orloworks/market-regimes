# How closely do the flags track historical episodes?

**Volatility is useful as a broad risk indicator. Its extra rules added little over trailing SPY volatility in this sample.** The other legacy labels have partial or missing reference data. Passing all 17 project checks establishes that four flags fired during selected events. We cannot give the seven flags a single historical accuracy score.

## Scope and decision rule

Use detector version 8 unchanged. Check the [published calculations](paper-audit.md#two-partial-replications), [sources behind each label](historical-label-sources.md) and the project's dated tests separately. Report both missed intervals and alerts outside the windows. Then measure risk *after* entry and how often a day-two decision still leaves time to act. Keep the [frozen strategy test](../research/README.md#one-primary-review) separate. None of these retrospective checks authorize an allocation change.

[Reproduce the audit](../research/README.md#historical-label-audit) on the corrected archive. It covers 5,217 closes from July 29, 2005 through April 24, 2026 after 756 warm-up sessions. The dates were used in development. M2 has a publication lag but lacks original vintages. The windows can overlap across flags and only approximate the conditions the signals measure.

## Which parts have external agreement?

No external body assigns the seven daily labels. The [source audit](historical-label-sources.md) distinguishes three claims.

1. An index provider can define a series, or a committee can date an event. [Cboe](https://www.cboe.com/tradable_products/vix/faqs) measures 30-day implied volatility. [NBER](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) dates economic contractions. [FRED](https://fred.stlouisfed.org/series/T10YIE) reports inflation compensation. The [New York Fed](https://www.newyorkfed.org/markets/programs-archive/large-scale-asset-purchases) records asset purchases. These are different quantities.
2. The project chose the proxies, thresholds, weights, severity ranks and entry and exit delays. Even some test windows and pass criteria were adjusted during development. Numerical agreement with a paper or a second implementation verifies a calculation. Reusing the development windows checks behavior on familiar examples.
3. For external agreement we can compare the output with a third-party measure defined separately. For strategy use we can score later outcomes without assuming any regime dates are correct. See the [risk forecasts](risk-study.md).

See also the [monthly newspaper comparison](public-discourse.md). It measures what the financial press discussed, while the stress index measures financial conditions.

### A separate daily stress measure

The US Office of Financial Research defines [positive global FSI](https://www.financialresearch.gov/financial-stress-index/) as above-average financial stress. We used its published zero cutoff without tuning any flag. In the [download](https://www.financialresearch.gov/financial-stress-index/data/fsi.csv), 1,571 of 5,215 matched closes (30.1%) were positive. February 25, 2022 and February 14, 2024 were absent and excluded. Phi is the correlation between two binary series, with zero meaning no linear association.

| Indicator | FSI positive when on | FSI positive when off | Positive FSI days caught | Phi |
|---|---:|---:|---:|---:|
| Crisis | 508/528 (96.2%) | 22.7% | 32.3% | 0.483 |
| Trend drawdown | 714/764 (93.5%) | 19.3% | 45.4% | 0.572 |
| Volatile | 796/1,095 (72.7%) | 18.8% | 50.7% | 0.478 |
| Filtered high-volatility probability ≥ 50% | 955/1,695 (56.3%) | 17.5% | 60.8% | 0.397 |
| Turbulence | 330/1,078 (30.6%) | 30.0% | 21.0% | 0.005 |
| Magnitude surprise | 338/1,075 (31.4%) | 29.8% | 21.5% | 0.015 |

The crisis and drawdown flags concentrate in stressed periods. The two shock flags rank unusual moves against their own recent history and barely distinguish high from low stress. This comparison uses the latest available history by observation date. OFR reports a two-business-day publication lag. Its data never enter the forecasts. The index includes related market inputs, so agreement is descriptive and does not establish statistical independence, an exact crisis boundary or a causal effect. Global stress cannot validate a news event, a monetary policy action or inflation.

## How often do alerts land in the windows?

A target from close A through B contains both closes and only the intervals between them. A decision at close t affects the interval from t+1 to t+2, even when the flag switches off by entry. **Coverage** divides the overlap by all target intervals. **Share inside** divides the same overlap by all intervals held. The last column asks how often we held on dates outside the windows. These three measures have different denominators.

| Flag | Windows passed | Matching closes / target closes | Matching intervals / target intervals | Coverage | Share inside | Held when outside |
|---|---:|---:|---:|---:|---:|---:|
| Volatile | 8/8 | 314/329 | 306/321 | 95.3% | 306/1,096 (27.9%) | 16.1% |
| Crisis | 3/3 | 345/656 | 339/653 | 51.9% | 339/528 (64.2%) | 4.1% |
| Inflationary | 2/2 | 149/183 | 148/181 | 81.8% | 148/1,561 (9.5%) | 28.8% |
| QE | 4/4 | 513/1,519 | 515/1,515 | 34.0% | 515/1,432 (36.0%) | 24.8% |

We exclude unavailable detector readings from both sides of the overlap calculation. For inflationary, the first 131 decision days after warm-up precede the first DBC quote. That leaves 5,084 usable one-close-delay intervals. The outside rate is 1,413 held intervals divided by 4,903 outside the targets.

The [tests](../tests/convergence.test.ts) allow an already-active flag. Crisis starts its clock at a 15% SPY drawdown when available. Its three apparent zero-day lags become **33, 25 and 88 sessions** from the first target close through next-close entry. QE and the 2022 bear only require timely entry. Severity is untested. Trend drawdown has spot checks, choppy lacks dated targets and news-driven never activated on corrected opens.

## Does the reference choice change the answer?

- **Volatility.** Rebuilding VIX > 30 for at least 10 observations from Cboe reproduced every project window. Directly acting on VIX > 30 alone covered 313/321 intervals with 313/449 inside. That comparison favors the input used to define the targets. The broad flag stayed on for up to 61 additional intervals after a target ended, sometimes through another spike.
- **Whaley.** The [original four runs](paper-audit.md#two-partial-replications) used more than 20 observations above 34.22. From 2010 onward, one qualifying run occurred, March 5 to April 24, 2020. The broad flag covered 35/35 intervals and was active for 777 intervals overall. Waiting until day 21 to know the run qualified left **14/35** intervals after next-close execution. Backdating the confirmed signal to day one would give it credit for information unavailable then.
- **Crisis.** Scoring only [NBER contraction months](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) removes the two peak months and the 2022 bear. Coverage becomes 265/418 (63.4%), with 265/528 (50.2%) inside. An equity selloff can occur during economic expansion.
- **Inflationary.** Both sustained 2.5% [breakeven](https://fred.stlouisfed.org/series/T10YIE) windows reproduced. A direct threshold using the previous available rate covered 177/181 intervals with 177/425 inside. The ETF momentum signal can fire when inflation compensation is rising from lower levels. Neither check dates realized CPI inflation.
- **QE.** Replacing just the first response window with the [announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20081125b.htm) through [mortgage purchase completion](https://www.newyorkfed.org/markets/mbs) moved first entry from 44 to 171 sessions after the start, beyond the project's 90-session limit. First-window coverage fell from 111/316 to 93/337. The label measures a market response with considerable delay.

## Did risk persist after the fill?

For this exploratory check, high risk means annualized sample standard deviation of the **next 21 SPY simple returns after entry** of at least 20%, using 252 sessions per year. The cutoff and horizon match the existing volatility gate. We require a full trailing window after warm-up and a complete future window. At a one-close delay, 1,086 of 5,174 outcomes (21.0%) qualified. Adjacent observations overlap heavily.

| Reading at decision | Risk high when on | Risk high when off | Share of high-risk outcomes caught |
|---|---:|---:|---:|
| Confirmed volatile | 637/1,096 (58.1%) | 11.0% | 58.7% |
| Trailing SPY volatility ≥ 20% | 649/1,086 (59.8%) | 10.7% | 59.8% |
| VIX > 30 | 391/447 (87.5%) | 14.7% | 36.0% |
| Filtered high-volatility probability ≥ 50% | 762/1,692 (45.0%) | 9.3% | 70.2% |

Even among entries whose **first held interval** fell outside the project VIX windows, high volatility followed 350/790 flagged decisions (44.3%) and 434/4,063 unflagged ones (10.7%). This partition is retrospective. The next 21 sessions can include a new spike. Counting every outside alert as an error would miss real risk. The simpler trailing rule had similar or slightly better coverage and precision at one, two and five closes. These are descriptive differences on one history.

## How much time remained for individual strategies?

We independently recomputed both shock states from SPY and TLT log returns using NumPy sample covariance, a linear solve and a strict rank against the previous 252 scores. Each matched the package on **all 5,217 closes**. This verifies the implementation of our selected thresholds. The [papers](measurement-sources.md#stockbond-turbulence-and-its-two-components) do not prescribe our ETF pair or thresholds.

Count each observed run once at day two. At delay d, a full interval requires the original run to remain active through day 2+d+1. A restart cannot rescue an expired signal.

| State | Reached day two | Still active at next fill | Full interval after 1 close | After 2 | After 5 |
|---|---:|---:|---:|---:|---:|
| Turbulence | 205 | 63 | 36 (17.6%) | 16 | 4 |
| Magnitude surprise | 199 | 72 | 36 (18.1%) | 15 | 4 |

The [individual strategy replay](reaction-study.md) uses **every** decision from day two onward, including exits. That weights longer runs more heavily. Of 352 established turbulence dates, 84 retained a full interval at the next close. Median reduction in squared return forecast error among nine eligible strategies was +0.76%, +0.26% and −0.10% at delays of one, two and five closes. Magnitude surprise yielded +0.55%, +0.10% and +0.11%. The metric measures forecast accuracy. Portfolio returns require a separate test. No comparison among 696 eligible tests cleared the joint screen. The prospective recorder must accumulate new observations before a confirmatory claim.
