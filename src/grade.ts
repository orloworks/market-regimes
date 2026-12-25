import type { RawReading, Severity } from "./types";
import { percentileRank } from "./helpers";

/** Number of trailing trading days used to build the percentile distribution */
export const PERCENTILE_HISTORY_DAYS = 504;

/** With fewer prior days than this the percentile is 0, so only an override can activate. */
const MIN_HISTORY_DAYS = 11;

/** Uniform severity thresholds applied to all detectors */
const SEVERITY_PCTILE = { mild: 0.60, moderate: 0.75, severe: 0.90 } as const;

export function severityFromPercentile(pctile: number): Severity {
  if (pctile >= SEVERITY_PCTILE.severe) return "severe";
  if (pctile >= SEVERITY_PCTILE.moderate) return "moderate";
  if (pctile >= SEVERITY_PCTILE.mild) return "mild";
  return "off";
}

/** Grade day `i` of one regime's readings, oldest first, against the days before it. */
export function gradeAt(
  readings: ReadonlyArray<Pick<RawReading, "active" | "score" | "override">>,
  i: number,
): { severity: Severity; percentile: number } {
  const today = readings[i]!;
  const prior = readings.slice(Math.max(0, i - PERCENTILE_HISTORY_DAYS), i).map((r) => r.score);
  const percentile = prior.length >= MIN_HISTORY_DAYS ? percentileRank(today.score, prior) : 0;
  if (today.override) return { severity: "severe", percentile };
  return { severity: today.active ? severityFromPercentile(percentile) : "off", percentile };
}
