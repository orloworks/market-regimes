"""Which states leave time to act and improve a strategy forecast after detection?"""

import argparse
import csv
import json
from pathlib import Path
from datetime import date
from collections import Counter
from contextlib import ExitStack
import numpy as np

from daily import (
    MIN_DAYS,
    MIN_EPISODES,
    MIN_TRAIN,
    BLOCK,
    TARGETS,
    assess,
    attribution,
    compare,
    controls,
    gain,
    predictions,
    status,
)
from episodes import (
    DELAYS,
    FEE,
    HOLD,
    continuation,
    exposure_test,
    mean_or_none,
    reference_capture,
    qualify,
    timing,
    trades,
)
from evaluate import PENALTY, read_nav
from inputs import HERE, ROOT, market_data, sha
from scoring import SEED, number

WARMUP = 756
STAGES = ("active", "established", "likelyToLast")
REFERENCES = ("volatile", "inflationary", "crisis", "qe")


def market_report(dates, ages, writer):
    targets = {}
    hashes = {}
    for name in REFERENCES:
        path = ROOT / f"tests/testdata/targets/{name}-regime-dates.json"
        targets[name] = json.loads(path.read_text())["eventWindows"]
        hashes[path.name] = sha(path)
    states = {}
    probabilities = {}
    for name, age in ages.items():
        out = timing(age)
        future, prior, by_age = continuation(age)
        probabilities[name] = by_age
        valid = np.isfinite(future) & np.isfinite(by_age) & np.isfinite(prior)
        out["durationForecast"] = dict(
            n=int(valid.sum()),
            pooledBrier=mean_or_none((future[valid] - prior[valid]) ** 2),
            ageBrier=mean_or_none((future[valid] - by_age[valid]) ** 2),
            gain=gain(
                (future[valid] - prior[valid]) ** 2,
                (future[valid] - by_age[valid]) ** 2,
            ),
            latestAge=number(age[-1]),
            latestProbability=number(by_age[-1]),
        )
        out["references"] = {
            label: reference_capture(dates, age, windows)
            for label, windows in targets.items()
        }
        for i in np.flatnonzero(age > 0):
            writer.writerow(
                [
                    name,
                    dates[i],
                    int(age[i]),
                    number(prior[i]),
                    number(by_age[i]),
                    number(future[i]),
                ]
            )
        states[name] = out
    return states, hashes, probabilities


def trade_report(age, probability, p, dates, writer, strategy, name):
    gates = {
        "active": age,
        "established": np.maximum(age - 1, 0),
        "likelyToLast": qualify(age, probability),
    }
    results = {}
    for stage, gate in gates.items():
        events = list(trades(gate, p, dates))
        for event in events:
            writer.writerow([strategy, name, stage, *event.values()])
        results[stage] = dict(
            completedTrades=len(events),
            meanRoundTripNet=mean_or_none([e["net"] for e in events]),
            meanInsideReturn=mean_or_none([e["insideReturn"] for e in events]),
            exposure=exposure_test(gate, p),
        )
    return results


def strategy_report(
    path, dates, ages, probabilities, spy, tlt, forecast_writer, trade_writer, cases
):
    nav, edit = read_nav(path)
    curve = np.array([nav.get(date.fromisoformat(d), np.nan) for d in dates])
    valid = np.flatnonzero(np.isfinite(curve))
    if not len(valid) or valid[-1] - valid[0] + 1 != len(valid):
        raise ValueError(f"{path.name}: missing NAV within benchmark overlap")
    end = valid[-1] + 1
    p = curve[:end]
    edited = (
        int(np.searchsorted(dates, edit.isoformat(), side="right")) - 1
        if edit
        else None
    )
    x = controls(p, spy[:end], tlt[:end])
    x[: max(WARMUP, valid[0] + 63)] = np.nan
    labels = {k: v[:end] for k, v in ages.items()}
    out = {}
    for delay in DELAYS:
        for name, t, n, y, mean, base, model in predictions(
            p, x, labels, delay, common_delay=max(DELAYS)
        ):
            age = labels[name]
            if delay == 1:
                a = t[0]
                # The trading test is from the first forecast date. Censored episodes
                # contribute to realized portfolio performance but not complete trades.
                today = p[t] / p[t - 1] - 1
                on = age[t] > 0
                out[name] = dict(
                    firstSignal=dates[a],
                    lastExit=dates[t[-1] + 2],
                    trading=trade_report(
                        age[a:],
                        probabilities[name][a:end],
                        p[a:],
                        dates[a:end],
                        trade_writer,
                        path.stem,
                        name,
                    ),
                    onSameDayAbs=mean_or_none(abs(today[on])),
                    offSameDayAbs=mean_or_none(abs(today[~on])),
                    onNextAbs=mean_or_none(y[on, 1]),
                    offNextAbs=mean_or_none(y[~on, 1]),
                )
                for j in np.flatnonzero(on):
                    s = t[j]
                    forecast_writer.writerow(
                        [
                            path.stem,
                            name,
                            dates[s],
                            int(age[s]),
                            dates[s + 1],
                            dates[s + 2],
                            n[j],
                            number(probabilities[name][s]),
                            *y[j],
                            *mean[j],
                            *base[j],
                            *model[j],
                        ]
                    )
            selected = dict(
                active=age[t] > 0,
                established=age[t] > 1,
                likelyToLast=(age[t] > 0) & (probabilities[name][t] >= 0.5),
            )
            for stage, mask in selected.items():
                row, days, loss = compare(t, age, y, mean, base, model, edited, mask)
                if delay == 1:
                    attribution(row, days, age, loss)
                    out[name][stage] = row
                    for j, key in enumerate(TARGETS):
                        target = row[key]
                        target.update(delay2=None, delay5=None)
                        if (
                            row["days"] >= MIN_DAYS
                            and row["starts"] >= MIN_EPISODES
                            and target["gain"] is not None
                        ):
                            cases.append((target, days, loss[:, j]))
                else:
                    for key in TARGETS:
                        out[name][stage][key][f"delay{delay}"] = row[key]["gain"]
    if not out:
        raise ValueError(
            f"{path.name}: insufficient aligned history for {MIN_TRAIN} completed daily labels"
        )
    return dict(lastEdit=str(edit) if edit else None, states=out)


def summarize(strategies, states):
    for name, state in states.items():
        state["forecasts"] = {}
        available = [
            s["states"][name] for s in strategies.values() if name in s["states"]
        ]
        for stage in STAGES:
            state["forecasts"][stage] = {}
            for key in TARGETS:
                counts = Counter(insufficient=len(strategies) - len(available))
                values = []
                for q in available:
                    row = q[stage][key]
                    row["status"] = status(row)
                    counts[row["status"]] += 1
                    if row["status"] != "insufficient":
                        values.append(row["gain"])
                state["forecasts"][stage][key] = dict(
                    counts=counts,
                    eligible=len(values),
                    improved=sum(v > 0 for v in values),
                    medianGain=float(np.median(values)) if values else None,
                )


def sheet(stack, path, columns):
    writer = csv.writer(stack.enter_context(path.open("w", newline="")))
    writer.writerow(columns.split())
    return writer


def write_evidence(path, strategies, states):
    """One row per hypothesis, including unsupported or unavailable comparisons."""
    with ExitStack() as stack:
        writer = sheet(
            stack,
            path,
            "strategy state stage target status days starts postEditDays gain delay2 delay5 vsMean firstHalf secondHalf afterEdit withoutBestRun lo hi jointLo jointHi insideDays exitDays afterDays insideGainPoints exitGainPoints afterGainPoints",
        )
        for strategy, curve in strategies.items():
            for name in states:
                for stage in STAGES:
                    row = curve["states"].get(name, {}).get(stage)
                    for target in TARGETS:
                        prefix = [strategy, name, stage, target]
                        if row is None:
                            writer.writerow(
                                [*prefix, "insufficient", 0, 0] + [None] * 19
                            )
                            continue
                        scores = row[target]
                        attribution = row["attribution"]
                        parts = [attribution[k] for k in ("inside", "exit", "after")]
                        writer.writerow(
                            [
                                *prefix,
                                scores["status"],
                                row["days"],
                                row["starts"],
                                row["postEditDays"],
                                scores["gain"],
                                scores["delay2"],
                                scores["delay5"],
                                scores["vsMean"],
                                *scores["halves"],
                                scores["afterEdit"],
                                scores["withoutBestRun"],
                                *(scores.get("interval") or [None, None]),
                                *scores.get("jointInterval", [None, None]),
                                *[x["days"] for x in parts],
                                *[x[target] for x in parts],
                            ]
                        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nav_dir", type=Path)
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT / "tests/testdata/benchmark-data-full.json",
    )
    parser.add_argument("--output", type=Path, default=HERE / "output/reaction")
    parser.add_argument(
        "--prices-only",
        action="store_true",
        help="Offline price signals, excludes archived gaps and M2",
    )
    parser.add_argument("--draws", type=int, default=2000)
    args = parser.parse_args()
    files = sorted([*args.nav_dir.glob("*.json"), *args.nav_dir.glob("*.csv")])
    if not files or len({f.stem for f in files}) != len(files) or args.draws < 100:
        parser.error(
            "Provide uniquely named NAV files and at least 100 bootstrap draws"
        )
    data, rows, stamps = market_data(args.benchmark, not args.prices_only, states=True)
    dates = data["dates"]
    if len(dates) <= WARMUP + MIN_TRAIN + 2 * max(DELAYS) + 1:
        parser.error(
            "Benchmark needs warm-up, training and at least one scored interval"
        )
    ages = {
        k: np.array([row["ages"][k] for row in rows], float) for k in rows[0]["ages"]
    }
    for name, a in ages.items():
        a[:WARMUP] = np.nan
        # Whaley's historical cutoff was estimated through October 2008.
        if name == "vixRunAbove3422":
            a[: np.searchsorted(dates, "2010-01-01")] = np.nan
    folder = args.output / "prices-only" if args.prices_only else args.output
    folder.mkdir(parents=True, exist_ok=True)
    cases = []
    strategies = {}
    with ExitStack() as stack:
        f = sheet(
            stack,
            folder / "forecasts.csv",
            "strategy state signal age entry exit training survivalProbability actualReturn actualAbs meanReturn meanAbs controlReturn controlAbs stateReturn stateAbs",
        )
        trades_out = sheet(
            stack,
            folder / "trades.csv",
            "strategy state stage signal entry off exit remaining insideReturn gross net",
        )
        duration = sheet(
            stack,
            folder / "continuation.csv",
            "state signal age pooledProbability ageProbability survived",
        )
        states, references, probabilities = market_report(dates, ages, duration)
        for path in files:
            strategies[path.stem] = strategy_report(
                path,
                dates,
                ages,
                probabilities,
                np.array(data["spy"]["prices"]),
                np.array(data["tlt"]["prices"]),
                f,
                trades_out,
                cases,
            )
    critical = assess(cases, len(dates), args.draws)
    summarize(strategies, states)
    write_evidence(folder / "evidence.csv", strategies, states)
    report = dict(
        states=states,
        strategies=strategies,
        settings=dict(
            archiveEnd=dates[-1],
            firstMarketDate=dates[WARMUP],
            warmup=WARMUP,
            minTrain=MIN_TRAIN,
            penalty=PENALTY,
            minDecisions=MIN_DAYS,
            minStarts=MIN_EPISODES,
            block=BLOCK,
            draws=args.draws,
            seed=SEED,
            comparisons=len(cases),
            critical=critical,
            delays=DELAYS,
            hold=HOLD,
            fee=FEE,
            hashes=stamps,
            referenceHashes=references,
            navHashes={p.name: sha(p) for p in files},
            programs={
                n: sha(HERE / n)
                for n in (
                    "reaction.py",
                    "episodes.py",
                    "daily.py",
                    "scoring.py",
                    "evaluate.py",
                )
            },
        ),
    )
    (folder / "results.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(
        "State / complete episodes / fraction with five intervals left / median active error gains (return, absolute move)"
    )
    for name, s in states.items():
        print(
            f"{name:24}",
            s["complete"],
            s["delays"][1]["atLeastFive"],
            *[v["medianGain"] for v in s["forecasts"]["active"].values()],
        )
    print("Saved", folder)


if __name__ == "__main__":
    main()
