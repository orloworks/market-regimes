"use strict";
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/index.ts
var index_exports = {};
__export(index_exports, {
  CONFIRMATION_RULES: () => CONFIRMATION_RULES,
  PERCENTILE_HISTORY_DAYS: () => PERCENTILE_HISTORY_DAYS,
  REGIME_DETECTOR_VERSION: () => REGIME_DETECTOR_VERSION,
  REGIME_LABELS: () => REGIME_LABELS,
  REGIME_TYPES: () => REGIME_TYPES,
  SMA: () => SMA,
  STATE_RULES: () => STATE_RULES,
  averageStreakLength: () => averageStreakLength,
  clamp: () => clamp,
  classifyRegimeSeries: () => classifyRegimeSeries,
  countCrossovers: () => countCrossovers,
  dailyReturns: () => dailyReturns,
  describeMarket: () => describeMarket,
  detectAllRegimes: () => detectAllRegimes,
  detectAllRegimesRaw: () => detectAllRegimesRaw,
  detectChoppy: () => detectChoppy,
  detectCrisis: () => detectCrisis,
  detectInflationary: () => detectInflationary,
  detectNewsDriven: () => detectNewsDriven,
  detectQE: () => detectQE,
  detectTrendDrawdown: () => detectTrendDrawdown,
  detectVolatile: () => detectVolatile,
  excessKurtosis: () => excessKurtosis,
  filteredHighVolatility: () => filteredHighVolatility,
  financialTurbulence: () => financialTurbulence,
  impliedVolatilitySeries: () => impliedVolatilitySeries,
  measureRegimeSeries: () => measureRegimeSeries,
  measureStrategyRisk: () => measureStrategyRisk,
  modifiedRescaledRange: () => modifiedRescaledRange,
  percentileRank: () => percentileRank,
  regimeStateSeries: () => regimeStateSeries,
  rollingKurtosis: () => rollingKurtosis,
  segmentReturnsByRegime: () => segmentReturnsByRegime,
  severityFromPercentile: () => severityFromPercentile,
  turbulenceComponents: () => turbulenceComponents,
  variance: () => variance,
  varianceRatio: () => varianceRatio
});
module.exports = __toCommonJS(index_exports);

// src/types.ts
var REGIME_TYPES = ["volatile", "trendDrawdown", "choppy", "inflationary", "qe", "crisis", "newsDriven"];
var REGIME_DETECTOR_VERSION = 8;
var CONFIRMATION_RULES = {
  volatile: { activateDays: 2, deactivateDays: 7 },
  trendDrawdown: { activateDays: 3, deactivateDays: 10 },
  choppy: { activateDays: 3, deactivateDays: 5 },
  inflationary: { activateDays: 5, deactivateDays: 10 },
  qe: { activateDays: 7, deactivateDays: 10 },
  crisis: { activateDays: 1, deactivateDays: 10 },
  newsDriven: { activateDays: 3, deactivateDays: 5 }
};

// src/detectors.ts
var import_nanuquant_ts2 = require("nanuquant-ts");

// src/helpers.ts
var import_nanuquant_ts = require("nanuquant-ts");
function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max);
}
function dailyReturns(prices) {
  const r = [];
  for (let i = 1; i < prices.length; i++) {
    r.push((prices[i] - prices[i - 1]) / prices[i - 1]);
  }
  return r;
}
function SMA(prices, period) {
  const result = [];
  for (let i = 0; i < prices.length; i++) {
    if (i < period - 1) {
      result.push(NaN);
    } else {
      let sum = 0;
      for (let j = i - period + 1; j <= i; j++) sum += prices[j];
      result.push(sum / period);
    }
  }
  return result;
}
function countCrossovers(prices, sma, window) {
  let crossCount = 0;
  const start = Math.max(0, prices.length - window);
  for (let i = start + 1; i < prices.length; i++) {
    if (isNaN(sma[i]) || isNaN(sma[i - 1])) continue;
    const prevAbove = prices[i - 1] > sma[i - 1];
    const currAbove = prices[i] > sma[i];
    if (prevAbove !== currAbove) crossCount++;
  }
  return crossCount;
}
function percentileRank(value, distribution) {
  const valid = distribution.filter((x) => !isNaN(x));
  if (valid.length === 0) return NaN;
  const below = valid.filter((x) => x < value).length;
  return below / valid.length;
}
function averageStreakLength(returns) {
  if (returns.length === 0) return 0;
  const streaks = [];
  let currentLen = 1;
  for (let i = 1; i < returns.length; i++) {
    if (returns[i] >= 0 === returns[i - 1] >= 0) {
      currentLen++;
    } else {
      streaks.push(currentLen);
      currentLen = 1;
    }
  }
  streaks.push(currentLen);
  return streaks.length > 0 ? streaks.reduce((a, b) => a + b, 0) / streaks.length : 0;
}
function variance(arr) {
  const m = (0, import_nanuquant_ts.mean)(arr);
  return (0, import_nanuquant_ts.mean)(arr.map((x) => (x - m) ** 2));
}
function excessKurtosis(returns) {
  return (0, import_nanuquant_ts.kurtosis)(returns);
}
function rollingKurtosis(returns, window) {
  const result = [];
  for (let i = 0; i < returns.length; i++) {
    if (i < window - 1) {
      result.push(NaN);
    } else {
      const slice = returns.slice(i - window + 1, i + 1);
      try {
        result.push((0, import_nanuquant_ts.kurtosis)(slice));
      } catch {
        result.push(NaN);
      }
    }
  }
  return result;
}

// src/grade.ts
var PERCENTILE_HISTORY_DAYS = 504;
var MIN_HISTORY_DAYS = 11;
var SEVERITY_PCTILE = { mild: 0.6, moderate: 0.75, severe: 0.9 };
function severityFromPercentile(pctile) {
  if (pctile >= SEVERITY_PCTILE.severe) return "severe";
  if (pctile >= SEVERITY_PCTILE.moderate) return "moderate";
  if (pctile >= SEVERITY_PCTILE.mild) return "mild";
  return "off";
}
function gradeAt(readings, i) {
  const today = readings[i];
  const prior = readings.slice(Math.max(0, i - PERCENTILE_HISTORY_DAYS), i).map((r) => r.score);
  const percentile = prior.length >= MIN_HISTORY_DAYS ? percentileRank(today.score, prior) : 0;
  if (today.override) return { severity: "severe", percentile };
  return { severity: today.active ? severityFromPercentile(percentile) : "off", percentile };
}

// src/detectors.ts
function assertAligned(data, days) {
  for (const name of ["spy", "qqq", "tlt", "vt", "tip", "gld", "dbc", "m2"]) {
    const series = data[name];
    if (name === "m2" && !series) continue;
    const required = ["spy", "qqq", "tlt"].includes(name) ? ["prices", "opens", "returns"] : name === "m2" ? ["values", "yoyGrowth"] : ["prices", "returns"];
    for (const field of required) {
      const expected = field === "returns" ? Math.max(0, days - 1) : days;
      const actual = series?.[field]?.length;
      if (actual !== expected)
        throw new RangeError(`Expected ${expected} entries in ${name}.${field}, got ${actual ?? "none"}`);
    }
  }
}
function truncateData(data, daysBack) {
  if (daysBack <= 0) return data;
  const s = (arr) => arr.slice(0, -daysBack);
  return {
    spy: { prices: s(data.spy.prices), opens: s(data.spy.opens), returns: s(data.spy.returns) },
    qqq: { prices: s(data.qqq.prices), opens: s(data.qqq.opens), returns: s(data.qqq.returns) },
    tlt: { prices: s(data.tlt.prices), opens: s(data.tlt.opens), returns: s(data.tlt.returns) },
    vt: { prices: s(data.vt.prices), returns: s(data.vt.returns) },
    tip: { prices: s(data.tip.prices), returns: s(data.tip.returns) },
    gld: { prices: s(data.gld.prices), returns: s(data.gld.returns) },
    dbc: { prices: s(data.dbc.prices), returns: s(data.dbc.returns) },
    ...data.m2 ? { m2: { values: s(data.m2.values), yoyGrowth: s(data.m2.yoyGrowth) } } : {}
  };
}
function unavailable() {
  return { active: false, score: 0, signals: {}, unavailable: true };
}
function detectCrisis(data) {
  const spyPrices = data.spy.prices;
  const vtPrices = data.vt?.prices ?? [];
  const spyReturns = data.spy.returns;
  const tltReturns = data.tlt.returns;
  if (spyPrices.length < 10 || spyReturns.length < 10) return unavailable();
  const lookback = Math.min(spyPrices.length, 252);
  const recentPrices = spyPrices.slice(-lookback);
  const spyHigh252 = Math.max(...recentPrices);
  const spyLast = spyPrices[spyPrices.length - 1];
  const spyDrawdown = (spyLast - spyHigh252) / spyHigh252;
  const ddScore = clamp(-spyDrawdown / 0.2, 0, 1);
  let globalConfirm = 0;
  const vtLast = vtPrices.length > 0 ? vtPrices[vtPrices.length - 1] : NaN;
  const vtHasData = vtPrices.length >= 10 && !isNaN(vtLast) && vtLast > 0;
  if (vtHasData) {
    const vtLookback = Math.min(vtPrices.length, 252);
    const recentVt = vtPrices.slice(-vtLookback).filter((p) => !isNaN(p) && p > 0);
    if (recentVt.length >= 10) {
      const vtHigh252 = Math.max(...recentVt);
      const vtDrawdown = (vtLast - vtHigh252) / vtHigh252;
      globalConfirm = clamp(-vtDrawdown / 0.2, 0, 1);
    }
  }
  let corrCrisis = 0;
  let spyTltCorr21 = 0;
  if (spyReturns.length >= 21 && tltReturns.length >= 21) {
    const minLen = Math.min(spyReturns.length, tltReturns.length);
    const spyR = spyReturns.slice(-minLen);
    const tltR = tltReturns.slice(-minLen);
    const rollCorr = (0, import_nanuquant_ts2.rollingCorrelation)(spyR, tltR, 21);
    for (let i = rollCorr.length - 1; i >= 0; i--) {
      if (!isNaN(rollCorr[i])) {
        spyTltCorr21 = rollCorr[i];
        break;
      }
    }
    corrCrisis = clamp(spyTltCorr21 / 0.5, 0, 1);
  }
  const recent21 = spyReturns.slice(-21);
  const extremeDays = recent21.filter((r) => r < -0.02).length;
  const tailScore = clamp(extremeDays / 4, 0, 1);
  let crisisScore;
  if (vtHasData) {
    crisisScore = ddScore * 0.35 + globalConfirm * 0.2 + corrCrisis * 0.25 + tailScore * 0.2;
  } else {
    const w = 0.35 + 0.25 + 0.2;
    crisisScore = ddScore * (0.35 / w) + corrCrisis * (0.25 / w) + tailScore * (0.2 / w);
  }
  const signals = {
    spyDrawdown,
    ddScore,
    globalConfirm,
    spyTltCorr21,
    corrCrisis,
    extremeDays,
    tailScore,
    crisisScore
  };
  if (Object.values(signals).some((v) => isNaN(v))) {
    return unavailable();
  }
  const override = spyDrawdown < -0.15 && spyTltCorr21 > 0.3 || spyDrawdown < -0.3;
  const recentPrices5d = spyPrices.slice(-6);
  const velocity5d = recentPrices5d.length >= 6 ? (recentPrices5d[recentPrices5d.length - 1] - recentPrices5d[0]) / recentPrices5d[0] : 0;
  const hasVelocity = velocity5d < -0.05;
  signals.velocity5d = velocity5d;
  const hasDrawdown = spyDrawdown < -0.15;
  const hasModerateDrawdown = spyDrawdown < -0.08;
  const hasConcentratedSelling = tailScore >= 0.75;
  const hasIntenseConcentratedSelling = tailScore >= 1;
  const gateActive = hasDrawdown && hasConcentratedSelling || hasVelocity && hasIntenseConcentratedSelling && hasModerateDrawdown;
  return {
    active: gateActive,
    score: crisisScore,
    signals,
    override
  };
}
function detectVolatile(data) {
  const spyReturns = data.spy.returns;
  if (spyReturns.length < 21) return unavailable();
  const recent21 = spyReturns.slice(-21);
  const vol21 = (0, import_nanuquant_ts2.std)(recent21, 1) * Math.sqrt(252);
  const volHistory = (0, import_nanuquant_ts2.rollingVolatility)(spyReturns, {
    rollingPeriod: 21,
    periodsPerYear: 252
  });
  const volPercentile = percentileRank(vol21, volHistory);
  const signals = { vol21, volPercentile };
  if (isNaN(vol21) || isNaN(volPercentile)) return unavailable();
  const gateActive = vol21 >= 0.2;
  return {
    active: gateActive,
    score: volPercentile,
    signals
  };
}
function detectTrendDrawdown(data) {
  const spyPrices = data.spy.prices;
  if (spyPrices.length < 50) return unavailable();
  const sma50 = SMA(spyPrices, 50);
  const sma200 = spyPrices.length >= 200 ? SMA(spyPrices, 200) : [];
  const lastSma50 = sma50[sma50.length - 1];
  const lastSma200 = sma200.length > 0 ? sma200[sma200.length - 1] : NaN;
  if (isNaN(lastSma50)) return unavailable();
  const hasSma200 = !isNaN(lastSma200) && lastSma200 > 0;
  const maCrossover = hasSma200 ? lastSma50 / lastSma200 : 1;
  const crossScore = hasSma200 ? clamp((1 - maCrossover) / 0.05, 0, 1) : 0;
  const lookback = Math.min(spyPrices.length, 252);
  const recentPrices = spyPrices.slice(-lookback);
  const peak252 = Math.max(...recentPrices);
  const current = spyPrices[spyPrices.length - 1];
  const drawdownDepth = peak252 > 0 ? Math.max(0, (peak252 - current) / peak252) : 0;
  const ddScore = clamp(drawdownDepth / 0.2, 0, 1);
  let peakIndex = 0;
  for (let i = 0; i < recentPrices.length; i++) {
    if (recentPrices[i] >= peak252) peakIndex = i;
  }
  const drawdownDuration = recentPrices.length - 1 - peakIndex;
  const durationScore = clamp(drawdownDuration / 63, 0, 1);
  const belowBoth = current < lastSma50 && (!hasSma200 || current < lastSma200) ? 1 : 0;
  const trendScore = crossScore * 0.2 + ddScore * 0.4 + durationScore * 0.15 + belowBoth * 0.25;
  const signals = {
    maCrossover,
    crossScore,
    drawdownDepth,
    ddScore,
    drawdownDuration,
    durationScore,
    belowBoth,
    trendScore
  };
  if (Object.values(signals).some((v) => isNaN(v))) return unavailable();
  const gateActive = drawdownDepth >= 0.1;
  return {
    active: gateActive,
    score: trendScore,
    signals
  };
}
function detectChoppy(data) {
  const spyPrices = data.spy.prices;
  const spyReturns = data.spy.returns;
  if (spyPrices.length < 63 || spyReturns.length < 63) return unavailable();
  const sma50 = SMA(spyPrices, 50);
  const sma50Recent = sma50.slice(-21).filter((v) => !isNaN(v));
  let smaFlatness = 0;
  if (sma50Recent.length >= 2) {
    const sma50Returns = dailyReturns(sma50Recent);
    const smaSlope = sma50Returns.reduce((a, b) => a + b, 0) / sma50Returns.length;
    smaFlatness = 1 - Math.min(Math.abs(smaSlope) / 2e-3, 1);
  }
  const crossCount = countCrossovers(spyPrices, sma50, 42);
  const crossScore = Math.min(crossCount / 8, 1);
  let meanRevScore = 0;
  let vrMin = 1;
  if (spyReturns.length >= 63) {
    const recent63 = spyReturns.slice(-63);
    const var1 = variance(recent63);
    if (var1 > 0) {
      for (const q of [2, 5, 10]) {
        const qReturns = [];
        for (let i = q - 1; i < recent63.length; i++) {
          let cum = 0;
          for (let j = i - q + 1; j <= i; j++) cum += recent63[j];
          qReturns.push(cum);
        }
        const vr = variance(qReturns) / (q * var1);
        if (vr < vrMin) vrMin = vr;
      }
      meanRevScore = clamp((1 - vrMin) / 0.5, 0, 1);
    }
  }
  const recent63Returns = spyReturns.slice(-63);
  const avgStreak = averageStreakLength(recent63Returns);
  const streakScore = 1 - Math.min((avgStreak - 1) / 3, 1);
  const spyVol21 = (0, import_nanuquant_ts2.std)(spyReturns.slice(-21), 1) * Math.sqrt(252);
  const netReturn63 = (0, import_nanuquant_ts2.comp)(recent63Returns);
  const chopScore = smaFlatness * 0.15 + crossScore * 0.15 + meanRevScore * 0.35 + streakScore * 0.35;
  const signals = {
    smaFlatness,
    crossCount,
    crossScore,
    vrMin,
    meanRevScore,
    avgStreak,
    streakScore,
    spyVol21,
    netReturn63,
    chopScore
  };
  if (Object.values(signals).some((v) => isNaN(v))) return unavailable();
  const isVolatile = spyVol21 >= 0.3;
  const isDirectional = Math.abs(netReturn63) > 0.08;
  const gateActive = vrMin < 0.85 && crossCount >= 2 && !isVolatile && !isDirectional;
  return {
    active: gateActive,
    score: chopScore,
    signals
  };
}
function detectInflationary(data) {
  const tipPrices = data.tip?.prices ?? [];
  const tltPrices = data.tlt.prices;
  const gldPrices = data.gld?.prices ?? [];
  const dbcPrices = data.dbc?.prices ?? [];
  if (tipPrices.length < 64 || tltPrices.length < 64 || gldPrices.length < 64 || dbcPrices.length < 64) return unavailable();
  const tipLast = tipPrices[tipPrices.length - 1];
  const tltLast = tltPrices[tltPrices.length - 1];
  const gldLast = gldPrices[gldPrices.length - 1];
  const dbcLast = dbcPrices[dbcPrices.length - 1];
  if (!tipLast || !tltLast || !gldLast || !dbcLast) return unavailable();
  if (isNaN(tipLast) || isNaN(tltLast) || isNaN(gldLast) || isNaN(dbcLast)) return unavailable();
  const tipTltLast = tipLast / tltLast;
  const idx63 = tipPrices.length - 64;
  const tipTlt63Ago = tipPrices[idx63] / tltPrices[idx63];
  if (!tipTlt63Ago || isNaN(tipTlt63Ago) || tipTlt63Ago === 0) return unavailable();
  const tipTltRatio63 = tipTltLast / tipTlt63Ago - 1;
  const tipTltScore = clamp(tipTltRatio63 / 0.05, 0, 1);
  const dbcReturns = dailyReturns(dbcPrices);
  const dbcHasValidData = dbcPrices.slice(-64).every((p) => p > 0 && !isNaN(p));
  const dbcReturn63 = dbcHasValidData ? (0, import_nanuquant_ts2.comp)(dbcReturns.slice(-63)) : NaN;
  const dbcScore = dbcHasValidData && !isNaN(dbcReturn63) ? clamp(dbcReturn63 / 0.1, 0, 1) : 0;
  const gldReturns = dailyReturns(gldPrices);
  const gldRecent63 = gldReturns.slice(-63);
  const gldReturn63 = (0, import_nanuquant_ts2.comp)(gldRecent63);
  const gldScore = clamp(gldReturn63 / 0.1, 0, 1);
  const tltReturns = dailyReturns(tltPrices);
  const tltRecent63 = tltReturns.slice(-63);
  const tltReturn63 = (0, import_nanuquant_ts2.comp)(tltRecent63);
  const tltWeakScore = clamp(-tltReturn63 / 0.08, 0, 1);
  const inflationScore = tipTltScore * 0.35 + dbcScore * 0.25 + gldScore * 0.2 + tltWeakScore * 0.2;
  const signals = {
    tipTltRatio63,
    tipTltScore,
    dbcReturn63: isNaN(dbcReturn63) ? 0 : dbcReturn63,
    dbcScore,
    gldReturn63,
    gldScore,
    tltReturn63,
    tltWeakScore,
    inflationScore
  };
  if (Object.values(signals).some((v) => isNaN(v))) return unavailable();
  const breakevensRising = tipTltRatio63 > 0.02;
  const bondsWeak = tltReturn63 < -0.02;
  const dbcStrong = dbcHasValidData && !isNaN(dbcReturn63) && dbcReturn63 > 0.03;
  const gldStrong = gldReturn63 > 0.04;
  const realAssetConfirmation = dbcStrong && gldStrong;
  const gateActive = breakevensRising && (bondsWeak || realAssetConfirmation);
  return {
    active: gateActive,
    score: inflationScore,
    signals
  };
}
function detectQE(data) {
  const spyReturns = data.spy.returns;
  const tltReturns = data.tlt.returns;
  const spyPrices = data.spy.prices;
  if (spyReturns.length < 63 || tltReturns.length < 63 || spyPrices.length < 50) return unavailable();
  const spyReturn63 = (0, import_nanuquant_ts2.comp)(spyReturns.slice(-63));
  const equityMomentum = clamp(spyReturn63 / 0.1, 0, 1);
  const tltReturn63 = (0, import_nanuquant_ts2.comp)(tltReturns.slice(-63));
  const bondStrength = clamp((tltReturn63 + 0.05) / 0.1, 0, 1);
  let spyTltCorr21 = 0;
  const minLen = Math.min(spyReturns.length, tltReturns.length);
  if (minLen >= 21) {
    const spyR = spyReturns.slice(-minLen);
    const tltR = tltReturns.slice(-minLen);
    const rollCorr = (0, import_nanuquant_ts2.rollingCorrelation)(spyR, tltR, 21);
    for (let i = rollCorr.length - 1; i >= 0; i--) {
      if (!isNaN(rollCorr[i])) {
        spyTltCorr21 = rollCorr[i];
        break;
      }
    }
  }
  const decorrelation = clamp(-spyTltCorr21, 0, 1);
  const vol21 = (0, import_nanuquant_ts2.std)(spyReturns.slice(-21), 1) * Math.sqrt(252);
  const sma50 = SMA(spyPrices, 50);
  const lastSma50 = sma50[sma50.length - 1];
  const spyAboveSma = !isNaN(lastSma50) && spyPrices[spyPrices.length - 1] > lastSma50;
  const meltUpScore = spyAboveSma ? clamp((0.12 - vol21) / 0.07, 0, 1) : 0;
  const m2 = data.m2;
  const hasM2 = m2 && m2.yoyGrowth.length > 0;
  const m2YoY = hasM2 ? m2.yoyGrowth[m2.yoyGrowth.length - 1] : NaN;
  const m2GrowthScore = hasM2 && !isNaN(m2YoY) ? clamp(m2YoY / 0.15, 0, 1) : NaN;
  let qeScore;
  if (!isNaN(m2GrowthScore)) {
    qeScore = equityMomentum * 0.25 + bondStrength * 0.15 + decorrelation * 0.2 + meltUpScore * 0.15 + m2GrowthScore * 0.25;
  } else {
    qeScore = equityMomentum * 0.3 + bondStrength * 0.25 + decorrelation * 0.25 + meltUpScore * 0.2;
  }
  const signals = {
    spyReturn63,
    equityMomentum,
    tltReturn63,
    bondStrength,
    spyTltCorr21,
    decorrelation,
    vol21,
    meltUpScore,
    m2YoY: isNaN(m2YoY) ? 0 : m2YoY,
    m2GrowthScore: isNaN(m2GrowthScore) ? 0 : m2GrowthScore,
    qeScore
  };
  if (isNaN(qeScore)) return unavailable();
  const hasStrongMomentum = spyReturn63 > 0.03;
  const hasM2Expansion = Boolean(hasM2) && !isNaN(m2YoY) && m2YoY > 0.05;
  const hasEasyConditions = meltUpScore > 0.15 || decorrelation > 0.3;
  const gateActive = (hasStrongMomentum || hasM2Expansion) && spyAboveSma && hasEasyConditions;
  return {
    active: gateActive,
    score: qeScore,
    signals
  };
}
function detectNewsDriven(data) {
  const spyPrices = data.spy.prices;
  const spyOpens = data.spy.opens;
  const spyReturns = data.spy.returns;
  const qqqPrices = data.qqq.prices;
  const qqqOpens = data.qqq.opens;
  const qqqReturns = data.qqq.returns;
  if (spyPrices.length < 42 || spyOpens.length < 42) return unavailable();
  if (spyReturns.length < 42) return unavailable();
  const dailyVol = spyReturns.length >= 21 ? (0, import_nanuquant_ts2.std)(spyReturns.slice(-21), 1) : 7e-3;
  const LARGE_GAP = Math.max(0.015, dailyVol * 1.5);
  const lookback = 21;
  const start = spyPrices.length - lookback;
  let spyLargeGaps = 0;
  let qqqLargeGaps = 0;
  let maxGap = 0;
  for (let i = start; i < spyPrices.length; i++) {
    if (i < 1) continue;
    const spyGap = Math.abs(spyOpens[i] - spyPrices[i - 1]) / spyPrices[i - 1];
    if (!isNaN(spyGap)) {
      if (spyGap > LARGE_GAP) spyLargeGaps++;
      if (spyGap > maxGap) maxGap = spyGap;
    }
    if (qqqPrices.length > i && qqqOpens.length > i) {
      const qqqGap = Math.abs(qqqOpens[i] - qqqPrices[i - 1]) / qqqPrices[i - 1];
      if (!isNaN(qqqGap)) {
        if (qqqGap > LARGE_GAP) qqqLargeGaps++;
        if (qqqGap > maxGap) maxGap = qqqGap;
      }
    }
  }
  const avgLargeGaps = (spyLargeGaps + qqqLargeGaps) / 2;
  const gapFreqScore = clamp(avgLargeGaps / 6, 0, 1);
  const recentSpyReturns = spyReturns.slice(-lookback);
  const recentQqqReturns = qqqReturns.slice(-lookback);
  const spyOutliers = recentSpyReturns.filter((r) => Math.abs(r) > 0.015).length;
  const qqqOutliers = recentQqqReturns.filter((r) => Math.abs(r) > 0.015).length;
  const avgOutliers = (spyOutliers + qqqOutliers) / 2;
  const outlierScore = clamp(avgOutliers / 7, 0, 1);
  const recent42 = spyReturns.slice(-42);
  let kurt = 0;
  if (recent42.length >= 20) {
    try {
      kurt = excessKurtosis(recent42);
    } catch {
    }
  }
  const kurtScore = clamp(kurt / 5, 0, 1);
  const newsScore = gapFreqScore * 0.35 + outlierScore * 0.4 + kurtScore * 0.25;
  const signals = {
    spyLargeGaps,
    qqqLargeGaps,
    avgLargeGaps,
    gapFreqScore,
    maxGap,
    spyOutliers,
    qqqOutliers,
    avgOutliers,
    outlierScore,
    kurtosis: kurt,
    kurtScore,
    newsScore
  };
  if (Object.values(signals).some((v) => isNaN(v))) return unavailable();
  const gateActive = avgOutliers >= 7 && avgLargeGaps >= 5;
  return {
    active: gateActive,
    score: newsScore,
    signals
  };
}
var DETECTORS = {
  volatile: detectVolatile,
  trendDrawdown: detectTrendDrawdown,
  choppy: detectChoppy,
  inflationary: detectInflationary,
  qe: detectQE,
  crisis: detectCrisis,
  newsDriven: detectNewsDriven
};
function detectAllRegimesRaw(data) {
  const results = {};
  for (const rt of REGIME_TYPES) {
    results[rt] = DETECTORS[rt](data);
  }
  return results;
}
function gradeLastDays(data, count) {
  const read = Math.max(count, Math.min(data.spy.prices.length, count + PERCENTILE_HISTORY_DAYS));
  const readings = Array.from({ length: read }, (_, i) => detectAllRegimesRaw(truncateData(data, read - 1 - i)));
  const byRegime = REGIME_TYPES.map((rt) => ({ rt, days: readings.map((day) => day[rt]) }));
  return Array.from({ length: count }, (_, k) => {
    const i = read - count + k;
    const results = {};
    for (const { rt, days } of byRegime) {
      const today = days[i];
      const { severity, percentile } = gradeAt(days, i);
      results[rt] = {
        active: severity !== "off",
        severity,
        score: percentile,
        signals: { ...today.signals, rawScore: today.score, percentile },
        ...today.unavailable ? { unavailable: true } : {}
      };
    }
    return results;
  });
}
function detectAllRegimes(data) {
  assertAligned(data, data.spy.prices.length);
  return gradeLastDays(data, 1)[0];
}

// src/confirmation.ts
function confirmSeverities(regimeType, proposed) {
  const { activateDays, deactivateDays } = CONFIRMATION_RULES[regimeType];
  let confirmed = "off";
  let run = 0;
  return proposed.map((severity, i) => {
    run = severity === proposed[i - 1] ? run + 1 : 1;
    const needed = severity === "off" ? deactivateDays : confirmed === "off" ? activateDays : 1;
    if (run >= needed) confirmed = severity;
    return confirmed;
  });
}

// src/classify.ts
function classifyRegimeSeries(input) {
  assertAligned(input, input.dates.length);
  const days = gradeLastDays(input, input.dates.length);
  for (const rt of REGIME_TYPES) {
    confirmSeverities(rt, days.map((day) => day[rt].severity)).forEach((severity, i) => {
      days[i][rt] = { ...days[i][rt], active: severity !== "off", severity };
    });
  }
  return days;
}
function segmentReturnsByRegime(regimeSeries, symphonyReturns) {
  const result = {};
  for (const rt of REGIME_TYPES) {
    result[rt] = { onReturns: [], offReturns: [] };
  }
  const len = Math.min(regimeSeries.length, symphonyReturns.length);
  for (let i = 0; i < len; i++) {
    for (const rt of REGIME_TYPES) {
      if (regimeSeries[i][rt].active) {
        result[rt].onReturns.push(symphonyReturns[i]);
      } else {
        result[rt].offReturns.push(symphonyReturns[i]);
      }
    }
  }
  return result;
}

// src/markov.ts
function predict(m, p) {
  return p * m.p11 + (1 - p) * (1 - m.p00);
}
function update(m, prior, x) {
  const logOdds = Math.log(prior / (1 - prior)) + 0.5 * (Math.log(m.v0 / m.v1) + x * x * (1 / m.v0 - 1 / m.v1));
  return 1 / (1 + Math.exp(-logOdds));
}
function filter(m, sample) {
  const post = [];
  for (const x of sample) {
    const prior = post.length ? predict(m, post[post.length - 1]) : 0.5;
    post.push(update(m, prior, x));
  }
  return post;
}
function fit(sample) {
  const n = sample.length;
  const scale = sample.reduce((a, x) => a + x * x, 0) / n;
  if (!(scale > 0)) return null;
  let m = { v0: scale / 2, v1: scale * 2, p00: 0.95, p11: 0.95 };
  const bound = (p) => Math.min(0.999, Math.max(1e-3, p));
  for (let step = 0; step < 40; step++) {
    const post = filter(m, sample);
    let gamma = post[n - 1];
    let w1 = 0, ss0 = 0, ss1 = 0, stay0 = 0, stay1 = 0;
    for (let i = n - 1; i >= 0; i--) {
      const sq = sample[i] ** 2;
      ss0 += (1 - gamma) * sq;
      ss1 += gamma * sq;
      w1 += gamma;
      if (i === 0) break;
      const p = post[i - 1];
      const prior = predict(m, p);
      const both1 = gamma * p * m.p11 / prior;
      const both0 = (1 - gamma) * (1 - p) * m.p00 / (1 - prior);
      stay1 += both1;
      stay0 += both0;
      gamma = both1 + (1 - gamma) * p * (1 - m.p11) / (1 - prior);
    }
    const outgoing1 = w1 - post[n - 1];
    const outgoing0 = n - 1 - outgoing1;
    if (Math.min(outgoing0, outgoing1) < 1e-8) return null;
    const next = {
      v0: Math.max(scale * 1e-6, ss0 / (n - w1)),
      v1: Math.max(scale * 1e-6, ss1 / w1),
      p00: bound(stay0 / outgoing0),
      p11: bound(stay1 / outgoing1)
    };
    const change = Math.max(
      Math.abs(next.p00 - m.p00),
      Math.abs(next.p11 - m.p11),
      Math.abs(next.v0 - m.v0) / scale,
      Math.abs(next.v1 - m.v1) / scale
    );
    m = next;
    if (change < 1e-7) break;
  }
  return Math.abs(m.v1 - m.v0) < scale * 1e-6 ? null : m;
}
function filteredHighVolatility(returns) {
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite log returns");
  const out = Array(returns.length).fill(null);
  let model = null;
  let p = 0.5;
  for (let i = 504; i < returns.length; i++) {
    if ((i - 504) % 63 === 0) {
      const training = returns.slice(i - 504, i);
      model = fit(training);
      if (model) p = filter(model, training)[503];
    }
    if (!model) continue;
    p = update(model, predict(model, p), returns[i]);
    out[i] = model.v1 > model.v0 ? p : 1 - p;
  }
  return out;
}

// src/measurements.ts
function average(x) {
  return x.reduce((a, b) => a + b, 0) / x.length;
}
function centered(x) {
  const mean2 = average(x);
  return x.map((v) => v - mean2);
}
function isConstant(x, d) {
  const squares = (v) => v.reduce((a, b) => a + b * b, 0);
  return squares(d) <= 1e-20 * squares(x);
}
function varianceRatio(returns, q) {
  const n = returns.length;
  if (!Number.isInteger(q) || q < 2 || q >= n) throw new RangeError("Require 2 <= q < sample size");
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite returns");
  const d = centered(returns);
  if (isConstant(returns, d)) return null;
  const ss = d.reduce((a, v) => a + v * v, 0);
  let window = 0, overlapping = 0;
  for (let i = 0; i < n; i++) {
    window += d[i];
    if (i >= q) window -= d[i - q];
    if (i >= q - 1) overlapping += window * window;
  }
  const m = q * (n - q + 1) * (1 - q / n);
  const ratio = overlapping / m / (ss / (n - 1));
  let variance2 = 0;
  for (let j = 1; j < q; j++) {
    let products = 0;
    for (let i = j; i < n; i++) products += (d[i] * d[i - j]) ** 2;
    variance2 += (2 * (1 - j / q)) ** 2 * products / (ss * ss);
  }
  return { ratio, robustZ: variance2 > 0 ? (ratio - 1) / Math.sqrt(variance2) : null };
}
function modifiedRescaledRange(returns, lag) {
  const n = returns.length;
  if (n < 2 || !Number.isInteger(lag) || lag < 0 || lag >= n)
    throw new RangeError("Require n >= 2 and 0 <= lag < n");
  if (!returns.every(Number.isFinite)) throw new RangeError("Expected finite returns");
  const d = centered(returns);
  if (isConstant(returns, d)) return null;
  let sum = 0, low = 0, high = 0;
  for (const v of d) {
    sum += v;
    low = Math.min(sum, low);
    high = Math.max(sum, high);
  }
  let scaled = 0;
  for (let j = 0; j <= lag; j++) {
    let cross = 0;
    for (let i = j; i < n; i++) cross += d[i] * d[i - j];
    scaled += j === 0 ? cross : 2 * (1 - j / (lag + 1)) * cross;
  }
  return scaled > 0 ? (high - low) / Math.sqrt(scaled) : null;
}
function financialTurbulence(x, y) {
  return turbulenceComponents(x, y).turbulence;
}
function turbulenceComponents(x, y) {
  if (x.length !== y.length || x.length < 4 || !x.every(Number.isFinite) || !y.every(Number.isFinite))
    throw new RangeError("Expected two matching finite series with at least three prior observations");
  const n = x.length - 1;
  const mx = average(x.slice(0, n)), my = average(y.slice(0, n));
  let a = 0, b = 0, c = 0;
  for (let i = 0; i < n; i++) {
    const u = x[i] - mx, v = y[i] - my;
    a += u * u;
    b += u * v;
    c += v * v;
  }
  const det = a * c - b * b;
  const dx = x[n] - mx, dy = y[n] - my;
  const magnitudeSurprise = a > 0 && c > 0 ? (n - 1) * (dx * dx / a + dy * dy / c) / 2 : null;
  const turbulence = det <= 1e-12 * a * c ? null : (n - 1) * (c * dx * dx - 2 * b * dx * dy + a * dy * dy) / det;
  const correlationSurprise = turbulence !== null && magnitudeSurprise !== null && magnitudeSurprise > 0 ? turbulence / (2 * magnitudeSurprise) : null;
  return { turbulence, magnitudeSurprise, correlationSurprise };
}
function impliedVolatilitySeries(levels) {
  let run = 0;
  return levels.map((x, i) => {
    if (x !== null && (!Number.isFinite(x) || x <= 0))
      throw new RangeError("Expected positive implied volatility");
    run = x !== null && x > 34.22 ? run + 1 : 0;
    const prior = levels.slice(Math.max(0, i - 504), i);
    const ready = x !== null && prior.length === 504 && prior.every((v) => v !== null);
    const rank = ready ? prior.filter((v) => v !== null && v < x).length / 504 : null;
    return {
      vix: x,
      vixRank504: rank,
      vixRecord504: rank === null ? null : Number(rank === 1),
      vixRunAbove3422: x === null ? null : run
    };
  });
}
function logReturns(prices, length) {
  if (prices.length !== length || !prices.every((v) => Number.isFinite(v) && v > 0))
    throw new RangeError("Expected one positive close per date");
  return prices.slice(1).map((p, i) => Math.log(p / prices[i]));
}
function measureRegimeSeries(input) {
  const { dates, spy, tlt } = input;
  if (!dates.every(
    (d, i) => /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0, 10) === d && (!i || d > dates[i - 1])
  ))
    throw new RangeError("Expected unique increasing ISO dates");
  const x = logReturns(spy.prices, dates.length);
  const y = logReturns(tlt.prices, dates.length);
  const filtered = filteredHighVolatility(x);
  const implied = impliedVolatilitySeries(dates.map((d) => input.vix?.[d] ?? null));
  return dates.map((date, i) => {
    const r = x.slice(Math.max(i - 252, 0), i);
    const vr = (q) => i >= 252 ? varianceRatio(r, q) : null;
    const short = vr(2), week = vr(5), fortnight = vr(10);
    const meanSquare = (w, down = false) => i < w ? null : average(r.slice(-w).map((v) => down && v > 0 ? 0 : v * v));
    const price = spy.prices[i];
    const ma = i >= 199 ? average(spy.prices.slice(i - 199, i + 1)) : null;
    const be = input.breakeven10y?.[date] ?? null;
    const prev = i >= 63 ? input.breakeven10y?.[dates[i - 63]] : void 0;
    if (be !== null && !Number.isFinite(be)) throw new RangeError("Expected finite breakeven rate");
    return {
      date,
      ...implied[i],
      meanSquare1: meanSquare(1),
      meanSquare5: meanSquare(5),
      meanSquare22: meanSquare(22),
      downsideMeanSquare22: meanSquare(22, true),
      highVolProbability: filtered[i - 1] ?? null,
      vr2: short?.ratio ?? null,
      vr5: week?.ratio ?? null,
      vr10: fortnight?.ratio ?? null,
      vr2Z: short?.robustZ ?? null,
      vr5Z: week?.robustZ ?? null,
      vr10Z: fortnight?.robustZ ?? null,
      modifiedRange: i >= 252 ? modifiedRescaledRange(r, 5) : null,
      maGap200: ma === null ? null : price / ma - 1,
      logReturn252: i >= 252 ? Math.log(price / spy.prices[i - 252]) : null,
      ...i >= 253 ? turbulenceComponents(x.slice(i - 253, i), y.slice(i - 253, i)) : { turbulence: null, magnitudeSurprise: null, correlationSurprise: null },
      breakeven10y: be,
      breakevenChange63: be !== null && prev != null ? be - prev : null
    };
  });
}

// src/states.ts
var STATE_RULES = {
  meanSquare1: ["upperTail", 0.8],
  meanSquare5: ["upperTail", 0.8],
  meanSquare22: ["upperTail", 0.8],
  downsideMeanSquare22: ["upperTail", 0.8],
  highVolProbability: ["gte", 0.5],
  vr2: ["lt", 1],
  vr5: ["lt", 1],
  vr10: ["lt", 1],
  vr2Z: ["lte", -1.96],
  vr5Z: ["lte", -1.96],
  vr10Z: ["lte", -1.96],
  modifiedRange: ["lowerTail", 0.8],
  maGap200: ["lt", 0],
  logReturn252: ["lt", 0],
  turbulence: ["upperTail", 0.8],
  magnitudeSurprise: ["upperTail", 0.8],
  correlationSurprise: ["gt", 1],
  vix: ["gt", 30],
  vixRank504: ["gte", 0.8],
  vixRecord504: ["gt", 0],
  vixRunAbove3422: ["gte", 21],
  breakeven10y: ["gt", 2.5],
  breakevenChange63: ["gt", 0]
};
function testReading(rows, i, field) {
  const x = rows[i][field];
  if (x === null || !Number.isFinite(x)) return null;
  const [op, threshold] = STATE_RULES[field];
  switch (op) {
    case "gt":
      return x > threshold;
    case "gte":
      return x >= threshold;
    case "lt":
      return x < threshold;
    case "lte":
      return x <= threshold;
    case "upperTail":
    case "lowerTail": {
      if (i < 252) return null;
      let count = 0;
      for (let j = i - 252; j < i; j++) {
        const earlier = rows[j][field];
        if (earlier === null || !Number.isFinite(earlier)) return null;
        if (op === "upperTail" ? x > earlier : x < earlier) count++;
      }
      return count / 252 >= threshold;
    }
  }
}
function regimeStateSeries(rows, confirmed) {
  if (confirmed && confirmed.length !== rows.length)
    throw new RangeError("Mismatched classification length");
  const fields = Object.keys(STATE_RULES);
  let previous = {};
  return rows.map(({ date }, i) => {
    if (i && date <= rows[i - 1].date) throw new RangeError("Expected increasing measurement dates");
    const ages = {};
    function set(name, on) {
      ages[name] = on === null ? null : on ? (previous[name] ?? 0) + 1 : 0;
    }
    for (const name of REGIME_TYPES) {
      const flag = confirmed?.[i]?.[name];
      set(name, !flag || flag.unavailable ? null : flag.active);
    }
    for (const field of fields) set(field, testReading(rows, i, field));
    previous = ages;
    return { date, ages };
  });
}

// src/profile.ts
var import_nanuquant_ts3 = require("nanuquant-ts");
var REGIME_LABELS = Object.freeze({
  volatile: "Elevated SPY volatility",
  trendDrawdown: "Sustained SPY drawdown",
  choppy: "Range-bound reversals",
  inflationary: "TIP strength relative to TLT",
  qe: "SPY above trend with low volatility or negative bond correlation",
  crisis: "Equity selloff stress",
  newsDriven: "Frequent gaps and outsized moves"
});
function describeMarket(data) {
  const n = data.dates.length;
  if (n < 757) throw new RangeError("Expected at least 757 closes for confirmed labels");
  for (const key of ["spy", "qqq", "tlt", "vt", "tip", "gld", "dbc"]) {
    const asset = data[key];
    if (asset.prices.length !== n || asset.returns.length !== n - 1 || !Number.isFinite(asset.prices[n - 1]) || asset.prices[n - 1] <= 0)
      throw new RangeError(`Misaligned or missing ${key} closes`);
  }
  for (const key of ["spy", "qqq"]) {
    const opens = data[key].opens;
    if (opens.length !== n || !opens.slice(-21).every((x) => Number.isFinite(x) && x > 0))
      throw new RangeError(`Missing recent ${key} opens`);
  }
  if (data.m2 && (data.m2.yoyGrowth.length !== n || !Number.isFinite(data.m2.yoyGrowth[n - 1])))
    throw new RangeError("Missing latest M2 growth");
  const measurements = measureRegimeSeries(data);
  const confirmed = classifyRegimeSeries(data);
  const latest = regimeStateSeries(measurements, confirmed)[n - 1];
  return {
    date: latest.date,
    version: REGIME_DETECTOR_VERSION,
    usesM2: Boolean(data.m2),
    labels: REGIME_LABELS,
    flags: confirmed[n - 1],
    ages: latest.ages,
    measurements: measurements[n - 1]
  };
}
var defaultMath = { downsideDeviation: import_nanuquant_ts3.downsideDeviation, maxDrawdown: import_nanuquant_ts3.maxDrawdown, std: import_nanuquant_ts3.std };
function measureStrategyRisk(nav, math = defaultMath) {
  if (nav.length < 3 || !nav.every((x) => Number.isFinite(x) && x > 0))
    throw new RangeError("Expected the entry NAV and at least two subsequent positive closes");
  const r = nav.slice(1).map((p, i) => (p - nav[i]) / nav[i]);
  return {
    downside: math.downsideDeviation(r, { mar: 0, periodsPerYear: 252, annualize: true }),
    // Include starting capital in the running peak even in nanuquant-ts 1.0.0.
    drawdown: Math.abs(math.maxDrawdown([0, ...r])),
    volatility: math.std(r, 1) * Math.sqrt(252),
    breach5: Number(nav.some((p) => p <= 0.95 * nav[0]))
  };
}
// Annotate the CommonJS export names for ESM import in node:
0 && (module.exports = {
  CONFIRMATION_RULES,
  PERCENTILE_HISTORY_DAYS,
  REGIME_DETECTOR_VERSION,
  REGIME_LABELS,
  REGIME_TYPES,
  SMA,
  STATE_RULES,
  averageStreakLength,
  clamp,
  classifyRegimeSeries,
  countCrossovers,
  dailyReturns,
  describeMarket,
  detectAllRegimes,
  detectAllRegimesRaw,
  detectChoppy,
  detectCrisis,
  detectInflationary,
  detectNewsDriven,
  detectQE,
  detectTrendDrawdown,
  detectVolatile,
  excessKurtosis,
  filteredHighVolatility,
  financialTurbulence,
  impliedVolatilitySeries,
  measureRegimeSeries,
  measureStrategyRisk,
  modifiedRescaledRange,
  percentileRank,
  regimeStateSeries,
  rollingKurtosis,
  segmentReturnsByRegime,
  severityFromPercentile,
  turbulenceComponents,
  variance,
  varianceRatio
});
//# sourceMappingURL=index.js.map