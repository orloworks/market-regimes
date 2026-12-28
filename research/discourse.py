"""Descriptive calendar-month agreement with US newspaper volatility coverage."""

import json
from collections import defaultdict

import numpy as np

from inputs import HERE, ROOT, market_data, public_file, sha
from reaction import WARMUP

COLUMNS = {
    "overall": "Overall EMV Tracker",
    "crisis": "Financial Crises EMV Tracker",
    "inflationary": "Macro – Inflation EMV Indicator",
    "qe": "Monetary Policy EMV Tracker",
}
FLAGS = (
    "volatile",
    "crisis",
    "inflationary",
    "qe",
    "trendDrawdown",
    "choppy",
    "newsDriven",
)


def newspaper(path):
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = iter(book["EMV Index"].values)
        header = next(rows)
        keys = {key: header.index(label) for key, label in COLUMNS.items()}
        result = {}
        for row in rows:
            if not isinstance(row[0], int):  # Attribution footer
                continue
            month = f"{row[0]:04d}-{row[1]:02d}"
            values = {key: float(row[i]) for key, i in keys.items()}
            if (
                month in result
                or not all(np.isfinite(list(values.values())))
                or values["overall"] <= 0
            ):
                raise ValueError(f"Invalid or duplicate EMV month {month}")
            result[month] = values
        return result
    finally:
        book.close()


def rank(values):
    # Average ranks for ties, particularly the months with no active closes.
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    return (counts.cumsum() - (counts - 1) / 2)[inverse]


def association(x, y):
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None
    return float(np.corrcoef(rank(x), rank(y))[0, 1])


def compare(dates, ages, spy_returns, articles):
    """One row per interior month. Never fill missing flags or repeat monthly outcomes."""
    groups = defaultdict(list)
    for i, day in enumerate(dates):
        groups[day[:7]].append(i)
    months = list(groups)[1:-1]
    if not months or not set(months) <= articles.keys():
        raise ValueError("Need complete EMV coverage of interior months")
    records = []
    for month in months:
        days = groups[month]
        press = articles[month]
        row = dict(month=month, overall=press["overall"])
        row["spyVol"] = float(np.std(spy_returns[days], ddof=1) * np.sqrt(252))
        for name, age in ages.items():
            a = age[days]
            row[name] = float(np.mean(a > 0)) if np.isfinite(a).all() else None
            if name in COLUMNS:
                row[name + "Level"] = press[name]
                row[name + "Share"] = press[name] / press["overall"]
        records.append(row)
    out = {}
    for name in [*ages, "spyVol"]:
        rows = [r for r in records if r[name] is not None]

        def corr(sample, key):
            return association([r[name] for r in sample], [r[key] for r in sample])

        result = dict(months=len(rows), overall=corr(rows, "overall"))
        key = name + "Share" if name in COLUMNS else "overall"
        if name in COLUMNS:
            result.update(
                topicLevel=corr(rows, name + "Level"), topicShare=corr(rows, key)
            )
        mid = len(rows) // 2
        result["halves"] = [corr(rows[:mid], key), corr(rows[mid:], key)]
        out[name] = result
    return dict(first=months[0], last=months[-1], scores=out, monthly=records)


def audit():
    data, states, stamps = market_data(
        ROOT / "tests/testdata/benchmark-data-full.json", True, states=True
    )
    path = public_file("EMV_Data.xlsx")
    ages = {
        name: np.array([r["ages"][name] for r in states[WARMUP:]], float)
        for name in FLAGS
    }
    returns = np.asarray(data["spy"]["returns"])[WARMUP - 1 :]
    result = compare(data["dates"][WARMUP:], ages, returns, newspaper(path))
    result["hashes"] = {**stamps, path.name: sha(path)}
    return result


if __name__ == "__main__":
    result = audit()
    path = HERE / "output/discourse.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["first"], result["last"], json.dumps(result["scores"], indent=2))
