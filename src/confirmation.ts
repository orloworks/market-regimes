import type { RegimeType, Severity } from "./types";
import { CONFIRMATION_RULES } from "./types";

/**
 * Turn each day's proposed severity into the confirmed one.
 *
 * `proposed` holds one severity per trading day, oldest first, starting at the first day of history.
 * Entry needs the same level `activateDays` in a row, so a level change restarts that count.
 * Once active, a level change applies at once and leaving needs `deactivateDays` of "off" in a row.
 */
export function confirmSeverities(regimeType: RegimeType, proposed: Severity[]): Severity[] {
  const { activateDays, deactivateDays } = CONFIRMATION_RULES[regimeType];
  let confirmed: Severity = "off";
  let run = 0; // consecutive days with the same proposed level
  return proposed.map((severity, i) => {
    run = severity === proposed[i - 1] ? run + 1 : 1;
    const needed = severity === "off" ? deactivateDays : confirmed === "off" ? activateDays : 1;
    if (run >= needed) confirmed = severity;
    return confirmed;
  });
}
