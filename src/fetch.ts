/**
 * Fetch benchmark data from Yahoo Finance.
 *
 * Provides a ready-to-use BenchmarkDataWithDates for regime detection
 * by downloading daily adjusted close prices for all 7 required tickers.
 *
 * Usage:
 *   import { fetchBenchmarkData } from "market-regimes/fetch";
 *   const data = await fetchBenchmarkData({ lookbackDays: 1150 });
 *   const regimes = detectAllRegimes(data);
 */

import type { BenchmarkDataWithDates } from "./types";

const TICKERS = ["SPY", "QQQ", "TLT", "VT", "TIP", "GLD", "DBC"] as const;

interface YahooChartResult {
  timestamp: number[];
  indicators: {
    quote: Array<{ open: number[]; close: number[] }>;
    adjclose?: Array<{ adjclose: number[] }>;
  };
}

interface YahooResponse {
  chart: {
    result: YahooChartResult[] | null;
    error: unknown;
  };
}

interface FetchOptions {
  /** Calendar days to look back from today. Default: 756 (about 520 closes). detectAllRegimes needs about 1150 (757 closes) to rank against 504 complete readings. */
  lookbackDays?: number;
  /** Start date override (ISO string, e.g. "2020-01-01"). Takes precedence over lookbackDays. */
  startDate?: string;
  /** End date override (ISO string). Default: today. */
  endDate?: string;
  /** Delay between Yahoo requests in ms. Default: 500. */
  rateLimitMs?: number;
  /** FRED API key for M2 money supply data. If omitted, falls back to FRED CSV endpoint (no auth). */
  fredApiKey?: string;
  /** Default true. Dated by publication, but later revisions are included, so unsuitable for historical forecasts. */
  fetchM2?: boolean;
  /** When supplied, each ETF must have its own final quote on this date before alignment. */
  requiredLastDate?: string;
}

interface TickerSeries {
  dates: string[];
  prices: number[];
  opens: number[];
  returns: number[];
}

// ─── FRED M2 Money Supply ──────────────────────────────────────────────

interface FredObservation {
  date: string;
  value: string;
}

interface FredResponse {
  observations: FredObservation[];
}

interface M2Series {
  /** Latest monthly M2 value published by each trading date */
  values: number[];
  /** Year-over-year growth rate at each trading date */
  yoyGrowth: number[];
}

/**
 * FRED dates a month's M2 on its 1st but publishes it late in the next month,
 * so a month counts as known from the 1st of the month two later.
 */
const M2_LAG_MONTHS = 2;

/** Extra months requested so that a month FRED marks as missing leaves an earlier one to use. */
const M2_SPARE_MONTHS = 3;

/** First day of the month `n` months before an ISO date, in any timezone. */
function monthsBefore(date: string, n: number): string {
  return new Date(Date.UTC(+date.slice(0, 4), +date.slice(5, 7) - 1 - n, 1)).toISOString().slice(0, 10);
}

async function fetchFredM2(startDate: string, endDate: string, apiKey?: string): Promise<Map<string, number>> {
  const fredStart = monthsBefore(startDate, M2_LAG_MONTHS + 12 + M2_SPARE_MONTHS);

  if (apiKey) {
    // Authenticated FRED API
    const url = `https://api.stlouisfed.org/fred/series/observations?series_id=M2SL&observation_start=${fredStart}&observation_end=${endDate}&api_key=${apiKey}&file_type=json`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`FRED API returned ${response.status}`);

    const data = (await response.json()) as FredResponse;
    const monthly = new Map<string, number>();
    for (const obs of data.observations) {
      if (obs.value !== ".") monthly.set(obs.date, parseFloat(obs.value));
    }
    return monthly;
  }

  // Fallback: FRED CSV endpoint (no API key required)
  const url = `https://fred.stlouisfed.org/graph/fredgraph.csv?id=M2SL&cosd=${fredStart}&coed=${endDate}`;
  const response = await fetch(url, { redirect: "follow" });
  if (!response.ok) throw new Error(`FRED CSV returned ${response.status}`);

  const csv = await response.text();
  const monthly = new Map<string, number>();
  for (const line of csv.trim().split("\n").slice(1)) {
    const [date, value] = line.split(",");
    if (date && value && value !== ".") monthly.set(date, parseFloat(value));
  }
  return monthly;
}

function buildM2DailySeries(monthlyM2: Map<string, number>, tradingDates: string[]): M2Series {
  // Only months that can be compared with exactly 12 months earlier.
  const usable = [...monthlyM2.keys()]
    .filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d) && monthlyM2.has(monthsBefore(d, 12))).sort();
  const values: number[] = [];
  const yoyGrowth: number[] = [];

  for (const date of tradingDates) {
    const latest = monthsBefore(date, M2_LAG_MONTHS);
    const month = usable.filter((d) => d <= latest).pop();
    const value = month ? monthlyM2.get(month)! : NaN;
    const prior = month ? monthlyM2.get(monthsBefore(month, 12))! : NaN;
    const growth = (value - prior) / prior;
    // Also catches an HTML page served with status 200 by the CSV endpoint.
    if (!Number.isFinite(growth)) throw new Error(`FRED returned no usable M2 growth for ${date}`);
    values.push(value);
    yoyGrowth.push(growth);
  }

  return { values, yoyGrowth };
}

async function fetchTicker(ticker: string, period1: number, period2: number): Promise<TickerSeries> {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${ticker}?period1=${period1}&period2=${period2}&interval=1d&includeAdjustedClose=true`;

  const response = await fetch(url, {
    headers: { "User-Agent": "Mozilla/5.0 (market-regimes)" },
  });

  if (!response.ok) {
    throw new Error(`Yahoo Finance returned ${response.status} for ${ticker}`);
  }

  const data = (await response.json()) as YahooResponse;

  if (data.chart.error) {
    throw new Error(`Yahoo Finance error for ${ticker}: ${JSON.stringify(data.chart.error)}`);
  }

  const result = data.chart.result?.[0];
  if (!result?.timestamp) throw new Error(`Yahoo Finance returned no prices for ${ticker}`);
  const timestamps = result.timestamp;
  const quote = result.indicators.quote[0]!;
  const adjClose = result.indicators.adjclose?.[0]?.adjclose ?? quote.close;

  const dates: string[] = [];
  const prices: number[] = [];
  const opens: number[] = [];

  for (let i = 0; i < timestamps.length; i++) {
    const price = adjClose[i]!;
    const open = quote.open[i];
    if (price == null || isNaN(price)) continue;

    const d = new Date(timestamps[i]! * 1000);
    dates.push(d.toISOString().slice(0, 10));
    prices.push(price);
    // Apply the same adjustment factor as the close. A missing quote is not a gap.
    const close = quote.close[i];
    opens.push(open != null && open > 0 && close != null && close > 0
      ? open * (price / close) : NaN);
  }
  if (prices.length === 0) throw new Error(`Yahoo Finance returned no prices for ${ticker}`);

  const returns: number[] = [];
  for (let i = 1; i < prices.length; i++) {
    returns.push((prices[i]! - prices[i - 1]!) / prices[i - 1]!);
  }

  return { dates, prices, opens, returns };
}

/**
 * Fetch benchmark data from Yahoo Finance for all 7 required tickers.
 *
 * Downloads daily adjusted close prices, aligns to common trading dates,
 * and computes returns. Tickers with shorter histories (VT, TIP, GLD, DBC)
 * get NaN-filled for dates before their inception. A range that ends before one
 * of them started rejects.
 *
 * Rejects if any ticker download fails or stops before the last date SPY and TLT share, or if M2 fails and `fetchM2` is not false:
 * a missing series would still produce normal-looking but wrong labels.
 *
 * @example
 * ```typescript
 * import { fetchBenchmarkData } from "market-regimes/fetch";
 * import { detectAllRegimes } from "market-regimes";
 *
 * const data = await fetchBenchmarkData({ lookbackDays: 1150 });
 * const regimes = detectAllRegimes(data);
 * ```
 */
export async function fetchBenchmarkData(options: FetchOptions = {}): Promise<BenchmarkDataWithDates> {
  const {
    lookbackDays = 756,
    rateLimitMs = 500,
    fredApiKey,
    fetchM2: shouldFetchM2 = true,
  } = options;

  const endDate = options.endDate ?? new Date().toISOString().slice(0, 10);
  const startDate = options.startDate ??
    new Date(Date.now() - lookbackDays * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

  const period1 = Math.floor(new Date(startDate).getTime() / 1000);
  const period2 = Math.floor(new Date(endDate).getTime() / 1000);

  // Fetch all tickers
  const tickerData: Record<string, TickerSeries> = {};
  for (const ticker of TICKERS) {
    tickerData[ticker] = await fetchTicker(ticker, period1, period2);
    if (options.requiredLastDate && tickerData[ticker]!.dates.at(-1) !== options.requiredLastDate) {
      throw new Error(`Expected ${ticker} final quote on ${options.requiredLastDate}`);
    }
    if (rateLimitMs > 0) {
      await new Promise((r) => setTimeout(r, rateLimitMs));
    }
  }

  // Align to common dates (SPY ∩ TLT as anchor — both required)
  const spyDates = new Set(tickerData["SPY"]!.dates);
  const tltDates = new Set(tickerData["TLT"]!.dates);
  const commonDates = [...spyDates].filter((d) => tltDates.has(d)).sort();

  if (commonDates.length === 0) {
    throw new Error("No common trading dates between SPY and TLT — check date range or network");
  }

  // Carrying the last price forward to the end would produce normal-looking but wrong labels.
  const lastDate = commonDates[commonDates.length - 1]!;
  for (const ticker of TICKERS) {
    const { dates } = tickerData[ticker]!;
    const last = dates[dates.length - 1]!;
    if (last < lastDate)
      throw new Error(`Yahoo Finance prices for ${ticker} stop at ${last}, before the last shared date ${lastDate}`);
  }

  // Build aligned series per ticker
  const buildSeries = (ticker: string): { prices: number[]; opens: number[]; returns: number[] } => {
    const td = tickerData[ticker]!;
    const dateIdx = new Map(td.dates.map((d, i) => [d, i]));
    const prices: number[] = [];
    const opens: number[] = [];
    let lastPrice = NaN;
    let lastOpen = NaN;

    for (const d of commonDates) {
      const idx = dateIdx.get(d);
      if (idx !== undefined) {
        lastPrice = td.prices[idx]!;
        lastOpen = td.opens[idx]!;
      }
      prices.push(lastPrice);
      opens.push(lastOpen);
    }

    // Recompute returns from aligned prices
    const returns: number[] = [];
    for (let i = 1; i < prices.length; i++) {
      if (isNaN(prices[i]!) || isNaN(prices[i - 1]!)) {
        returns.push(NaN);
      } else {
        returns.push((prices[i]! - prices[i - 1]!) / prices[i - 1]!);
      }
    }

    return { prices, opens, returns };
  };

  // Fetch M2 money supply from FRED (uses CSV fallback if no API key)
  let m2: { values: number[]; yoyGrowth: number[] } | undefined;
  if (shouldFetchM2) {
    const monthlyM2 = await fetchFredM2(startDate, endDate, fredApiKey);
    m2 = buildM2DailySeries(monthlyM2, commonDates);
  }

  return {
    dates: commonDates,
    spy: buildSeries("SPY"),
    qqq: buildSeries("QQQ"),
    tlt: buildSeries("TLT"),
    vt: buildSeries("VT"),
    tip: buildSeries("TIP"),
    gld: buildSeries("GLD"),
    dbc: buildSeries("DBC"),
    ...(m2 ? { m2 } : {}),
  };
}
