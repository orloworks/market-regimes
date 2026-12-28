"""Compare each confirmed label with one unconfirmed rule on matched dates."""

import argparse
import json
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows

from daily import (
    BLOCK,
    MIN_DAYS,
    MIN_EPISODES,
    MIN_TRAIN,
    assess,
    gain,
    ridge_forecasts,
)
from episodes import DELAYS
from evaluate import PENALTY
from inputs import HERE, ROOT, market_data, sha
from label_audit import purchase_windows, stress_levels, table
from reaction import WARMUP
from risk import TARGETS, aligned_curve, bound, features
from scoring import SEED

HORIZON = 5


def aligned(n, values, condition):
    """Right-align a trailing statistic, retaining missing windows as unknown."""
    out = np.full(n, np.nan)
    out[-len(values) :] = np.where(np.isfinite(values), condition, np.nan)
    return out


def simple_rules(data):
    """One gate per label. Every window ends on the decision close."""

    def prices(key):
        p = np.asarray(data[key]["prices"], float)
        return np.where(p > 0, p, np.nan)

    spy = prices("spy")
    n = len(spy)
    vol = windows(np.diff(spy) / spy[:-1], 21).std(axis=1, ddof=1) * np.sqrt(252)
    high = windows(spy, 252).max(axis=1)
    drawdown = (high - spy[251:]) / high
    gap = spy[49:] - windows(spy, 50).mean(axis=1)
    above = np.where(np.isfinite(gap), gap > 0, np.nan)
    crossings = windows(np.abs(np.diff(above)), 41).sum(axis=1)
    ratio = prices("tip") / prices("tlt")
    # Comparing levels avoids cancellation when the ratio rises exactly 2%.
    excess = ratio[63:] - 1.02 * ratio[:-63]
    counts = []
    for key in ("spy", "qqq"):
        previous = prices(key)[:-1]
        opening = np.asarray(data[key]["opens"][1:], float)
        jumps = np.abs(np.where(opening > 0, opening, np.nan) - previous) / previous
        counts.append(
            windows(np.where(np.isfinite(jumps), jumps > 0.015, np.nan), 21).sum(axis=1)
        )
    frequency = np.mean(counts, axis=0)
    return {
        "volatile": aligned(n, vol, vol >= 0.20),
        "trendDrawdown": aligned(n, drawdown, drawdown >= 0.10),
        "choppy": aligned(n, crossings, crossings >= 2),
        "inflationary": aligned(n, excess, excess > 0),
        "qe": aligned(n, gap, gap > 0),
        "crisis": aligned(n, drawdown, drawdown > 0.15),
        "newsDriven": aligned(n, frequency, frequency >= 5),
    }


def series(dates, levels):
    return np.array([levels.get(day, np.nan) for day in dates], float)


def references(data, hashes):
    """Retrospective targets only. The controls separately use continuous VIX."""
    dates = data["dates"]
    n = len(dates)
    stress = series(dates, stress_levels(hashes))
    stress_on = aligned(n, stress, stress > 0)
    vix = series(dates, data["vix"])
    rates = series(dates, data["breakeven10y"])
    delta = rates[63:] - rates[:-63]
    p = np.asarray(data["spy"]["prices"], float)
    distance = windows(np.abs(np.diff(p)), 63).sum(axis=1)
    efficiency = np.divide(
        np.abs(p[63:] - p[:-63]),
        distance,
        out=np.full_like(distance, np.nan),
        where=distance > 0,
    )
    path = ROOT / "tests/testdata/targets/qe-regime-dates.json"
    hashes[path.name] = sha(path)
    periods = purchase_windows(json.loads(path.read_text())["eventWindows"])
    policy = np.array(
        [any(w["start"] <= day <= w["end"] for w in periods) for day in dates]
    )
    return {
        "volatile": ("vixAbove30", aligned(n, vix, vix > 30)),
        "trendDrawdown": ("positiveOfr", stress_on),
        "choppy": ("lowPathEfficiency63", aligned(n, efficiency, efficiency <= 0.10)),
        "inflationary": ("risingBreakeven63", aligned(n, delta, delta > 0)),
        "qe": ("purchaseWindows", policy),
        "crisis": ("positiveOfr", stress_on),
    }


def agreement(age, simple, reference=None):
    valid = np.isfinite(age) & np.isfinite(simple)
    flag, rule = age[valid] > 0, simple[valid] > 0
    union = int((flag | rule).sum())
    both = int((flag & rule).sum())
    result = dict(
        days=len(flag),
        flag=int(flag.sum()),
        rule=int(rule.sum()),
        both=both,
        jaccard=both / union if union else None,
        reference=None,
    )
    if reference is not None:
        key, values = reference
        matched = valid & np.isfinite(values)
        target = values[matched] > 0
        result["reference"] = dict(
            name=key,
            flag=table(age[matched], target),
            rule=table(simple[matched], target),
        )
    return result


def paired(x, risk, age, rule, min_train=MIN_TRAIN):
    """Two equal-size models plus the common controls. Never use a future exit to select a day."""
    valid = np.isfinite(x).all(axis=1) & np.isfinite(age) & np.isfinite(rule)
    t = np.flatnonzero(valid[: -(HORIZON + max(DELAYS))])
    ready = np.searchsorted(t + HORIZON + max(DELAYS), t, side="right")
    test = np.flatnonzero(ready >= min_train)
    if not len(test):
        return
    days = t[test]
    inputs = np.column_stack([rule[t], age[t] > 0])
    for delay in DELAYS:
        y = risk[t + delay]
        if not np.isfinite(y).all():
            raise ValueError("Incomplete holding period")
        n = np.searchsorted(t + HORIZON + delay, days, side="right")
        _, base, models = ridge_forecasts(x[t], inputs, y, test, n)
        simple, flag = bound(models).transpose(1, 0, 2)
        yield delay, days, y[test], bound(base), simple, flag


def compare(x, risk, age, rule, cases):
    result = dict(days=0, active=0, starts=0, eligible=False, targets={})
    for delay, days, actual, base, simple, flag in paired(x, risk, age, rule):
        if delay == 1:
            active = int((age[days] > 0).sum())
            starts = int(((age[days] == 1) & (age[days - 1] == 0)).sum())
            result.update(
                days=len(days),
                active=active,
                starts=starts,
                eligible=active >= MIN_DAYS and starts >= MIN_EPISODES,
            )
            if active in (0, len(days)) or np.ptp(rule[days]) == 0:
                result["eligible"] = False
                return result
        control_loss, rule_loss, flag_loss = (
            (actual - p) ** 2 for p in (base, simple, flag)
        )
        for i, target in enumerate(TARGETS[:3]):
            loss = np.column_stack([rule_loss[:, i], flag_loss[:, i]])
            reduction = gain(*loss.T)
            if delay == 1:
                row = dict(
                    gain=reduction,
                    flagVsControls=gain(control_loss[:, i], loss[:, 1]),
                    ruleVsControls=gain(control_loss[:, i], loss[:, 0]),
                )
                result["targets"][target] = row
                if result["eligible"] and reduction is not None:
                    cases.append((row, days, loss))
            else:
                result["targets"][target][f"delay{delay}"] = reduction
    return result


def aggregate(results, key):
    """Only summarize strategies meeting the activity and episode requirements."""
    eligible = [r[key] for r in results.values() if r[key]["eligible"]]
    summary = {}
    for target in TARGETS[:3]:
        fits = [r["targets"][target] for r in eligible]
        gains = [fit["gain"] for fit in fits if fit["gain"] is not None]
        summary[target] = dict(
            eligible=len(gains),
            medianGain=float(np.median(gains)) if gains else None,
            jointIntervals=sum("jointInterval" in fit for fit in fits),
        )
    return summary


def run(benchmark, files=(), draws=2000):
    data, states, hashes = market_data(benchmark, True, states=True)
    dates = data["dates"]
    rules = simple_rules(data)
    ages = {k: np.array([s["ages"][k] for s in states], float) for k in rules}
    refs = references(data, hashes)
    summary = {}
    for key, rule in rules.items():
        ref = refs.get(key)
        summary[key] = agreement(
            ages[key][WARMUP:],
            rule[WARMUP:],
            (ref[0], ref[1][WARMUP:]) if ref else None,
        )
    report = dict(first=dates[WARMUP], last=dates[-1], hashes=hashes, agreement=summary)
    if not files:
        return report
    cases, results = [], {}
    spy, tlt = (np.asarray(data[k]["prices"], float) for k in ("spy", "tlt"))
    vix = series(dates, data["vix"])
    for path in files:
        curve, first, _ = aligned_curve(path, dates)
        end = len(curve)
        x, risk = features(curve, spy[:end], tlt[:end], HORIZON, first)
        controls = np.column_stack([x, vix[:end]])
        results[path.stem] = {
            k: compare(controls, risk, ages[k][:end], rule[:end], cases)
            for k, rule in rules.items()
        }
    critical = assess(cases, len(dates), draws)
    report.update(
        strategies=results,
        aggregate={k: aggregate(results, k) for k in rules},
        settings=dict(
            navHashes={p.name: sha(p) for p in files},
            horizon=HORIZON,
            delays=DELAYS,
            minTrain=MIN_TRAIN,
            minDays=MIN_DAYS,
            minStarts=MIN_EPISODES,
            penalty=PENALTY,
            block=BLOCK,
            seed=SEED,
            draws=draws,
            eligible=len(cases),
            jointIntervals=sum("jointInterval" in row for row, _, _ in cases),
            critical=critical,
            jointPositive=sum(
                row.get("jointInterval", [0])[0] > 0 for row, _, _ in cases
            ),
            jointNegative=sum(
                row.get("jointInterval", [0, 0])[1] < 0 for row, _, _ in cases
            ),
        ),
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nav_dir", type=Path, nargs="?")
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT / "tests/testdata/benchmark-data-full.json",
    )
    parser.add_argument("--output", type=Path, default=HERE / "output/benchmarks.json")
    parser.add_argument("--draws", type=int, default=2000)
    args = parser.parse_args()
    files = []
    if args.nav_dir:
        files = sorted([*args.nav_dir.glob("*.json"), *args.nav_dir.glob("*.csv")])
        if not files or len({p.stem for p in files}) != len(files) or args.draws < 100:
            parser.error("Require uniquely named NAV files and at least 100 draws")
    result = run(args.benchmark, files, args.draws)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")
    for name, stats in result["agreement"].items():
        print(
            name, "flag", stats["flag"], "simple", stats["rule"], "both", stats["both"]
        )
    if files:
        print(
            "Eligible comparisons",
            result["settings"]["eligible"],
            "joint intervals",
            result["settings"]["jointIntervals"],
            "joint positive",
            result["settings"]["jointPositive"],
            "joint negative",
            result["settings"]["jointNegative"],
        )
    print("Saved", args.output)
