"""Load only explicitly specified local portfolio data and public historical indicators."""

import csv
import hashlib
import json
import subprocess
from bisect import bisect_left
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / ".cache"
ARCHIVES = {
    "vxoarchive.xls": "https://cdn.cboe.com/resources/us/indices/vxoarchive.xls",
    "VIX.csv": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
    "OEX.csv": "https://cdn.cboe.com/api/global/us_indices/daily_prices/OEX_History.csv",
    "T10YIE.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10YIE&cosd=2003-01-01&coed=2026-04-24",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_file(name):
    CACHE.mkdir(exist_ok=True)
    target = CACHE / name
    if not target.exists():
        with TemporaryDirectory(dir=CACHE) as temp:
            path = Path(temp) / name
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "2",
                    "--max-time",
                    "60",
                    ARCHIVES[name],
                    "-o",
                    path,
                ],
                check=True,
            )
            if path.stat().st_size < 1000:
                raise ValueError(f"Unexpected response for {name}")
            path.replace(target)
    return target


def cboe(name, field):
    with public_file(name).open(newline="") as f:
        return {
            datetime.strptime(row["DATE"], "%m/%d/%Y")
            .date()
            .isoformat(): float(row[field])
            for row in csv.DictReader(f)
        }


def lagged_rates(dates, rates):
    # Strictly earlier observation, with a cap on stale holiday carries. No vintage guarantee.
    observed = sorted(rates)
    usable = {}
    for day in dates:
        pos = bisect_left(observed, day) - 1
        if (
            pos >= 0
            and (date.fromisoformat(day) - date.fromisoformat(observed[pos])).days <= 7
        ):
            usable[day] = rates[observed[pos]]
    return usable


def node_measure(data, mode):
    out = subprocess.run(
        ["node", HERE / "measure.mjs", mode],
        input=json.dumps(data, allow_nan=False),
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def market_data(fixture, external):
    data = json.loads(fixture.read_text())
    stamps = {
        "benchmark": sha(fixture),
        "bundle": sha(ROOT / "dist/index.mjs"),
        "bridge": sha(HERE / "measure.mjs"),
        "inputs": sha(Path(__file__)),
    }
    if external:
        data["vix"] = cboe("VIX.csv", "CLOSE")
        with public_file("T10YIE.csv").open() as f:
            rates = {
                row["observation_date"]: float(row["T10YIE"])
                for row in csv.DictReader(f)
                if row["T10YIE"] not in ("", ".")
            }
        data["breakeven10y"] = lagged_rates(data["dates"], rates)
        if data["dates"][-1] > "2026-04-24":
            raise ValueError(
                "The historical T10YIE download ends 2026-04-24. Use --prices-only for a later fixture."
            )
        stamps.update({key: sha(CACHE / key) for key in ("VIX.csv", "T10YIE.csv")})
    CACHE.mkdir(exist_ok=True)
    key = hashlib.sha256(json.dumps(stamps, sort_keys=True).encode()).hexdigest()
    path = CACHE / f"measurements-{key}.json"
    if not path.exists():
        result = node_measure(data, "market")
        with TemporaryDirectory(dir=CACHE) as temp:
            new = Path(temp) / path.name
            new.write_text(json.dumps(result, allow_nan=False))
            new.replace(path)
    result = json.loads(path.read_text())
    if [r["date"] for r in result["rows"]] != data["dates"]:
        raise ValueError("Measurement dates do not match benchmark")
    return data, result["rows"], dict(stamps, detectorVersion=result["version"])
