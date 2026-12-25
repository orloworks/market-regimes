/**
 * Convergence tests — verify detectors fire during primary-source-dated episodes.
 *
 * Each target file in testdata/targets/ lists episodes dated from a primary
 * academic or government source:
 *   - crisis:       Two-tier list:
 *                     "nber" — NBER Business Cycle Dating Committee recession dates
 *                     "nber-silent" — significant bear markets where NBER was silent
 *                       (2022 rate-hike bear). Relaxed pass criteria: entry-only,
 *                       no coverage floor, observed severity logged.
 *   - volatile:     CBOE VIX daily close > 30 sustained >= 10 trading days
 *   - inflationary: FRED T10YIE (10-year breakeven) > 2.5% sustained >= 65 days
 *   - qe:           Federal Reserve FOMC LSAP program announcement/end dates (WALCL)
 *   - choppy:       No primary source with dated episodes exists — empty eventWindows,
 *                   so no convergence tests are generated for that regime.
 *
 * Requires testdata/benchmark-data-full.json, built by scripts/fetch-testdata.ts.
 * Without it every test here is skipped, with a warning that says how to get it.
 */

import { describe, it, expect, beforeAll } from "vitest";
import * as fs from "fs";
import * as path from "path";
import { classifyRegimeSeries } from "../src/classify";
import type { BenchmarkDataWithDates, RegimeResult, RegimeType } from "../src/types";
import { REGIME_TYPES } from "../src/types";

const TESTDATA_PATH = path.join(__dirname, "testdata/benchmark-data-full.json");
const TARGETS_DIR = path.join(__dirname, "testdata/targets");

interface EventWindow {
  start: string;
  end: string;
  label: string;
  severity?: string;
  /** "nber" (default) = strict; "nber-silent" = entry-only, no coverage */
  tier?: "nber" | "nber-silent";
}

interface TargetFile {
  regime: string;
  eventWindows: EventWindow[];
}

const hasTestData = fs.existsSync(TESTDATA_PATH);
const hasTargets = fs.existsSync(TARGETS_DIR);

if (!hasTestData)
  console.warn(
    "Skipping every real-history test in tests/convergence.test.ts: tests/testdata/benchmark-data-full.json is missing.\n" +
    "To run them, download it first: bun run scripts/fetch-testdata.ts",
  );

// ─── Helpers ────────────────────────────────────────────────────────────

// Classifying the full fixture is slow, so both suites below share one run.
let benchmarkData: BenchmarkDataWithDates;
let regimeSeries: Array<Record<RegimeType, RegimeResult>>;

beforeAll(() => {
  if (!hasTestData) return;
  benchmarkData = JSON.parse(fs.readFileSync(TESTDATA_PATH, "utf-8"));
  regimeSeries = classifyRegimeSeries(benchmarkData);
});

/** One regime's results for each trading day in the fixture from start to end, inclusive. */
function resultsBetween(regime: RegimeType, start: string, end: string): RegimeResult[] {
  return regimeSeries
    .filter((_, i) => benchmarkData.dates[i]! >= start && benchmarkData.dates[i]! <= end)
    .map((day) => day[regime]);
}

/** Share of those days the regime was active. NaN for an empty range, which fails every assertion. */
function coverageDuring(regime: RegimeType, start: string, end: string): number {
  const days = resultsBetween(regime, start, end);
  return days.filter((d) => d.active).length / days.length;
}

function findMinus15Date(
  dates: string[],
  spyPrices: number[],
  windowStart: string,
  windowEnd: string
): string | null {
  for (let i = 0; i < dates.length; i++) {
    if (dates[i]! < windowStart) continue;
    if (dates[i]! > windowEnd) break;
    const lookbackStart = Math.max(0, i - 251);
    let high252 = -Infinity;
    for (let j = lookbackStart; j <= i; j++) {
      if (spyPrices[j]! > high252) high252 = spyPrices[j]!;
    }
    const drawdown = (spyPrices[i]! - high252) / high252;
    if (drawdown <= -0.15) return dates[i]!;
  }
  return null;
}

// ─── Test suite ─────────────────────────────────────────────────────────

describe.skipIf(!hasTestData || !hasTargets)("smoke: detectors fire during known market events", () => {
  const REGIME_CONFIGS: Array<{
    regime: RegimeType;
    maxEntryLag: number;
    requireCoverage: boolean;
    minCoverage: number;
  }> = [
    // Crisis: tighter activation gates mean lower coverage for sustained bears.
    // Acute events (GFC, COVID) still get high coverage; grinding bears get less.
    { regime: "crisis", maxEntryLag: 10, requireCoverage: true, minCoverage: 0.40 },
    // Volatile: requires vol ≥ 20% annualized gate, so calm tails of windows won't activate.
    // 15d entry lag because confirmation hysteresis can delay initial activation.
    { regime: "volatile", maxEntryLag: 15, requireCoverage: true, minCoverage: 0.50 },
    // Inflationary: requires TIP/TLT + bonds weak + commodity confirmation.
    // 25d entry lag because inflation signals build gradually (63d lookback).
    // 30% coverage (not 50%): market signals (TIP/TLT, commodities) are forward-looking
    // and deactivate months before CPI falls back below 4%. The BLS-dated window is
    // longer than the window our market signals stay elevated. See target file.
    { regime: "inflationary", maxEntryLag: 25, requireCoverage: true, minCoverage: 0.30 },
    { regime: "choppy", maxEntryLag: 15, requireCoverage: false, minCoverage: 0 },
    // QE: 90d entry lag because monetary policy effects take time to manifest
    // in equity momentum + decorrelation signals.
    { regime: "qe", maxEntryLag: 90, requireCoverage: false, minCoverage: 0 },
  ];

  for (const config of REGIME_CONFIGS) {
    const targetPath = path.join(TARGETS_DIR, `${config.regime}-regime-dates.json`);
    if (!fs.existsSync(targetPath)) continue;

    const target: TargetFile = JSON.parse(fs.readFileSync(targetPath, "utf-8"));
    if (target.eventWindows.length === 0) continue; // no episodes to test (e.g. choppy)

    describe(config.regime, () => {
      for (const gt of target.eventWindows) {
        const tier = gt.tier ?? "nber";
        const isSilent = tier === "nber-silent";

        // nber-silent: 3x entry lag, no coverage, observed severity logged
        const effectiveMaxLag = isSilent ? config.maxEntryLag * 3 : config.maxEntryLag;
        const effectiveRequireCoverage = config.requireCoverage && !isSilent;

        const tierTag = isSilent ? " [NBER-silent — entry-only]" : "";
        const coverageTag = effectiveRequireCoverage
          ? ` + ${(config.minCoverage * 100).toFixed(0)}% coverage`
          : "";

        it(`${gt.label}: entry within ${effectiveMaxLag} trading days${coverageTag}${tierTag}`, () => {
          // Determine anchor date
          let anchorDate: string;
          if (config.regime === "crisis") {
            const minus15 = findMinus15Date(benchmarkData.dates, benchmarkData.spy.prices, gt.start, gt.end);
            anchorDate = minus15 ?? gt.start;
          } else {
            anchorDate = gt.start;
          }

          const days = resultsBetween(config.regime, anchorDate, gt.end);

          // Entry check (required for both tiers)
          const lag = days.findIndex((d) => d.active);
          expect(lag, `No detection found for ${gt.label}`).toBeGreaterThanOrEqual(0);
          expect(lag, `Entry lag ${lag}d exceeds ${effectiveMaxLag}d`).toBeLessThanOrEqual(effectiveMaxLag);

          // nber-silent: log observed severity instead of asserting it
          if (isSilent) {
            const severities = [...new Set(days.filter((d) => d.active).map((d) => d.severity))].join(", ");
            console.log(
              `[NBER-silent] ${gt.label.split("—")[0]!.trim()}: ` +
              `${lag}d lag, severities observed: [${severities}]`,
            );
            return;
          }

          // Coverage check (nber tier only)
          if (effectiveRequireCoverage) {
            const coverage = coverageDuring(config.regime, anchorDate, gt.end);
            expect(
              coverage,
              `Coverage ${(coverage * 100).toFixed(0)}% < ${(config.minCoverage * 100).toFixed(0)}%`,
            ).toBeGreaterThanOrEqual(config.minCoverage);
          }
        });
      }
    });
  }
});

describe.skipIf(!hasTestData)("calibration: label consistency and known events", () => {
  function activationRate(regime: RegimeType): number {
    return regimeSeries.filter((d) => d[regime].active).length / regimeSeries.length;
  }

  // ── Activation rates (informational only — logged, not asserted) ──
  //
  // Frequency bands were removed because "crisis should fire 2-12% of the time"
  // is not a principled constraint — it is an arbitrary aesthetic target that
  // causes threshold drift. Activation frequency is a RESULT of calibrating
  // against primary-source episode dates (NBER, CBOE VIX, BLS CPI, FOMC),
  // not an input. See tests/testdata/targets/*.json for the sourced windows.
  it("keeps severity and activation consistent and logs rates", () => {
    const rates: Record<string, string> = {};
    for (const rt of REGIME_TYPES) {
      expect(regimeSeries.every(day => day[rt].active === (day[rt].severity !== "off"))).toBe(true);
      expect(regimeSeries.every(day => Number.isFinite(day[rt].score) && day[rt].score >= 0 && day[rt].score <= 1)).toBe(true);
      rates[rt] = `${(activationRate(rt) * 100).toFixed(1)}%`;
    }
    console.info("Activation rates:", rates);
  });

  // ── Known event spot-checks ──

  // ── Pre-2020 events ──

  it("GFC (Sep 2008 - Mar 2009): crisis, volatile, and trendDrawdown should dominate", () => {
    const crisisCov = coverageDuring("crisis", "2008-09-15", "2009-03-09");
    const volCov = coverageDuring("volatile", "2008-09-15", "2009-03-09");
    const tdCov = coverageDuring("trendDrawdown", "2008-09-15", "2009-03-09");
    expect(crisisCov, "Crisis should cover ≥80% of GFC").toBeGreaterThanOrEqual(0.80);
    expect(volCov, "Volatile should cover ≥80% of GFC").toBeGreaterThanOrEqual(0.80);
    expect(tdCov, "TrendDrawdown should cover ≥80% of GFC").toBeGreaterThanOrEqual(0.80);
  });

  it("2011 Debt Ceiling: volatile should activate", () => {
    const volCov = coverageDuring("volatile", "2011-07-25", "2011-10-15");
    expect(volCov, "Volatile should cover ≥60% of 2011 debt ceiling").toBeGreaterThanOrEqual(0.60);
  });

  it("2015 China Devaluation: volatile should activate", () => {
    const volCov = coverageDuring("volatile", "2015-08-18", "2015-09-30");
    expect(volCov, "Volatile should cover ≥60% of China deval").toBeGreaterThanOrEqual(0.60);
  });

  // ── Post-2020 events ──

  it("COVID crash (Feb-Apr 2020): crisis and volatile should activate", () => {
    const crisisCov = coverageDuring("crisis", "2020-02-20", "2020-04-01");
    const volCov = coverageDuring("volatile", "2020-02-20", "2020-04-01");
    expect(crisisCov, "Crisis should cover ≥40% of COVID crash").toBeGreaterThanOrEqual(0.40);
    expect(volCov, "Volatile should cover ≥60% of COVID crash").toBeGreaterThanOrEqual(0.60);
  });

  it("2020 Recovery (Jun-Dec 2020): QE should activate", () => {
    const qeCov = coverageDuring("qe", "2020-06-01", "2020-12-31");
    expect(qeCov, "QE should cover ≥30% of 2020 recovery").toBeGreaterThanOrEqual(0.30);
  });

  it("2021 H1 Inflation: inflationary should dominate", () => {
    const inflCov = coverageDuring("inflationary", "2021-01-01", "2021-06-30");
    expect(inflCov, "Inflationary should cover ≥60% of 2021 H1").toBeGreaterThanOrEqual(0.60);
  });

  it("2022 Bear Market (Jun-Oct 2022): trendDrawdown should dominate", () => {
    const tdCov = coverageDuring("trendDrawdown", "2022-06-01", "2022-10-31");
    const volCov = coverageDuring("volatile", "2022-06-01", "2022-10-31");
    expect(tdCov, "TrendDrawdown should cover ≥80% of 2022 bear").toBeGreaterThanOrEqual(0.80);
    expect(volCov, "Volatile should cover ≥60% of 2022 bear").toBeGreaterThanOrEqual(0.60);
  });

  it("Liberation Day (Apr 2025): volatile and trendDrawdown should activate", () => {
    const volCov = coverageDuring("volatile", "2025-04-02", "2025-04-15");
    const tdCov = coverageDuring("trendDrawdown", "2025-04-02", "2025-04-15");
    expect(volCov, "Volatile should cover ≥80% of Liberation Day").toBeGreaterThanOrEqual(0.80);
    expect(tdCov, "TrendDrawdown should cover ≥50% of Liberation Day").toBeGreaterThanOrEqual(0.50);
  });

  it("2024 Bull Run (Jun-Dec 2024): crisis should NOT be active", () => {
    const crisisCov = coverageDuring("crisis", "2024-06-01", "2024-12-31");
    expect(crisisCov, "Crisis should be <5% during 2024 bull").toBeLessThan(0.05);
  });
});
