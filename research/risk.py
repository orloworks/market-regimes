"""Walk-forward risk forecasts on benchmark closes for each archived strategy."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from daily import (
    BLOCK,
    MIN_DAYS,
    MIN_EPISODES,
    MIN_TRAIN,
    assess,
    controls,
    gain,
    ridge_forecasts,
    status,
)
from episodes import DELAYS
from evaluate import FLAGS, PENALTY, read_nav
from inputs import HERE, ROOT, market_data, sha
from reaction import WARMUP
from scoring import SEED

HORIZONS = (5, 21)
TARGETS = ("downside", "drawdown", "volatility", "breach5")
RAW = ("vix", "magnitudeSurprise", "turbulence")


def outcomes(prices, h):
    """Row j starts at close j. Returns exclude the move into that close."""
    paths = sliding_window_view(prices, h + 1)
    r = np.diff(paths, axis=1) / paths[:, :-1]
    downside = np.sqrt(252 * np.mean(np.minimum(r, 0) ** 2, axis=1))
    drawdown = (1 - paths / np.maximum.accumulate(paths, axis=1)).max(axis=1)
    vol = np.sqrt(252) * r.std(axis=1, ddof=1)
    breach = paths[:, 1:].min(axis=1) <= 0.95 * paths[:, 0]
    return np.column_stack([downside, drawdown, vol, breach])


def features(prices, spy, tlt, h, first):
    """Trailing risk is observable by t only if its window starts at t-h."""
    risk = outcomes(prices, h)
    trailing = np.full((len(prices), 2 if h == 21 else 3), np.nan)
    trailing[h:] = risk[:, : trailing.shape[1]]
    # Daily 21-session volatility is already one of the seven controls.
    x = np.column_stack([controls(prices, spy, tlt), trailing])
    x[: max(first + 63, WARMUP)] = np.nan
    return x, risk


def bound(pred):
    p = np.maximum(pred, 0)
    p[..., [1, 3]] = np.minimum(1, p[..., [1, 3]])
    return p


def outside_shocks(dates, h):
    """Scoring sensitivity from the weekly study. Keep full training histories."""
    shock = np.array([day[:7] in ("2020-03", "2020-04", "2025-04") for day in dates])
    # Exclude any overlap from decision t through primary exit t+1+h.
    return ~sliding_window_view(shock, h + 2).any(axis=1)


def forecasts(x, risk, raw, ages, h, delay, min_train=MIN_TRAIN):
    """Paired predictions with identical decision dates for all execution delays."""
    available = np.isfinite(x).all(axis=1) & np.isfinite(raw).all(axis=1)
    available[-(h + max(DELAYS)) :] = False
    groups = {}
    for name, age in ages.items():
        mask = available & np.isfinite(age)
        groups.setdefault(mask.tobytes(), []).append(name)

    # A missing flag affects only models that use it. Keep the continuous
    # comparisons on the full calendar and pair flag models on the intersection.
    all_days = available.tobytes()
    flags_observed = np.isfinite(np.column_stack([ages[k] for k in FLAGS])).all(axis=1)
    common = (available & flags_observed).tobytes()
    groups.setdefault(all_days, [])
    groups.setdefault(common, [])
    for mask, names in groups.items():
        t = np.flatnonzero(np.frombuffer(mask, dtype=bool))
        ready = np.searchsorted(t + h + max(DELAYS), t, side="right")
        test = np.flatnonzero(ready >= min_train)
        if not len(test):
            continue
        days = t[test]
        n = np.searchsorted(t + h + delay, days, side="right")
        y = risk[t + delay]
        if not np.isfinite(y).all():
            raise ValueError("Incomplete holding period")
        on = (
            np.column_stack([ages[name][t] > 0 for name in names]).astype(float)
            if names
            else np.empty((len(t), 0))
        )
        strict = np.column_stack([x[t], raw[t, 0]])
        mean, base, models = ridge_forecasts(strict, on, y, test, n)
        base, models = bound(base), bound(models)
        for i, name in enumerate(names):
            yield name, days, n, y[test], mean, base, models[:, i]

        if mask not in (all_days, common):
            continue

        def fit(inputs):
            _, pred, _ = ridge_forecasts(inputs, on[:, :0], y, test, n)
            return bound(pred)

        basic = fit(x[t])
        if mask == all_days:
            yield "vixLevel", days, n, y[test], mean, basic, base
        if mask == common:
            flags = np.column_stack([ages[k][t] > 0 for k in FLAGS])
            yield "fiveFlags", days, n, y[test], mean, basic, fit(
                np.column_stack([x[t], flags])
            )
            yield "flagsGivenVix", days, n, y[test], mean, base, fit(
                np.column_stack([strict, flags])
            )
        if mask != all_days:
            continue
        for key, extra in [
            ("magnitudeLevel", raw[t, 1]),
            ("turbulenceLevel", raw[t, 2]),
        ]:
            yield key, days, n, y[test], mean, base, fit(
                np.column_stack([strict, extra])
            )


def score(t, y, mean, base, model, edited, age, minimum_age, outside):
    """Use only decision-close information for selection, including early exits."""
    keep = age[t] >= minimum_age if age is not None else np.ones(len(t), bool)
    days = t[keep]
    starts = None
    if age is not None:
        start = np.unique(days - age[days].astype(int) + 1)
        start = start[(start >= t[0]) & (start > 0)]
        starts = int((age[start - 1] == 0).sum())
    early = days < t[len(t) // 2]
    after = days > edited if edited is not None else np.zeros(len(days), bool)
    actual = y[keep]
    clean = outside[days]
    b, m, avg = ((actual - forecast[keep]) ** 2 for forecast in (base, model, mean))
    for j, target in enumerate(TARGETS):
        loss = np.column_stack([b[:, j], m[:, j]])
        row = dict(
            days=len(days),
            starts=starts,
            postEditDays=int(after.sum()) if edited is not None else None,
            gain=gain(*loss.T),
            vsMean=gain(avg[:, j], m[:, j]),
            halves=[gain(*loss[side].T) for side in (early, ~early)],
            afterEdit=gain(*loss[after].T),
            withoutShocks=gain(*loss[clean].T),
            observedMean=float(actual[:, j].mean()) if len(days) else None,
            predicted=float(model[keep, j].mean()) if len(days) else None,
            controlMse=float(b[:, j].mean()) if len(days) else None,
            mse=float(m[:, j].mean()) if len(days) else None,
            breaches=int(actual[:, j].sum()) if target == "breach5" else None,
            delay2=None,
            delay5=None,
        )
        yield target, row, days, loss


def aligned_curve(path, dates):
    """Retain calendar offsets, trimming only dates after the last NAV."""
    nav, edit = read_nav(path)
    curve = np.array([nav.get(date.fromisoformat(day), np.nan) for day in dates])
    valid = np.flatnonzero(np.isfinite(curve))
    if not len(valid) or valid[-1] - valid[0] + 1 != len(valid):
        raise ValueError(f"{path.name}: missing NAV in benchmark overlap")
    end = valid[-1] + 1
    edited = (
        int(np.searchsorted(dates, edit.isoformat(), side="right")) - 1
        if edit
        else None
    )
    return curve[:end], valid[0], edited


def strategy(path, dates, spy, tlt, raw, ages, cases, writer):
    curve, first, edited = aligned_curve(path, dates)
    end = len(curve)
    labels = {k: v[:end] for k, v in ages.items()}
    rows = {}
    for h in HORIZONS:
        x, risk = features(curve, spy[:end], tlt[:end], h, first)
        outside = outside_shocks(dates[:end], h)
        for delay in DELAYS:
            for name, t, n, y, mean, base, model in forecasts(
                x, risk, raw[:end], labels, h, delay
            ):
                age = labels.get(name)
                stages = {"all": 0} if age is None else {"active": 1, "established": 2}
                if delay == 1 and age is None:
                    for i, d in enumerate(t):
                        writer.writerow(
                            [
                                path.stem,
                                h,
                                name,
                                dates[d],
                                dates[d + 1],
                                dates[d + 1 + h],
                                n[i],
                                *y[i],
                                *mean[i],
                                *base[i],
                                *model[i],
                            ]
                        )
                for stage, minimum in stages.items():
                    for target, row, days, loss in score(
                        t, y, mean, base, model, edited, age, minimum, outside
                    ):
                        key = h, name, stage, target
                        if delay != 1:
                            rows[key][f"delay{delay}"] = row["gain"]
                            continue
                        row.update(
                            strategy=path.stem,
                            horizon=h,
                            signal=name,
                            stage=stage,
                            target=target,
                            first=dates[days[0]] if len(days) else None,
                            lastExit=dates[days[-1] + 1 + h] if len(days) else None,
                        )
                        rows[key] = row
                        if (
                            target != "breach5"
                            and row["days"] >= MIN_DAYS
                            and (age is None or row["starts"] >= MIN_EPISODES)
                            and row["gain"] is not None
                        ):
                            cases.append((row, days, loss))
    if not all((h, "fiveFlags", "all", "volatility") in rows for h in HORIZONS):
        raise ValueError(
            f"{path.name}: insufficient history or missing common flag calendar"
        )
    return list(rows.values())


def run(files, benchmark, folder, draws):
    data, states, hashes = market_data(benchmark, True, states=True)
    _, values, source = market_data(benchmark, True)
    dates = data["dates"]
    raw = np.array([[v[k] for k in RAW] for v in values], float)
    ages = {
        k: np.array([r["ages"][k] for r in states], float) for k in states[0]["ages"]
    }
    ages["vixRunAbove3422"][: np.searchsorted(dates, "2010-01-01")] = np.nan
    spy, tlt = (np.asarray(data[k]["prices"]) for k in ("spy", "tlt"))
    folder.mkdir(exist_ok=True, parents=True)
    cases, rows = [], []
    with (folder / "forecasts.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "strategy",
                "horizon",
                "signal",
                "decision",
                "entry",
                "exit",
                "training",
                *(
                    f"{model}_{target}"
                    for model in ("actual", "mean", "base", "augmented")
                    for target in TARGETS
                ),
            ]
        )
        for path in files:
            rows.extend(strategy(path, dates, spy, tlt, raw, ages, cases, writer))
    critical = assess(cases, len(dates), draws)
    for row in rows:
        row["status"] = "diagnostic" if row["target"] == "breach5" else status(row)
        row["firstHalf"], row["secondHalf"] = row.pop("halves")
        row["lo"], row["hi"] = row.pop("interval", None) or (None, None)
        row["jointLo"], row["jointHi"] = row.pop("jointInterval", (None, None))
    with (folder / "evidence.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    settings = dict(
        hashes=hashes,
        measurements=source,
        navHashes={p.name: sha(p) for p in files},
        horizons=HORIZONS,
        delays=DELAYS,
        penalty=PENALTY,
        minTrain=MIN_TRAIN,
        minDays=MIN_DAYS,
        minStarts=MIN_EPISODES,
        block=BLOCK,
        draws=draws,
        seed=SEED,
        critical=critical,
        benchmarkEnd=dates[-1],
    )
    (folder / "results.json").write_text(
        json.dumps(dict(settings=settings, rows=rows), allow_nan=False, indent=2) + "\n"
    )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nav_dir", type=Path)
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT / "tests/testdata/benchmark-data-full.json",
    )
    parser.add_argument("--output", type=Path, default=HERE / "output/risk")
    parser.add_argument("--draws", type=int, default=2000)
    args = parser.parse_args()
    files = sorted([*args.nav_dir.glob("*.json"), *args.nav_dir.glob("*.csv")])
    if not files or len({p.stem for p in files}) != len(files) or args.draws < 100:
        parser.error("Require uniquely named NAV files and at least 100 draws")
    rows = run(files, args.benchmark, args.output, args.draws)
    for label in (
        "supported",
        "candidate",
        "descriptive",
        "insufficient",
        "diagnostic",
    ):
        print(label, sum(r["status"] == label for r in rows))
    print("Saved", args.output)
