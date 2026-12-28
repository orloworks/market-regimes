// Thin bridge to the same build consumed by package users.
import { readFileSync } from "node:fs";
import {
  classifyRegimeSeries,
  impliedVolatilitySeries,
  measureRegimeSeries,
  REGIME_DETECTOR_VERSION,
  regimeStateSeries,
  STATE_RULES,
} from "../dist/index.mjs";
const input = JSON.parse(readFileSync(0, "utf8"));
if (process.argv[2] === "implied") {
  process.stdout.write(JSON.stringify(impliedVolatilitySeries(input)));
} else if (process.argv[2] === "states") {
  // JSON null represents missing observations. Preserve alignment without inventing gaps.
  for (const ticker of ["spy", "qqq"]) {
    input[ticker].opens = input[ticker].opens.map((x) => x ?? NaN);
  }
  if (input.m2) input.m2.yoyGrowth = input.m2.yoyGrowth.map((x) => x ?? NaN);
  const flags = classifyRegimeSeries(input);
  const rows = regimeStateSeries(measureRegimeSeries(input), flags);
  process.stdout.write(JSON.stringify({ version: REGIME_DETECTOR_VERSION, rules: STATE_RULES, rows }));
} else {
  // These five flags do not use M2 or opening prices. Exclude the others even when available.
  const keys = ["volatile", "trendDrawdown", "choppy", "inflationary", "crisis"];
  const flags = classifyRegimeSeries(input);
  const rows = measureRegimeSeries(input).map((m, i) => ({
    ...m,
    ...Object.fromEntries(keys.map((k) => [k, flags[i][k].unavailable ? null : Number(flags[i][k].active)])),
    vol21: flags[i].volatile.signals.vol21,
  }));
  process.stdout.write(JSON.stringify({ version: REGIME_DETECTOR_VERSION, rows }));
}
