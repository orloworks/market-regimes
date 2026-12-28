import { downsideDeviation, maxDrawdown, std } from "nanuquant-ts";
import { classifyRegimeSeries } from "./classify";
import { measureRegimeSeries, type MeasurementInput } from "./measurements";
import { regimeStateSeries } from "./states";
import { REGIME_DETECTOR_VERSION, type BenchmarkDataWithDates, type RegimeType } from "./types";

/** Display names describe the price pattern. Persist the stable RegimeType keys. */
export const REGIME_LABELS = Object.freeze({
  volatile: "Elevated SPY volatility",
  trendDrawdown: "Sustained SPY drawdown",
  choppy: "Range-bound reversals",
  inflationary: "TIP strength relative to TLT",
  qe: "SPY above trend with low volatility or negative bond correlation",
  crisis: "Equity selloff stress",
  newsDriven: "Frequent gaps and outsized moves",
} as const satisfies Record<RegimeType, string>);

/** Latest confirmed description, with the same history and age counts as a replay. */
export function describeMarket(data: BenchmarkDataWithDates & MeasurementInput) {
  const n = data.dates.length;
  if (n < 757) throw new RangeError("Expected at least 757 closes for confirmed labels");
  for (const key of ["spy", "qqq", "tlt", "vt", "tip", "gld", "dbc"] as const) {
    const asset = data[key];
    if (asset.prices.length !== n || asset.returns.length !== n - 1 ||
        !Number.isFinite(asset.prices[n - 1]) || asset.prices[n - 1]! <= 0)
      throw new RangeError(`Misaligned or missing ${key} closes`);
  }
  for (const key of ["spy", "qqq"] as const) {
    const opens = data[key].opens;
    if (opens.length !== n || !opens.slice(-21).every(x => Number.isFinite(x) && x > 0))
      throw new RangeError(`Missing recent ${key} opens`);
  }
  if (data.m2 && (data.m2.yoyGrowth.length !== n || !Number.isFinite(data.m2.yoyGrowth[n - 1])))
    throw new RangeError("Missing latest M2 growth");
  const measurements = measureRegimeSeries(data);
  const confirmed = classifyRegimeSeries(data);
  const latest = regimeStateSeries(measurements, confirmed)[n - 1]!;
  return {
    date: latest.date,
    version: REGIME_DETECTOR_VERSION,
    usesM2: Boolean(data.m2),
    labels: REGIME_LABELS,
    flags: confirmed[n - 1]!,
    ages: latest.ages,
    measurements: measurements[n - 1]!,
  };
}

/** Common subset of the published and workspace NanuQuant packages. */
export interface RiskMath {
  downsideDeviation: typeof downsideDeviation;
  maxDrawdown: typeof maxDrawdown;
  std: typeof std;
}

const defaultMath = { downsideDeviation, maxDrawdown, std };

/** Realized risk for one window of closing NAVs, starting with the entry close. */
export function measureStrategyRisk(nav: readonly number[], math: RiskMath = defaultMath) {
  if (nav.length < 3 || !nav.every(x => Number.isFinite(x) && x > 0))
    throw new RangeError("Expected the entry NAV and at least two subsequent positive closes");
  const r = nav.slice(1).map((p, i) => (p - nav[i]!) / nav[i]!);
  return {
    downside: math.downsideDeviation(r, { mar: 0, periodsPerYear: 252, annualize: true }),
    // Include starting capital in the running peak even in nanuquant-ts 1.0.0.
    drawdown: Math.abs(math.maxDrawdown([0, ...r])),
    volatility: math.std(r, 1) * Math.sqrt(252),
    breach5: Number(nav.some(p => p <= 0.95 * nav[0]!)),
  };
}
