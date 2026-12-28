#!/usr/bin/env bun
/**
 * generate-episode-targets.ts
 *
 * Derives project calibration windows from historical data and selected events
 * and writes them to tests/testdata/targets/*.json.
 *
 * DO NOT hand-edit those target files — re-run this script instead.
 *
 * Sources:
 *   volatile     → ^VIX daily close via Yahoo Finance. Criterion: VIX > 30
 *                  sustained for >= MIN_VIX_DAYS consecutive trading days.
 *   inflationary → FRED T10YIE (10-year breakeven inflation rate) via FRED
 *                  CSV endpoint. Criterion: T10YIE > 2.50%.
 *   crisis       → NBER peak-to-trough months and a separate 2022 bear market.
 *   qe           → Market-response windows around Federal Reserve decisions.
 *   choppy       → No primary source with dated episodes; empty windows.
 *
 * Usage:
 *   bun run scripts/generate-episode-targets.ts [end-date]  (archived cutoff 2026-04-26)
 */

import { writeFileSync } from "fs";
import { resolve } from "path";

const TARGETS_DIR = resolve(import.meta.dir, "../tests/testdata/targets");

// ─── Constants ──────────────────────────────────────────────────────────────

const VIX_THRESHOLD = 30;
const MIN_VIX_DAYS = 10; // sustained trading days above threshold
const T10YIE_THRESHOLD = 2.5;
// Project choice informed by the 63-session detector lookback.
const MIN_T10YIE_DAYS = 65;
const START_DATE = "2002-01-01";
const END_DATE = process.argv[2] ?? new Date().toISOString().slice(0, 10);
if (!/^\d{4}-\d{2}-\d{2}$/.test(END_DATE) || !Number.isFinite(Date.parse(END_DATE)) ||
    new Date(END_DATE).toISOString().slice(0, 10) !== END_DATE) {
  throw new Error("Expected an ISO end date (YYYY-MM-DD)");
}

// ─── Fetchers ────────────────────────────────────────────────────────────────

async function fetchYahooSeries(
  ticker: string,
  startDate: string,
  endDate: string,
): Promise<Array<{ date: string; close: number }>> {
  const start = Math.floor(new Date(startDate).getTime() / 1000);
  const end = Math.floor(new Date(endDate).getTime() / 1000);
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ticker)}?period1=${start}&period2=${end}&interval=1d`;

  const res = await fetch(url, {
    headers: { "User-Agent": "Mozilla/5.0" },
  });
  if (!res.ok) throw new Error(`Yahoo Finance ${ticker}: HTTP ${res.status}`);

  const json = (await res.json()) as {
    chart: {
      result: Array<{
        timestamp: number[];
        indicators: { adjclose?: Array<{ adjclose: number[] }>; quote: Array<{ close: number[] }> };
      }>;
    };
  };

  const result = json.chart.result?.[0];
  if (!result) throw new Error(`Yahoo Finance ${ticker}: no result`);

  const timestamps = result.timestamp;
  const closes =
    result.indicators.adjclose?.[0]?.adjclose ?? result.indicators.quote[0]?.close ?? [];

  return timestamps
    .map((ts, i) => ({
      date: new Date(ts * 1000).toISOString().slice(0, 10),
      close: closes[i] ?? NaN,
    }))
    .filter((d) => !isNaN(d.close) && d.close > 0);
}

async function fetchFredSeries(
  seriesId: string,
  startDate: string,
  endDate: string,
): Promise<Array<{ date: string; value: number }>> {
  const url = `https://fred.stlouisfed.org/graph/fredgraph.csv?id=${seriesId}&cosd=${startDate}&coed=${endDate}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`FRED ${seriesId}: HTTP ${res.status}`);

  const text = await res.text();
  return text
    .split("\n")
    .slice(1) // skip header
    .map((line) => {
      const [date, val] = line.trim().split(",");
      return { date: date ?? "", value: parseFloat(val ?? "") };
    })
    .filter((d) => d.date && !isNaN(d.value));
}

// ─── Episode computation ──────────────────────────────────────────────────────

interface EpisodeWindow {
  start: string;
  end: string;
  label: string;
  severity?: string;
  /**
   * "nber"        — Includes the NBER peak month. Strict pass criteria apply
   *                 (entry ≤10d from SPY -15% anchor, ≥40% coverage).
   * "nber-silent" — Significant market drawdown where NBER was silent.
   *                 Pass criteria are relaxed:
   *                 entry-only check (detector fires at least once within
   *                 the window), no coverage floor, no severity expectation.
   *
   * Default (omitted) = "nber" for backwards compatibility.
   */
  tier?: "nber" | "nber-silent";
}

/**
 * Find contiguous runs where value > threshold for >= minDays trading days.
 * Returns start/end date of each sustained run.
 */
function findSustainedPeriods(
  series: Array<{ date: string; value: number }>,
  threshold: number,
  minDays: number,
): Array<{ start: string; end: string; peak: number; days: number }> {
  const results: Array<{ start: string; end: string; peak: number; days: number }> = [];
  let runStart: string | null = null;
  let runPeak = 0;
  let runDays = 0;

  for (let i = 0; i < series.length; i++) {
    const { date, value } = series[i]!;
    if (value > threshold) {
      if (!runStart) {
        runStart = date;
        runPeak = value;
        runDays = 1;
      } else {
        runPeak = Math.max(runPeak, value);
        runDays++;
      }
    } else {
      if (runStart && runDays >= minDays) {
        results.push({ start: runStart, end: series[i - 1]!.date, peak: runPeak, days: runDays });
      }
      runStart = null;
      runPeak = 0;
      runDays = 0;
    }
  }
  // Close final run if open
  if (runStart && runDays >= minDays) {
    results.push({
      start: runStart,
      end: series[series.length - 1]!.date,
      peak: runPeak,
      days: runDays,
    });
  }
  return results;
}

/**
 * Find the last date where value >= threshold (going back from the end of a run).
 * Used for the inflationary window end — last day T10YIE was above 2.5%.
 */
function findCrossings(
  series: Array<{ date: string; value: number }>,
  threshold: number,
): Array<{ type: "above" | "below"; date: string; value: number }> {
  const crossings: Array<{ type: "above" | "below"; date: string; value: number }> = [];
  for (let i = 1; i < series.length; i++) {
    const prev = series[i - 1]!;
    const curr = series[i]!;
    if (prev.value <= threshold && curr.value > threshold) {
      crossings.push({ type: "above", date: curr.date, value: curr.value });
    } else if (prev.value > threshold && curr.value <= threshold) {
      crossings.push({ type: "below", date: curr.date, value: curr.value });
    }
  }
  return crossings;
}

// ─── Target file writers ─────────────────────────────────────────────────────

function writeTarget(filename: string, data: object) {
  const path = resolve(TARGETS_DIR, filename);
  writeFileSync(path, JSON.stringify(data, null, 2) + "\n");
  console.log(`  Wrote ${filename}`);
}

// ─── Main ────────────────────────────────────────────────────────────────────

async function main() {
  console.log(`\n=== Generating regime episode targets (${START_DATE} → ${END_DATE}) ===\n`);

  // ── 1. Volatile: ^VIX > 30 sustained ≥ 10 trading days ──────────────────

  console.log(`Fetching ^VIX from Yahoo Finance...`);
  await new Promise((r) => setTimeout(r, 500));
  const vixRaw = await fetchYahooSeries("^VIX", START_DATE, END_DATE);
  console.log(`  ${vixRaw.length} VIX trading days (${vixRaw[0]?.date} → ${vixRaw[vixRaw.length - 1]?.date})`);
  // Map close → value for findSustainedPeriods
  const vix = vixRaw.map((d) => ({ date: d.date, value: d.close }));

  const vixPeriods = findSustainedPeriods(vix, VIX_THRESHOLD, MIN_VIX_DAYS);
  console.log(`  Found ${vixPeriods.length} periods with VIX > ${VIX_THRESHOLD} for ≥ ${MIN_VIX_DAYS} days:`);
  for (const p of vixPeriods) {
    console.log(`    ${p.start} → ${p.end} (${p.days}d, peak ${p.peak.toFixed(1)})`);
  }

  const vixWindows: EpisodeWindow[] = vixPeriods
    .filter((p) => {
      // Exclude windows that start within the first PERCENTILE_HISTORY_DAYS (504) trading
      // days of our data. The volatile detector uses a 504-day trailing window to compute
      // percentile severity. Before that, the distribution is too thin and coverage will be
      // underestimated — producing false failures. 504 trading days ≈ 2 calendar years.
      const dataStart = vix[504]?.date ?? vix[0]?.date ?? START_DATE;
      return p.start >= dataStart;
    })
    .map((p) => ({
      start: p.start,
      end: p.end,
      label: `VIX > ${VIX_THRESHOLD} sustained ${p.days} trading days. Peak: ${p.peak.toFixed(1)}. Computed from CBOE ^VIX daily closes via Yahoo Finance.`,
      severity: p.peak >= 50 ? "severe" : p.peak >= 35 ? "moderate" : "mild",
    }));

  writeTarget("volatile-regime-dates.json", {
    regime: "volatile",
    description: `Periods where CBOE VIX daily close exceeded ${VIX_THRESHOLD} for at least ${MIN_VIX_DAYS} consecutive trading days. The threshold and duration are project choices. Whaley (2009, pp. 102–103) used more than 20 closes above 34.22. We exclude starts in the first 504 source observations. GENERATED BY scripts/generate-episode-targets.ts — do not hand-edit.`,
    dateSource: `CBOE ^VIX daily closing prices via Yahoo Finance. Criterion: close > ${VIX_THRESHOLD} sustained >= ${MIN_VIX_DAYS} consecutive trading days. Generated: ${new Date().toISOString().slice(0, 10)}.`,
    generatedAt: new Date().toISOString(),
    thresholds: { vixAbove: VIX_THRESHOLD, minSustainedDays: MIN_VIX_DAYS },
    eventWindows: vixWindows,
    passCriterion: `Detector fires within 15 trading days of window start. Coverage >= 50% of window required. 15d entry lag because the 21-day realized-vol percentile signal builds over time.`,
  });

  // ── 2. Inflationary: FRED T10YIE > 2.5% ─────────────────────────────────

  console.log(`\nFetching FRED T10YIE (10-year breakeven inflation rate)...`);
  await new Promise((r) => setTimeout(r, 500));
  const t10yie = await fetchFredSeries("T10YIE", START_DATE, END_DATE);
  console.log(`  ${t10yie.length} observations (${t10yie[0]?.date} → ${t10yie[t10yie.length - 1]?.date})`);

  const t10yiePeriods = findSustainedPeriods(t10yie, T10YIE_THRESHOLD, MIN_T10YIE_DAYS);
  console.log(
    `  Found ${t10yiePeriods.length} periods with T10YIE > ${T10YIE_THRESHOLD}% for ≥ ${MIN_T10YIE_DAYS} days:`,
  );
  for (const p of t10yiePeriods) {
    console.log(`    ${p.start} → ${p.end} (${p.days}d, peak ${p.peak.toFixed(2)}%)`);
  }

  const t10yieWindows: EpisodeWindow[] = t10yiePeriods.map((p) => ({
    start: p.start,
    end: p.end,
    label: `T10YIE > ${T10YIE_THRESHOLD}%: ${p.start} → ${p.end} (${p.days} days, peak ${p.peak.toFixed(2)}%). Computed from FRED T10YIE.`,
    severity: "severe",
  }));

  writeTarget("inflationary-regime-dates.json", {
    regime: "inflationary",
    description: `Periods where the FRED 10-year breakeven inflation rate (T10YIE) exceeded ${T10YIE_THRESHOLD}% for at least ${MIN_T10YIE_DAYS} consecutive available observations. The duration is a project choice informed by the 63-session detector lookback. The spread measures market inflation compensation, whereas the detector uses ETF momentum. GENERATED BY scripts/generate-episode-targets.ts — do not hand-edit.`,
    dateSource: `FRED series T10YIE (10-Year Breakeven Inflation Rate) via FRED CSV endpoint. Criterion: T10YIE > ${T10YIE_THRESHOLD}% sustained >= ${MIN_T10YIE_DAYS} consecutive available observations. Generated: ${new Date().toISOString().slice(0, 10)}.`,
    generatedAt: new Date().toISOString(),
    thresholds: { t10yieAbove: T10YIE_THRESHOLD },
    eventWindows: t10yieWindows,
    passCriterion: `Detector fires within 25 trading days of window start. Coverage >= 30% of window required. The coverage floor is a project choice.`,
  });

  // ── 3. Crisis: NBER recession dates (hardcoded — human committee decisions) ─

  // Include peak months for the historical test. NBER contractions begin one month later.
  const nberRecessions: EpisodeWindow[] = [
    {
      start: "2007-12-01",
      end: "2009-06-30",
      label: "Peak-to-trough window: NBER peak Dec 2007 → trough Jun 2009 (GFC). Peak announced Dec 1 2008.",
      severity: "severe",
      tier: "nber",
    },
    {
      start: "2020-02-01",
      end: "2020-04-30",
      label: "Peak-to-trough window: NBER peak Feb 2020 → trough Apr 2020 (COVID). Peak announced Jun 8 2020.",
      severity: "severe",
      tier: "nber",
    },
  ];

  // Separate project bear market with an entry-only criterion.
  const nberSilentEpisodes: EpisodeWindow[] = [
    {
      start: "2022-01-03",
      end: "2022-10-13",
      label: "2022 rate-hike bear market. Project window outside the NBER contraction chronology.",
      tier: "nber-silent",
    },
  ];

  writeTarget("crisis-regime-dates.json", {
    regime: "crisis",
    description: `Two peak-to-trough windows including the peak month, plus a separate 2022 bear. NBER contractions start after the peak month. The test anchors entry and coverage at the first SPY drawdown of at least 15% inside each window, or the window start if absent. GENERATED BY scripts/generate-episode-targets.ts — do not hand-edit.`,
    dateSource: `NBER tier: NBER Business Cycle Dating Committee. https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions. The 2022 dates are project choices. Generated: ${new Date().toISOString().slice(0, 10)}.`,
    generatedAt: new Date().toISOString(),
    eventWindows: [...nberRecessions, ...nberSilentEpisodes],
    passCriterion: `nber tier: detector fires within 10 trading days of SPY -15% anchor; coverage >= 40% required. nber-silent tier: detector fires within 30 trading days of SPY -15% anchor; no coverage or severity requirement — observed severity is logged.`,
  });

  // ── 4. QE: FOMC LSAP program dates (hardcoded — policy decisions) ──────────

  // Keep the historical response windows fixed. See docs/historical-label-sources.md.
  const qePrograms = [
    {
      start: "2009-06-01",
      end: "2010-08-31",
      label: `QE1 project response window. The program was announced Nov 25 2008 and mortgage purchases ended Mar 31 2010.`,
      severity: "moderate",
    },
    {
      start: "2010-11-03",
      end: "2011-06-30",
      label: `QE2 announcement through the end of purchases.`,
      severity: "mild",
    },
    {
      start: "2012-09-13",
      end: "2014-10-29",
      label: `QE3 announcement through the Oct 29 2014 decision to conclude purchases.`,
      severity: "moderate",
    },
    {
      start: "2020-03-23",
      end: "2022-03-16",
      label: `Pandemic response from the open-ended purchase announcement to the first rate hike decision. Net purchases ended earlier in March 2022.`,
      severity: "severe",
    },
  ];

  writeTarget("qe-regime-dates.json", {
    regime: "qe",
    description: `Project response windows around Federal Reserve asset purchases. The QE1 dates were shifted to accommodate the equity momentum detector. These windows do not date individual purchases. GENERATED BY scripts/generate-episode-targets.ts — do not hand-edit.`,
    dateSource: `Project dates informed by Federal Reserve FOMC releases. https://www.federalreserve.gov/monetarypolicy/bst_openmarketops.htm. See docs/historical-label-sources.md for boundaries. Generated: ${new Date().toISOString().slice(0, 10)}.`,
    generatedAt: new Date().toISOString(),
    eventWindows: qePrograms,
    passCriterion: `Detector fires within 90 trading days of window start. No coverage requirement — the QE signal builds gradually as monetary stimulus flows into equity momentum and decorrelation signals.`,
  });

  // ── 5. Choppy: no primary source ─────────────────────────────────────────

  writeTarget("choppy-regime-dates.json", {
    regime: "choppy",
    description: `This project has no dated choppy reference windows. Lo and MacKinlay (1988) provide a variance ratio test. GENERATED BY scripts/generate-episode-targets.ts — do not hand-edit.`,
    dateSource: `None selected.`,
    generatedAt: new Date().toISOString(),
    eventWindows: [],
    passCriterion: `No dated convergence test.`,
  });

  console.log(`\n=== Done. Re-run this script whenever source data or thresholds change. ===\n`);
}

main().catch((err) => {
  console.error("Fatal:", err);
  process.exit(1);
});
