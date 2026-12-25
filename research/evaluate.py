"""Walk-forward forecasts for one strategy at a time. All competitors share the same dates."""

import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from inputs import ROOT, HERE, market_data, sha
from scoring import summarize, simulate

FLAGS = ["volatile", "trendDrawdown", "choppy", "inflationary", "crisis"]
PRICE_GROUPS = {
    "squaredReturns": ["meanSquare1", "meanSquare5", "meanSquare22"],
    "downside": ["downsideMeanSquare22"],
    "varianceRatios": ["vr2Z", "vr5Z", "vr10Z"],
    "modifiedRange": ["modifiedRange"],
    "trend": ["maGap200", "logReturn252"],
    "turbulence": ["turbulence"],
    "markov": ["highVolProbability"],
}
EXTERNAL = {
    "implied": ["vix", "vixRank504", "vixRecord504", "vixRunAbove3422"],
    "breakeven": ["breakeven10y", "breakevenChange63"],
}
MIN_TRAIN = 104
PENALTY = 0.1
EPOCH = date(1970, 1, 1)


def groups(external, shock_control=False):
    alternatives = {**PRICE_GROUPS, **(EXTERNAL if external else {})}
    # Keep the original combined specification fixed. These two follow-up tests
    # decompose the turbulence result after looking at the initial comparisons.
    extra = {} if shock_control else {"magnitude": ["magnitudeSurprise"]}
    return {
        "flags": FLAGS,
        **alternatives,
        "combined": sum(alternatives.values(), []),
        **extra,
        "correlation": ["correlationSurprise"],
    }


def read_nav(path):
    edit = None
    if path.suffix == ".csv":
        with path.open(newline="") as f:
            pairs = [
                (date.fromisoformat(row["date"]), float(row["nav"]))
                for row in csv.DictReader(f)
            ]
    else:
        obj = json.loads(path.read_text())
        (curve,) = obj["dvm_capital"].values()
        pairs = [
            (EPOCH + timedelta(days=int(day)), float(v)) for day, v in curve.items()
        ]
        if obj.get("last_semantic_update_at"):
            edit = date.fromisoformat(obj["last_semantic_update_at"][:10])
    if (
        not pairs
        or len(dict(pairs)) != len(pairs)
        or any(not np.isfinite(v) or v <= 0 for _, v in pairs)
    ):
        raise ValueError(f"{path.name} needs one finite positive NAV per date")
    return dict(pairs), edit


def prepare(data, rows, features, horizon, shock_control=False):
    days = [date.fromisoformat(t) for t in data["dates"]]
    if days != sorted(set(days)) or [r["date"] for r in rows] != data["dates"]:
        raise ValueError("Unaligned market dates")
    for name in ("spy", "qqq", "tlt", "vt", "tip", "gld", "dbc"):
        asset = data[name]
        prices = np.asarray(asset["prices"], dtype=float)
        if len(prices) != len(days) or len(asset["returns"]) != len(days) - 1:
            raise ValueError(f"Unexpected {name} series length")
        if name in ("spy", "tlt") and not np.allclose(
            np.diff(prices) / prices[:-1], asset["returns"], rtol=0, atol=1e-12
        ):
            raise ValueError(f"{name} returns must end on the corresponding close")
    spy = np.array(data["spy"]["prices"])
    r = np.array(data["spy"]["returns"])
    bonds = np.array(data["tlt"]["returns"])
    ends = [
        i
        for i in range(504, len(days) - 1)
        if days[i].isocalendar()[:2] != days[i + 1].isocalendar()[:2]
    ]
    fields = list(dict.fromkeys(sum(features.values(), [])))
    # The first seven columns are always the three strategy and four market controls.
    models = {"controls": list(range(7))}
    for name, keys in features.items():
        models[name] = models["controls"] + [7 + fields.index(k) for k in keys]
    if shock_control:
        # Same inputs and lookback as turbulence, with off-diagonal covariance set to zero.
        # Append to every model to isolate the contribution of cross-asset dependence.
        for idx in models.values():
            idx.append(7 + len(fields))
    signals = []
    for j, t in enumerate(ends):
        if horizon is None and j + 1 == len(ends):
            break
        exit_idx = t + 1 + horizon if horizon else ends[j + 1] + 1
        if exit_idx >= len(days):
            break
        recent = r[t - 21 : t]
        vol = recent.std(ddof=1)
        if not np.isclose(vol * np.sqrt(252), rows[t]["vol21"], atol=1e-10, rtol=0):
            raise ValueError(f"Trailing SPY volatility disagrees on {days[t]}")
        values = [
            vol,
            spy[t] / spy[t - 251 : t + 1].max() - 1,
            spy[t] / spy[t - 63] - 1,
            np.corrcoef(recent, bonds[t - 21 : t])[0, 1],
            *[rows[t][k] for k in fields],
        ]
        if shock_control:
            values.append(rows[t]["magnitudeSurprise"])
        signals.append((t, exit_idx, np.asarray(values, dtype=float)))
    return days, signals, models


def predict(x, y, signals, exits, models, bound_inputs=False):
    # i-1 can still be open. For longer horizons several recent rows can be open.
    completed = np.searchsorted(exits, signals, side="right")
    test = np.flatnonzero(completed >= MIN_TRAIN)
    if not len(test):
        raise ValueError(
            f"Need at least {MIN_TRAIN} completed training outcomes and a test period"
        )
    pred = np.empty((len(test), len(models) + 1, y.shape[1]))
    for j, i in enumerate(test):
        n = completed[i]
        train = x[:n]
        avg, sd = train.mean(axis=0), train.std(axis=0)
        sd[sd < 1e-10] = 1
        z = (train - avg) / sd
        value = (
            x[i].clip(train.min(axis=0), train.max(axis=0)) if bound_inputs else x[i]
        )
        obs = (value - avg) / sd
        mu = y[:n].mean(axis=0)
        gram = z.T @ z + np.eye(x.shape[1]) * (PENALTY * n)
        cross = z.T @ (y[:n] - mu)
        pred[j, 0] = mu
        for k, idx in enumerate(models.values(), 1):
            coef = np.linalg.solve(gram[np.ix_(idx, idx)], cross[idx])
            pred[j, k] = mu + obs[idx] @ coef
    pred[:, :, -1] = pred[:, :, -1].clip(0, 1)
    if y.shape[1] == 3:
        pred[:, :, 1] = np.maximum(pred[:, :, 1], 0)
    return test, pred, completed[test]


def forecast(prepared, nav, edit, horizon, bound_inputs=False):
    days, signals, models = prepared
    p = np.array([nav.get(d, np.nan) for d in days])
    valid = np.flatnonzero(np.isfinite(p))
    if (
        not len(valid)
        or len(valid) != valid[-1] - valid[0] + 1
        or not np.all(p[valid] > 0)
    ):
        raise ValueError("Missing benchmark session within NAV history or no overlap")
    r = np.diff(p) / p[:-1]
    times, exits, xs, ys = [], [], [], []
    skipped = 0
    for t, finish, f in signals:
        start = t + 1
        if t - valid[0] < 63 or finish > valid[-1]:
            continue
        if not np.isfinite(f).all() or (horizon != 1 and finish - start < 2):
            skipped += 1
            continue
        times.append(t)
        exits.append(finish)
        xs.append(
            [
                p[t] / p[t - 21] - 1,
                r[t - 21 : t].std(ddof=1),
                p[t] / p[t - 62 : t + 1].max() - 1,
                *f,
            ]
        )
        y = [p[finish] / p[start] - 1]
        if horizon != 1:
            y.append(np.std(r[start:finish], ddof=1) * np.sqrt(252))
        y.append(float(p[start + 1 : finish + 1].min() <= 0.95 * p[start]))
        ys.append(y)
    x, y = np.array(xs), np.array(ys)
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Nonfinite training data")
    test, pred, completed = predict(x, y, times, exits, models, bound_inputs)
    ts, ends = np.array(times)[test], np.array(exits)[test]
    dates = [days[t].isoformat() for t in ts]
    flags = x[test, 7 : 7 + len(FLAGS)] > 0
    starts = flags & ~np.vstack([np.zeros_like(flags[:1]), flags[:-1]])
    meta = dict(
        weeks=len(test),
        firstEntry=str(days[ts[0] + 1]),
        lastExit=str(days[ends[-1]]),
        lastEdit=str(edit) if edit else None,
        weeksAfterEdit=sum(days[t] > edit for t in ts) if edit else None,
        skipped=skipped,
        breaches=int(y[test, -1].sum()),
        flagRuns=dict(zip(FLAGS, starts.sum(axis=0).tolist())),
    )
    if horizon is None and np.array_equal(ends[:-1], ts[1:] + 1):
        meta["sizing"] = simulate(p, ts + 1, ends, pred[:, :, 1], ["mean", *models])
    return dict(
        dates=dates,
        entries=[str(days[t + 1]) for t in ts],
        exits=[str(days[t]) for t in ends],
        completed=completed,
        meta=meta,
        pred=pred,
        out=y[test],
        loss=(pred - y[test, None, :]) ** 2,
    )


def save_forecasts(path, curves, models, targets):
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["strategy", "signal", "entry", "exit", "training_size"]
            + [f"{m}_{k}" for m in ["actual", *models] for k in targets]
        )
        for name, c in curves.items():
            for i, d in enumerate(c["dates"]):
                writer.writerow(
                    [
                        name,
                        d,
                        c["entries"][i],
                        c["exits"][i],
                        c["completed"][i],
                        *c["out"][i],
                        *c["pred"][i].ravel(),
                    ]
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "nav_dir",
        type=Path,
        help="Directory with one Composer JSON or date,nav CSV per strategy",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=ROOT / "tests/testdata/benchmark-data-full.json",
    )
    parser.add_argument(
        "--prices-only",
        action="store_true",
        help="Omit external VIX and breakeven families",
    )
    parser.add_argument(
        "--horizon",
        type=int,
        choices=[1, 5, 21, 63],
        help="Fixed sessions from entry. Default is the next weekly rebalance",
    )
    parser.add_argument(
        "--shock-control",
        action="store_true",
        help="Add a diagonal-covariance stock/bond shock to all control sets",
    )
    parser.add_argument(
        "--bound-inputs",
        action="store_true",
        help="Clip each new predictor to its expanding training range",
    )
    parser.add_argument("--output", type=Path, default=HERE / "output")
    parser.add_argument("--draws", type=int, default=5000)
    args = parser.parse_args()
    files = sorted([*args.nav_dir.glob("*.json"), *args.nav_dir.glob("*.csv")])
    if not files or len({f.stem for f in files}) != len(files) or args.draws < 100:
        parser.error(
            "Provide uniquely named NAV files and at least 100 bootstrap draws"
        )
    features = groups(not args.prices_only, args.shock_control)
    data, rows, stamps = market_data(args.benchmark, not args.prices_only)
    prepared = prepare(data, rows, features, args.horizon, args.shock_control)
    curves = {}
    for path in files:
        try:
            curves[path.stem] = forecast(
                prepared, *read_nav(path), args.horizon, args.bound_inputs
            )
        except (ValueError, KeyError) as error:
            raise ValueError(f"{path.name}: {error}") from error
    targets = (
        ["return", "breach"]
        if args.horizon == 1
        else ["return", "volatility", "breach"]
    )
    models = ["mean", *prepared[-1]]
    blocks = 26 if args.horizon == 63 else 13
    results = summarize(curves, models, targets, blocks, args.draws)
    results["settings"] = dict(
        horizon=args.horizon or "weekly",
        features=features,
        shockControl=args.shock_control,
        boundInputs=args.bound_inputs,
        minTrain=MIN_TRAIN,
        penalty=PENALTY,
        blockWeeks=blocks,
        draws=args.draws,
        hashes=stamps,
        navHashes={f.name: sha(f) for f in files},
        programs={name: sha(HERE / name) for name in ("evaluate.py", "scoring.py")},
    )
    output = args.output / str(args.horizon or "weekly")
    if args.prices_only:
        output = output / "prices-only"
    if args.shock_control:
        output = output / "shock-control"
    if args.bound_inputs:
        output = output / "bound-inputs"
    output.mkdir(exist_ok=True, parents=True)
    (output / "results.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
    save_forecasts(output / "forecasts.csv", curves, models, targets)
    print("Median % reduction in squared error vs controls", *targets)
    for name, metrics in results["summary"].items():
        print(
            f"{name:18}",
            *[
                (
                    f"{v['median']:+.2f} ({v['improved']}/{v['defined']})"
                    if v["median"] is not None
                    else "undefined"
                )
                for v in metrics.values()
            ],
        )
    print("Saved", output)


if __name__ == "__main__":
    main()
