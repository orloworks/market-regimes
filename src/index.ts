// Types
export type { RegimeType, Severity, RegimeResult, RawReading, BenchmarkData, BenchmarkDataWithDates } from "./types";
export { REGIME_TYPES, CONFIRMATION_RULES, REGIME_DETECTOR_VERSION } from "./types";

// Detectors
export {
  detectCrisis,
  detectVolatile,
  detectTrendDrawdown,
  detectChoppy,
  detectInflationary,
  detectQE,
  detectNewsDriven,
  detectAllRegimes,
  detectAllRegimesRaw,
} from "./detectors";
export { severityFromPercentile, PERCENTILE_HISTORY_DAYS } from "./grade";

// Classification
export { classifyRegimeSeries, segmentReturnsByRegime } from "./classify";

// Helpers (exported for advanced usage / testing)
export {
  clamp,
  dailyReturns,
  SMA,
  countCrossovers,
  percentileRank,
  averageStreakLength,
  variance,
  excessKurtosis,
  rollingKurtosis,
} from "./helpers";

// Point-in-time measurements, independent of heuristic flag thresholds.
export { measureRegimeSeries, varianceRatio, modifiedRescaledRange, financialTurbulence, turbulenceComponents, impliedVolatilitySeries } from "./measurements";
export type { MeasurementInput, RegimeMeasurements } from "./measurements";
export { filteredHighVolatility } from "./markov";

// Causal, individually testable states. These do not change the legacy labels.
export { regimeStateSeries, STATE_RULES } from "./states";
export type { StateName, StateAges } from "./states";

export { describeMarket, measureStrategyRisk, REGIME_LABELS } from "./profile";
export type { RiskMath } from "./profile";
