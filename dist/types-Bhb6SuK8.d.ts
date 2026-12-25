type RegimeType = "volatile" | "trendDrawdown" | "choppy" | "inflationary" | "qe" | "crisis" | "newsDriven";
type Severity = "off" | "mild" | "moderate" | "severe";
interface RegimeResult {
    active: boolean;
    severity: Severity;
    score: number;
    signals: Record<string, number>;
    /**
     * The detector had too little history or undefined inputs that day, so this is not a calm reading.
     * Only present when true. A label confirmed earlier can still be active on such a day.
     */
    unavailable?: true;
}
/** One detector's reading for one day, before it is graded against earlier days. */
interface RawReading {
    /** Whether the activation gate is open. A closed gate grades "off" whatever the score. */
    active: boolean;
    score: number;
    signals: Record<string, number>;
    /** Grade "severe" whatever the score or gate. Only the crisis detector sets it. */
    override?: boolean;
    /** The day could not be read. It still ranks and confirms as a score of 0 with the gate closed. */
    unavailable?: true;
}
/** N prices, N consistently adjusted opens and N−1 simple returns in chronological order. */
interface BenchmarkData {
    spy: {
        prices: number[];
        opens: number[];
        returns: number[];
    };
    qqq: {
        prices: number[];
        opens: number[];
        returns: number[];
    };
    tlt: {
        prices: number[];
        opens: number[];
        returns: number[];
    };
    vt: {
        prices: number[];
        returns: number[];
    };
    tip: {
        prices: number[];
        returns: number[];
    };
    gld: {
        prices: number[];
        returns: number[];
    };
    dbc: {
        prices: number[];
        returns: number[];
    };
    /** M2 money supply from FRED (M2SL). Each day holds the latest month published by then. */
    m2?: {
        values: number[];
        yoyGrowth: number[];
    };
}
interface BenchmarkDataWithDates extends BenchmarkData {
    dates: string[];
}
declare const REGIME_TYPES: RegimeType[];
/** Current detector logic version — bump when detector logic changes */
declare const REGIME_DETECTOR_VERSION = 8;
declare const CONFIRMATION_RULES: Record<RegimeType, {
    activateDays: number;
    deactivateDays: number;
}>;

export { type BenchmarkDataWithDates as B, CONFIRMATION_RULES as C, type RegimeType as R, type Severity as S, type BenchmarkData as a, type RegimeResult as b, type RawReading as c, REGIME_DETECTOR_VERSION as d, REGIME_TYPES as e };
