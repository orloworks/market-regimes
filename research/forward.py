"""Freeze a local prospective experiment, record one completed close, or score prior calls."""

import argparse
import fcntl
import gzip
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np
from daily import MIN_DAYS, MIN_EPISODES, MIN_TRAIN, controls, ridge_forecasts
from episodes import DELAYS, FEE
from evaluate import PENALTY
from forward_feed import COMPOSER, append_marks, collect, session_dates
from forward_score import MIN_AGE, summarize
from inputs import HERE, ROOT, sha

SIGNALS = ("turbulence", "magnitudeSurprise")
WARMUP = 756
DEFAULT = ROOT.parent if ROOT.name == "runtime" else HERE / "output/forward"
SCRIPTS = (
    "forward.py",
    "forward_feed.py",
    "forward_score.py",
    "forward_setup.py",
    "inputs.py",
    "evaluate.py",
    "daily.py",
    "episodes.py",
    "scoring.py",
    "shocks.mjs",
)
FILES = [
    "dist/index.mjs",
    *["research/" + name for name in SCRIPTS],
    "research/requirements.txt",
    "research/forward_requirements.txt",
]


def dependencies():
    return {name: version(name) for name in ("numpy", "pandas", "exchange_calendars")}


def now():
    return datetime.now(timezone.utc)


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def copy_runtime(destination):
    for name in FILES:
        dst = destination / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dst)
    lib = "node_modules/nanuquant-ts"
    shutil.copytree(ROOT / lib, destination / lib)


def freeze(store, nav_dir, weekly=None):
    """Only public Composer definitions from the source directory paired with the pilot."""
    if store.exists():
        raise FileExistsError(f"Study already exists: {store}")
    store.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=store.parent) as temp:
        staging = Path(temp) / "new"
        staging.mkdir(mode=0o700)
        (staging / "scores").mkdir()
        (staging / "sessions").mkdir()
        cohort = {}
        for p in sorted(nav_dir.glob("*.json")):
            src = nav_dir.parent / "sources" / p.name
            source = json.loads(src.read_text())
            old = json.loads(p.read_text())
            name = p.stem
            if (
                name in ("SPY", "TLT")
                or source["step"] != "root"
                or set(old["dvm_capital"]) != {source["id"]}
            ):
                raise ValueError(f"Invalid source/backtest pair for {name}")
            shutil.copyfile(src, staging / "scores" / p.name)
            cohort[name] = {
                "score": sha(src),
                "pilot": sha(p),
                "edit": old["last_semantic_update_at"],
            }
        if weekly is not None:
            expected = json.loads(weekly.read_bytes())["settings"]["navHashes"]
            if {f"{k}.json": v["pilot"] for k, v in cohort.items()} != expected:
                raise ValueError("Pilot cohort differs from the weekly archive")
        if not cohort:
            raise ValueError(
                "Expected public Composer backtests and paired definitions"
            )
        copy_runtime(staging / "runtime")
        manifest = {
            "frozenAt": now().isoformat(),
            "cohort": cohort,
            "signals": SIGNALS,
            "minAge": MIN_AGE,
            "dependencies": dependencies(),
            "primary": "return",
            "secondary": "absoluteMove",
            "delays": DELAYS,
            "warmup": WARMUP,
            "penalty": PENALTY,
            "minTrain": MIN_TRAIN,
            "minDays": MIN_DAYS,
            "minEpisodes": MIN_EPISODES,
            "oneWayFee": FEE,
            "composer": COMPOSER,
            "engine": {
                str(p.relative_to(staging / "runtime")): sha(p)
                for p in sorted((staging / "runtime").rglob("*"))
                if p.is_file()
            },
        }
        (staging / "manifest.json").write_bytes(encode(manifest))
        staging.rename(store)
    print(f"Frozen {len(cohort)} public strategies in {store}")


def verify(store):
    manifest = json.loads((store / "manifest.json").read_bytes())
    if manifest["dependencies"] != dependencies():
        raise ValueError("Study dependencies changed. Restore the frozen requirements.")
    for file, expected in manifest["engine"].items():
        if sha(ROOT / file) != expected:
            raise ValueError(f"Study code changed: {file}. Run the frozen runtime.")
    scores = {}
    for name, meta in manifest["cohort"].items():
        path = store / "scores" / (name + ".json")
        if sha(path) != meta["score"]:
            raise ValueError(f"Definition changed: {name}")
        scores[name] = json.loads(path.read_bytes())
    return scores


def signals(dates, prices):
    feed = {
        "dates": dates,
        "spy": {"prices": prices["SPY"]},
        "tlt": {"prices": prices["TLT"]},
    }
    proc = subprocess.run(
        ["node", HERE / "shocks.mjs"],
        input=encode(feed),
        stdout=subprocess.PIPE,
        check=True,
    )
    readings = json.loads(proc.stdout)
    age = np.array([readings[k]["ages"] for k in SIGNALS], float).T
    if age.shape != (len(dates), len(SIGNALS)) or not np.isfinite(age[WARMUP:]).all():
        raise ValueError("Missing state in usable history")
    return age, {
        k: {"age": int(age[-1, i]), "reading": readings[k]["reading"]}
        for i, k in enumerate(SIGNALS)
    }


def forecast(nav, spy, tlt, age):
    """Fit only through labels ending on or before this close. Never construct a future return."""
    p = np.full(len(spy), np.nan)
    p[-len(nav) :] = nav
    x = controls(p, np.asarray(spy), np.asarray(tlt))
    first = max(WARMUP, len(p) - len(nav) + 63)
    if not np.isfinite(x[first:]).all():
        raise ValueError("Invalid strategy or benchmark controls")
    out = {}
    for delay in DELAYS:
        # Training signal i exits at i+d+1. The current feature row has no label.
        t = np.arange(first, len(p) - delay - 1)
        n = len(t)
        if n < MIN_TRAIN:
            raise ValueError("Insufficient completed daily outcomes")
        r = p[t + delay + 1] / p[t + delay] - 1
        rows = np.r_[t, len(p) - 1]
        y = np.column_stack([r, abs(r)])
        mean, base, model = ridge_forecasts(
            x[rows],
            (age[rows] > 0).astype(float),
            np.vstack([y, [0.0, 0.0]]),
            np.array([n]),
            np.array([n]),
        )
        out[str(delay)] = dict(
            trained=n,
            mean=mean[0].tolist(),
            controls=base[0].tolist(),
            **{k: model[0, j].tolist() for j, k in enumerate(SIGNALS)},
        )
    return out


def load(store):
    """Reconstruct the recorded path, rejecting deletions or changes within the chain."""
    prior = sha(store / "manifest.json")
    manifest = json.loads((store / "manifest.json").read_bytes())
    names = set(manifest["cohort"])
    previous_time = datetime.fromisoformat(manifest["frozenAt"])
    dates, history, records = [], {}, {}
    for file in sorted((store / "sessions").glob("*.json.gz")):
        item = json.loads(gzip.decompress(file.read_bytes()))
        checksum = item.pop("checksum")
        days = item["dates"]
        captured = datetime.fromisoformat(item["recordedAt"])
        if (
            checksum != sha256(encode(item)).hexdigest()
            or item["previous"] != prior
            or not previous_time <= captured < datetime.fromisoformat(item["deadline"])
            or not days
            or days != sorted(set(days))
            or days[-1] + ".json.gz" != file.name
            or (dates and days[0] <= dates[-1])
            or set(item["marks"]) != names | {"SPY", "TLT"}
            or set(item["forecasts"]) != names
            or set(item["states"]) != set(SIGNALS)
        ):
            raise ValueError(f"Broken recording chain at {file.name}")
        for name, marks in item["marks"].items():
            # Only the initial strategy NAV can start later than the market.
            minimum = 1 if not dates and name in names else len(days)
            if not minimum <= len(marks) <= len(days):
                raise ValueError(f"Misaligned marks for {name} at {file.name}")
            history.setdefault(name, []).extend(marks)
        dates.extend(days)
        records[len(dates) - 1] = item
        previous_time = captured
        prior = sha(file)
    return prior, dates, history, records


def save(file, item):
    # A completed gzip becomes visible atomically. A second writer cannot replace a forecast.
    with tempfile.NamedTemporaryFile(dir=file.parent) as pending:
        checksum = sha256(encode(item)).hexdigest()
        pending.write(gzip.compress(encode(dict(item, checksum=checksum)), mtime=0))
        pending.flush()
        os.fsync(pending.fileno())
        if now() >= datetime.fromisoformat(item["deadline"]):
            raise ValueError(
                "The next session has opened. Refusing to backdate a forecast."
            )
        os.link(pending.name, file)


def record(store):
    window = session_dates(now())
    if window is None:
        print("No eligible completed session before the next open.")
        return
    dates, deadline = window
    path = store / "sessions" / (dates[-1] + ".json.gz")
    if path.exists():
        print("Already recorded", dates[-1])
        return
    scores = verify(store)
    prior, past, history, _ = load(store)
    if dates[: len(past)] != past:
        raise ValueError("Exchange calendar no longer matches recorded history")
    raw = collect(dates, scores)
    added = len(dates) - len(past)
    prices = append_marks(history, raw, added)
    age, last = signals(dates, prices)
    forecasts = {
        name: forecast(prices[name], prices["SPY"], prices["TLT"], age)
        for name in scores
    }
    item = {
        "recordedAt": now().isoformat(),
        "deadline": deadline.isoformat(),
        "previous": prior,
        "dates": dates[len(past) :],
        "marks": {k: v[-added:] for k, v in prices.items()},
        # Preserve both neighboring raw marks at each vendor splice.
        "asReported": {k: v[-added - 1 :] for k, v in raw.items()} if past else {},
        "states": last,
        "forecasts": forecasts,
    }
    save(path, item)
    print(f"Recorded {dates[-1]} for {len(scores)} strategies.", last)


def report(store):
    verify(store)
    _, dates, history, records = load(store)
    if not dates:
        print("No sessions recorded.")
        return
    result = summarize(dates, history, records)
    path = store / "report.json"
    with tempfile.NamedTemporaryFile(dir=store, delete=False) as tmp:
        tmp.write(json.dumps(result, indent=2, allow_nan=False).encode())
    os.replace(tmp.name, path)
    print("Prospective study:", {k: v for k, v in result.items() if k != "strategies"})
    print("Report:", path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=DEFAULT)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument(
        "nav_dir",
        type=Path,
        help="Archived Composer public bt directory with sibling sources/",
    )
    init.add_argument(
        "--weekly",
        type=Path,
        help="Require the exact NAV hashes from weekly results.json",
    )
    sub.add_parser("record")
    sub.add_parser("report")
    args = parser.parse_args()
    store = args.store.resolve()
    if args.command == "init":
        freeze(store, args.nav_dir, args.weekly)
        return
    with (store / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.command == "record":
            record(store)
        report(store)


if __name__ == "__main__":
    main()
