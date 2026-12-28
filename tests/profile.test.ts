import { describe, expect, it, vi } from "vitest";
import * as nanuquant from "nanuquant-ts";
import {
  classifyRegimeSeries,
  dailyReturns,
  describeMarket,
  measureStrategyRisk,
  REGIME_LABELS,
  REGIME_TYPES,
  REGIME_DETECTOR_VERSION,
} from "../src";
import { fetchBenchmarkData } from "../src/fetch";

function history(n: number) {
  const dates = Array.from({ length: n }, (_, i) => new Date(Date.UTC(2018, 0, i + 1)).toISOString().slice(0, 10));
  const prices = dates.map((_, i) => 100 + Math.sin(i * 1.3) + i * 0.05 + (i === 760 ? 30 : 0));
  const asset = { prices, opens: prices, returns: dailyReturns(prices) };
  return { dates, spy: asset, qqq: asset, tlt: asset, vt: asset, tip: asset, gld: asset, dbc: asset };
}

describe("confirmed descriptions", () => {
  it("retains confirmation and age even with a one-day spike", () => {
    const data = history(762);
    const before = describeMarket(history(761));
    const last = describeMarket(data);
    expect(before.flags.volatile.active).toBe(false);
    expect(last.flags).toEqual(classifyRegimeSeries(data).at(-1));
    expect(last.version).toBe(REGIME_DETECTOR_VERSION);
    expect(last.date).toBe(data.dates.at(-1));
    expect(last.ages.volatile).toBe(1);
    expect(Object.keys(last.flags)).toEqual(REGIME_TYPES);
    expect(last.labels).toBe(REGIME_LABELS);
    expect(Object.isFrozen(last.labels)).toBe(true);
    expect(Object.keys(last.labels)).toEqual(REGIME_TYPES);
    expect(new Set(Object.values(last.labels)).size).toBe(REGIME_TYPES.length);
    expect(last.labels.newsDriven).toBe("Frequent gaps and outsized moves");
    expect(last.usesM2).toBe(false);
    expect(last.measurements.vix).toBeNull();
  });

  it("rejects incomplete inputs and an ETF stale before alignment", async () => {
    expect(() => describeMarket(history(756))).toThrow(/757/);
    const data = history(760);
    expect(() => describeMarket({ ...data, qqq: { ...data.qqq, opens: [] } })).toThrow(/opens/);
    const quote = { close: [100], open: [100] };
    const result = { timestamp: [1704153600], indicators: { quote: [quote] } };
    const reply = { ok: true, json: async () => ({ chart: { result: [result] } }) };
    vi.stubGlobal("fetch", vi.fn(async () => reply));
    try {
      await expect(fetchBenchmarkData({ requiredLastDate: "2024-01-03", rateLimitMs: 0 }))
        .rejects.toThrow(/SPY final quote/);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("NanuQuant risk conventions", () => {
  it("allows an injected implementation and adds an entry anchor only for drawdown", () => {
    const math = {
      maxDrawdown: vi.fn(nanuquant.maxDrawdown),
      std: vi.fn(nanuquant.std),
      downsideDeviation: vi.fn(nanuquant.downsideDeviation),
    };
    const nav = [100, 90, 99];
    expect(measureStrategyRisk(nav, math)).toEqual(measureStrategyRisk(nav));
    expect(math.maxDrawdown).toHaveBeenCalledWith([0, -0.1, 0.1]);
    expect(math.std).toHaveBeenCalledWith([-0.1, 0.1], 1);
    expect(math.downsideDeviation).toHaveBeenCalledWith(
      [-0.1, 0.1], { mar: 0, periodsPerYear: 252, annualize: true }
    );
  });

  it("includes entry in the peak, and only actual returns in both annualized metrics", () => {
    const result = measureStrategyRisk([100, 90, 99]);
    expect(result.drawdown).toBeCloseTo(0.1, 12);
    expect(result.downside).toBeCloseTo(Math.sqrt(252 * 0.01 / 2), 12);
    expect(result.volatility).toBeCloseTo(Math.sqrt(252 * 0.02), 12);
    expect(result.breach5).toBe(1);
  });
  it("distinguishes drawdown from loss since entry and requires complete NAVs", () => {
    const result = measureStrategyRisk([100, 120, 108]);
    expect(result.drawdown).toBeCloseTo(0.1, 12);
    expect(result.breach5).toBe(0);
    expect(measureStrategyRisk([100, 95, 101]).breach5).toBe(1);
    expect(measureStrategyRisk([100, 100, 100]).volatility).toBe(0);
    for (const p of [[1, 2], [1, 0, 1], [1, NaN, 1]]) expect(() => measureStrategyRisk(p)).toThrow();
  });
});
