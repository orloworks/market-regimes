"""Audit historical flags against dated references without changing any detector."""

import csv
import json
from bisect import bisect_left, bisect_right
from itertools import groupby

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from episodes import DELAYS, continuation, reference_capture
from inputs import HERE, ROOT, market_data, public_file, sha
from reaction import REFERENCES, WARMUP

# Entry limit in sessions and minimum coverage in tests/convergence.test.ts.
GATES = {
    "crisis": (10, 0.4),
    "volatile": (15, 0.5),
    "inflationary": (25, 0.3),
    "qe": (90, 0),
}


def sustained(values, level, length, start, end):
    """Date a run retrospectively on the source's observation calendar."""
    days = sorted(d for d in values if d <= end)
    windows = []
    for high, group in groupby(days, lambda day: values[day] > level):
        run = list(group)
        if high and len(run) >= length and run[0] >= start:
            windows.append(dict(start=run[0], end=run[-1]))
    return windows


def table(signal, target):
    """One confusion table on matched observations. Unknown signals do not count as off."""
    valid = np.isfinite(signal)
    on = signal[valid] > 0
    inside = target[valid]
    hits = int((on & inside).sum())
    active, marked = int(on.sum()), int(inside.sum())
    return dict(
        observations=len(on),
        active=active,
        marked=marked,
        hits=hits,
        coverage=hits / marked if marked else None,
        shareInside=hits / active if active else None,
        outsideRate=(active - hits) / (len(on) - marked) if len(on) > marked else None,
    )


def stress_levels(hashes):
    path = public_file("OFR-FSI.csv")
    hashes[path.name] = sha(path)
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["Date"]: float(r["OFR FSI"]) for r in csv.DictReader(f)}


def purchase_windows(windows):
    """Replace only QE1's project response period with announcement through MBS completion."""
    return [dict(start="2008-11-25", end="2010-03-31"), *windows[1:]]


def stress_agreement(days, ages, levels):
    """OFR defines positive global FSI as above-average stress. Evaluation only."""
    fsi = np.array([levels.get(day, np.nan) for day in days])
    observed = np.isfinite(fsi)
    if not observed.any():
        raise ValueError("No matching OFR dates")
    rows = {}
    for name, age in ages.items():
        valid = observed & np.isfinite(age)
        on = age[valid] > 0
        stressed = fsi[valid] > 0
        stats = table(on, stressed)
        stats["stressWhenOff"] = float(stressed[~on].mean()) if (~on).any() else None
        stats["phi"] = (
            float(np.corrcoef(on, stressed)[0, 1])
            if len(on) and on.min() != on.max() and stressed.min() != stressed.max()
            else None
        )
        rows[name] = stats
    return dict(missing=[d for d, ok in zip(days, observed) if not ok], states=rows)


def masks(days, windows):
    """Map inclusive source dates to closes and intervals with both ends inside."""
    labels = np.zeros(len(days), bool)
    intervals = np.zeros(len(days) - 1, bool)
    for w in windows:
        a = bisect_left(days, w["start"])
        b = bisect_right(days, w["end"]) - 1
        if (
            w["start"] < days[0]
            or w["end"] > days[-1]
            or b <= a
            or labels[a : b + 1].any()
        ):
            raise ValueError(f"Expected complete, disjoint dated windows: {w}")
        labels[a : b + 1] = True
        intervals[a:b] = True
    return labels, intervals


def overlap(days, age, windows):
    """Score inclusive daily labels, then the intervals between the target closes."""
    labels, intervals = masks(days, windows)
    delays = {}
    for d in DELAYS:
        # Decision t earns the interval starting at t+d, including delayed exits.
        stats = table(age[: -d - 1], intervals[d:])
        detail = reference_capture(days, age, windows, d)["windows"]
        if len(detail) != len(windows) or stats["hits"] != sum(
            w["held"] for w in detail
        ):
            raise ValueError("Missing signal or inconsistent reference interval counts")
        delays[d] = dict(**stats, windows=detail)
    return dict(closes=table(age, labels), delays=delays)


def gate(name, days, age, spy, window):
    """Independently replay the repo's smoke criteria on the corrected inputs."""
    first = a = bisect_left(days, window["start"])
    b = bisect_right(days, window["end"])
    limit, floor = GATES[name]
    if name == "crisis":
        for i in range(a, b):
            high = max(spy[max(0, i - 251) : i + 1])
            if (spy[i] - high) / high <= -0.15:
                a = i
                break
        if window.get("tier") == "nber-silent":
            limit, floor = 30, 0
    if b <= a or not np.isfinite(age[a:b]).all():
        raise ValueError("Incomplete gate window")
    on = np.flatnonzero(age[a:b] > 0)
    lag = int(on[0]) if len(on) else None
    coverage = len(on) / (b - a)
    return dict(
        start=days[first],
        anchor=days[a],
        lag=lag,
        coverage=coverage,
        passed=lag is not None and lag <= limit and coverage >= floor,
    )


def shock_states(prices):
    """Independent NumPy calculation using the 252 returns strictly before each pair."""
    returns = np.diff(np.log(prices), axis=0)
    scores = np.full_like(prices, np.nan, dtype=float)
    for i in range(252, len(returns)):
        prior = returns[i - 252 : i]
        delta = returns[i] - prior.mean(axis=0)
        cov = np.cov(prior, rowvar=False)
        scores[i + 1, 0] = delta @ np.linalg.solve(cov, delta)
        scores[i + 1, 1] = np.mean(delta**2 / cov.diagonal())
    windows = sliding_window_view(scores, 253, axis=0)
    active = np.full_like(scores, np.nan)
    # Strictly greater than at least 202 of 252 prior readings. Ties do not count.
    higher = (windows[:, :, -1:] > windows[:, :, :-1]).sum(axis=2)
    active[252:] = np.where(np.isfinite(windows).all(axis=2), higher >= 202, np.nan)
    return active


def remaining(age):
    """First day-two decisions and all established decisions, including failed entries."""
    first = np.zeros(len(age), bool)
    first[2:] = (age[2:] == 2) & (age[1:-1] == 1) & (age[:-2] == 0)
    out = {}
    for d in DELAYS:
        outcome, _, _ = continuation(age, delay=d, hold=1)
        stats = {}
        for key, mask in (("dayTwo", first), ("established", age >= 2)):
            valid = mask & np.isfinite(outcome)
            indices = np.flatnonzero(valid)
            stats[key] = dict(
                decisions=len(indices),
                censored=int((mask & ~valid).sum()),
                activeAtFill=int((age[indices + d] == age[indices] + d).sum()),
                fullInterval=int(outcome[valid].sum()),
            )
        out[d] = stats
    return out


def volatility_check(prices, signals, reference, horizon=21):
    """Separate outcome. Annualized SPY volatility of returns strictly after entry."""
    vol = sliding_window_view(np.diff(prices) / prices[:-1], horizon).std(
        axis=1, ddof=1
    ) * np.sqrt(252)
    high = vol >= 0.20
    trailing = np.r_[np.full(horizon, np.nan), high]
    # high[j] uses prices j through j+horizon. Entry is at j = t+d.
    result = {}
    for d in DELAYS:
        outcome = high[horizon + d :]
        outside = ~reference[horizon + d : len(high)]
        result[d] = {}
        for name, signal in dict(signals, trailing=trailing).items():
            decision = signal[horizon : len(high) - d]
            result[d][name] = dict(
                all=table(decision, outcome),
                # Ex post attribution only. Never use target membership for entry.
                outside=table(decision[outside], outcome[outside]),
            )
    return result


def audit():
    data, rows, hashes = market_data(
        ROOT / "tests/testdata/benchmark-data-full.json", True, states=True
    )
    days = data["dates"][WARMUP:]
    spy = np.array(data["spy"]["prices"])
    ages = {
        k: np.array([r["ages"][k] for r in rows[WARMUP:]], float)
        for k in rows[0]["ages"]
    }
    published = bisect_left(days, "2010-01-01")
    ages["vixRunAbove3422"][:published] = np.nan
    windows, gates, results = {}, {}, {}
    for name in REFERENCES:
        path = ROOT / f"tests/testdata/targets/{name}-regime-dates.json"
        hashes[path.name] = sha(path)
        windows[name] = json.loads(path.read_text())["eventWindows"]
        gates[name] = [
            gate(name, days, ages[name], spy[WARMUP:], w) for w in windows[name]
        ]
        results[name] = overlap(days, ages[name], windows[name])

    with public_file("T10YIE.csv").open() as f:
        rates = {
            r["observation_date"]: float(r["T10YIE"])
            for r in csv.DictReader(f)
            if r["T10YIE"] not in ("", ".")
        }
    for name, source, level, length, simple in (
        ("volatile", data["vix"], 30, 10, "vix"),
        ("inflationary", rates, 2.5, 65, "breakeven10y"),
    ):
        reconstructed = sustained(source, level, length, days[0], days[-1])
        expected = [dict(start=w["start"], end=w["end"]) for w in windows[name]]
        if not expected or reconstructed != expected:
            raise ValueError(f"{name} reference dates changed: {reconstructed}")
        results[simple] = overlap(days, ages[simple], reconstructed)

    # Reference sensitivity only. None of these dates are inputs to the signals.
    # See docs/historical-label-sources.md for the original source conventions.
    nber = [
        dict(start="2008-01-01", end="2009-06-30"),
        dict(start="2020-03-01", end="2020-04-30"),
    ]
    results["crisisNberMonths"] = overlap(days, ages["crisis"], nber)
    results["qeWithOriginalProgramOne"] = overlap(
        days, ages["qe"], purchase_windows(windows["qe"])
    )
    later = days[published:]
    whaley = sustained(data["vix"], 34.22, 21, later[0], later[-1])
    for name in ("volatile", "vixRunAbove3422"):
        results[name + "Whaley"] = overlap(later, ages[name][published:], whaley)

    independent = shock_states(np.column_stack((spy, data["tlt"]["prices"])))[WARMUP:]
    for i, name in enumerate(("turbulence", "magnitudeSurprise")):
        if not np.isfinite(ages[name]).all() or not np.array_equal(
            independent[:, i], ages[name] > 0
        ):
            raise ValueError(f"{name} does not match the independent calculation")

    signals = {k: ages[k] for k in ("volatile", "vix", "highVolProbability")}
    levels = stress_levels(hashes)
    return dict(
        first=days[0],
        last=days[-1],
        sessions=len(days),
        hashes=hashes,
        gates=gates,
        overlap=results,
        stress=stress_agreement(days, ages, levels),
        remaining={k: remaining(age) for k, age in ages.items()},
        volatility=volatility_check(
            spy[WARMUP:], signals, masks(days, windows["volatile"])[1]
        ),
    )


if __name__ == "__main__":
    report = audit()
    path = HERE / "output/labels.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name, cases in report["gates"].items():
        print(name, sum(r["passed"] for r in cases), "of", len(cases), "gates passed")
    for name, entry in report["overlap"].items():
        d = entry["delays"][1]
        print(
            name,
            d["hits"],
            "hits in",
            d["marked"],
            "target and",
            d["active"],
            "active intervals",
        )
    print("Saved", path)
