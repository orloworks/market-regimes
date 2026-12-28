# Do the labels mean what market commentators mean?

**The strongest use case is explaining the price conditions a strategy encountered.** The seven flags are overlapping descriptions with different clocks. Their names can imply more than their inputs can establish. The most defensible headline is that the tool measures specific market behavior and lets users test what followed.

## Three competing claims

1. **A market regime classifier.** The case for this description is consistency. Fixed inputs, a fixed historical start and versioned rules give repeatable labels. The objection is that the seven flags mix realized risk, price paths, relative performance, possible causes and policy. There is no common external answer key or calibrated probability of being correct.
2. **A shorthand for the financial conversation.** A volatility label should often coincide with concern about volatile markets. A stronger test asks whether a label tracks the specific topic its name suggests after allowing for the volume of attention to markets generally. The newspaper comparison below finds limited support for that stronger reading.
3. **A tool for investigating strategy behavior.** This is the most useful claim to test. A reader can identify the drivers of a flag, compare strategies over matching dates and see what remained after a delay. Whether the labels improve an analyst's explanations still needs a blinded user study. Whether they improve forecasts has a separate [retrospective test](risk-study.md) and [prospective protocol](../research/README.md#prospective-study).

## Evidence from newspapers

We paired the fraction of observed trading closes with each confirmed label active in a month with the US [Equity Market Volatility tracker](https://www.policyuncertainty.com/EMV_monthly.html) from Scott Baker, Nicholas Bloom, Steven J. Davis and Kyle Kost, [*Policy News and Stock Market Volatility*](https://www.nber.org/papers/w25720). The tracker counts articles matching economic, equity market and volatility or risk terms across 11 US newspapers. The authors scale the overall index to a historical VIX mean. That constant scaling leaves ranks unchanged. A category index is overall EMV multiplied by the share of EMV articles discussing that topic.

We report **Spearman rank correlations**, with average ranks for ties. Each month contributes one observation. The first and last archive months after warm-up are excluded to avoid partial months. August 2005 through March 2026 gives 248 months. We exclude seven months with missing inflationary readings. We use contemporaneous full-month data, solely for retrospective comparison.

| Signal | Months | Overall EMV | Category level | Category share | Category used |
|---|---:|---:|---:|---:|---|
| Monthly realized SPY volatility | 248 | +0.630 | — | — | Simple comparison |
| `volatile` | 248 | +0.542 | — | — | Overall volatility attention |
| `crisis` | 248 | +0.436 | +0.288 | +0.072 | Financial crises |
| `trendDrawdown` | 248 | +0.412 | — | — | No direct topic match |
| `inflationary` | 241 | +0.081 | +0.022 | +0.002 | Inflation |
| `choppy` | 248 | −0.014 | — | — | No direct topic match |
| `qe` | 248 | −0.135 | −0.251 | −0.259 | Monetary policy, broader than easing |
| `newsDriven` | 248 | Undefined | — | — | No active months |

**Interpretation.** The volatility flag and straightforward monthly sample volatility both track financial coverage. The flag's correlation fell from +0.671 in the first half to +0.383 in the second. The crisis label coincides with broad attention more than with the share of reporting about crises. This can coexist with strong [OFR stress agreement](historical-labels.md#a-separate-daily-stress-measure). The OFR measures financial conditions, while newspapers divide attention among competing topics.

The inflation flag's topic-share correlation is close to zero. The monetary policy share moves in the opposite direction from the QE flag. Tightening and policy uncertainty can make news when conditions are unfavorable to the price-based QE rule. The comparison cannot identify a policy intervention, establish consensus among investors or measure the percentage of dates classified correctly. These are exploratory associations from related and serially dependent observations. There is no independent validation of a preferred name or threshold here.

### An instructive disagreement in March 2020

On [March 23 the Fed expanded securities purchases](https://www.federalreserve.gov/newsevents/pressreleases/monetary20200323b.htm). The corrected historical series had volatile, crisis and trend drawdown active at that close. QE was off. Its next confirmed activation was June 16. The [QE formula](regime-rules.md#qe) requires favorable equity conditions even when money growth is strong. A user wanting an event calendar would have missed the announcement.

An [Oaktree memo, p. 3](https://www.oaktreecapital.com/docs/default-source/memos/calibrating.pdf#page=3) recalls a client note describing panic and buying opportunities. It distinguishes the March 19 client date from public availability on March 24. One investor's interpretation illustrates why the same observed stress can produce different portfolio decisions. Neither that later publication nor the finished monthly index was available as a March 23 public signal in this experiment.

## What the math gets right and what it can miss

| API label | Plain-language reading supported by inputs | Boundary of the claim |
|---|---|---|
| `volatile` | Elevated trailing SPY volatility | A daily realized measure can lag an options market repricing. |
| `trendDrawdown` | A sustained decline from a trailing high | A local peak need not match the high used in a bear-market headline. |
| `choppy` | Frequent reversals with limited net movement | Large two-way swings can fail the 30% volatility exclusion. |
| `crisis` | Acute selling and drawdown stress | This does not date recessions or identify systemic failures. |
| `inflationary` | TIP outperforming TLT with bond or commodity confirmation | Relative ETF returns cannot identify CPI inflation. |
| `qe` | Favorable equity and cross-asset conditions, optionally informed by M2 | Confirmed activation can follow Fed action by months. |
| `newsDriven` | Frequent large gaps and price outliers | Prices cannot identify a news cause. The archive supplies no positive examples. |

**Controlled path test.** After 300 flat closes, use three identical 21-return blocks with ten gains of 0.5%, ten losses of 0.5% and one final flat return. Alternate the signs in one history and group gains before losses in the other. Both finish down about 0.075% with 7.94% annualized trailing volatility. The [paired test](../tests/detectors.test.ts) counts 39 moving-average crossings versus four and produces severe choppy versus off. The detector responds to order even when the net change and volatility match. This establishes one desired behavior, with no claim about ordinary readers' vocabulary.

**Confirmation test.** [Three mild proposals](../tests/confirmation.test.ts) activate choppy on day three. Mild, moderate, severe remains off on day three because each change restarts confirmation. Two more severe days activate it on day five. A strengthening signal can therefore take longer to appear. The [documented rule](regime-rules.md#grading-and-confirmation) is deterministic, and the preference for stable severity is a design choice.

## What would establish more?

For direct language agreement, sample quiet months, selloffs and contentious cases before looking at the labels. Have independent readers code dated reporting and investor commentary using multiple labels, none or unknown. Preserve the first public timestamp and separate articles that simply repeat the same price inputs. Report reader agreement, precision and recall by label, unmatched events and the distribution of detection delays. For large jumps, [Baker and coauthors' newspaper attribution method](https://www.stockmarketjumps.com/files/BBDS_BigJumps.pdf#page=7) illustrates how next-day reporting can supply retrospective evidence. It cannot be used as prior-day knowledge.

For product value, randomly give analysts identical charts and exposure histories with or without labels. Score factual errors, unsupported claims about cause and time to explain a loss. Compare with simply displaying the underlying measurements. Keep [lagged strategy forecasting](forecast-math.md) separate from either language test.

[Reproduce the newspaper comparison](../research/README.md#newspaper-agreement). The [implementation](../research/discourse.py) records input hashes. The archived [PolicyUncertainty.com workbook](https://www.policyuncertainty.com/media/EMV_Data.xlsx) had SHA-256 `ef7babf8eba312bcf30fc9fa9704b68037b8bab5000c48a7e99fec264336e78f`. The provider updates the workbook and historical values may change.

## Where a news service belongs

Keep live news collection in a separate service. Provider credentials, licensing, polling, article storage, duplicate detection, corrections and text classification have their own operational requirements. A market history must remain replayable when that service is offline. This repository owns the [price patterns and their benchmarks](label-benchmarks.md), the optional newspaper audit and any future tests of news as a separate input.

For a future integration, export immutable, versioned observations with event ID, asset or market scope, source, topic, score, coverage status, event time, first publication time, revision time, receipt time and the time the score became available. At a decision close, take only the latest revision already published, received and scored by that close. Preserve the earlier record when an article changes. Distinguish a functioning feed reporting zero stories from a missing feed. Keep monthly retrospective totals out of daily forecasts.

As a first test, compare a price-only forecast with the same model plus timestamped news on exactly the same decisions. Score future strategy risk after the same delay. For the separate question of attribution, compare with independently coded event reports and count both missed events and unexplained jumps. A later explanation can be useful for attribution even when it arrived too late to forecast. The existing `newsDriven` key stays price-only.
