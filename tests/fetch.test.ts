import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchBenchmarkData } from "../src/fetch";

const TICKERS = ["SPY", "QQQ", "TLT", "VT", "TIP", "GLD", "DBC"];
const DAY = 86_400;
const FIRST = Date.UTC(2024, 0, 2) / 1000;

function yahoo(from = 0, days = 5, first = FIRST, missing: number[] = []) {
  const index = Array.from({ length: days - from }, (_, i) => i + from);
  const close = index.map((i) => missing.includes(i) ? null : 100 + i);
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

/** Monthly M2 from Jan 2020 (1000) up by 1 a month, from the requested start as FRED serves it. "." marks a missing month. */
function fred(url: string, missing: string[] = []) {
  const params = new URL(url).searchParams;
  const start = params.get("cosd") ?? params.get("observation_start")!;
  const observations = Array.from({ length: 49 }, (_, i) => {
    const date = new Date(Date.UTC(2020, i, 1)).toISOString().slice(0, 10);
    return { date, value: missing.includes(date) ? "." : String(1000 + i) };
  }).filter((o) => o.date >= start);
  return params.has("api_key")
    ? Response.json({ observations })
    : new Response(["observation_date,M2SL", ...observations.map((o) => `${o.date},${o.value}`)].join("\n"));
}

/** Every download succeeds except those overridden by ticker, or by "M2". */
function stub(overrides: Record<string, (url: string) => Response> = {}) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const key = TICKERS.find((t) => url.includes(`/chart/${t}?`)) ?? "M2";
    return (overrides[key] ?? (key === "M2" ? fred : () => yahoo()))(url);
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

  // January 2024 uses November 2023 (1046) against November 2022 (1034).
  it.each([undefined, "key"].flatMap((key) => [
    { key, missing: [], month: 1046 },
    { key, missing: ["2023-11-01"], month: 1045 }, // October instead
    { key, missing: ["2022-11-01"], month: 1045 }, // no 13-month growth
    { key, missing: ["2023-11-01", "2022-10-01"], month: 1044 },
  ]))("uses the latest M2 month with a year-earlier value (API key: $key, missing: $missing)", async ({ key, missing, month }) => {
    stub({ M2: (url) => fred(url, missing) });
    const { m2 } = await fetchBenchmarkData({
      startDate: "2024-01-02", endDate: "2024-01-08", rateLimitMs: 0, fredApiKey: key,
    });
    expect(m2!.values[0]).toBe(month);
    expect(m2!.yoyGrowth[0]).toBe(12 / (month - 12));
  });

  it.each(TICKERS.filter((t) => t !== "SPY" && t !== "TLT"))("rejects, naming the ticker, when %s stops early", async (ticker) => {
    stub({ [ticker]: () => yahoo(0, 4) });
    await expect(load()).rejects.toThrow(`${ticker} stop at 2024-01-05, before the last shared date 2024-01-06`);
    stub({ [ticker]: () => yahoo(0, 5, FIRST, [4]) }); // the last day is there without a price
    await expect(load()).rejects.toThrow(`${ticker} stop at 2024-01-05`);
  });

  it("carries a price over a missing day in the middle", async () => {
    stub({ TIP: () => yahoo(0, 5, FIRST, [2]) });
    expect((await load()).tip.prices).toEqual([100, 101, 101, 103, 104]);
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
    // Daily rows Apr 29 to May 3, 2021. M2 is 1000 in Jan 2020 and 1015 in Apr 2021.
    const first = Date.UTC(2021, 3, 29) / 1000;
    stub(Object.fromEntries(TICKERS.map((t) => [t, () => yahoo(0, 5, first)])));
    const { m2 } = await fetchBenchmarkData({ startDate: "2021-04-29", endDate: "2021-05-04", rateLimitMs: 0 });
    expect(m2!.values).toEqual([1013, 1013, 1014, 1014, 1014]); // February, then March from May 1
    expect(m2!.yoyGrowth).toEqual([12 / 1001, 12 / 1001, 12 / 1002, 12 / 1002, 12 / 1002]);
    expect(vi.mocked(fetch).mock.calls.at(-1)![0]).toContain("cosd=2019-11-01");
  });
});
