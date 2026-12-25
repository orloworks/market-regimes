import { describe, expect, it, vi } from "vitest";
import {
  REGIME_TYPES, classifyRegimeSeries, dailyReturns, detectAllRegimes, detectAllRegimesRaw, detectVolatile, percentileRank,
} from "../src";
import { fetchBenchmarkData } from "../src/fetch";

function market(n: number) {
  const dates = Array.from({ length: n }, (_, i) =>
    new Date(Date.UTC(2021, 0, i + 1)).toISOString().slice(0, 10),
  );
  const prices = dates.map((_, i) => 100 + Math.sin(i * 1.3) + i * 0.05 + (i === 85 ? 30 : 0));
  const asset = { prices, returns: dailyReturns(prices), opens: prices };
  return {
    dates,
    spy: asset,
    qqq: asset,
    tlt: asset,
    vt: asset,
    tip: asset,
    gld: asset,
    dbc: asset,
    m2: { values: prices, yoyGrowth: prices.map((v) => v / 100 - 1) },
  };
}

describe("return end dates", () => {
  it("leaves every earlier flag, severity, score and component unchanged after a future shock", () => {
    const prefix = market(85);
    const history = classifyRegimeSeries(market(95));
    expect(history[84]!.volatile.signals.vol21).toBeCloseTo(detectVolatile(prefix).signals.vol21!, 12);
    expect(history.slice(0, 85)).toEqual(classifyRegimeSeries(prefix));
    expect(history[20]!.volatile.active).toBe(false);
    expect(history[20]!.volatile.signals.vol21).toBeUndefined();
  });

  // Arrays are cut from the end, so a short `dates` would show every day later prices.
  it.each([
    ["dates", (d: ReturnType<typeof market>) => { d.dates = d.dates.slice(0, -5); }],
    ["a return per price", (d) => { d.gld = { ...d.gld, returns: d.gld.prices }; }],
    ["m2", (d) => { d.m2.values = d.m2.values.slice(1); }],
    ["opens", (d) => { d.qqq = { ...d.qqq, opens: undefined as unknown as number[] }; }],
  ] as Array<[string, (d: ReturnType<typeof market>) => void]>)("rejects arrays that do not line up: %s", (name, misalign) => {
    const data = market(90);
    misalign(data);
    expect(() => classifyRegimeSeries(data)).toThrow(RangeError);
    if (name !== "dates") expect(() => detectAllRegimes(data)).toThrow(RangeError);
  });

  it("marks days a detector could not read, in the series and the snapshot", () => {
    const history = classifyRegimeSeries(market(90));
    const unread = (rt: (typeof REGIME_TYPES)[number]) => history.filter((day) => day[rt].unavailable).length;
    // Prices needed for a first reading, less one.
    expect(Object.fromEntries(REGIME_TYPES.map((rt) => [rt, unread(rt)]))).toEqual({
      volatile: 21, trendDrawdown: 49, choppy: 63, inflationary: 63, qe: 63, crisis: 10, newsDriven: 42,
    });
    expect(history[20]!.volatile).toMatchObject({ active: false, severity: "off", score: 0, unavailable: true });
    expect(history[21]!.volatile).not.toHaveProperty("unavailable");
    expect(detectAllRegimes(market(63)).choppy.unavailable).toBe(true);
    expect(detectAllRegimes(market(64)).choppy).not.toHaveProperty("unavailable");
  });

  it("marks one unreadable day in the middle without dropping a confirmed label", () => {
    // Bonds falling against TIPS, gold and commodities keeps inflationary on from day 80.
    const n = 120;
    const rising = Array.from({ length: n }, (_, i) => 100 * 1.002 ** Math.max(0, i - 60));
    const falling = rising.map((p) => 10000 / p);
    const asset = (prices: number[]) => ({ prices, opens: prices, returns: dailyReturns(prices) });
    const data = { ...market(n), tlt: asset(falling), tip: asset(rising), gld: asset(rising), dbc: asset(rising) };
    const gap = { ...data, tip: { ...data.tip, prices: data.tip.prices.map((p, i) => (i === 100 ? NaN : p)) } };
    const history = classifyRegimeSeries(gap);
    expect(history.flatMap((day, i) => (i >= 63 && day.inflationary.unavailable ? [i] : []))).toEqual([100]);
    expect(history[100]!.inflationary).toMatchObject({ active: true, score: 0, unavailable: true });
  });

  it("the series waits for the confirmation days, the snapshot does not", () => {
    // The shock lands on day 85. Entering volatile takes 2 days.
    const history = classifyRegimeSeries(market(95));
    expect(detectAllRegimes(market(86)).volatile.active).toBe(true);
    expect(history.slice(84, 87).map((day) => day.volatile.active)).toEqual([false, false, true]);
  });

  it.each([260, 521])("snapshot of %i days grades today as the series does, and ranks it against past days on their own", (n) => {
    const data = market(n);
    const snapshot = detectAllRegimes(data);
    const lastDay = classifyRegimeSeries(data).at(-1)!;
    const today = detectAllRegimesRaw(data);
    const past = Array.from({ length: Math.min(504, n - 1) }, (_, k) => detectAllRegimesRaw(market(n - 1 - k)));
    for (const rt of REGIME_TYPES) {
      expect(snapshot[rt].score, rt).toBe(lastDay[rt].score);
      expect(snapshot[rt].signals, rt).toEqual(lastDay[rt].signals);
      expect(snapshot[rt].active, rt).toBe(snapshot[rt].severity !== "off");
      expect(snapshot[rt].signals.rawScore, rt).toBe(today[rt].score);
      expect(snapshot[rt].score, rt).toBe(percentileRank(today[rt].score, past.map((day) => day[rt].score)));
    }
  });

  it("keeps the opening price and adjusted close on the same scale", async () => {
    const quote = { open: [98, 102, 104], close: [100, 104, 106] };
    const result = {
      timestamp: [1704153600, 1704240000, 1704326400],
      indicators: {
        quote: [quote],
        adjclose: [{ adjclose: [50, 52, 53] }],
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({ ok: true, json: async () => ({ chart: { result: [result] } }) })),
    );
    try {
      const data = await fetchBenchmarkData({ fetchM2: false, rateLimitMs: 0 });
      expect(data.spy.opens).toEqual([49, 51, 52]);
      expect(data.spy.returns).toEqual(dailyReturns([50, 52, 53]));
      expect(data.spy.opens[1]! / data.spy.prices[0]! - 1).toBeCloseTo(0.02);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
