import { describe, expect, it } from "vitest";
import { confirmSeverities } from "../src/confirmation";
import { CONFIRMATION_RULES, REGIME_TYPES, type Severity } from "../src/types";

const repeat = (severity: Severity, days: number): Severity[] => Array(days).fill(severity);

describe("confirmSeverities", () => {
  it.each(REGIME_TYPES)("%s enters on day activateDays and leaves on day deactivateDays", (regime) => {
    const { activateDays, deactivateDays } = CONFIRMATION_RULES[regime];
    expect(confirmSeverities(regime, [...repeat("mild", activateDays), ...repeat("off", deactivateDays)])).toEqual([
      ...repeat("off", activateDays - 1),
      ...repeat("mild", deactivateDays),
      "off",
    ]);
  });

  it("restarts the entry count when the level changes", () => {
    expect(confirmSeverities("choppy", ["mild", "moderate", "mild", "mild", "mild"]))
      .toEqual(["off", "off", "off", "off", "mild"]);
  });

  it("requires persistence at the same level even when severity keeps increasing", () => {
    expect(confirmSeverities("choppy", ["mild", "mild", "mild"]))
      .toEqual(["off", "off", "mild"]);
    expect(confirmSeverities("choppy", ["mild", "moderate", "severe", "severe", "severe"]))
      .toEqual(["off", "off", "off", "off", "severe"]);
  });

  it("applies a level change at once while active", () => {
    expect(confirmSeverities("volatile", ["mild", "mild", "severe", "moderate"]))
      .toEqual(["off", "mild", "severe", "moderate"]);
  });

  it("restarts the exit count after one active day", () => {
    const { activateDays, deactivateDays } = CONFIRMATION_RULES.volatile;
    const almostOut = repeat("off", deactivateDays - 1);
    const confirmed = confirmSeverities("volatile", [
      ...repeat("mild", activateDays), ...almostOut, "mild", ...almostOut,
    ]);
    expect(confirmed.slice(activateDays - 1)).not.toContain("off");
  });

  it("enters a crisis on its first day", () => {
    expect(confirmSeverities("crisis", ["off", "severe"])).toEqual(["off", "severe"]);
  });
});
