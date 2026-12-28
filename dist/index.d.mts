import { a as BenchmarkData, R as RegimeType, b as RegimeResult, c as RawReading, S as Severity, B as BenchmarkDataWithDates } from './types-Bhb6SuK8.mjs';
export { C as CONFIRMATION_RULES, d as REGIME_DETECTOR_VERSION, e as REGIME_TYPES } from './types-Bhb6SuK8.mjs';
import { downsideDeviation, maxDrawdown, std } from 'nanuquant-ts';

/**
 * Regime detectors — pure functions, zero framework dependencies.
 *
 * Each detector takes BenchmarkData and returns a RawReading for its last day.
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

declare function detectCrisis(data: BenchmarkData): RawReading;
declare function detectVolatile(data: BenchmarkData): RawReading;
declare function detectTrendDrawdown(data: BenchmarkData): RawReading;
declare function detectChoppy(data: BenchmarkData): RawReading;
declare function detectInflationary(data: BenchmarkData): RawReading;
declare function detectQE(data: BenchmarkData): RawReading;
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
declare function detectNewsDriven(data: BenchmarkData): RawReading;
/** Run all detectors on the last day of `data`, without grading. */
declare function detectAllRegimesRaw(data: BenchmarkData): Record<RegimeType, RawReading>;
/**
 * Grade the last day of `data` by the same rule as classifyRegimeSeries (see gradeAt),
 * without the confirmation days.
 *
 * `score` is the percentile rank (0–1) against up to 504 preceding days. Supply at least that
 * many plus 253 closes for the detectors' own lookbacks. The composite score is in `signals.rawScore`.
 */
declare function detectAllRegimes(data: BenchmarkData): Record<RegimeType, RegimeResult>;

/** Number of trailing trading days used to build the percentile distribution */
declare const PERCENTILE_HISTORY_DAYS = 504;
declare function severityFromPercentile(pctile: number): Severity;

/**
 * Classify every day of a series: grade each one as the detectAllRegimes snapshot does
 * (gradeLastDays), then apply the confirmation days.
 */

/** One result per date, using only data known at that day's close. `score` is the percentile rank (0–1). */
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

type Field = Exclude<keyof RegimeMeasurements, "date">;
/**
 * Research hypotheses, separate from the estimators. Tail probabilities compare
 * today's reading with 252 complete PREVIOUS readings, with strict ties.
 */
declare const STATE_RULES: {
    readonly meanSquare1: readonly ["upperTail", 0.8];
    readonly meanSquare5: readonly ["upperTail", 0.8];
    readonly meanSquare22: readonly ["upperTail", 0.8];
    readonly downsideMeanSquare22: readonly ["upperTail", 0.8];
    readonly highVolProbability: readonly ["gte", 0.5];
    readonly vr2: readonly ["lt", 1];
    readonly vr5: readonly ["lt", 1];
    readonly vr10: readonly ["lt", 1];
    readonly vr2Z: readonly ["lte", -1.96];
    readonly vr5Z: readonly ["lte", -1.96];
    readonly vr10Z: readonly ["lte", -1.96];
    readonly modifiedRange: readonly ["lowerTail", 0.8];
    readonly maGap200: readonly ["lt", 0];
    readonly logReturn252: readonly ["lt", 0];
    readonly turbulence: readonly ["upperTail", 0.8];
    readonly magnitudeSurprise: readonly ["upperTail", 0.8];
    readonly correlationSurprise: readonly ["gt", 1];
    readonly vix: readonly ["gt", 30];
    readonly vixRank504: readonly ["gte", 0.8];
    readonly vixRecord504: readonly ["gt", 0];
    readonly vixRunAbove3422: readonly ["gte", 21];
    readonly breakeven10y: readonly ["gt", 2.5];
    readonly breakevenChange63: readonly ["gt", 0];
};
type StateName = Field | RegimeType;
type StateAges = Record<StateName, number | null>;
/**
 * 0 = off, positive = observed active sessions including today, null = unknown.
 * Supply classifyRegimeSeries results on the same calendar to include the seven flags.
 * A gap breaks a streak. Age one after a gap is not a verified off-to-on transition.
 */
declare function regimeStateSeries(rows: readonly RegimeMeasurements[], confirmed?: readonly Record<RegimeType, {
    active: boolean;
    unavailable?: true;
}>[]): {
    date: string;
    ages: StateAges;
}[];

/** Display names describe the price pattern. Persist the stable RegimeType keys. */
declare const REGIME_LABELS: Readonly<{
    readonly volatile: "Elevated SPY volatility";
    readonly trendDrawdown: "Sustained SPY drawdown";
    readonly choppy: "Range-bound reversals";
    readonly inflationary: "TIP strength relative to TLT";
    readonly qe: "SPY above trend with low volatility or negative bond correlation";
    readonly crisis: "Equity selloff stress";
    readonly newsDriven: "Frequent gaps and outsized moves";
}>;
/** Latest confirmed description, with the same history and age counts as a replay. */
declare function describeMarket(data: BenchmarkDataWithDates & MeasurementInput): {
    date: string;
    version: number;
    usesM2: boolean;
    labels: Readonly<{
        readonly volatile: "Elevated SPY volatility";
        readonly trendDrawdown: "Sustained SPY drawdown";
        readonly choppy: "Range-bound reversals";
        readonly inflationary: "TIP strength relative to TLT";
        readonly qe: "SPY above trend with low volatility or negative bond correlation";
        readonly crisis: "Equity selloff stress";
        readonly newsDriven: "Frequent gaps and outsized moves";
    }>;
    flags: Record<RegimeType, RegimeResult>;
    ages: StateAges;
    measurements: {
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
    };
};
/** Common subset of the published and workspace NanuQuant packages. */
interface RiskMath {
    downsideDeviation: typeof downsideDeviation;
    maxDrawdown: typeof maxDrawdown;
    std: typeof std;
}
/** Realized risk for one window of closing NAVs, starting with the entry close. */
declare function measureStrategyRisk(nav: readonly number[], math?: RiskMath): {
    downside: number;
    drawdown: number;
    volatility: number;
    breach5: number;
};

export { BenchmarkData, BenchmarkDataWithDates, type MeasurementInput, PERCENTILE_HISTORY_DAYS, REGIME_LABELS, RawReading, type RegimeMeasurements, RegimeResult, RegimeType, type RiskMath, SMA, STATE_RULES, Severity, type StateAges, type StateName, averageStreakLength, clamp, classifyRegimeSeries, countCrossovers, dailyReturns, describeMarket, detectAllRegimes, detectAllRegimesRaw, detectChoppy, detectCrisis, detectInflationary, detectNewsDriven, detectQE, detectTrendDrawdown, detectVolatile, excessKurtosis, filteredHighVolatility, financialTurbulence, impliedVolatilitySeries, measureRegimeSeries, measureStrategyRisk, modifiedRescaledRange, percentileRank, regimeStateSeries, rollingKurtosis, segmentReturnsByRegime, severityFromPercentile, turbulenceComponents, variance, varianceRatio };
