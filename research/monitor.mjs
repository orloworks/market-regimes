// Only the description command fetches data. Strategy NAVs stay local.
import { readFileSync } from "node:fs";
import { describeMarket, measureRegimeSeries, measureStrategyRisk } from "../dist/index.mjs";
import { fetchBenchmarkData } from "../dist/fetch.mjs";

const input = JSON.parse(readFileSync(0, "utf8"));
let result;
switch (process.argv[2]) {
  case "description": {
    const { dates } = input;
    const last = dates.at(-1);
    const data = await fetchBenchmarkData({
      startDate: dates[0],
      endDate: new Date(Date.parse(last) + 86400000).toISOString().slice(0, 10),
      requiredLastDate: last,
    });
    if (data.dates.length !== dates.length || dates.some((d, i) => data.dates[i] !== d))
      throw new Error("Unexpected benchmark calendar");
    result = describeMarket(data);
    break;
  }
  case "continuous":
    result = measureRegimeSeries(input).map(({ magnitudeSurprise, turbulence }) => [magnitudeSurprise, turbulence]);
    break;
  case "realized":
    result = input.map(nav => measureStrategyRisk(nav));
    break;
  default:
    throw new Error("Unknown monitor command");
}
process.stdout.write(JSON.stringify(result));
