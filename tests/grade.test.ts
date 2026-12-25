import { describe, expect, it } from "vitest";
import { gradeAt } from "../src/grade";

const day = (score: number, active = true, override = false) => ({ score, active, override });
/** `days` prior scores of which `below` rank under 0.5, then today at 0.5. */
const ranked = (below: number, days: number) =>
  [...Array.from({ length: days }, (_, i) => day(i < below ? 0 : 1)), day(0.5)];

describe("gradeAt", () => {
  it.each([[59, "off"], [60, "mild"], [75, "moderate"], [90, "severe"]])("rank %i of 100 is %s", (below, severity) => {
    expect(gradeAt(ranked(below, 100), 100)).toEqual({ severity, percentile: below / 100 });
  });

  it("is off when the gate is closed, whatever the rank", () => {
    expect(gradeAt([...ranked(100, 100).slice(0, 100), day(0.5, false)], 100)).toEqual({ severity: "off", percentile: 1 });
  });

  it("is severe on an override, even with a closed gate and no history", () => {
    expect(gradeAt([day(0.1, false, true)], 0)).toEqual({ severity: "severe", percentile: 0 });
  });

  it("needs 11 prior days", () => {
    expect(gradeAt(ranked(10, 10), 10)).toEqual({ severity: "off", percentile: 0 });
    expect(gradeAt(ranked(11, 11), 11)).toEqual({ severity: "severe", percentile: 1 });
  });

  it("ranks against the 504 days before it, and nothing later", () => {
    const readings = [day(1), ...Array.from({ length: 504 }, () => day(0)), day(0.5), day(1), day(1)];
    expect(gradeAt(readings, 505).percentile).toBe(1);
    expect(gradeAt(readings, 504).percentile).toBe(0);
  });
});
