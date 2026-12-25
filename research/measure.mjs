// Thin bridge to the same build consumed by package users.
import { readFileSync } from "node:fs";
import {
  classifyRegimeSeries,
  impliedVolatilitySeries,
  measureRegimeSeries,
  REGIME_DETECTOR_VERSION,
} from "../dist/index.mjs";
const input = JSON.parse(readFileSync(0, "utf8"));
if (process.argv[2] === "implied") {
  process.stdout.write(JSON.stringify(impliedVolatilitySeries(input)));
} else {
  // These five flags do not use M2 or opening prices. Exclude the others even when available.
  const keys = [
    "volatile",
    "trendDrawdown",
    "choppy",
    "inflationary",
    "crisis",
  ];
  const flags = classifyRegimeSeries(input);
  const rows = measureRegimeSeries(input).map((m, i) => ({
    ...m,
    ...Object.fromEntries(keys.map((k) => [k, Number(flags[i][k].active)])),
    vol21: flags[i].volatile.signals.vol21,
  }));
  process.stdout.write(
    JSON.stringify({ version: REGIME_DETECTOR_VERSION, rows }),
  );
}
