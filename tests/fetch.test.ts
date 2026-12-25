import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchBenchmarkData } from "../src/fetch";

const TICKERS = ["SPY", "QQQ", "TLT", "VT", "TIP", "GLD", "DBC"];
const DAY = 86_400;
const FIRST = Date.UTC(2024, 0, 2) / 1000;

function yahoo(from = 0, days = 5, first = FIRST) {
  const index = Array.from({ length: days - from }, (_, i) => i + from);
  const close = index.map((i) => 100 + i);
  return Response.json({
    chart: {
      error: null,
      result: [{
        timestamp: index.map((i) => first + i * DAY),
        indicators: { quote: [{ open: close, close }], adjclose: [{ adjclose: close }] },
      }],
    },
  });
}

function fredCsv(months = 16) {
  const rows = Array.from({ length: months }, (_, i) =>
    `${new Date(Date.UTC(2022, 10 + i, 1)).toISOString().slice(0, 10)},${1000 + i}`);
  return new Response(["observation_date,M2SL", ...rows].join("\n"));
}

/** Every download succeeds except those overridden by ticker, or by "M2". */
function stub(overrides: Record<string, () => Response> = {}) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const key = TICKERS.find((t) => url.includes(`/chart/${t}?`)) ?? "M2";
    return (overrides[key] ?? (key === "M2" ? () => fredCsv() : () => yahoo()))();
  }));
}

const load = (fetchM2 = true) =>
  fetchBenchmarkData({ startDate: "2024-01-02", endDate: "2024-01-08", rateLimitMs: 0, fetchM2 });

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("fetchBenchmarkData", () => {
  it.each(TICKERS)("rejects, naming the ticker, when %s fails", async (ticker) => {
    stub({ [ticker]: () => new Response("", { status: 429 }) });
    await expect(load()).rejects.toThrow(`429 for ${ticker}`);
  });

  it("rejects when Yahoo returns no prices", async () => {
    stub({ GLD: () => Response.json({ chart: { result: null, error: null } }) });
    await expect(load()).rejects.toThrow("no prices for GLD");
    stub({ GLD: () => yahoo(5) });
    await expect(load()).rejects.toThrow("no prices for GLD");
  });

  it("rejects when M2 fails or is not data, unless M2 was not requested", async () => {
    stub({ M2: () => new Response("", { status: 503 }) });
    await expect(load()).rejects.toThrow("503");
    await expect(load(false)).resolves.not.toHaveProperty("m2");
    const page = Array.from({ length: 20 }, (_, i) => `Sorry ${i}, try again later`).join("\n");
    stub({ M2: () => new Response(page) });
    await expect(load()).rejects.toThrow("no usable M2 growth for 2024-01-02");
  });

  it("rejects when M2 lacks the year-earlier month", async () => {
    stub({ M2: () => new Response("observation_date,M2SL\n2023-11-01,1012\n2023-12-01,1013") });
    await expect(load()).rejects.toThrow("no usable M2 growth");
  });

  it.each([undefined, "key"])("skips a month FRED marks as missing (API key: %s)", async (fredApiKey) => {
    const months = Array.from({ length: 13 }, (_, i) => ({
      date: new Date(Date.UTC(2022, 9 + i, 1)).toISOString().slice(0, 10), value: String(1000 + i),
    }));
    const observations = [...months, { date: "2023-11-01", value: "." }];
    stub({
      M2: () => fredApiKey
        ? Response.json({ observations })
        : new Response(["observation_date,M2SL", ...observations.map((o) => `${o.date},${o.value}`)].join("\n")),
    });
    const data = await fetchBenchmarkData({ startDate: "2024-01-02", endDate: "2024-01-08", rateLimitMs: 0, fredApiKey });
    expect(data.m2!.values[0]).toBe(1012);
    expect(data.m2!.yoyGrowth[0]).toBe(12 / 1000);
  });

  it("keeps leading NaN for a ticker that starts inside the range", async () => {
    stub({ VT: () => yahoo(2) });
    const data = await load();
    expect(data.vt.prices).toEqual([NaN, NaN, 102, 103, 104]);
    expect(data.m2!.values).toHaveLength(5);
  });

  // West of UTC, local-time arithmetic turns "12 months before March 2021" into February 2020.
  it.each(["UTC", "America/Los_Angeles", "Pacific/Auckland"])("dates M2 by publication and compares 12 months, in %s", async (tz) => {
    vi.stubEnv("TZ", tz);
    // Daily rows Apr 29 to May 3, 2021. FRED serves Jan 2020 (1000) to May 2021 (1016).
    const first = Date.UTC(2021, 3, 29) / 1000;
    const months = Array.from({ length: 17 }, (_, i) =>
      `${new Date(Date.UTC(2020, i, 1)).toISOString().slice(0, 10)},${1000 + i}`);
    stub({
      ...Object.fromEntries(TICKERS.map((t) => [t, () => yahoo(0, 5, first)])),
      M2: () => new Response(["observation_date,M2SL", ...months].join("\n")),
    });
    const { m2 } = await fetchBenchmarkData({ startDate: "2021-04-29", endDate: "2021-05-04", rateLimitMs: 0 });
    expect(m2!.values).toEqual([1013, 1013, 1014, 1014, 1014]); // February, then March from May 1
    expect(m2!.yoyGrowth).toEqual([12 / 1001, 12 / 1001, 12 / 1002, 12 / 1002, 12 / 1002]);
    expect(vi.mocked(fetch).mock.calls.at(-1)![0]).toContain("cosd=2020-02-01");
  });
});
