"""Are technical errors larger on announcement days, and can an event flag improve a later forecast?"""

import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from daily import (
    BLOCK,
    MIN_DAYS,
    MIN_EPISODES,
    MIN_TRAIN,
    assess,
    gain,
    ridge_forecasts,
)
from evaluate import PENALTY
from inputs import HERE, ROOT, cboe, public_file, sha
from news_inputs import archives, feed_snapshot, session_closes
from risk import TARGETS, aligned_curve, bound, features
from scoring import SEED, interval

HORIZON = 5


def forecasts(x, y, maturity, signal=None, min_train=MIN_TRAIN):
    """y[s] ends at s + maturity. Missing outcomes never suppress a prediction."""
    valid = np.isfinite(x).all(axis=1)
    if signal is not None:
        valid &= np.isfinite(signal)
    decisions = np.flatnonzero(valid[:-maturity])
    observed = decisions[np.isfinite(y[decisions]).all(axis=1)]
    n = np.searchsorted(observed + maturity, decisions, side="right")
    ready = n >= min_train
    if not ready.any():
        return None
    # Only the first n[i] settled examples enter each fit. Prediction rows
    # appended after the training panel may have missing or unsettled outcomes.
    days = decisions[ready]
    t = np.concatenate([observed, days])
    test = np.arange(len(observed), len(t))
    on = signal[t, None] if signal is not None else np.empty((len(t), 0))
    _, base, extra = ridge_forecasts(x[t], on, y[t], test, n[ready])
    return days, y[days], base, extra[:, 0] if signal is not None else None


def year_interval(differences, years):
    """Resample whole matched years. All reuse of a comparison date stays in its year."""
    _, indices = np.unique(years, return_inverse=True)
    counts = np.bincount(indices)
    if len(counts) < 5:
        return None
    totals = np.bincount(indices, weights=differences)
    draws = np.random.default_rng(SEED).integers(len(counts), size=(2000, len(counts)))
    return interval(100 * totals[draws].sum(axis=1) / counts[draws].sum(axis=1))


def summarize_breaks(miss, strata, events, quiet):
    """Only for descriptive comparisons. Each matched event carries one vote."""
    controls = defaultdict(list)
    for i in np.flatnonzero(quiet):
        controls[strata[i]].append(miss[i])
    rates = {s: float(np.mean(v)) for s, v in controls.items()}
    matched = [i for i in np.flatnonzero(events) if strata[i] in rates]
    result = dict(
        days=int(events.sum()),
        misses=int(miss[events].sum()),
        rate=float(miss[events].mean()) if events.any() else None,
        matched=len(matched),
        matchedRate=None,
        referenceRate=None,
        excessPP=None,
        yearIntervalPP=None,
    )
    if matched:
        observed = float(miss[matched].mean())
        reference = np.array([rates[strata[i]] for i in matched])
        expected = float(reference.mean())
        result.update(
            matchedRate=observed,
            referenceRate=expected,
            excessPP=100 * (observed - expected),
            yearIntervalPP=year_interval(
                miss[matched] - reference, [strata[i][0] for i in matched]
            ),
        )
    return result


def technical_misses(x, returns, min_train=MIN_TRAIN):
    """Label at realization, one close after the news-blind technical forecast."""
    misses = np.full(len(x), np.nan)
    pair = forecasts(x, returns[:, None], 1, min_train=min_train)
    if pair is not None:
        t, actual, predicted, _ = pair
        valid = x[t, 1] > 0
        misses[t[valid] + 1] = (
            abs(actual[valid, 0] - predicted[valid, 0]) > 2 * x[t[valid], 1]
        )
    return misses


def breakage(misses, dates, vix, tags):
    t = np.flatnonzero(
        np.isfinite(misses[1:]) & np.isfinite(tags["any"][1 : len(misses)])
    )
    miss = misses[t + 1]
    if not len(t):
        return {}
    strata = [
        (
            dates[i + 1].year,
            dates[i + 1].weekday(),
            int(np.searchsorted([20, 30], vix[i], side="right")),
        )
        for i in t
    ]
    quiet = tags["any"][t + 1] == 0
    result = {
        k: summarize_breaks(miss, strata, values[t + 1] > 0, quiet)
        for k, values in tags.items()
    }
    result["other"] = dict(
        days=int(quiet.sum()),
        misses=int(miss[quiet].sum()),
        rate=float(miss[quiet].mean()) if quiet.any() else None,
    )
    return result


def score(pair, signal, names, cases):
    if pair is None:
        return None
    settled = np.isfinite(pair[1]).all(axis=1)
    t, actual, base, augmented = (v[settled] for v in pair)
    if names == TARGETS[:3]:
        base, augmented = bound(base), bound(augmented)
    elif names == ("miss",):
        base, augmented = np.clip(base, 0, 1), np.clip(augmented, 0, 1)
    active = signal[t] > 0
    starts = int((active & (signal[t - 1] == 0)).sum())
    result = dict(days=len(t), events=int(active.sum()), starts=starts, targets={})
    if not active.any() or active.all():
        return result
    for j, name in enumerate(names):
        losses = np.column_stack(
            [(actual[:, j] - p[:, j]) ** 2 for p in (base, augmented)]
        )
        selected = losses[active]
        row = dict(
            gain=gain(*selected.T),
            allDaysGain=gain(*losses.T),
            controlMse=float(selected[:, 0].mean()),
            newsMse=float(selected[:, 1].mean()),
        )
        result["targets"][name] = row
        if (
            len(selected) >= MIN_DAYS
            and starts >= MIN_EPISODES
            and row["gain"] is not None
        ):
            cases.append((row, t[active], selected))
    return result


def warning(x, misses, signal, cases):
    """Can the flag at t predict a miss at t+2? Misses only enter training once realized."""
    pair = forecasts(x, misses[2:, None], 2, signal[: len(x)])
    return score(pair, signal, ("miss",), cases)


def strategy(curve, first, data, events, cases):
    dates, spy, tlt, vix, calendar = data
    tags, released, planned = events
    n = len(curve)
    x, risk = features(curve, spy[:n], tlt[:n], HORIZON, first)
    controls = np.column_stack([x, vix[:n], calendar[:n]])
    r = np.diff(curve) / curve[:-1]
    misses = technical_misses(controls, r)
    result = dict(sameDay=breakage(misses, dates, vix, tags))
    if planned is not None:
        # At t, a prior-year schedule identifies an announcement during the held interval.
        targets = np.column_stack([r[1:], abs(r[1:])])
        pair = forecasts(controls, targets, 2, planned[:n])
        result["advance"] = score(pair, planned, ("return", "absoluteMove"), cases)
        result["advanceWarning"] = warning(controls, misses, planned, cases)
    # At t, use only releases already seen. Entry is t+1, exit t+6.
    pair = forecasts(controls, risk[1:], HORIZON + 1, released[:n])
    result["after"] = score(pair, released, TARGETS[:3], cases)
    result["afterWarning"] = warning(controls, misses, released, cases)
    return result


def aggregate(results):
    out = {}
    for key in ("advance", "advanceWarning", "after", "afterWarning"):
        grouped = defaultdict(list)
        for report in results:
            for name, row in (report.get(key) or {}).get("targets", {}).items():
                if row.get("jointInterval") is not None:
                    grouped[name].append(row)
        out[key] = {
            name: dict(
                tested=len(rows),
                medianGain=float(np.median([r["gain"] for r in rows])),
                positive=sum(r["jointInterval"][0] > 0 for r in rows),
                negative=sum(r["jointInterval"][1] < 0 for r in rows),
            )
            for name, rows in grouped.items()
        }
    grouped = defaultdict(list)
    for report in results:
        for name, row in report["sameDay"].items():
            if row.get("matched", 0) >= MIN_DAYS:
                grouped[name].append(row["excessPP"])
    out["sameDay"] = {
        k: dict(
            strategies=len(v),
            medianExcessPP=float(np.median(v)),
            higher=sum(x > 0 for x in v),
        )
        for k, v in grouped.items()
    }
    return out


def run(benchmark, files, feed=None, draws=2000):
    data = json.loads(benchmark.read_text())
    days = data["dates"]
    closes = session_closes(days)
    if feed is None:
        tags, released, planned, hashes = archives(days, closes)
    else:
        published, released = feed_snapshot(feed, days, closes)
        tags, planned, hashes = {"any": published}, None, {"feed": sha(feed)}
    spy, tlt = (np.asarray(data[k]["prices"], float) for k in ("spy", "tlt"))
    for p in (spy, tlt):
        if len(p) != len(days) or not (np.isfinite(p) & (p > 0)).all():
            raise ValueError("Expected positive aligned SPY and TLT")
    levels = cboe("VIX.csv", "CLOSE")
    hashes.update(benchmark=sha(benchmark), vix=sha(public_file("VIX.csv")))
    vix = np.array([levels.get(d, np.nan) for d in days])
    dates = [date.fromisoformat(d) for d in days]
    calendar = np.eye(5)[[d.weekday() for d in dates], :4]
    market = dates, spy, tlt, vix, calendar
    events = tags, released, planned
    # SPY gives a market reference. Only the supplied strategies enter the joint family.
    reference = strategy(spy, 0, market, events, [])
    cases, results = [], {}
    for path in files:
        curve, first, _ = aligned_curve(path, days)
        results[path.stem] = strategy(curve, first, market, events, cases)
    critical = assess(cases, len(days), draws)
    return dict(
        settings=dict(
            first=days[0],
            last=days[-1],
            hashes=hashes,
            navHashes={p.name: sha(p) for p in files},
            minTrain=MIN_TRAIN,
            minDays=MIN_DAYS,
            minStarts=MIN_EPISODES,
            penalty=PENALTY,
            horizon=HORIZON,
            block=BLOCK,
            seed=SEED,
            draws=draws,
            critical=critical,
            eligible=len(cases),
            jointIntervals=sum("jointInterval" in r for r, _, _ in cases),
        ),
        spy=reference,
        aggregate=aggregate(results.values()),
        strategies=results,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nav_dir", type=Path, nargs="?")
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT / "tests/testdata/benchmark-data-full.json",
    )
    parser.add_argument(
        "--feed",
        type=Path,
        help="Local timestamped feed export instead of macro archives",
    )
    parser.add_argument("--output", type=Path, default=HERE / "output/news.json")
    args = parser.parse_args()
    files = []
    if args.nav_dir:
        files = sorted([*args.nav_dir.glob("*.json"), *args.nav_dir.glob("*.csv")])
        if not files or len({p.stem for p in files}) != len(files):
            parser.error("Require uniquely named NAV files")
    result = run(args.benchmark, files, args.feed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")
    print("SPY large misses", result["spy"]["sameDay"].get("any"))
    print(
        "Strategy comparisons with joint intervals",
        result["settings"]["jointIntervals"],
    )
    print("Saved", args.output)
