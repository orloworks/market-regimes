// Forward study uses the same measurement and classification code as the historical replay.
import { readFileSync } from "node:fs";
import { measureRegimeSeries, regimeStateSeries } from "../dist/index.mjs";

const rows = measureRegimeSeries(JSON.parse(readFileSync(0, "utf8")));
const states = regimeStateSeries(rows);
const result = {};
for (const key of ["turbulence", "magnitudeSurprise"]) {
  result[key] = { ages: states.map((s) => s.ages[key]), reading: rows.at(-1)[key] };
}
process.stdout.write(JSON.stringify(result));
