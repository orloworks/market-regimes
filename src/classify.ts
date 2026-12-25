/**
 * Classify every day of a series: grade each one as the detectAllRegimes snapshot does
 * (gradeLastDays), then apply the confirmation days.
 */

import type { BenchmarkDataWithDates, RegimeResult, RegimeType } from "./types";
import { REGIME_TYPES } from "./types";
import { confirmSeverities } from "./confirmation";
import { assertAligned, gradeLastDays } from "./detectors";

/** One result per date, using only data known at that day's close. `score` is the percentile rank (0–1). */
export function classifyRegimeSeries(
  input: BenchmarkDataWithDates
): Array<Record<RegimeType, RegimeResult>> {
  assertAligned(input, input.dates.length);
  const days = gradeLastDays(input, input.dates.length);
  for (const rt of REGIME_TYPES) {
    confirmSeverities(rt, days.map((day) => day[rt].severity)).forEach((severity, i) => {
      days[i]![rt] = { ...days[i]![rt], active: severity !== "off", severity };
    });
  }
  return days;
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
