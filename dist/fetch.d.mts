import { B as BenchmarkDataWithDates } from './types-Bhb6SuK8.mjs';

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
declare function fetchBenchmarkData(options?: FetchOptions): Promise<BenchmarkDataWithDates>;

export { fetchBenchmarkData };
