# From market data to 30 daily states

A **measurement** is a number such as today's stock–bond turbulence. A **state** is the result of applying a rule to that number or confirming a composite label. An **episode** is an uninterrupted sequence of active closes for one state. A day can belong to several episodes. All calculations run forward from a fixed start date.

The [papers and estimators](measurement-sources.md) explain what the inputs measure. The rules below specify the project's own definitions. The [historical audit](historical-labels.md) checks agreement with external series, and the [forecast tests](forecast-math.md) ask what happens after a delay.

## Seven confirmed labels

The headings retain the historical API vocabulary. Use the [display names](../README.md#legacy-classifications) in reports. Each label has a [single-rule comparison](label-benchmarks.md) that skips grading and confirmation.

The [detectors](../src/detectors.ts) use simple adjusted returns. Let $c(x)=\min(1,\max(0,x))$. Let $R_k$ be the compounded return over $k$ intervals, $A_k$ the mean of the last $k$ closes, $D$ the positive drawdown fraction from the highest of the last 252 closes, and $V$ the sample standard deviation of the last 21 daily returns times $\sqrt{252}$. Unless a ticker is specified, these refer to SPY. Let $\rho$ be the latest defined 21-session SPY–TLT return correlation, falling back to zero. A threshold of 0.02 means 2%.

Each detector produces a raw score and an activation condition. A high score alone may leave the label off. These formulas describe full windows. See [input checks and early-history fallbacks](../src/detectors.ts) for initialization.

### Volatile

Rank $V$ against the rolling 21-session volatilities available since the start of the input, including today. The score is the fraction strictly below $V$. Require $V\ge0.20$. The common grading step then ranks this score again. The two ranks have different histories. This measures realized SPY volatility. [Giot](paper-audit.md#two-partial-replications) studied implied volatility.

### Trend drawdown

Let $L$ count closes since the most recent 252-close high and $B$ indicate price below both moving averages. Score

$$
0.20c((1-A_{50}/A_{200})/0.05)+0.40c(D/0.20)+0.15c(L/63)+0.25B.
$$

Require $D\ge0.10$. Before the 200-day average exists, the first term is zero and $B$ uses the 50-day average alone. The label can start before a moving-average crossover. It uses no later troughs or peaks.

### Choppy

Over 63 simple returns, form all overlapping $q$-return **sums** for $q=2,5,10$. Divide the population variance of each series of sums by $q$ times the one-day population variance. Let $m$ be the minimum of those ratios and 1, using 1 if the daily variance vanishes. This heuristic differs from the [bias-adjusted log-return ratios](measurement-sources.md#overlapping-variance-ratios).

Let $F$ be one minus $c$ of the absolute mean daily percentage change of the latest 21 values of $A_{50}$ divided by 0.002, using decimal returns. Count changes $X$ in whether price is above $A_{50}$ within the latest 42 closes. Let $S$ be the mean length of same-sign streaks among the last 63 returns, grouping zero with gains. Score

$$
0.15F+0.15c(X/8)+0.35c((1-m)/0.50)+0.35[1-c((S-1)/3)].
$$

Require $m<0.85$, $X\ge2$, $V<0.30$ and $|R_{63}|\le0.08$.

### Inflationary

Let $U$ be the 63-session return of the TIP/TLT price ratio. Write $b,g,t$ for 63-session DBC, GLD and TLT returns. Score

$$
0.35c(U/0.05)+0.25c(b/0.10)+0.20c(g/0.10)+0.20c(-t/0.08).
$$

Require $U>0.02$ and either $t<-0.02$ or both $b>0.03$ and $g>0.04$. Before DBC has a valid current price, the detector is unavailable. With a current price but fewer than 64 valid consecutive DBC closes, its score contribution is zero and the commodity condition cannot pass. [Breakeven yields](historical-label-sources.md#inflationary) provide a separate comparison.

### QE

Let $E=c(R_{63}/0.10)$, $B=c((R_{63}^{TLT}+0.05)/0.10)$ and $C=c(-\rho)$. Set $M=c((0.12-V)/0.07)$ above $A_{50}$ and zero otherwise. With available year-over-year M2 growth $g$, score $0.25E+0.15B+0.20C+0.15M+0.25c(g/0.15)$. Without it, score $0.30E+0.25B+0.25C+0.20M$.

Require price above $A_{50}$, either $R_{63}>0.03$ or $g>0.05$, and either $M>0.15$ or $C>0.30$. This proxy can fire outside official [asset-purchase programs](historical-label-sources.md#quantitative-easing).

### Crisis

Let $K$ count SPY returns strictly below −2% among the last 21. Score

$$
0.35c(D/0.20)+0.20c(D^{VT}/0.20)+0.25c(\rho/0.50)+0.20c(K/4).
$$

Without usable VT history the other three weights are divided by 0.80. Once VT has a valid last price and the calendar has at least ten closes, its weight applies, with a zero contribution until ten valid VT closes exist in the window. The gate requires either $D>0.15$ and $K\ge3$, or $D>0.08$, $K\ge4$ and $R_5<-0.05$. A drawdown over 30%, or over 15% with $\rho>0.30$, forces a severe proposal regardless of rank or gate.

### News-driven

Over 21 sessions, count absolute overnight gaps above $\max(0.015,1.5V/\sqrt{252})$ and absolute daily returns above 0.015. Both ETFs use the SPY volatility threshold. A gap compares an adjusted open with the preceding adjusted close. Average each count across SPY and QQQ, giving $G$ gaps and $O$ outliers. Let $K$ be NanuQuant's excess kurtosis on 42 SPY returns. Score $0.35c(G/6)+0.40c(O/7)+0.25c(K/5)$. Require $G\ge5$ and $O\ge7$. No corrected historical day met both conditions in the archive. The label does not identify the cause of a price move.

## Grading and confirmation

[Grading](../src/grade.ts) ranks today's raw score against at most 504 **previous** scores, counting strictly lower scores and assigning rank zero with fewer than 11 prior days. A closed gate proposes off unless the crisis override applies. An open gate proposes mild at 60%, moderate at 75% or severe at 90%, taking the highest qualifying level. Below 60% it proposes off.

[Confirmation](../src/confirmation.ts) requires the same non-off proposal for consecutive closes to enter. A change of proposed level restarts the entry count. Once active, a new non-off level takes effect immediately. Exiting requires consecutive off proposals. The [entry and exit counts](../src/types.ts#L50-L58) are also in the [README](../README.md#legacy-classifications). The reported score is today's percentile even while severity reflects an earlier proposal.

For example, volatile proposals of mild, moderate, moderate activate on the third close. Six subsequent off proposals leave the label active. The seventh turns it off. The [unconfirmed snapshot](../src/detectors.ts) and confirmed history can therefore disagree on the same day.

## The 23 measurement rules

[State code](../src/states.ts) applies these tests immediately without the legacy confirmation periods. A tail decision uses the 252 complete preceding values of the **same measurement**. At least 202 must be strictly below today's value for an upper-tail decision, or strictly above for a lower-tail decision. A tie contributes to neither count.

| Measurement | Active when |
|---|---|
| `meanSquare1`, `meanSquare5`, `meanSquare22`, `downsideMeanSquare22` | Upper tail of each series |
| `highVolProbability` | At least 0.5 |
| `vr2`, `vr5`, `vr10` | Below 1 |
| `vr2Z`, `vr5Z`, `vr10Z` | At most −1.96 |
| `modifiedRange` | Lower tail |
| `maGap200`, `logReturn252` | Below zero |
| `turbulence`, `magnitudeSurprise` | Upper tail of each series |
| `correlationSurprise` | Above 1 |
| `vix`, `vixRank504`, `vixRecord504`, `vixRunAbove3422` | Above 30, at least 0.8, strict record, or at least 21 consecutive closes above 34.22, respectively |
| `breakeven10y`, `breakevenChange63` | Above 2.5 percentage points or above zero, respectively |

Age is one on the first observed active close and increments while active. Off gives zero. Missing measurements or a detector marked `unavailable` give null and break the observed streak, even if confirmation retains a prior label. The first active observation after a gap cannot establish an observed off-to-on transition. The [research protocol](../research/README.md#signals-and-chronology) also imposes warm-up and publication cutoffs.
