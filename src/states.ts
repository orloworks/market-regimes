import type { RegimeMeasurements } from "./measurements";
import { REGIME_TYPES, type RegimeType } from "./types";

type Field = Exclude<keyof RegimeMeasurements, "date">;
type Rule = readonly ["gt" | "gte" | "lt" | "lte" | "upperTail" | "lowerTail", number];

/**
 * Research hypotheses, separate from the estimators. Tail probabilities compare
 * today's reading with 252 complete PREVIOUS readings, with strict ties.
 */
export const STATE_RULES = {
  meanSquare1: ["upperTail", 0.8],
  meanSquare5: ["upperTail", 0.8],
  meanSquare22: ["upperTail", 0.8],
  downsideMeanSquare22: ["upperTail", 0.8],
  highVolProbability: ["gte", 0.5],
  vr2: ["lt", 1],
  vr5: ["lt", 1],
  vr10: ["lt", 1],
  vr2Z: ["lte", -1.96],
  vr5Z: ["lte", -1.96],
  vr10Z: ["lte", -1.96],
  modifiedRange: ["lowerTail", 0.8],
  maGap200: ["lt", 0],
  logReturn252: ["lt", 0],
  turbulence: ["upperTail", 0.8],
  magnitudeSurprise: ["upperTail", 0.8],
  correlationSurprise: ["gt", 1],
  vix: ["gt", 30],
  vixRank504: ["gte", 0.8],
  vixRecord504: ["gt", 0],
  vixRunAbove3422: ["gte", 21],
  breakeven10y: ["gt", 2.5],
  breakevenChange63: ["gt", 0],
} as const satisfies Record<Field, Rule>;

export type StateName = Field | RegimeType;
export type StateAges = Record<StateName, number | null>;

function testReading(rows: readonly RegimeMeasurements[], i: number, field: Field): boolean | null {
  const x = rows[i]![field];
  if (x === null || !Number.isFinite(x)) return null;
  const [op, threshold] = STATE_RULES[field];
  switch (op) {
    case "gt":
      return x > threshold;
    case "gte":
      return x >= threshold;
    case "lt":
      return x < threshold;
    case "lte":
      return x <= threshold;
    case "upperTail":
    case "lowerTail": {
      if (i < 252) return null;
      let count = 0;
      for (let j = i - 252; j < i; j++) {
        const earlier = rows[j]![field];
        if (earlier === null || !Number.isFinite(earlier)) return null;
        if (op === "upperTail" ? x > earlier : x < earlier) count++;
      }
      return count / 252 >= threshold;
    }
  }
}

/**
 * 0 = off, positive = observed active sessions including today, null = unknown.
 * Supply classifyRegimeSeries results on the same calendar to include the seven flags.
 * A gap breaks a streak. Age one after a gap is not a verified off-to-on transition.
 */
export function regimeStateSeries(
  rows: readonly RegimeMeasurements[],
  confirmed?: readonly Record<RegimeType, { active: boolean; unavailable?: true }>[],
): { date: string; ages: StateAges }[] {
  if (confirmed && confirmed.length !== rows.length)
    throw new RangeError("Mismatched classification length");
  const fields = Object.keys(STATE_RULES) as Field[];
  let previous: Partial<StateAges> = {};
  return rows.map(({ date }, i) => {
    if (i && date <= rows[i - 1]!.date) throw new RangeError("Expected increasing measurement dates");
    const ages = {} as StateAges;
    function set(name: StateName, on: boolean | null) {
      ages[name] = on === null ? null : on ? (previous[name] ?? 0) + 1 : 0;
    }
    for (const name of REGIME_TYPES) {
      const flag = confirmed?.[i]?.[name];
      set(name, !flag || flag.unavailable ? null : flag.active);
    }
    for (const field of fields) set(field, testReading(rows, i, field));
    previous = ages;
    return { date, ages };
  });
}
