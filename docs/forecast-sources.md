# Sources for strategy risk forecasts

The [risk replay](risk-study.md) asks whether adding a signal reduces forecast error for an individual strategy. The [mathematical guide](forecast-math.md) gives the exact equations and a worked example. The [protocol](../research/README.md#strategy-risk-forecasts) specifies the formulas and timing. The papers below supply definitions and methods. The horizons, controls and evidence thresholds are project choices.

## What the forecasts measure

The [replay](../research/risk.py#L34-L42) and [monitor](../src/profile.ts#L46-L58) measure 5 or 21 daily simple returns from closing NAVs, starting at entry. Neither observes intraday losses.

- **Downside deviation.** [Barndorff-Nielsen, Kinnebrock and Shephard (2008), p. 4](https://repec.econ.au.dk/repec/creates/rp/08/rp08_42.pdf#page=5) sum squared negative intraday log returns for downside realized semivariance. We borrow the sign split, average squared negative daily returns over **all** sessions, count gains as zero, then take the square root and scale by $\sqrt{252}$. Their high-frequency interpretation of jumps does not carry over.
- **Maximum drawdown.** [Hsieh and Barmish (2017), §2](https://arxiv.org/pdf/1710.01503) measure the largest fractional loss from a running peak. We reset the peak at entry so the first loss counts. We use their definition only. Their trading rule seeks to enforce a drawdown limit.
- **Volatility.** The [NIST handbook, §1.3.5.6](https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm) gives the sample standard deviation about the window mean with divisor $h-1$ for $h$ returns. We multiply by $\sqrt{252}$ to express daily dispersion in annual units. The forecast horizon remains 5 or 21 sessions.
- **Breach probability.** A breach requires a subsequent close at least 5% below **entry**. A fall from 110 to 103 after entering at 100 produces a drawdown over 6% without a breach.

## How forecasts compete

**Walk-forward evaluation.** Following the rolling forecast origin in [Hyndman and Athanasopoulos, §5.10](https://otexts.com/fpp3/toolbox.html#sec-tscv), the [replay](../research/risk.py#L69-L95) expands training at each decision close using only outcomes whose exit has occurred. It matches decision dates across entry delays of one, two and five closes, requiring 504 completed examples even at the longest delay.

**Ridge regression.** [Hoerl and Kennard (1970), p. 57, equation (2.1)](https://www.stat.cmu.edu/technometrics/70-79/VOL-12-01/v1201055.pdf#page=3) add a diagonal penalty to the least-squares system. Our [fit](../research/daily.py#L42-L76) uses training-only standardization, an unpenalized intercept and a [fixed penalty of 0.1](../research/evaluate.py#L27) on squared slopes with **mean** squared loss. The [prediction bounds](../research/risk.py#L56-L59) floor all estimates at zero and cap drawdown and breach probability at one. The probability is a clipped linear prediction.

**Paired loss.** We [compare mean squared errors](../research/risk.py#L136-L169) on identical dates. For breaches, [Hughes (1967), equation (1)](https://library.oarcloud.noaa.gov/noaa_documents.lib/NOAA_historic_documents/ESSA/ESSA_TM_WBTM_CR/TM_WBTM_CR_18.pdf#page=3) gives the binary Brier loss $(p-y)^2$ for probability $p$ and indicator $y$. [Brier (1950), p. 1, equation (2)](https://citeseerx.ist.psu.edu/document?doi=feee6551179612b9691f021b583d8a99b81b9b86&repid=rep1&type=pdf) sums over both categories, doubling that loss because the complementary error has the opposite sign. The factor cancels in [percentage error reduction](../research/daily.py#L103-L106), which is undefined at zero baseline loss.

## Uncertainty in the historical replay

**Dependent observations.** Adjacent windows share returns. [Politis and White, §3.1, case A](https://mathweb.ucsd.edu/~politis/SBblock-revER.pdf#page=3) describe the fixed-length circular bootstrap of Politis and Romano. The [replay](../research/daily.py#L173-L219) samples 63-session blocks with wraparound, sharing starts across comparisons. Each of 2,000 default draws recomputes gains from paired losses, giving unavailable dates zero weight. Forecasts stay fixed. [Pointwise intervals](../research/scoring.py#L92-L96) use the 2.5th and 97.5th percentiles.

**Simultaneous bounds.** [Romano and Wolf (2005), §4.1, equation (10), and §5](https://users.ssc.wisc.edu/~behansen/718/RomanoWolf2005.pdf#page=16) motivate a joint maximum and a two-sided extension. For each usable draw we divide each absolute deviation from observed gain by that comparison’s bootstrap standard deviation, then take the maximum. The 95th percentile of these maxima sets a common multiplier for symmetric bounds across [eligible comparisons](../research/risk.py#L212-L236) at a one-close entry delay. Breaches remain diagnostic. We hold each scale fixed across draws and omit the paper’s stepdown procedure. These approximate bounds cannot correct for earlier strategy selection. The [monitor](../research/monitor.py#L116-L158) reports point estimates only.
