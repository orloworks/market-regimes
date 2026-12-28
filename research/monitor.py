"""Local confirmed market descriptions and prospective continuous risk forecasts."""

import argparse
import csv
import fcntl
import gzip
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import numpy as np

import forward
from daily import MIN_TRAIN, gain, ridge_forecasts
from forward import encode
from forward_feed import session_dates
from inputs import ARCHIVES, HERE, ROOT, sha
from risk import HORIZONS, TARGETS, bound, features

STORE = ROOT.parent if ROOT.name == "runtime" else HERE / "output/monitor"
EXTRA = (
    "dist/fetch.mjs",
    "research/monitor.mjs",
    "research/monitor.py",
    "research/risk.py",
    "research/reaction.py",
)
MODELS = ("mean", "controls", "vix", "vixMagnitude", "vixTurbulence")


def node(command, data):
    proc = subprocess.run(
        ["node", HERE / "monitor.mjs", command],
        input=encode(data),
        stdout=subprocess.PIPE,
        check=True,
        timeout=360,
    )
    return json.loads(proc.stdout)


def vix_closes(dates):
    """The historical cache may be stale. Require fresh, exact Cboe observations."""
    text = subprocess.check_output(
        ["curl", "-fsSL", "--retry", "2", "--max-time", "60", ARCHIVES["VIX.csv"]],
        text=True,
    )
    values = {}
    for row in csv.DictReader(text.splitlines()):
        day = datetime.strptime(row["DATE"], "%m/%d/%Y").date().isoformat()
        if day in values:
            raise ValueError(f"Duplicate VIX close for {day}")
        values[day] = float(row["CLOSE"])
    closes = [values.get(day, np.nan) for day in dates]
    if not np.isfinite(closes).all() or min(closes) <= 0:
        raise ValueError(f"Incomplete Cboe history through {dates[-1]}")
    return closes


def forecast(nav, spy, tlt, raw, h):
    """Forecast at the final close using only outcomes through that close."""
    p = np.full(len(spy), np.nan)
    p[-len(nav) :] = nav
    x, risk = features(p, spy, tlt, h, len(p) - len(nav))
    ready = np.isfinite(x).all(axis=1) & np.isfinite(raw).all(axis=1)
    last = len(p) - 1
    # Entry at i+1, last return ends at i+1+h. The feature at last has no outcome.
    train = np.flatnonzero(ready[: last - h])
    n = len(train)
    if n < MIN_TRAIN or not ready[last]:
        raise ValueError("Insufficient completed history or missing decision inputs")
    rows = np.r_[train, last]
    y = np.vstack([risk[train + 1], np.zeros(len(TARGETS))])
    if not np.isfinite(y).all():
        raise ValueError("Missing training outcomes")
    out = {"trained": n, "mean": dict(zip(TARGETS, y[:-1].mean(axis=0).tolist()))}
    for key, extra in (
        ("controls", []),
        ("vix", [0]),
        ("vixMagnitude", [0, 1]),
        ("vixTurbulence", [0, 2]),
    ):
        design = np.column_stack([x[rows], raw[rows][:, extra]])
        _, pred, _ = ridge_forecasts(
            design, np.empty((n + 1, 0)), y, np.array([n]), np.array([n])
        )
        out[key] = dict(zip(TARGETS, bound(pred)[0].tolist()))
    return out


def project(dates, history, vix):
    spy, tlt = (np.array(history[k]) for k in ("SPY", "TLT"))
    shots = node(
        "continuous",
        dict(dates=dates, spy=dict(prices=spy.tolist()), tlt=dict(prices=tlt.tolist())),
    )
    raw = np.column_stack([vix, np.asarray(shots, float)])
    if not np.isfinite(raw[forward.WARMUP :]).all():
        raise ValueError("Missing continuous measurements")
    return dict(
        date=dates[-1],
        inputs=dict(zip(("vix", "magnitudeSurprise", "turbulence"), raw[-1].tolist())),
        forecasts={
            name: {str(h): forecast(nav, spy, tlt, raw, h) for h in HORIZONS}
            for name, nav in history.items()
            if name not in ("SPY", "TLT")
        },
    )


def settle(dates, history, recorded, calls):
    """Score only stored predictions. Every close in a realized path must be recorded."""
    result = {}
    for h in HORIZONS:
        done = [i for i in calls if i + 1 + h < len(dates)]
        valid = [i for i in done if all(j in recorded for j in range(i + 1, i + h + 2))]
        summary = dict(
            pending=len(calls) - len(done),
            missing=len(done) - len(valid),
            settled=len(valid),
            strategies={},
        )
        result[str(h)] = summary
        if not valid:
            continue
        names = list(calls[valid[0]]["forecasts"])
        windows = []
        for name in names:
            offset = len(dates) - len(history[name])
            for i in valid:
                start = i + 1 - offset
                if start < 0:
                    raise ValueError(f"Missing entry NAV for {name} at {dates[i + 1]}")
                windows.append(history[name][start : start + h + 1])
        actual = node("realized", windows)
        for k, name in enumerate(names):
            outcomes = actual[k * len(valid) : (k + 1) * len(valid)]
            forecasts = [calls[i]["forecasts"][name][str(h)] for i in valid]
            stats = {}
            for target in TARGETS:
                y = np.array([row[target] for row in outcomes])
                errors = {
                    key: (y - np.array([f[key][target] for f in forecasts])) ** 2
                    for key in MODELS
                }
                stats[target] = dict(
                    mse={k: float(v.mean()) for k, v in errors.items()},
                    vixVsControls=gain(errors["controls"], errors["vix"]),
                    magnitudeBeyondVix=gain(errors["vix"], errors["vixMagnitude"]),
                    turbulenceBeyondVix=gain(errors["vix"], errors["vixTurbulence"]),
                )
            summary["strategies"][name] = stats
    return result


def freeze(store):
    if store.exists():
        raise FileExistsError(f"Monitor already exists: {store}")
    source = store.parent / "forward/manifest.json"
    with tempfile.TemporaryDirectory(dir=store.parent) as temp:
        staging = Path(temp) / "new"
        staging.mkdir(mode=0o700)
        runtime = staging / "runtime"
        forward.copy_runtime(runtime)
        for file in EXTRA:
            shutil.copyfile(ROOT / file, runtime / file)
        for name in ("risk", "descriptions"):
            (staging / name).mkdir()
        manifest = dict(
            frozenAt=forward.now().isoformat(),
            source=sha(source),
            dependencies=forward.dependencies(),
            horizons=HORIZONS,
            delay=1,
            models=MODELS,
            targets=TARGETS,
            engine={
                str(p.relative_to(runtime)): sha(p)
                for p in sorted(runtime.rglob("*"))
                if p.is_file()
            },
        )
        (staging / "manifest.json").write_bytes(encode(manifest))
        staging.rename(store)


def verify(store):
    manifest = json.loads((store / "manifest.json").read_bytes())
    if manifest["source"] != sha(store.parent / "forward/manifest.json"):
        raise ValueError("Return study manifest changed")
    if manifest["dependencies"] != forward.dependencies() or any(
        sha(ROOT / k) != v for k, v in manifest["engine"].items()
    ):
        raise ValueError("Use the frozen monitor runtime and dependencies")
    return manifest


def read_item(path):
    item = json.loads(gzip.decompress(path.read_bytes()))
    checksum = item.pop("checksum")
    if (
        sha256(encode(item)).hexdigest() != checksum
        or path.name != item["date"] + ".json.gz"
        or datetime.fromisoformat(item["recordedAt"])
        >= datetime.fromisoformat(item["deadline"])
    ):
        raise ValueError(f"Invalid monitor record {path.name}")
    return item


def read_risk(store, dates, recorded):
    prior = sha(store / "manifest.json")
    previous_time = datetime.fromisoformat(
        json.loads((store / "manifest.json").read_bytes())["frozenAt"]
    )
    index = {d: i for i, d in enumerate(dates)}
    calls, vix = {}, []
    for path in sorted((store / "risk").glob("*.json.gz")):
        item = read_item(path)
        day = item["date"]
        i = index.get(day)
        captured = datetime.fromisoformat(item["recordedAt"])
        if (
            i not in recorded
            or item["previous"] != prior
            or not item["vix"]
            or not np.isfinite(item["vix"]).all()
            or min(item["vix"]) <= 0
            or item["inputs"]["vix"] != item["vix"][-1]
            or len(vix) + len(item["vix"]) != i + 1
            or item["source"] != sha(store.parent / "forward/sessions" / path.name)
            or set(item["forecasts"]) != set(recorded[i]["forecasts"])
            or item["deadline"] != recorded[i]["deadline"]
            or captured < datetime.fromisoformat(recorded[i]["recordedAt"])
            or captured < previous_time
        ):
            raise ValueError(f"Broken risk record chain at {day}")
        calls[i] = item
        vix.extend(item["vix"])
        prior = sha(path)
        previous_time = captured
    return calls, vix, prior


def record(store, window):
    dates, deadline = window
    source = store.parent / "forward"
    filename = dates[-1] + ".json.gz"
    risk = store / "risk" / filename
    description = store / "descriptions" / filename
    try:
        if not risk.exists():
            _, past, history, recorded = forward.load(source)
            if past != dates:
                raise ValueError(
                    f"Waiting for the original return study through {dates[-1]}"
                )
            if recorded[len(dates) - 1]["deadline"] != deadline.isoformat():
                raise ValueError("Recorded deadline disagrees with exchange calendar")
            _, vix, prior = read_risk(store, past, recorded)
            added = vix_closes(dates[len(vix) :])
            item = project(dates, history, vix + added)
            item.update(
                recordedAt=forward.now().isoformat(),
                deadline=deadline.isoformat(),
                previous=prior,
                source=sha(source / "sessions" / filename),
                vix=added,
            )
            forward.save(risk, item)
    finally:
        # Either feed can fail without invalidating or duplicating the other output.
        if not description.exists():
            item = node("description", dict(dates=dates))
            if item["date"] != dates[-1]:
                raise ValueError("Stale market description")
            item.update(
                recordedAt=forward.now().isoformat(), deadline=deadline.isoformat()
            )
            forward.save(description, item)


def report(store):
    _, dates, history, recorded = forward.load(store.parent / "forward")
    calls, _, _ = read_risk(store, dates, recorded)
    descriptions = sorted((store / "descriptions").glob("*.json.gz"))
    latest = calls[max(calls)] if calls else None
    frozen = datetime.fromisoformat(
        json.loads((store / "manifest.json").read_bytes())["frozenAt"]
    )
    now = forward.now()
    missed = [
        dates[i]
        for i, row in recorded.items()
        if i not in calls and frozen < datetime.fromisoformat(row["deadline"]) <= now
    ]
    result = dict(
        sessions=len(calls),
        missedRiskOnRecordedCloses=missed,
        latestSource=dates[-1] if dates else None,
        description=read_item(descriptions[-1]) if descriptions else None,
        risk=(
            {k: latest[k] for k in ("date", "recordedAt", "inputs", "forecasts")}
            if latest
            else None
        ),
        scores=settle(dates, history, recorded, calls),
    )
    path = store / "report.json"
    with tempfile.NamedTemporaryFile(dir=store, delete=False) as tmp:
        tmp.write(json.dumps(result, indent=2, allow_nan=False).encode())
    os.replace(tmp.name, path)
    print(
        f"{len(calls)} risk sessions, {len(descriptions)} descriptions. Report in {path}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "record", "report"])
    parser.add_argument("--store", type=Path, default=STORE)
    args = parser.parse_args()
    store = args.store.resolve()
    if args.command == "init":
        freeze(store)
        return
    with (store / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        verify(store)
        try:
            if args.command == "record":
                window = session_dates(forward.now())
                if window is not None:
                    record(store, window)
        finally:
            report(store)


if __name__ == "__main__":
    main()
