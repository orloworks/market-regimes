/**
 * Time-series classification with percentile-based severity and confirmation logic.
 *
 * Two-pass approach:
 *   Pass 1: Compute raw composite scores for every day in the series.
 *   Pass 2: Percentile-rank each day's score against a trailing window of
 *           prior scores (expanding up to 504 days), assign severity using
 *           uniform thresholds, then apply hysteresis confirmation rules.
 *
 * This ensures the historical regime bands use the same percentile-based
 * severity as the current-day snapshot (detectAllRegimes).
 */

import type { BenchmarkDataWithDates, RegimeResult, RegimeType, Severity } from "./types";
import { REGIME_TYPES } from "./types";
import { confirmSeverities } from "./confirmation";
import { detectAllRegimesRaw, severityFromPercentile, truncateData, PERCENTILE_HISTORY_DAYS } from "./detectors";
import { percentileRank } from "./helpers";

/**
 * Process a multi-year date series sequentially through all detectors.
 *
 * Pass 1: Compute raw composite scores for every day.
 * Pass 2: Percentile-rank each day against a trailing window of prior
 *         scores, assign severity, then apply confirmation/hysteresis.
 */
export function classifyRegimeSeries(
  input: BenchmarkDataWithDates
): Array<Record<RegimeType, RegimeResult>> {
  const { dates } = input;

  // ── Pass 1: raw scores for all days ──

  const rawByDay = dates.map((_, i) => detectAllRegimesRaw(truncateData(input, dates.length - 1 - i)));

  // ── Pass 2: percentile-rank + confirmation ──

  const results = dates.map(() => ({}) as Record<RegimeType, RegimeResult>);

  for (const rt of REGIME_TYPES) {
    const readings = rawByDay.map((day) => day[rt]);
    const percentiles: number[] = [];
    const proposed = readings.map((raw, i): Severity => {
      const history = readings.slice(Math.max(0, i - PERCENTILE_HISTORY_DAYS), i).map((r) => r.score);
      percentiles.push(history.length > 10 ? percentileRank(raw.score, history) : raw.score);
      if (raw.signals._crisisOverride === 1) return "severe";
      return raw.active ? severityFromPercentile(percentiles[i]!) : "off";
    });
    confirmSeverities(rt, proposed).forEach((severity, i) => {
      results[i]![rt] = {
        active: severity !== "off",
        severity,
        score: percentiles[i]!,
        signals: readings[i]!.signals,
      };
    });
  }

  return results;
}

/** Positional attribution only. Callers must align the return interval with the intended signal date. */
export function segmentReturnsByRegime(
  regimeSeries: Array<Record<RegimeType, RegimeResult>>,
  symphonyReturns: number[]
): Record<RegimeType, { onReturns: number[]; offReturns: number[] }> {
  const result = {} as Record<RegimeType, { onReturns: number[]; offReturns: number[] }>;
  for (const rt of REGIME_TYPES) {
    result[rt] = { onReturns: [], offReturns: [] };
  }

  const len = Math.min(regimeSeries.length, symphonyReturns.length);
  for (let i = 0; i < len; i++) {
    for (const rt of REGIME_TYPES) {
      if (regimeSeries[i]![rt].active) {
        result[rt].onReturns.push(symphonyReturns[i]!);
      } else {
        result[rt].offReturns.push(symphonyReturns[i]!);
      }
    }
  }

  return result;
}
