# What the market measures estimate

Use the [daily measurements](../src/measurements.ts) as competing descriptions of the same close. The variance ratio and modified R/S probe dependence at different scales. Squared returns measure the size of moves, VIX measures option-implied volatility, and the moving average gives direction. Whether any measure improves a forecast requires a [separate test](strategy-results.md).

For the ETF calculations, $r_t=\log(P_t/P_{t-1})$ ends at close $t$. A window of $T$ returns needs $T+1$ positive closes. Write $x_i=r_i-\bar r$ for returns centered on that window and $S=\sum_{i=1}^T x_i^2$. Page numbers below follow the printed pages of each linked version.

## From a statistic to a decision

The [30 rules](regime-rules.md) define each threshold, comparison window and confirmation delay. The [paper audit](paper-audit.md#what-has-been-reproduced) identifies the checks against published numbers. The [forecast equations](forecast-math.md) and [forecast references](forecast-sources.md) describe the separate strategy tests. For a counterexample to treating a name as the underlying event, see the [March 2020 policy announcement](public-discourse.md#an-instructive-disagreement-in-march-2020).

## Overlapping variance ratios

[Lo and MacKinlay (1988)](https://doi.org/10.1093/rfs/1.1.41), pp. 46–48, equations (10)–(16), use all $T-q+1$ overlapping sums for horizon $1<q<T$, with $T=nq$ in their notation. The finite-sample correction targets the two variance estimates under the constant-variance null. Their ratio can still be biased.

$$
m=q(T-q+1)(1-q/T),\qquad
VR(q)=\frac{m^{-1}\sum_{i=q}^{T}\left(\sum_{k=0}^{q-1}x_{i-k}\right)^2}{S/(T-1)}.
$$

**Robust scaling.** Theorem 3 on pp. 49–50 allows heteroskedasticity under uncorrelated increments, mixing and moment conditions, and a fourth-moment restriction that removes cross-lag covariances. Equation (19) in the 1988 printing omits $T$ from the numerator. [The authors’ later chapter, p. 26, equations (2.1.19)–(2.1.20)](https://www.cis.upenn.edu/~mkearns/teaching/cis700/lo-excerpt.pdf#page=8) shows the factor explicitly. The [1990 erratum](https://doi.org/10.1093/rfs/3.1.ii) was unavailable in full text.

$$
D_j=\frac{\sum_{i=j+1}^T x_i^2x_{i-j}^2}{S^2},\qquad
\hat\delta_j=T D_j,\qquad
w_j=2(1-j/q).
$$

$$
z^*(q)=\frac{\sqrt T\,[VR(q)-1]}{\sqrt{\sum_{j=1}^{q-1}w_j^2\hat\delta_j}}
=\frac{VR(q)-1}{\sqrt{\sum_{j=1}^{q-1}w_j^2D_j}}.
$$

The second form cancels both sample-size factors. An extra $\sqrt T$ would inflate the statistic. Table 1a, p. 51, uses 1,216 weekly CRSP returns from 1962–85 and $q=2,4,8,16$. At two weeks the equal-weighted index has $VR=1.30$ and $z^*=7.51$.

**Daily use.** `vr2`, `vr5` and `vr10` use all 252 trailing SPY log returns, including when $q$ does not divide 252. A ratio below one suggests negative weighted autocorrelation across lags 1 through $q-1$. It cannot establish price mean reversion. The standard normal reference for `vr2Z`, `vr5Z` and `vr10Z` is asymptotic and applies to each prespecified horizon. Selecting the lowest ratio changes the test. A zero denominator leaves the affected statistic undefined. For both variance ratios and modified R/S, the implementation also treats a series as numerically constant when its centered sum of squares is at most $10^{-20}$ times its uncentered sum of squares.

## Modified rescaled range (R/S)

[Lo (1991)](https://doi.org/10.2307/2938368), pp. 1289–91, equations (3.5)–(3.7), and p. 1297, equation (4.2), adjusts the range of centered partial sums $C_k=\sum_{i=1}^k x_i$ for short-run dependence. The Bartlett HAC estimator of long-run variance uses truncation lag $0\le L<T$ and divisor $T$ at every lag.

$$
\hat\gamma_j=T^{-1}\sum_{i=j+1}^T x_ix_{i-j},\qquad
s_L^2=\hat\gamma_0+2\sum_{j=1}^L(1-j/(L+1))\hat\gamma_j.
$$

$$
V_T=\frac{Q_T}{\sqrt T}=\frac{\max_k C_k-\min_k C_k}{\sqrt{T s_L^2}}.
$$

Under Lo’s short-memory null with mixing, moment and positive long-run variance conditions, $V_T$ converges in distribution to the range of a Brownian bridge. Theorem 3.1 allows $L$ to grow with $T$ subject to assumption A5. Table II, p. 1288, gives a central 95% interval of $[0.809,1.862]$. For 6,409 daily CRSP observations, 1962–87, Lo tries 90, 180, 270 and 360 lags. The equal-weighted statistic falls from 2.63 without adjustment to 1.46 at 90 lags (Table III and discussion, pp. 1298–99).

**Daily use.** `modifiedRange` gives the test statistic $V_T$ with $T=252$ and $L=5$. Check sensitivity to both choices. The asymptotic interval offers no exact coverage guarantee for that window. Estimating a Hurst exponent from range scaling would require multiple window lengths (p. 1289).

## Downside variation

[Barndorff-Nielsen, Kinnebrock and Shephard (2008)](https://repec.econ.au.dk/repec/creates/rp/08/rp08_42.pdf#page=5), pp. 4–5 and 8–9, equation (3) and Corollary 1, split intraday log returns $u_i$ by sign. Downside realized semivariance is $RS^-=\sum_i u_i^2\mathbf{1}\{u_i\leq0\}$. The positive side completes the sum of squares. With increasingly fine sampling and finite-activity jumps, each side captures half the integrated variance plus squared jumps of its own sign. For GE in 1995–2005 they sample every 15 trades. Table 2, p. 13, reports mean downside and upside components of 1.28 and 1.33 in squared percentage points.

**Daily use.** `downsideMeanSquare22` averages $r_i^2\mathbf{1}\{r_i<0\}$ over **all 22 sessions**, counting up days as zero. Compare it with `meanSquare22` for the same dates. Close-to-close returns include overnight moves and can hide intraday reversals. The high-frequency jump interpretation does not carry over.

## Volatility across horizons

[Corsi (2009)](https://statmath.wu.ac.at/~hauser/LVs/FinEtricsQF/References/Corsi2009JFinEtrics_LMmodelRealizedVola.pdf#page=4), pp. 177–78 and 181, equations (3), (4) and (8), defines daily realized **volatility** as $v_t=\sqrt{\sum_i u_{t,i}^2}$. Let $\bar v_{t,h}$ average the last $h$ daily values through $t$. The HAR-RV regression is

$$
v_{t+1}=c+\beta_d v_t+\beta_w\bar v_{t,5}+\beta_m\bar v_{t,22}+\epsilon_{t+1}.
$$

Corsi uses a two-scale estimator on tick data for USD/CHF, S&P 500 futures and Treasury bond futures. The fitted coefficients vary by market (pp. 186–88, Table 2 and discussion).

**Daily use.** `meanSquare1`, `meanSquare5` and `meanSquare22` average squared close-to-close log returns over 1, 5 and 22 sessions. These are unannualized variance proxies. They borrow the horizons only. A fitted HAR-RV forecast would also require an intraday volatility series and estimated coefficients.

## Implied volatility relative to recent history

[Giot (2005)](https://doi.org/10.3905/jpm.2005.500363), pp. 97–99, equations (5)–(8), Exhibits 6–7 and notes 2, 6–7, ranks today’s implied level against the **preceding two years through yesterday**. The 5th, 10th, …, 95th percentiles define the usual bins. Rank 21 requires a strict new high. Giot pairs the original VIX with the S&P 100 and VXN with the Nasdaq 100, then estimates mean forward log returns at 1, 5, 20 and 60 sessions with Newey–West standard errors. The Nasdaq record category has just 11 observations. Forward windows can overlap.

**Daily use.** `vixRank504` is the fraction of 504 complete prior VIX closes strictly below today’s level. `vixRecord504` equals one only at a strict record. The continuous rank, tie convention, fixed session count and modern S&P 500 VIX are project choices. Giot’s exhibits provide no calibration for ETF realized-volatility severity thresholds.

## Persistent high implied volatility

[Whaley (2009)](https://www.whaley.info/_files/ugd/1362e1_436ab1bb3c504593afa818c471e08668.pdf#page=5), Exhibit 2 and text on pp. 102–03, counts four runs of **more than 20 consecutive daily closes above 34.22**. That level was the 95th percentile of 5,754 closes from January 1986 through October 2008. Note 9, p. 104, scales the OEX-based series by 0.9727 before September 22, 2003, then uses SPX-based VIX. Both the scale and percentile use later data for early dates.

**Daily use.** `vixRunAbove3422` counts the current run on the supplied VIX series. Equality resets the count. Missing closes break the run. The first observable qualifying day is day 21. Treat 34.22 as a historical benchmark and check the [series used in the replication](paper-audit.md#two-partial-replications).

## Direction relative to a slow moving average

[Brock, Lakonishok and LeBaron (1992)](https://finance.martinsewell.com/stylized-facts/dependence/BrockLakonishokLeBaron1992.pdf#page=10), pp. 1735–36, 1738–40 and 1744, classify each day above or below the 200-day moving average under their variable-length $(1,200,0)$ rule. Table II, panel A, reports 15,182 buy days and 9,440 sell days for the daily Dow Jones index in 1897–1986. The price index excludes dividends. The separate fixed-length rule studies ten days after a crossing.

**Daily use.** `maGap200` keeps the signed distance $P_t/(\frac{1}{200}\sum_{j=0}^{199}P_{t-j})-1$ using SPY closes through today. Zero denotes equality. The sign implements the directional comparison. The magnitude and the separate `logReturn252` momentum measure are project choices. Historical index results alone cannot establish ETF trading performance after costs.

## Twelve-month momentum

[Moskowitz, Ooi and Pedersen (2012)](https://pages.stern.nyu.edu/~lpederse/papers/TimeSeriesMomentum.pdf), section 3 and Figure 2, study the direction of past 12-month excess returns on futures and forwards, with volatility scaling. `logReturn252` is simply $\log(P_t/P_{t-252})$ for adjusted SPY. It keeps the magnitude, uses 252 trading intervals as a year and includes no cash subtraction or position sizing. The moving-average gap above measures a different aspect of trend. A sudden rebound can put price above its average while the one-year return remains negative.

## Stock–bond turbulence and its two components

[Kritzman and Li (2010)](https://www.top1000funds.com/wp-content/uploads/2010/11/FAJskulls.pdf#page=2), equation (2), measure a return vector's squared Mahalanobis distance. Set $u=r_t-\hat\mu$ using a two-asset vector of SPY and TLT log returns. Our mean and sample covariance $\hat\Sigma$ use the **previous** 252 pairs, excluding the pair under test. Define $z_i=u_i/\sqrt{\hat\Sigma_{ii}}$.

$$
D=u^\top\hat\Sigma^{-1}u,\qquad M=(z_1^2+z_2^2)/2,\qquad C=\frac{D/2}{M}.
$$

[Kinlaw and Turkington, *Correlation surprise*](https://link.springer.com/article/10.1057/jam.2013.27), equations (1)–(5), normalize turbulence by the number of assets. `turbulence` returns Kritzman and Li's $D$, `magnitudeSurprise` returns $M$ and `correlationSurprise` returns $C$. Thus $D=2MC$. The magnitude score ignores cross-covariances. The ratio asks how unusual the joint direction is given the size of the moves. It can be high even on a very quiet day. It is undefined at zero magnitude. If the covariance determinant is at most $10^{-12}$ times the product of the two marginal variances, the implementation treats the matrix as singular. A singular or near-singular covariance makes $D$ and $C$ unavailable. The two-ETF universe, daily log returns, window and ridge forecast are project choices. The paper's conditional portfolio experiments use other data and selection rules.

**Worked check.** In Figure 1 both assets have mean zero, 5% volatility and correlation 0.5. A pair of +5% moves gives $M=1$, $D/2=C=2/3$. Reversing the second move to −5% leaves $M=1$ and gives $D/2=C=2$. The [test](../tests/measurements.test.ts) constructs three historical pairs with those exact sample moments and reproduces both published cases. This verifies the algebra and normalization. The weekly strategy exercise is a separate empirical question.

## Filtered probability of a high-variance state

[Ang and Timmermann (2012)](https://doi.org/10.1146/annurev-financial-110311-101808), equations (1)–(2), sections 2.3 and 2.7 and Figure 4, describe Markov switching and the distinction between filtering and smoothing. See also the [authors’ working paper](https://rady.ucsd.edu/_files/faculty-research/timmermann/regime_changes_June_22.pdf). The project restricts the state-dependent distribution to $r_t\mid S_t=j\sim N(0,v_j)$ for SPY daily log returns. This is a volatility model. It cannot infer a positive or negative conditional mean inside either state.

For transition probabilities $p_{ij}=P(S_t=j\mid S_{t-1}=i)$ and filtered state-1 probability $f_{t-1}$, the one-step prior and posterior are

$$
a_t=p_{11} f_{t-1}+(1-p_{00})(1-f_{t-1}),\qquad
f_t=\frac{a_t\phi(r_t;0,v_1)}{a_t\phi(r_t;0,v_1)+(1-a_t)\phi(r_t;0,v_0)}.
$$

`highVolProbability` returns the posterior of the higher-variance state, using $1-f_t$ if state 0 has higher variance. [The fit](../src/markov.ts) uses expectation maximization on 504 completed returns **before** the first scored observation, then refits every 63 sessions from the same starting convention. Smoothed state and transition probabilities are used only inside that training window. Each variance update is the posterior-weighted mean squared return, and each transition probability is its expected transition count divided by the expected count leaving that state. We re-filter the training window at the fitted parameters and update with today's return. Past outputs stay frozen. Keeping the same historical start date matters because it anchors the refit schedule.

**Numerical choices.** Both states start with probability 0.5. Initial stay probabilities are 0.95. Initial variances are half and twice the sample mean square. Stay probabilities are bounded to [0.001, 0.999] and the variance floor is one millionth of the mean square. Stop after 40 updates or a maximum change below $10^{-7}$ in probabilities and scale-normalized variances. Degenerate fits return `null`. These choices make fitting repeatable. They do not guarantee a global optimum or reproduce the paper’s monthly estimates. [Tests](../tests/measurements.test.ts) compare filtered values against an independent two-vector forward/backward calculation and check prefix invariance across refits.

## Breakeven inflation

[FRED T10YIE](https://fred.stlouisfed.org/series/T10YIE) reports the spread between 10-year nominal Treasury and inflation-indexed constant maturity yields, in percentage points. `breakeven10y` is the supplied observation and `breakevenChange63` subtracts the value available 63 sessions earlier. A change from 2.10 to 2.35 gives 0.25 percentage point. This is market pricing of inflation compensation. It can include risk and liquidity effects. A TIP/TLT return ratio also embeds different durations and cash flows, so the two measures can diverge.

The [research loader](../research/inputs.py) uses only observations dated strictly before the trading session and carries them for at most seven calendar days. This convention and the 63-session horizon are project choices. FRED's current download can contain revisions. An authentic historical replay needs release timestamps and data vintages. API callers supply their own as-of mapping.
