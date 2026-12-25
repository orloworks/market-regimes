import { expect, it, describe } from "vitest";
import {
  financialTurbulence,
  turbulenceComponents,
  modifiedRescaledRange,
  varianceRatio,
  measureRegimeSeries,
  filteredHighVolatility,
  impliedVolatilitySeries,
} from "../src";

const x = [1, -3, 8, -4, 5, -3, -1, 2, 1, -2, 2, -2];
describe("published statistics", () => {
  // Independent reference: NumPy convolution of demeaned returns, sample
  // variance, and dot products of lagged squares for the robust denominator.
  it.each([
    [2, 0.2981042654028436, -1.9861211194382329],
    [4, 0.26392180094786727, -1.1833803236185214],
    [8, 0.17334123222748815, -0.9832655389334775],
  ])("overlapping variance ratio q=%i", (q, vr, z) => {
    const actual = varianceRatio(x, q)!;
    expect(actual.ratio).toBeCloseTo(vr, 12);
    expect(actual.robustZ).toBeCloseTo(z, 12);
    expect(
      varianceRatio(
        x.map((v) => 0.1 + 2 * v),
        q,
      )!.ratio,
    ).toBeCloseTo(vr, 12);
  });
  it("allows positive dependence and guards degenerate windows", () => {
    expect(varianceRatio([-3, -2, -1, 1, 2, 3], 2)!.ratio).toBeGreaterThan(1);
    expect(varianceRatio([0.4, 0.4, 0.4], 2)).toBeNull();
    expect(modifiedRescaledRange([0, 0, 0], 0)).toBeNull();
    // Steady growth leaves only rounding noise in the returns.
    const steady = Array.from({ length: 253 }, (_, i) => 100 * 1.0003 ** i);
    const returns = steady.slice(1).map((p, i) => Math.log(p / steady[i]!));
    expect(new Set(returns).size).toBeGreaterThan(1);
    expect(varianceRatio(returns, 2)).toBeNull();
    expect(modifiedRescaledRange(returns, 5)).toBeNull();
    expect(() => varianceRatio(x, x.length)).toThrow();
    expect(() => modifiedRescaledRange(x, -1)).toThrow();
  });
  it("matches the range divided by sqrt(statsmodels S_hac_simple)", () => {
    expect(modifiedRescaledRange(x, 0)).toBeCloseTo(0.6745193127832112, 12);
    expect(modifiedRescaledRange(x, 3)).toBeCloseTo(1.4117647058823528, 12);
  });
  it("matches a direct NumPy sample covariance inverse excluding today's pair", () => {
    expect(financialTurbulence([1, 2, 2, 4, 1], [1, 2, 1, 6, 4])).toBeCloseTo(24.3970588235294, 11);
    expect(financialTurbulence(x, x)).toBeNull();
  });
  it("reproduces Kinlaw & Turkington Fig. 1, including the two-asset normalization", () => {
    // First three pairs give zero means, 5% sample SDs and correlation 0.5.
    const x = [0.05, -0.05, 0, 0.05];
    for (const [last, expected] of [
      [0.05, 2 / 3],
      [-0.05, 2],
    ] as const) {
      const result = turbulenceComponents(x, [0.05, 0, -0.05, last]);
      expect(result.magnitudeSurprise).toBeCloseTo(1, 12);
      expect(result.turbulence! / 2).toBeCloseTo(expected, 12);
      expect(result.correlationSurprise).toBeCloseTo(expected, 12);
    }
    expect(turbulenceComponents([1, -1, 0, 0], [1, 0, -1, 0]).correlationSurprise).toBeNull();
    expect(turbulenceComponents(x, x).correlationSurprise).toBeNull();
  });
  it("ranks strictly against previous closes and never backdates a sustained run", () => {
    const values = [...Array(504).fill(20), 34.22, ...Array(21).fill(40), null, 42];
    const out = impliedVolatilitySeries(values);
    expect(out[503]?.vixRank504).toBeNull();
    expect(out[504]?.vixRunAbove3422).toBe(0);
    expect(out[505]?.vixRecord504).toBe(1);
    expect(out[506]?.vixRecord504).toBe(0);
    expect(out[506]?.vixRank504).toBeCloseTo(503 / 504);
    expect(out[525]?.vixRunAbove3422).toBe(21);
    expect(out[526]?.vixRunAbove3422).toBeNull();
    expect(out[527]?.vixRank504).toBeNull();
    expect(out[527]?.vixRunAbove3422).toBe(1);
  });
});

function sample(n: number) {
  const dates = Array.from({ length: n }, (_, i) =>
    new Date(Date.UTC(2015, 0, i + 1)).toISOString().slice(0, 10),
  );
  const spy = {
    prices: dates.map((_, i) => 100 + Math.sin(i / 4) + 0.01 * i + (i % 90 > 60 ? 4 * Math.sin(i) : 0)),
  };
  const tlt = { prices: dates.map((_, i) => 90 + Math.cos(i / 7)) };
  const vix = Object.fromEntries(dates.map((d, i) => [d, 20 + (i % 17)]));
  const breakeven10y = Object.fromEntries(dates.map((d, i) => [d, i / 100]));
  return { dates, spy, tlt, vix, breakeven10y };
}
it("computes explicit warm-ups, signed downside contributions and trailing trend", () => {
  const data = sample(510);
  const out = measureRegimeSeries(data);
  expect(out[0]!.meanSquare1).toBeNull();
  expect(out[199]!.maGap200).toBeCloseTo(
    data.spy.prices[199]! / (data.spy.prices.slice(0, 200).reduce((a, b) => a + b) / 200) - 1,
    12,
  );
  expect(out[251]!.vr2).toBeNull();
  expect(out[252]!.vr2).toBeGreaterThan(0);
  expect(out[252]!.turbulence).toBeNull();
  expect(out[253]!.turbulence).toBeGreaterThan(0);
  expect(out[504]!.highVolProbability).toBeNull();
  expect(out[505]!.highVolProbability).toBeTypeOf("number");
  expect(out[63]!.breakevenChange63).toBeCloseTo(0.63);
  const series = measureRegimeSeries({ ...sample(23), spy: { prices: [1, 2, ...Array(21).fill(1)] } });
  expect(series[22]!.meanSquare22).toBeCloseTo((2 * Math.log(2) ** 2) / 22, 12);
  expect(series[22]!.downsideMeanSquare22).toBeCloseTo(Math.log(2) ** 2 / 22, 12);
  expect(series[22]!.meanSquare5).toBe(0);
});
it("fills every field from its own estimator and window", () => {
  const data = sample(700);
  const logs = (prices: number[]) => prices.slice(1).map((p, i) => Math.log(p / prices[i]!));
  const spy = logs(data.spy.prices), tlt = logs(data.tlt.prices);
  const implied = impliedVolatilitySeries(Object.values(data.vix));
  const high = filteredHighVolatility(spy);
  const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;
  const out = measureRegimeSeries(data);
  for (const i of [600, 699]) {
    // The return at index i - 1 ends at close i.
    const last = (r: number[], n: number) => r.slice(i - n, i);
    const [vr2, vr5, vr10] = [2, 5, 10].map((q) => varianceRatio(last(spy, 252), q)!);
    const expected = {
      ...implied[i]!,
      meanSquare1: spy[i - 1]! ** 2,
      meanSquare5: mean(last(spy, 5).map((r) => r * r)),
      meanSquare22: mean(last(spy, 22).map((r) => r * r)),
      downsideMeanSquare22: mean(last(spy, 22).map((r) => Math.min(r, 0) ** 2)),
      highVolProbability: high[i - 1]!,
      vr2: vr2!.ratio, vr5: vr5!.ratio, vr10: vr10!.ratio,
      vr2Z: vr2!.robustZ, vr5Z: vr5!.robustZ, vr10Z: vr10!.robustZ,
      modifiedRange: modifiedRescaledRange(last(spy, 252), 5),
      maGap200: data.spy.prices[i]! / mean(data.spy.prices.slice(i - 199, i + 1)) - 1,
      logReturn252: Math.log(data.spy.prices[i]! / data.spy.prices[i - 252]!),
      ...turbulenceComponents(last(spy, 253), last(tlt, 253)), // 252 earlier pairs, then today's
      breakeven10y: i / 100,
      breakevenChange63: 0.63,
    };
    const { date, ...row } = out[i]!;
    expect(date).toBe(data.dates[i]);
    expect(Object.keys(row).sort()).toEqual(Object.keys(expected).sort());
    for (const [field, value] of Object.entries(expected))
      expect(row[field as keyof typeof row], field).toBeCloseTo(value!, 12);
  }
});
it("preserves every earlier row after appending data across Markov refits", () => {
  const full = sample(700);
  full.spy.prices[602] = 1;
  expect(measureRegimeSeries(full).slice(0, 602)).toEqual(measureRegimeSeries(sample(602)));
});
it("distinguishes volatility states without learning from the observation being filtered", () => {
  const training = Array.from({ length: 504 }, (_, i) => Math.sin(i) * (i % 84 < 42 ? 0.005 : 0.04));
  // Independent NumPy reference using scaled forward and backward likelihood vectors
  // and explicit 2x2 joint probabilities for each adjacent pair during EM.
  const filtered = filteredHighVolatility([...training, 0.002, 0.001, 0.01, 0.005]);
  [0.8766049048320887, 0.44937486808995464, 0.8417882444058569, 0.618935817427588].forEach(
    (expected, i) => expect(filtered[504 + i]).toBeCloseTo(expected, 11),
  );
  const probs = filteredHighVolatility([...training, ...Array(10).fill(0.001), 0.14]);
  expect(probs[513]).toBeLessThan(0.1);
  expect(probs[514]).toBeGreaterThan(0.9);
  expect(filteredHighVolatility(Array(505).fill(0))[504]).toBeNull();
});
it("refits the volatility states every 63 returns on the latest 504", () => {
  const returns = Array.from({ length: 640 }, (_, i) => Math.sin(i * i) * (i % 97 < 40 ? 0.005 : 0.03));
  const from = (start: number) => filteredHighVolatility(returns.slice(start)).slice(504);
  const all = from(0);
  expect(all.slice(63)).toEqual(from(63)); // a refit starts afresh, so dropping older returns changes nothing
  expect(all[21]).not.toBeCloseTo(from(21)[0]!, 6); // no refit in between
});
it("reports the higher-variance state when fitting swaps the two", () => {
  // Alternating calm and busy days make the state that starts out high end up low.
  const training = Array.from({ length: 504 }, (_, i) => Math.sin(i * 1.37) * (i % 2 ? 0.04 : 0.005));
  const after = (r: number) => filteredHighVolatility([...training, r])[504]!;
  expect(after(0.2)).toBeGreaterThan(after(0.001) + 0.01);
});
it("rejects misaligned dates and undefined price history", () => {
  const input = sample(3);
  input.dates[2] = input.dates[1]!;
  expect(() => measureRegimeSeries(input)).toThrow(/dates/);
  expect(() => measureRegimeSeries({ ...sample(3), tlt: { prices: [1, 2] } })).toThrow(/close/);
});
