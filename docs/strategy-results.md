# Do market conditions help forecast individual strategies?

**The existing flags made the typical forecast worse. The most promising alternative was the size of a one-day move in stocks and bonds.** Its improvement depended heavily on a few shared market shocks. No individual return improvement cleared the simultaneous uncertainty check, and the volatility-sizing experiment gave up growth. These results support a prospective test of shock size. They give little reason to switch strategies on and off today.

## Weekly comparison

The inputs were ten related, private Composer backtests, each with 3 bp of modeled internal slippage. The common market archive covers July 30, 2002 through April 24, 2026. The last complete weekly exit is April 20, 2026. There are 5,097 scored strategy-weeks across **837 distinct signal weeks**. Each model used the same dates within a strategy, with no missing-feature skips.

Each week, estimate the strategy’s next holding-period return at the last close of the week. Enter at the next close. Compare against the same expanding ridge regression using only the strategy's own history and basic SPY and TLT features. Train on at least 104 fully completed outcomes. The [protocol and commands](../research/README.md) specify every window, group, trade, target and uncertainty calculation.

A gain of +10% means the model reduced mean squared forecast error by 10% relative to controls. **It does not mean the strategy earned 10%.** Each row below reports a median of ten individual percentage changes. Wins count strategies with strictly lower error.

| Added inputs | Return gain | Wins | Volatility gain | Wins |
|---|---:|---:|---:|---:|
| Five confirmed flags | −3.12% | 2 | −3.91% | 0 |
| Squared returns at 1, 5 and 22 sessions | −22.26% | 0 | −7.28% | 1 |
| Downside contribution | −6.86% | 1 | −6.37% | 2 |
| Robust variance-ratio statistics | −1.55% | 1 | −0.84% | 2 |
| Modified rescaled range | −0.03% | 4 | −0.37% | 3 |
| Moving-average gap and trailing return | −0.16% | 4 | −0.30% | 3 |
| SPY–TLT turbulence | +12.36% | 9 | +10.51% | 9 |
| Filtered high-volatility probability | −0.64% | 1 | −0.45% | 0 |
| VIX level, rank, record and run | −30.55% | 1 | +1.73% | 6 |
| Breakeven level and change | −0.60% | 2 | −0.35% | 3 |
| All nine initial alternatives together | −23.87% | 1 | +3.74% | 6 |
| Magnitude surprise, follow-up | +12.77% | 9 | +11.63% | 8 |
| Correlation surprise, follow-up | −0.15% | 1 | −0.17% | 2 |

The controls themselves beat an expanding historical mean on returns for six strategies and on volatility for nine. The five flags cover volatility, trend drawdown, choppiness, inflation and crisis. The archive mixes raw opens with adjusted closes, and the M2 observations lack release vintages. We excluded the news and QE flags. The [original pilot](paper-audit.md) documents the prior look-ahead bug.

## Where the apparent improvement comes from

[Kritzman and Li](https://www.top1000funds.com/wp-content/uploads/2010/11/FAJskulls.pdf#page=2) measure how unusual today's return vector is given historical covariance. After seeing the turbulence result, we split it using [Kinlaw and Turkington](https://link.springer.com/article/10.1057/jam.2013.27). Standardize each of today's two log returns against its previous 252 returns and average the squared standardized values. This **magnitude surprise** measures how far the assets moved individually. The second component measures how unusual their direction was relative to their usual correlation. See the [equations and Figure 1 check](measurement-sources.md#stockbond-turbulence-and-its-two-components).

With magnitude already included in the controls, adding turbulence changed median return accuracy by **−0.13%** with two wins. Adding correlation surprise changed it by **−0.23%** with no wins. The evidence is consistent with simple shock size explaining much of the initial result.

Individual strategies and their results are private, so this page reports only medians, counts and totals across them.

The paired 13-week block bootstrap gives a 95% interval of **−0.06% to +22.14%** for median magnitude return gain and **−0.35% to +20.46%** for volatility gain. The median flag return interval is −6.35% to −0.95%. Across 130 weekly strategy/group return comparisons, **no simultaneous interval lies entirely above zero**. The bootstrap preserves shared weeks across strategies and conditions on the already fitted forecasts. It cannot undo strategy selection or the decision to investigate magnitude after seeing turbulence.

## Stress tests and limits

- **Common episodes.** Omit only signals dated April 4, 2025 and the magnitude return gain falls to +8.13%. Omit March–April 2020 and April 2025 and it falls to +1.91%. These are exploratory exclusions from scoring only. The regressions retain those observations once their outcomes become available.
- **Sensitivity to extremes.** Magnitude improves mean absolute error by a median 3.48%. Clipping each predictor to the observed training range gives a magnitude squared-error gain of +11.08%. The combined model changes from −23.87% to +10.72% with clipping. Its forecasts are unstable under extrapolation.
- **Different horizons.** On the same weekly decision schedule, magnitude return gains for 1, 5, 21 and 63 sessions from entry are +2.38%, +10.81%, +4.25% and +1.08%. Corresponding flag gains are −6.99%, −3.16%, −4.52% and −2.33%. Longer outcomes overlap. They do not provide independent replications.
- **Versions.** Seven of ten backtests have no scored weeks after their last recorded semantic edit. Among the other three, the 225 post-edit observations give a median magnitude gain of +32.68%. Excluding April 2025 leaves 213 observations and a gain of −4.86%. All dates predate this research and the detector changes. No untouched prospective period was available.
- **Downside.** There were 54 weekly breaches of a 5% loss from entry at any held close. Most came from a small minority of the strategies. Four strategies have zero control Brier loss, making their relative comparisons undefined. The historical frequency beat the regression controls for all six remaining strategies. Magnitude helped two and flags helped one.
- **Costed sizing.** Targeting 15% annual volatility with magnitude forecasts and a 100% exposure cap gave a median average target of 99.18%. Against the fixed target matched to each strategy's average, annualized volatility fell for all ten by a median 1.41 percentage points. Annualized growth fell for all ten by a median 2.72 points. Maximum drawdown improved for four. The fixed target uses hindsight. Against control-based sizing, magnitude improved annualized growth for two. The simulation charges 3 bp per dollar of allocation turnover and assumes zero cash yield.

## Follow-up studies

The [daily study](reaction-study.md) tests whether a confirmed signal leaves enough time to enter before exit. The [risk study](risk-study.md) compares continuous shocks against a baseline that already has VIX. The [prospective study](../research/README.md#one-primary-review) records established daily shocks and uses a single joint return review. Its design differs from this weekly exploratory replay. The [risk monitor](../research/README.md#market-descriptions-and-risk-monitor) separately tracks future downside, drawdown and volatility.

To run the same comparison on your own strategies, put one NAV file per strategy in a directory, as the [research guide](../research/README.md#strategy-inputs) describes.

```sh
npm run research:strategies -- "$NAV_DIR"
```

For replication, the benchmark SHA-256 is `0d2cdef94accc114f6209fbae53275f20544a27574c6225032d9eb393e8f841e`. The locally generated results include per-input hashes and individual forecasts. No private NAV files are distributed here.
