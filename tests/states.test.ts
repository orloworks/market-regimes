import { describe, expect, it } from "vitest";
import {
  measureRegimeSeries,
  regimeStateSeries,
  STATE_RULES,
  REGIME_TYPES,
  type RegimeMeasurements,
} from "../src";

function example(n: number) {
  const dates = Array.from({ length: n }, (_, i) =>
    new Date(Date.UTC(2010, 0, i + 1)).toISOString().slice(0, 10),
  );
  const spy = { prices: dates.map((_, i) => 100 + Math.sin(i / 6) + 0.02 * i) };
  const tlt = { prices: dates.map((_, i) => 100 + Math.sin(i / 4)) };
  return measureRegimeSeries({ dates, spy, tlt });
}

describe("independent causal states", () => {
  it("covers every measured field and keeps missing flags unknown", () => {
    const rows = example(55);
    const state = regimeStateSeries(rows)[54]!.ages;
    expect(Object.keys(STATE_RULES).sort()).toEqual(
      Object.keys(rows[0]!)
        .filter((k) => k !== "date")
        .sort(),
    );
    for (const name of REGIME_TYPES) expect(state[name]).toBeNull();
    expect(state.vix).toBeNull();
    expect(state.breakeven10y).toBeNull();
    expect(() => regimeStateSeries(rows, [])).toThrow(/length/);
    expect(() => regimeStateSeries(rows.reverse())).toThrow(/increasing/);
  });
  it("retains the confirmation lag, resets at missing closes, and never backdates VIX", () => {
    const rows = example(6);
    const flags = rows.map((r, i) => {
      r.vix = [30, 31, 32, null, 31, 30][i]!;
      r.vixRunAbove3422 = 18 + i;
      return Object.fromEntries(REGIME_TYPES.map((k) => [k, { active: i >= 2 }])) as Record<
        (typeof REGIME_TYPES)[number],
        { active: boolean; unavailable?: true }
      >;
    });
    const states = regimeStateSeries(rows, flags);
    expect(states.map((x) => x.ages.vix)).toEqual([0, 1, 2, null, 1, 0]);
    expect(states.map((x) => x.ages.vixRunAbove3422)).toEqual([0, 0, 0, 1, 2, 3]);
    expect(states.map((x) => x.ages.volatile)).toEqual([0, 0, 1, 2, 3, 4]);
    // A prior confirmed label can persist while its detector is unreadable.
    flags[0]!.volatile.unavailable = true;
    flags[4]!.volatile.unavailable = true;
    expect(regimeStateSeries(rows, flags).map(x => x.ages.volatile))
      .toEqual([null, 0, 1, 2, null, 1]);
  });
  it("requires 252 complete prior values, uses strict ranks and preserves prefixes", () => {
    const rows: RegimeMeasurements[] = example(512);
    for (const [i, r] of rows.entries()) {
      r.magnitudeSurprise = i === 252 || i === 253 ? 3 : 2;
      r.modifiedRange = i === 252 ? 1 : 2;
      r.meanSquare5 = i === 15 ? null : i;
    }
    const states = regimeStateSeries(rows);
    expect(states[251]!.ages.magnitudeSurprise).toBeNull();
    expect(states[252]!.ages.magnitudeSurprise).toBe(1);
    expect(states[253]!.ages.magnitudeSurprise).toBe(2);
    expect(states[254]!.ages.magnitudeSurprise).toBe(0);
    expect(states[252]!.ages.modifiedRange).toBe(1);
    expect(states[267]!.ages.meanSquare5).toBeNull();
    expect(states[268]!.ages.meanSquare5).toBe(1);
    expect(regimeStateSeries(rows.slice(0, 300))).toEqual(states.slice(0, 300));
  });
});
