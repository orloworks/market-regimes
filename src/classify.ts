/**
 * Classify every day of a series: read all days, grade each against the days before it
 * (gradeAt, shared with the detectAllRegimes snapshot), then apply the confirmation days.
 */

import type { BenchmarkDataWithDates, RegimeResult, RegimeType } from "./types";
import { REGIME_TYPES } from "./types";
import { confirmSeverities } from "./confirmation";
import { assertAligned, detectAllRegimesRaw, truncateData } from "./detectors";
import { gradeAt } from "./grade";

/** One result per date, using only data known at that day's close. `score` is the percentile rank (0–1). */
export function classifyRegimeSeries(
  input: BenchmarkDataWithDates
): Array<Record<RegimeType, RegimeResult>> {
  const { dates } = input;
  assertAligned(input, dates.length);
  const rawByDay = dates.map((_, i) => detectAllRegimesRaw(truncateData(input, dates.length - 1 - i)));
  const results = dates.map(() => ({}) as Record<RegimeType, RegimeResult>);

  for (const rt of REGIME_TYPES) {
    const readings = rawByDay.map((day) => day[rt]);
    const grades = readings.map((_, i) => gradeAt(readings, i));
    confirmSeverities(rt, grades.map((g) => g.severity)).forEach((severity, i) => {
      results[i]![rt] = {
        active: severity !== "off",
        severity,
        score: grades[i]!.percentile,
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
