import { a as BenchmarkData, R as RegimeType, b as RegimeResult, S as Severity, B as BenchmarkDataWithDates } from './types-CRfxhujV.mjs';
export { C as CONFIRMATION_RULES, c as REGIME_DETECTOR_VERSION, d as REGIME_TYPES } from './types-CRfxhujV.mjs';

/**
 * Regime detectors — pure functions, zero framework dependencies.
 *
 * Each detector takes BenchmarkData and returns RegimeResult.
 * All 7 detectors implemented (crisis, volatile, trendDrawdown, choppy,
 * inflationary, QE, newsDriven).
 *
 * Severity is percentile-based: each detector's raw composite score is
 * ranked against a trailing 504-day (2-year) history of that same score.
 * Uniform thresholds:
 *   - mild     ≥ 60th percentile
 *   - moderate ≥ 75th percentile
 *   - severe   ≥ 90th percentile
 *
 * This ensures severity is empirically grounded ("how unusual is today's
 * reading vs recent history?") rather than relying on arbitrary score cutoffs.
 */

/** Number of trailing trading days used to build the percentile distribution */
declare const PERCENTILE_HISTORY_DAYS = 504;
declare function severityFromPercentile(pctile: number): Severity;
declare function detectCrisis(data: BenchmarkData): RegimeResult;
declare function detectVolatile(data: BenchmarkData): RegimeResult;
declare function detectTrendDrawdown(data: BenchmarkData): RegimeResult;
declare function detectChoppy(data: BenchmarkData): RegimeResult;
declare function detectInflationary(data: BenchmarkData): RegimeResult;
declare function detectQE(data: BenchmarkData): RegimeResult;
/**
 * Detects news-driven regimes via large gap frequency, return outliers,
 * and excess kurtosis.
 *
 * News-driven markets are characterized by:
 * 1. Frequent large overnight gaps (>1.5% — well above median ~0.9%)
 * 2. Return outlier clustering (many days with |return| > 1.5%)
 * 3. Fat-tailed return distribution (excess kurtosis)
 *
 * Open and previous close must be on the same adjustment basis.
 *
 */
declare function detectNewsDriven(data: BenchmarkData): RegimeResult;
/**
 * Run all detectors and return raw composite scores (no percentile ranking).
 * Used by classifyRegimeSeries which applies its own per-series percentile.
 */
declare function detectAllRegimesRaw(data: BenchmarkData): Record<RegimeType, RegimeResult>;
/**
 * Run all 7 regime detectors with percentile-based severity.
 *
 * For each detector:
 * 1. Compute raw composite score for today
 * 2. Compute raw composite scores for each of the trailing 504 trading days
 * 3. Percentile-rank today's score against that 2-year distribution
 * 4. Apply uniform severity: mild ≥ 60th, moderate ≥ 75th, severe ≥ 90th
 *
 * The `score` field in the result is the percentile rank (0–1).
 * The raw composite score is preserved in `signals.rawScore`.
 *
 * Special cases:
 * - Trend drawdown requires a drawdown of at least 10%.
 *   Percentile only determines severity when the gate is active.
 * - Crisis has an override: -15% drawdown + positive SPY-TLT correlation
 *   immediately triggers "severe" regardless of percentile.
 * - News-driven is a price-based proxy for gaps and extreme returns.
 */
declare function detectAllRegimes(data: BenchmarkData): Record<RegimeType, RegimeResult>;

/**
 * Time-series classification with percentile-based severity and confirmation logic.
 *
 * Two-pass approach:
 *   Pass 1: Compute raw composite scores for every day in the series.
 *   Pass 2: Percentile-rank each day's score against a trailing window of
 *           prior scores (expanding up to 504 days), assign severity using
 *           uniform thresholds, then apply hysteresis confirmation rules.
 *
 * This ensures the historical regime bands use the same percentile-based
 * severity as the current-day snapshot (detectAllRegimes).
 */

declare function shouldTransition(regimeType: RegimeType, currentSeverity: Severity, proposedSeverity: Severity, consecutiveDays: number): boolean;
/**
 * Process a multi-year date series sequentially through all detectors.
 *
 * Pass 1: Compute raw composite scores for every day.
 * Pass 2: Percentile-rank each day against a trailing window of prior
 *         scores, assign severity, then apply confirmation/hysteresis.
 */
declare function classifyRegimeSeries(input: BenchmarkDataWithDates): Array<Record<RegimeType, RegimeResult>>;
/** Positional attribution only. Callers must align the return interval with the intended signal date. */
declare function segmentReturnsByRegime(regimeSeries: Array<Record<RegimeType, RegimeResult>>, symphonyReturns: number[]): Record<RegimeType, {
    onReturns: number[];
    offReturns: number[];
}>;

declare function clamp(value: number, min: number, max: number): number;
declare function dailyReturns(prices: number[]): number[];
declare function SMA(prices: number[], period: number): number[];
declare function countCrossovers(prices: number[], sma: number[], window: number): number;
declare function percentileRank(value: number, distribution: number[]): number;
declare function averageStreakLength(returns: number[]): number;
declare function variance(arr: number[]): number;
declare function excessKurtosis(returns: number[]): number;
declare function rollingKurtosis(returns: number[], window: number): number[];

/** Each row describes a close using only observations available through that close. */
interface MeasurementInput {
    dates: readonly string[];
    spy: {
        prices: readonly number[];
    };
    tlt: {
        prices: readonly number[];
    };
    /** Implied volatility closes in index points, keyed by session. */
    vix?: Readonly<Record<string, number>>;
    /** 10-year breakeven in percentage points, keyed by first usable session, already lagged. */
    breakeven10y?: Readonly<Record<string, number>>;
}
/** Lo & MacKinlay (1988), equations 12–13 and 19–20. Pass one-period log returns. */
declare function varianceRatio(returns: readonly number[], q: number): {
    ratio: number;
    robustZ: number | null;
} | null;
/** Lo (1991), equations 3.5–3.7. Returns V_n = Q_n / sqrt(n). */
declare function modifiedRescaledRange(returns: readonly number[], lag: number): number | null;
/** Kritzman & Li (2010), eq. 2. Last pair is the observation being scored. */
declare function financialTurbulence(x: readonly number[], y: readonly number[]): number | null;
/** Two-asset decomposition. Kinlaw & Turkington (2013), equations 1–5, divide squared distance by two. */
declare function turbulenceComponents(x: readonly number[], y: readonly number[]): {
    turbulence: number | null;
    magnitudeSurprise: number | null;
    correlationSurprise: number | null;
};
/** Prior-window rank, Giot record flag and Whaley run length. Missing closes break runs and ranks. */
declare function impliedVolatilitySeries(levels: readonly (number | null)[]): {
    vix: number | null;
    vixRank504: number | null;
    vixRecord504: number | null;
    vixRunAbove3422: number | null;
}[];
/** Continuous estimators and explicit events. Null means unavailable or undefined. */
declare function measureRegimeSeries(input: MeasurementInput): {
    breakeven10y: number | null;
    breakevenChange63: number | null;
    turbulence: number | null;
    magnitudeSurprise: number | null;
    correlationSurprise: number | null;
    meanSquare1: number | null;
    meanSquare5: number | null;
    meanSquare22: number | null;
    downsideMeanSquare22: number | null;
    highVolProbability: number | null;
    vr2: number | null;
    vr5: number | null;
    vr10: number | null;
    vr2Z: number | null;
    vr5Z: number | null;
    vr10Z: number | null;
    modifiedRange: number | null;
    maGap200: number | null;
    logReturn252: number | null;
    vix: number | null;
    vixRank504: number | null;
    vixRecord504: number | null;
    vixRunAbove3422: number | null;
    date: string;
}[];
type RegimeMeasurements = ReturnType<typeof measureRegimeSeries>[number];

/** P(high variance at t | log returns through t). Refit on the prior 504 observations every 63 sessions. */
declare function filteredHighVolatility(returns: readonly number[]): (number | null)[];

export { BenchmarkData, BenchmarkDataWithDates, type MeasurementInput, PERCENTILE_HISTORY_DAYS, type RegimeMeasurements, RegimeResult, RegimeType, SMA, Severity, averageStreakLength, clamp, classifyRegimeSeries, countCrossovers, dailyReturns, detectAllRegimes, detectAllRegimesRaw, detectChoppy, detectCrisis, detectInflationary, detectNewsDriven, detectQE, detectTrendDrawdown, detectVolatile, excessKurtosis, filteredHighVolatility, financialTurbulence, impliedVolatilitySeries, measureRegimeSeries, modifiedRescaledRange, percentileRank, rollingKurtosis, segmentReturnsByRegime, severityFromPercentile, shouldTransition, turbulenceComponents, variance, varianceRatio };
