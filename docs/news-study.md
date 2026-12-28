# Do announcements disrupt technical forecasts?

**Large misses were somewhat more common on the announcement days we measured. We found no dependable warning signal.** Seven of nine strategies with at least 100 matched announcement days had more large misses. The median increase was 1.15 percentage points. For SPY the corresponding increase was 1.29 points, with a 95% interval from −1.01 to +3.56. This sample remains compatible with no increase.

The study compares monetary policy statements, meeting minutes, inflation updates and jobs updates with other trading days. Other news can occur on either side. Emergency policy actions can respond to a selloff already underway. A daily association cannot establish causation or identify which headline moved a strategy.

[Run the study or supply a news export](../research/README.md#news-and-forecast-misses). The [forecast code](../research/news.py) and [event reader](../research/news_inputs.py) leave the seven price labels, including `newsDriven`, unchanged. The [monthly press study](public-discourse.md) asks a different question about public descriptions.

## How often did a forecast miss by a wide margin?

At each close, forecast the next close-to-close simple return using only previously observed market and strategy data plus weekday. Tag a **large miss** if the absolute forecast error exceeds twice the sample standard deviation of the previous 21 daily returns. Exactly twice does not qualify. Zero or missing volatility gives no observation. This is a practical scale for comparing strategies, without any assumption of normally distributed errors.

For SPY, the first scored return ended August 2, 2007 and the last ended April 24, 2026. Before matching, 57 of 747 announcement days had a large miss, compared with 275 of 3,965 other days. For each announcement day, use the average miss rate on all days with none of the tracked releases in the same calendar year, weekday and prior-close VIX range (below 20, 20 to below 30 or at least 30). Drop days without a match. Give each matched announcement day equal weight. A day with several events counts once in the combined row.

| SPY event | Matched days | Large misses | Matched comparison rate | Difference in percentage points |
|---|---:|---:|---:|---:|
| Any tracked announcement | 745 | 7.65% | 6.36% | +1.29 |
| Scheduled Fed statement | 149 | 10.07% | 6.89% | +3.18 |
| Unscheduled Fed statement | 12 | 25.00% | 8.06% | +16.94 |
| Fed minutes | 149 | 6.71% | 6.46% | +0.25 |
| CPI update | 239 | 5.44% | 6.93% | −1.49 |
| Employment update | 229 | 8.30% | 5.42% | +2.87 |

The largest difference rests on **three misses in twelve matched unscheduled events**. The sample is too small to generalize. The comparison days can occur later in the year, so matching is retrospective only. The report resamples whole matched years 2,000 times, preserving repeated use of comparison dates within each year. It reports percentile intervals when at least five years are available. These descriptive intervals are pointwise and assume that resampling years is informative. They do not adjust for trying several categories. The ten strategy histories are related simulations with different start dates.

## What could we have known in time?

For a decision at close $t$, entry is at $t+1$. The first return we can earn ends at $t+2$. We tested two signals separately.

1. **Advance schedule.** Would the original annual Fed plan have put a meeting end on $t+2$? Forecast that interval's signed return, absolute move and probability of a large miss. Use the [prior publications](../research/fomc-plans.csv) for 2007–2026, only after their publication date. For example, the [May 2019 announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20190517a.htm) lists March 17–18, 2020. The test keeps March 18 even though the [actual intervention](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200315a.htm) came on Sunday, March 15. Through April 24, 2026, 154 planned dates and 153 scheduled statements shared 145 dates. Using the final calendar would erase those differences.
2. **Already released.** Did a Fed statement or minutes become public since the preceding close and by $t$? Predict the probability of a large miss at $t+2$ and the strategy's downside deviation, maximum drawdown and realized volatility over the five returns from $t+1$ through $t+6$. This excludes the initial move into the decision close and the move into entry.

The probability forecast asks whether the ordinary technical model will miss by a wide margin. That underlying prediction will be made at $t+1$. The warning model uses only features at $t$ and earlier out-of-sample miss labels already realized by $t$. The miss itself becomes known at $t+2$. The additional training stage reduces the available sample.

### Forecast results

Use [expanding ridge regression and risk definitions](forecast-math.md) with the seven technical controls, three trailing five-session risk measures, continuous VIX and four decision-weekday indicators. The other model adds one event flag. Each fit requires 504 settled training examples after 756 market closes and 63 strategy intervals. Train on active and inactive dates. Score on the same event decisions in both models, including failed warnings. The report also records all-day scores.

For the binary warning, clip the linear estimate to zero through one and use squared probability error (Brier score). For continuous targets use squared error. Gain equals 100 times one minus the ratio of the event model's loss to the technical model's loss. Positive means less error. Require at least 100 event decisions, 20 observed starts from off, variation in the flag and positive baseline loss. Apply the [joint 95% interval calculation](forecast-math.md#comparing-errors-and-handling-many-tests) across eligible strategy tests with 2,000 shared 63-session circular block resamples. SPY is a separate descriptive reference.

| Information available at decision | Forecast | Eligible strategies | Median error reduction |
|---|---|---:|---:|
| Fed release already observed | Large miss on first held interval | 9 | −0.33% |
| Fed release already observed | Five-session downside deviation | 9 | −0.59% |
| Fed release already observed | Five-session maximum drawdown | 9 | −0.65% |
| Fed release already observed | Five-session volatility | 9 | −1.35% |
| Original Fed schedule | Large miss, signed return and absolute move | 1 per target | Single strategy only |

**All 39 joint intervals included zero.** Only one simulation had enough planned events for the advance tests. The large-miss warning and year resampling were added after the initial descriptive replay. These are exploratory comparisons on previously studied data. They provide no basis for a blanket instruction to disable technical signals on news days.

## Source and time boundaries

- The [San Francisco Fed USMPD](https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/) supplies Eastern timestamps and scheduling status. Read only the statements and minutes sheets. The replay assumes immediate public availability at the recorded timestamp. It excludes intraday price surprises and avoids counting press conferences twice. This historical database cannot verify a particular vendor's receipt time.
- The St. Louis Fed's ALFRED archives list [CPI](https://alfred.stlouisfed.org/release/downloaddates?rid=10) and [Employment Situation](https://alfred.stlouisfed.org/release/downloaddates?rid=50) update dates. Their download notes allow revisions and fallback dates. These observations enter retrospective grouping only. We assign a date to that session or the next session on holidays. Exact publication times are unavailable in these files.
- We use the first full annual schedule for each year, including the [combined 2025 and 2026 announcement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20240809a.htm). Later amendments stay out. The replay uses the actual XNYS session calendar, including early closes, and assumes session dates were known. Weekend releases map to the next close.
- A separate [news service export](../research/README.md#input-from-a-separate-news-service) can replace the public archives. The event must have occurred and been published, received and scored before it can inform a forecast. Missing coverage remains unknown. This replay included no general headline feed, article sentiment or company-specific news.

## Parked extension — unexpected news and surprise magnitude

Could an unexpected headline or the size of a release surprise help predict when a strategy's technical forecast will fail? This remains outside the active study. News collection and sentiment scoring would stay in a separate service.

If revisited, compare first-released figures with expectations recorded before publication. Test unscheduled headlines and sentiment separately. Use only information available by the decision close and compare against both the technical baseline and the existing announcement flag on the same dates. Keep same-day explanations separate from warnings that arrive in time to act.
