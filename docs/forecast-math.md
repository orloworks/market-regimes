# Testing a signal after there is time to act

**The question is incremental forecast accuracy.** At the decision close, would the same strategy have received a better forecast with the new measurement than with its own recent history and common market controls? A positive result for volatility says nothing by itself about the direction of returns or the value of reducing exposure.

See the [source notes](forecast-sources.md) for the underlying methods and the [runbook](../research/README.md) for commands. This page specifies the daily comparisons.

## What is known when?

Let $t$ be the close that supplies the features, $d$ the number of closes to wait before entry, and $h$ the number of returns held. All indices are exchange sessions. At $t$ the last realized training example can have decision date $s=t-d-h$. A later one still needs a future close.

| Event | Index | Example with one close of delay and five returns |
|---|---|---|
| Observe state and save prediction | $t$ | Monday close |
| Enter | $t+d$ | Tuesday close |
| First earned return ends | $t+d+1$ | Wednesday close |
| Last earned return ends | $t+d+h$ | Following Tuesday close, assuming no holidays |

A Monday-to-Tuesday loss cannot enter this outcome. A Tuesday-to-Wednesday loss must count. The [daily replay](../research/reaction.py) uses $h=1$ for return and absolute return. The [risk replay](../research/risk.py) uses $h=5,21$. The historical comparisons match decision dates across delays $d=1,2,5$, including enough room at the end of the archive for the longest delay. The prospective risk monitor uses $d=1$ alone.

The **established** subset requires observed age at least two at $t$. A signal can end before the fill. We still score the prediction. The [continuation estimate](../research/episodes.py) is a separate exercise. It estimates the chance of six more consecutive active closes, enough for one close of delay and five full intervals. In each age bucket, $w$ successes among $n$ completed examples give $(w+1)/(n+2)$ after $n\ge30$. All examples wait the full six sessions to mature.

## Outcomes and units

Set $P_j=\mathrm{NAV}_{t+d+j}$ for $j=0,\ldots,h$, $r_j=P_j/P_{j-1}-1$ for $j\ge1$, and $H_j=\max_{0\le k\le j}P_k$. Inputs are simulated or supplied closing NAVs. Returns are simple decimal changes. The market estimators in [measurement sources](measurement-sources.md) mostly use log returns.

$$
\begin{aligned}
\text{downside deviation} &= \sqrt{\frac{252}{h}\sum_{j=1}^h \min(r_j,0)^2},\\
\text{maximum drawdown} &= \max_{0\le j\le h}(1-P_j/H_j),\\
\text{volatility} &= \sqrt{\frac{252}{h-1}\sum_{j=1}^h (r_j-\bar r)^2},\\
\text{breach} &= \mathbf{1}\{\min_{1\le j\le h} P_j\le 0.95P_0\}.
\end{aligned}
$$

Both deviations are annualized. Drawdown is a positive fraction over the holding period. Breach is a binary loss-from-entry event. Intraday movements are unobserved.

**Worked check.** An entry at 100 followed by 90 and 99 gives daily returns −0.10 and +0.10. Drawdown is 0.10 and breach is 1. Downside is $\sqrt{252(0.01)/2}$ and volatility is $\sqrt{252(0.02)}$. An entry at 100 followed by 120 and 108 also gives 0.10 drawdown but breach is 0. See [TypeScript examples](../tests/profile.test.ts) and [NumPy parity tests](../research/test_monitor.py).

## What the competing models know

The seven controls are the strategy's 21-session return, 21-return standard deviation and gap from its highest close in 63 sessions, plus SPY's 21-return standard deviation, gap from its 252-close high, 63-session return and 21-return SPY–TLT correlation. High gaps are current price divided by the high minus one. The risk models also use the preceding $h$ returns' downside deviation, maximum drawdown and volatility through $t$, omitting duplicate 21-session volatility.

For each strategy, target and horizon, fit on completed examples with available inputs. Standardize each predictor using **training** means and population standard deviations. Keep the intercept unpenalized. With $n$ examples and standardized predictors $z_s$, minimize

$$
\frac{1}{n}\sum_s(y_s-a-z_s^\top b)^2+0.1\,b^\top b.
$$

For centered $Z$ this gives $b=(Z^\top Z+0.1nI)^{-1}Z^\top(y-\bar y)$ and $a=\bar y$. The [efficient fit](../research/daily.py) uses cumulative moments and solves linear systems. [Direct solves](../research/test_risk.py) test the equivalence. The expanding historical mean is a separate benchmark. Daily fits require 504 completed examples following the initial 756 market sessions and 63 strategy intervals.

| Question | Baseline | Additional inputs |
|---|---|---|
| Does a state help during an episode? | Seven controls | One binary state at a time |
| Do the original five flags help forecast risk? | Risk controls | Five flags jointly |
| Does implied volatility help? | Risk controls | Continuous VIX level |
| What adds information beyond VIX? | Risk controls and VIX | Separately, five flags together, continuous turbulence, continuous magnitude surprise, or one binary state |

The five flags exclude QE and news-driven because of input vintage and opening-price concerns. The [risk monitor](../research/monitor.py) saves the mean, risk controls, VIX model and its two continuous additions on every eligible close. Daily return predictions are unconstrained. Absolute moves and risk forecasts have a zero floor. Drawdown and event probability are capped at one.

## Comparing errors and handling many tests

Let $b_t$ and $m_t$ be squared errors from the baseline and augmented model on **the same dates**. For a binary breach this is Brier loss. Percentage gain is

$$
G=100\left(1-\frac{\sum_t m_t}{\sum_t b_t}\right).
$$

A fall in mean squared error from 0.0100 to 0.0097 is a 3% gain. A zero denominator yields no percentage. When attributing daily gains to intervals inside, crossing or after an episode, each group's numerator is its sum of $b_t-m_t$ and the denominator remains the **full** baseline loss. Contributions including unknown endpoints add to $G$ for one comparison. Medians of contributions need not add to the median gain.

[Daily inference](../research/daily.py#L173-L219) resamples 63-session circular blocks of paired errors 2,000 times using shared calendar draws. For each comparison $k$ estimate the standard deviation $s_k$ of valid resampled gains. A zero baseline loss invalidates a draw for that comparison. Require 95% usable draws. A near-zero scale cannot support a simultaneous interval. For draws valid across the retained family, use

$$
c=Q_{0.95}\left(\max_k |G_k^*-G_k|/s_k\right),\qquad
I_k=[G_k-cs_k,\ G_k+cs_k].
$$

The [daily evidence rules](../research/README.md#conditional-forecasts-and-interpretation) also check both halves, a two-close delay, the expanding mean and a pointwise interval. The return and risk replays form separate families. The weekly replay uses its [own weekly blocks](../research/README.md#forecast-design). None of these calculations reverses historical selection of strategies, thresholds or sample years.

The [prospective return test](../research/README.md#one-primary-review) waits for both signals to qualify before one joint review. The [risk monitor](../research/README.md#market-descriptions-and-risk-monitor) tracks point estimates. Both require actual recorded calls. A simulation on an earlier close cannot supply a missing prospective forecast.
