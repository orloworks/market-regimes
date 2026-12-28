# Can we act after a regime starts?

**The best lead is short lived.** On the second and later days of unusually large joint stock–bond moves, adding the turbulence flag reduced the typical strategy's next tradable return error by 0.76% at a one-close delay. The gain fell to 0.26% after two closes and −0.10% after five. Five strategies passed the exploratory screen. None passed the simultaneous comparison.

**Long episodes gave ample time to react without establishing forecast improvement.** The choppy flag left a median 17 full intervals after a next-close entry. Among six strategies with enough observations, no choppy return forecast passed the screen. The volatility flag covered 306 of 321 intervals in the eight reference windows, but too few distinct activations occurred after strategy warm-up to establish incremental predictive value.

## What counts as predictive?

At the close of day $t$, a strategy can use the state detected that day. With one close of reaction time, it can enter at $t+1$ and earn the change from $t+1$ to $t+2$. Every active decision counts, even if the state turns off before the position starts. This tests the information available to someone already watching an episode. It makes no demand that the signal predict onset.

The archived study covers ten related strategy backtests through April 24, 2026. The [daily replay instructions](../research/README.md#daily-reaction-and-exit-study) specify all choices. Each strategy's expanding regression with seven continuous controls competes against the same regression with **one additional binary signal**. Both predict the next tradable simple return and, separately, its absolute size. A positive gain means lower squared error. All comparisons below are retrospective.

| When the decision was made | Eligible return tests | Return candidates | Eligible move-size tests | Move-size candidates |
|---|---:|---:|---:|---:|
| Every active close | 146 | 0 | 146 | 3 |
| Day two or later of a continuous run | 141 | 8 | 141 | 4 |
| Historical continuation probability at least 50% | 61 | 0 | 61 | 0 |

Each row considers 30 states × 10 strategies for each target. We required 100 decisions and 20 distinct observed starts per comparison. Across the 696 eligible comparisons, **15 were exploratory candidates, 681 showed no stable improvement and none passed the simultaneous screen**. The other 1,104 comparisons lacked sufficient evidence. The three decision sets overlap. A strategy can appear more than once. These counts are not independent discoveries.

## Signals and timing

Each row represents one fixed direction or threshold, shown in the [state rules](../src/states.ts). The first three numeric columns describe complete market episodes after the July 2005 warm-up. “Left” counts full close-to-close intervals between next-close entry and the **last active close**. The fraction with five left is evaluated after the fact. It never decides entry. The other columns count eligible strategy return tests and show their median error reduction, evaluated during each strategy's own test period. A dash means insufficient data.

| State | Runs | Median left | ≥5 left | Active n | Active gain | Day 2+ n | Day 2+ gain |
|---|---:|---:|---:|---:|---:|---:|---:|
| `volatile` | 23 | 32 | 100.0% | 0 | — | 0 | — |
| `trendDrawdown` | 10 | 26 | 100.0% | 0 | — | 0 | — |
| `choppy` | 45 | 17 | 88.9% | 6 | +0.02% | 6 | +0.11% |
| `inflationary` | 24 | 56 | 100.0% | 0 | — | 0 | — |
| `qe` | 29 | 30 | 100.0% | 1 | +0.25% | 1 | +0.33% |
| `crisis` | 13 | 18 | 100.0% | 0 | — | 0 | — |
| `newsDriven` | 0 | — | — | 0 | — | 0 | — |
| `meanSquare1` | 726 | 0 | 0.4% | 9 | -0.21% | 9 | +0.09% |
| `meanSquare5` | 183 | 3 | 27.3% | 9 | -0.26% | 9 | -0.18% |
| `meanSquare22` | 61 | 6 | 52.5% | 9 | -0.17% | 9 | -0.16% |
| `downsideMeanSquare22` | 64 | 8 | 57.8% | 9 | +0.05% | 9 | +0.05% |
| `highVolProbability` | 141 | 2 | 38.3% | 9 | -0.16% | 9 | -0.14% |
| `vr2` | 74 | 0 | 35.1% | 9 | -0.11% | 8 | -0.13% |
| `vr5` | 28 | 13 | 60.7% | 5 | -0.04% | 4 | -0.04% |
| `vr10` | 20 | 8.5 | 55.0% | 0 | — | 0 | — |
| `vr2Z` | 36 | 0 | 19.4% | 0 | — | 0 | — |
| `vr5Z` | 7 | 0 | 28.6% | 0 | — | 0 | — |
| `vr10Z` | 10 | 0 | 30.0% | 0 | — | 0 | — |
| `modifiedRange` | 162 | 0 | 24.1% | 9 | -0.29% | 9 | -0.35% |
| `maGap200` | 64 | 2 | 37.5% | 9 | -0.34% | 9 | -0.41% |
| `logReturn252` | 35 | 1 | 28.6% | 5 | -0.27% | 4 | -0.82% |
| `turbulence` | 726 | 0 | 0.6% | 9 | +0.33% | 9 | +0.76% |
| `magnitudeSurprise` | 722 | 0 | 0.6% | 9 | +0.21% | 9 | +0.55% |
| `correlationSurprise` | 1274 | 0 | 2.5% | 10 | -0.04% | 10 | -0.03% |
| `vix` | 53 | 0 | 18.9% | 9 | +0.23% | 9 | -0.32% |
| `vixRank504` | 129 | 0 | 25.6% | 10 | -0.27% | 9 | -0.34% |
| `vixRecord504` | 24 | 0 | 0.0% | 0 | — | 0 | — |
| `vixRunAbove3422` | 1 | 14 | 100.0% | 0 | — | 0 | — |
| `breakeven10y` | 41 | 2 | 36.6% | 1 | -0.35% | 0 | — |
| `breakevenChange63` | 125 | 3 | 44.0% | 9 | -0.03% | 9 | -0.02% |

The old archive used raw opening prices with adjusted closes. After matching and adjusting every SPY and QQQ open, no day met the news detector's joint gate. Among days with enough outlying returns, the largest average count of large gaps was three. The rule needs five. No estimate of news-driven predictive ability is possible here. M2 was shifted by two months to match the package's publication convention. Its historical vintage remains unverified.

## Where the return candidates appeared

All eight came from day two or later. Five involved [financial turbulence](measurement-sources.md#stockbond-turbulence-and-its-two-components), two involved magnitude surprise and one involved correlation surprise. The table uses **all eligible** comparisons for each signal, including unsuccessful ones. Individual strategies and their results remain private.

| State | Eligible | Candidates | Median gain at 1 close | At 2 | At 5 |
|---|---:|---:|---:|---:|---:|
| Turbulence | 9 | 5 | +0.76% | +0.26% | −0.10% |
| Magnitude surprise | 9 | 2 | +0.55% | +0.10% | +0.11% |
| Correlation surprise | 10 | 1 | −0.03% | 0.00% | +0.06% |

At one close of delay the median contribution from intervals entirely inside an established turbulence run was +0.72 percentage points. The [attribution calculation](forecast-math.md#comparing-errors-and-handling-many-tests) keeps the full baseline loss in the denominator. It also counts intervals crossing an exit or starting after the episode ended. These categories are known only after the decision.

For absolute move size, three candidates on all active days involved squared returns or VIX rank. Four on established days involved turbulence or correlation surprise. The [daily replay](../research/README.md#execution-and-outputs) saves individual intervals and attribution locally.

## Predicting time left is a different question

We estimated the probability of five more full active intervals **after next-close entry**, using only historical observations with known outcomes at the decision. For the Markov high-volatility state, adding the current age bucket reduced Brier error by 13.75% relative to a pooled historical continuation probability. On 1,378 decisions with an estimate of at least 50%, the run lasted long enough 1,005 times (72.9%). Those are overlapping decisions. The same state had a median return forecast gain of −0.13% for the nine eligible strategies under that rule.

Only four of 726 complete turbulence runs left five full intervals after entry. The age-based estimate never reached 50% on a scored turbulence date. This explains why the short-horizon candidates do not show up in the five-interval screen. A slow exit confirmation can mechanically prolong a flag. Actual market behavior can change sooner.

For a separate check, a position following the legacy flags covered the following portions of the repository's dated targets. Coverage includes a one-close execution delay. The targets are retrospective calibration examples, including the adjusted QE1 window and the additional 2022 bear market. These examples were used in detector development. Some targets share inputs with particular states. They cannot serve as a blind validation set.

| Matched flag | Target windows | Intervals held / target intervals | Fraction invested outside targets |
|---|---:|---:|---:|
| Volatile | 8 | 306 / 321 | 16% |
| Crisis | 3 | 339 / 653 | 4% |
| Inflationary | 2 | 148 / 181 | 29% |
| QE | 4 | 515 / 1,515 | 25% |

## Economic check and limits

After the second consecutive turbulence close, a simple rule held the strategy from the next close through the close after the first off signal. The comparison used the same average exposure in a daily rebalanced constant allocation. Both paid 3 bp per dollar changed. Across the nine eligible strategies, timed exposure had higher annualized growth for nine (median difference +6.94 percentage points) and deeper maximum drawdowns for nine (median deterioration 2.94 points). Median exposure was 7.05%. The fixed exposure uses hindsight. The two paths have different risk. This separate trading diagnostic has no simultaneous statistical claim.

The nine strategies supplied 1,731 established turbulence decisions across only 290 distinct dates. Among the five turbulence return candidates, just 16 decisions occurred after the relevant strategy’s last recorded edit. The strategy versions and thresholds were examined on these same market years. The [prospective return test](../research/README.md#one-primary-review) freezes the two shock rules, forecasts during established runs and records the next available simulated fills.
