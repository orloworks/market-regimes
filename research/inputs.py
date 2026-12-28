"""Load only explicitly specified local portfolio data and public historical indicators."""

import csv
import hashlib
import json
import subprocess
from bisect import bisect_left
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = HERE / ".cache"
LEGACY_BENCHMARK = "0d2cdef94accc114f6209fbae53275f20544a27574c6225032d9eb393e8f841e"
ARCHIVES = {
    **{
        f"{sym}-quotes.json": f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1027987200&period2=1777075200&interval=1d&includeAdjustedClose=true"
        for sym in ("SPY", "QQQ")
    },
    "vxoarchive.xls": "https://cdn.cboe.com/resources/us/indices/vxoarchive.xls",
    "VIX.csv": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
    "OEX.csv": "https://cdn.cboe.com/api/global/us_indices/daily_prices/OEX_History.csv",
    "OFR-FSI.csv": "https://www.financialresearch.gov/financial-stress-index/data/fsi.csv",
    "EMV_Data.xlsx": "https://www.policyuncertainty.com/media/EMV_Data.xlsx",
    "USMPD.xlsx": "https://www.frbsf.org/wp-content/uploads/USMPD.xlsx",
    "release_dates_10.txt": "https://alfred.stlouisfed.org/release/downloaddates?rid=10&ff=txt",
    "release_dates_50.txt": "https://alfred.stlouisfed.org/release/downloaddates?rid=50&ff=txt",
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
                    "-A",
                    "Mozilla/5.0 (market-regimes)",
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


def lag_archived_m2(dates, series):
    # The v7 fixture indexes by observation month. Match the v8 two-month lag.
    months = [int(d[:4]) * 12 + int(d[5:7]) for d in dates]
    previous = {}
    out = {"values": [], "yoyGrowth": []}
    for i, month in enumerate(months):
        j = previous.get(month - 2)
        for key in out:
            out[key].append(series[key][j] if j is not None else None)
        previous[month] = i
    return out


def adjust_archived_opens(data, ticker, path):
    chart = json.loads(path.read_text())["chart"]["result"][0]
    quotes = chart["indicators"]["quote"][0]
    dates = [
        datetime.fromtimestamp(t, timezone.utc).date().isoformat()
        for t in chart["timestamp"]
    ]
    asset = data[ticker]
    if dates != data["dates"] or quotes["open"] != asset["opens"]:
        raise ValueError(f"Archive dates or raw {ticker} opens disagree with Yahoo")
    asset["opens"] = [
        op * (adj / raw)
        for op, adj, raw in zip(
            quotes["open"], asset["prices"], quotes["close"], strict=True
        )
    ]


def market_data(fixture, external, *, states=False):
    data = json.loads(fixture.read_text())
    stamps = {
        "benchmark": sha(fixture),
        "bundle": sha(ROOT / "dist/index.mjs"),
        "bridge": sha(HERE / "measure.mjs"),
        "inputs": sha(Path(__file__)),
    }
    if states:
        stamps["mode"] = "states"
        if stamps["benchmark"] == LEGACY_BENCHMARK:
            if external:
                data["m2"] = lag_archived_m2(data["dates"], data["m2"])
                stamps["m2"] = "archived, lagged two months"
                for ticker in ("spy", "qqq"):
                    path = public_file(f"{ticker.upper()}-quotes.json")
                    adjust_archived_opens(data, ticker, path)
                    stamps[path.name] = sha(path)
            else:
                # Offline legacy data lack the raw closes needed to repair opening gaps.
                data["spy"]["opens"] = data["qqq"]["opens"] = [None] * len(
                    data["dates"]
                )
                stamps["newsUnavailable"] = True
        if not external:
            data.pop("m2", None)
            data.pop("vix", None)
            data.pop("breakeven10y", None)
        stamps.setdefault("m2", "as supplied" if data.get("m2") else "price proxy only")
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
        result = node_measure(data, "states" if states else "market")
        with TemporaryDirectory(dir=CACHE) as temp:
            new = Path(temp) / path.name
            new.write_text(json.dumps(result, allow_nan=False))
            new.replace(path)
    result = json.loads(path.read_text())
    if [r["date"] for r in result["rows"]] != data["dates"]:
        raise ValueError("Measurement dates do not match benchmark")
    if states:
        stamps["stateRules"] = result["rules"]
        if stamps.get("newsUnavailable"):
            for row in result["rows"]:
                row["ages"]["newsDriven"] = None
    return data, result["rows"], dict(stamps, detectorVersion=result["version"])
