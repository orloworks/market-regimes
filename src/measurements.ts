import { filteredHighVolatility } from "./markov";

/** Each row describes a close using only observations available through that close. */
export interface MeasurementInput {
  dates: readonly string[];
  spy: { prices: readonly number[] };
  tlt: { prices: readonly number[] };
  /** Implied volatility closes in index points, keyed by session. */
  vix?: Readonly<Record<string, number>>;
  /** 10-year breakeven in percentage points, keyed by first usable session, already lagged. */
  breakeven10y?: Readonly<Record<string, number>>;
}

function average(x: readonly number[]) {
  return x.reduce((a, b) => a + b, 0) / x.length;
}

function centered(x: readonly number[]) {
  const mean = average(x);
  return x.map((v) => v - mean);
}

/** No variation beyond the rounding noise left by equal price ratios. `d` is `x` centered. */
function isConstant(x: readonly number[], d: readonly number[]) {
  const squares = (v: readonly number[]) => v.reduce((a, b) => a + b * b, 0);
  return squares(d) <= 1e-20 * squares(x);
}

/** Lo & MacKinlay (1988), equations 12–13 and 19–20. Pass one-period log returns. */
export function varianceRatio(returns: readonly number[], q: number) {
  const n = returns.length;
  if (!Number.isInteger(q) || q < 2 || q >= n) throw new RangeError("Require 2 <= q < sample size");
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite returns");
  const d = centered(returns);
  if (isConstant(returns, d)) return null;
  const ss = d.reduce((a, v) => a + v * v, 0);
  let window = 0,
    overlapping = 0;
  for (let i = 0; i < n; i++) {
    window += d[i]!;
    if (i >= q) window -= d[i - q]!;
    if (i >= q - 1) overlapping += window * window;
  }
  const m = q * (n - q + 1) * (1 - q / n);
  const ratio = overlapping / m / (ss / (n - 1));
  let variance = 0;
  for (let j = 1; j < q; j++) {
    let products = 0;
    for (let i = j; i < n; i++) products += (d[i]! * d[i - j]!) ** 2;
    // The sample-size factors in delta and sqrt(n) in z cancel here.
    variance += ((2 * (1 - j / q)) ** 2 * products) / (ss * ss);
  }
  return { ratio, robustZ: variance > 0 ? (ratio - 1) / Math.sqrt(variance) : null };
}

/** Lo (1991), equations 3.5–3.7. Returns V_n = Q_n / sqrt(n). */
export function modifiedRescaledRange(returns: readonly number[], lag: number): number | null {
  const n = returns.length;
  if (n < 2 || !Number.isInteger(lag) || lag < 0 || lag >= n)
    throw new RangeError("Require n >= 2 and 0 <= lag < n");
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite returns");
  const d = centered(returns);
  if (isConstant(returns, d)) return null;
  let sum = 0,
    low = 0,
    high = 0;
  for (const v of d) {
    sum += v;
    low = Math.min(sum, low);
    high = Math.max(sum, high);
  }
  // n times the Bartlett long-run variance estimate (autocovariances use divisor n).
  let scaled = 0;
  for (let j = 0; j <= lag; j++) {
    let cross = 0;
    for (let i = j; i < n; i++) cross += d[i]! * d[i - j]!;
    scaled += j === 0 ? cross : 2 * (1 - j / (lag + 1)) * cross;
  }
  return scaled > 0 ? (high - low) / Math.sqrt(scaled) : null;
}

/** Kritzman & Li (2010), eq. 2. Last pair is the observation being scored. */
export function financialTurbulence(x: readonly number[], y: readonly number[]): number | null {
  return turbulenceComponents(x, y).turbulence;
}

/** Two-asset decomposition. Kinlaw & Turkington (2013), equations 1–5, divide squared distance by two. */
export function turbulenceComponents(x: readonly number[], y: readonly number[]) {
  if (x.length !== y.length || x.length < 4 || !x.every(Number.isFinite) || !y.every(Number.isFinite))
    throw new RangeError("Expected two matching finite series with at least three prior observations");
  const n = x.length - 1;
  const mx = average(x.slice(0, n)),
    my = average(y.slice(0, n));
  let a = 0,
    b = 0,
    c = 0;
  for (let i = 0; i < n; i++) {
    const u = x[i]! - mx,
      v = y[i]! - my;
    a += u * u;
    b += u * v;
    c += v * v;
  }
  const det = a * c - b * b;
  const dx = x[n]! - mx,
    dy = y[n]! - my;
  const magnitudeSurprise = a > 0 && c > 0 ? ((n - 1) * ((dx * dx) / a + (dy * dy) / c)) / 2 : null;
  const turbulence =
    det <= 1e-12 * a * c ? null : ((n - 1) * (c * dx * dx - 2 * b * dx * dy + a * dy * dy)) / det;
  const correlationSurprise =
    turbulence !== null && magnitudeSurprise !== null && magnitudeSurprise > 0
      ? turbulence / (2 * magnitudeSurprise)
      : null;
  return { turbulence, magnitudeSurprise, correlationSurprise };
}

/** Prior-window rank, Giot record flag and Whaley run length. Missing closes break runs and ranks. */
export function impliedVolatilitySeries(levels: readonly (number | null)[]) {
  let run = 0;
  return levels.map((x, i) => {
    if (x !== null && (!Number.isFinite(x) || x <= 0))
      throw new RangeError("Expected positive implied volatility");
    run = x !== null && x > 34.22 ? run + 1 : 0;
    const prior = levels.slice(Math.max(0, i - 504), i);
    const ready = x !== null && prior.length === 504 && prior.every((v) => v !== null);
    const rank = ready ? prior.filter((v) => v !== null && v < x).length / 504 : null;
    return {
      vix: x,
      vixRank504: rank,
      vixRecord504: rank === null ? null : Number(rank === 1),
      vixRunAbove3422: x === null ? null : run,
    };
  });
}

function logReturns(prices: readonly number[], length: number) {
  if (prices.length !== length || !prices.every((v) => Number.isFinite(v) && v > 0))
    throw new RangeError("Expected one positive close per date");
  return prices.slice(1).map((p, i) => Math.log(p / prices[i]!));
}

/** Continuous estimators and explicit events. Null means unavailable or undefined. */
export function measureRegimeSeries(input: MeasurementInput) {
  const { dates, spy, tlt } = input;
  if (
    !dates.every(
      (d, i) =>
        /^\d{4}-\d{2}-\d{2}$/.test(d) &&
        Number.isFinite(Date.parse(d)) &&
        new Date(d).toISOString().slice(0, 10) === d &&
        (!i || d > dates[i - 1]!),
    )
  )
    throw new RangeError("Expected unique increasing ISO dates");
  const x = logReturns(spy.prices, dates.length);
  const y = logReturns(tlt.prices, dates.length);
  const filtered = filteredHighVolatility(x);
  const implied = impliedVolatilitySeries(dates.map((d) => input.vix?.[d] ?? null));
  return dates.map((date, i) => {
    // x[i-1] ends on date i. Never include x[i].
    const r = x.slice(Math.max(i - 252, 0), i);
    const vr = (q: number) => (i >= 252 ? varianceRatio(r, q) : null);
    const short = vr(2),
      week = vr(5),
      fortnight = vr(10);
    const meanSquare = (w: number, down = false) =>
      i < w ? null : average(r.slice(-w).map((v) => (down && v > 0 ? 0 : v * v)));
    const price = spy.prices[i]!;
    const ma = i >= 199 ? average(spy.prices.slice(i - 199, i + 1)) : null;
    const be = input.breakeven10y?.[date] ?? null;
    const prev = i >= 63 ? input.breakeven10y?.[dates[i - 63]!] : undefined;
    if (be !== null && !Number.isFinite(be)) throw new RangeError("Expected finite breakeven rate");
    return {
      date,
      ...implied[i]!,
      meanSquare1: meanSquare(1),
      meanSquare5: meanSquare(5),
      meanSquare22: meanSquare(22),
      downsideMeanSquare22: meanSquare(22, true),
      highVolProbability: filtered[i - 1] ?? null,
      vr2: short?.ratio ?? null,
      vr5: week?.ratio ?? null,
      vr10: fortnight?.ratio ?? null,
      vr2Z: short?.robustZ ?? null,
      vr5Z: week?.robustZ ?? null,
      vr10Z: fortnight?.robustZ ?? null,
      modifiedRange: i >= 252 ? modifiedRescaledRange(r, 5) : null,
      maGap200: ma === null ? null : price / ma - 1,
      logReturn252: i >= 252 ? Math.log(price / spy.prices[i - 252]!) : null,
      ...(i >= 253
        ? turbulenceComponents(x.slice(i - 253, i), y.slice(i - 253, i))
        : { turbulence: null, magnitudeSurprise: null, correlationSurprise: null }),
      breakeven10y: be,
      breakevenChange63: be !== null && prev != null ? be - prev : null,
    };
  });
}

export type RegimeMeasurements = ReturnType<typeof measureRegimeSeries>[number];
