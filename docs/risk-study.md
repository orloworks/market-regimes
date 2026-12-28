# Do regime signals help forecast individual strategy risk?

**The best lead is short-horizon volatility.** Predicting downside deviation or peak-to-trough drawdown was harder. The five legacy flags together increased median forecast error on all three targets at both horizons. None of 1,971 eligible comparisons cleared the joint uncertainty screen.

We replayed the ten archived Composer backtests through April 24, 2026. The [protocol](../research/README.md#strategy-risk-forecasts) defines the targets and timing. At each decision close, train separately on the strategy’s completed history and forecast risk over five or 21 sessions starting at the next close. A positive percentage means **less mean squared forecast error**. The three targets measure negative daily moves, maximum decline from a running peak including entry, and variability in either direction. No trades were placed.

## What helped across strategies?

The base model uses the strategy’s recent performance and risk plus SPY and TLT controls. The five flags are volatile, trend drawdown, choppy, inflationary and crisis. We also tested the same five after giving the model the VIX level. Continuous shock measurements and all 30 individual states must add information beyond VIX. Each row below is a median across ten matched strategy comparisons. Parentheses count improvements.

| Added input | Horizon | Downside | Drawdown | Volatility |
|---|---:|---:|---:|---:|
| Five flags | 5 | −0.70% (2) | −0.50% (3) | −2.18% (0) |
| VIX level | 5 | +0.39% (6) | +0.32% (6) | +5.34% (10) |
| Five flags beyond VIX | 5 | −0.45% (2) | −0.55% (3) | −1.51% (0) |
| Magnitude beyond VIX | 5 | −0.32% (3) | −0.30% (2) | +2.70% (8) |
| Turbulence beyond VIX | 5 | −0.32% (3) | −0.29% (3) | +2.80% (8) |
| Five flags | 21 | −3.62% (1) | −2.06% (3) | −2.52% (2) |
| VIX level | 21 | +1.07% (7) | +0.09% (5) | +2.70% (10) |
| Five flags beyond VIX | 21 | −2.53% (1) | −1.77% (3) | −1.97% (2) |
| Magnitude beyond VIX | 21 | −0.15% (4) | −0.40% (1) | +1.18% (8) |
| Turbulence beyond VIX | 21 | −0.12% (5) | −0.32% (1) | +1.14% (8) |

## How much independent history is there?

The full-calendar comparisons use the same dates for all five models within a strategy and horizon in this archive. Each decision produces several forecasts, and successive holding periods overlap. A market shock can therefore enter the error calculations many times.

| Horizon | Strategy decisions | Distinct dates | Decisions after the last strategy edit |
|---|---:|---:|---:|
| 5 sessions | 24,454 | 4,027 | 1,072 |
| 21 sessions | 24,134 | 3,995 | 1,024 |

Only three strategies contributed post-edit decisions. The [math guide](forecast-math.md) explains the paired dates and [source notes](forecast-sources.md) explain why the bootstrap resamples calendar blocks. The [replay](../research/README.md#strategy-risk-forecasts) writes per-strategy forecasts and scores locally. This page reports aggregates only.

## What survives a delay or a different sample?

- **VIX.** The median five-session volatility gain fell from +5.34% to +4.13% and +1.99% at one, two and five closes of delay. Removing windows touching March–April 2020 or April 2025 from scoring cut the one-close result to +0.15%, with five improvements. At 21 sessions the one-close gain went from +2.70% to −2.62% under the same exclusion. Those exclusions are exploratory. Training still uses completed history.
- **Continuous shocks.** Beyond VIX, five-session volatility gains at one, two and five closes were +2.80%, +2.00% and +0.68% for turbulence and +2.70%, +2.11% and +0.69% for magnitude. After the exclusions, each improved nine strategies at one close, with median gains of +2.01% and +2.02% respectively. Among the three strategies with post-edit observations, turbulence reduced five-session volatility error after the edit for all three. These versions were selected retrospectively.
- **Binary shocks.** From day two onward, the turbulence flag reduced five-session volatility error in four of nine eligible strategies, with a median gain of −0.01%. At 21 sessions only one improved. Continuous measurements across all dates and flags on active dates answer different questions.
- **Loss from entry.** Four strategies had no 5% breaches at either horizon. Their zero baseline Brier loss makes percentage improvements undefined. Of 269 five-session breach windows across strategies, two strategies contributed 215. A single loss can appear in many overlapping windows. The five flags beat the baseline Brier loss in zero of six defined comparisons at five sessions and one of six at 21 sessions.

## Individual leads and limits

Of 3,900 forecast comparisons, 1,929 lacked enough evidence, 1,934 had no stable incremental gain and 37 passed the exploratory screen. The 1,300 separate breach comparisons are diagnostics only. The forecast comparisons share 2,000 paired calendar-block draws across strategies, horizons, targets and signals. **No simultaneous lower bound exceeded zero.** The screen accounts for this set of comparisons, but cannot reverse earlier selection of strategy versions and market years.

The [prospective risk monitor](../research/README.md#market-descriptions-and-risk-monitor) retains continuous shock size and VIX as research comparisons. The historical results do not justify changing allocations or modifying the frozen prospective return test. The [external stress comparison](historical-labels.md#a-separate-daily-stress-measure) checks whether the flags describe contemporaneous market stress, a different question from subsequent strategy risk.
