import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchBenchmarkData } from "../src/fetch";

const TICKERS = ["SPY", "QQQ", "TLT", "VT", "TIP", "GLD", "DBC"];
const DAY = 86_400;
const FIRST = Date.UTC(2024, 0, 2) / 1000;

function yahoo(from = 0, days = 5) {
  const index = Array.from({ length: days - from }, (_, i) => i + from);
  const close = index.map((i) => 100 + i);
  return Response.json({
    chart: {
      error: null,
      result: [{
        timestamp: index.map((i) => FIRST + i * DAY),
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

afterEach(() => vi.unstubAllGlobals());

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
    stub({ M2: () => new Response("<html>\n<p>Sorry</p>\n</html>") });
    await expect(load()).rejects.toThrow("0 monthly M2 values");
  });

  it("keeps leading NaN for a ticker that starts inside the range", async () => {
    stub({ VT: () => yahoo(2) });
    const data = await load();
    expect(data.vt.prices).toEqual([NaN, NaN, 102, 103, 104]);
    expect(data.m2!.values).toHaveLength(5);
  });
});
