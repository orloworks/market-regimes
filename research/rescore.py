"""Diagnostic slices of completed predictions. Never fit a model using the selected sample."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from scoring import gains, number


def subset(folder, omit, after_edit):
    run = json.loads((folder / "results.json").read_text())
    by_strategy = defaultdict(list)
    with (folder / "forecasts.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            key = row["strategy"]
            edit = run["strategies"][key]["lastEdit"]
            if after_edit and (not edit or row["signal"] <= edit):
                continue
            if any(row["signal"].startswith(month) for month in omit):
                continue
            by_strategy[key].append(row)
    if not by_strategy:
        raise ValueError("No eligible forecasts")
    names = ["mean", "controls", *run["settings"]["features"]]
    scores = []
    for key, rows in by_strategy.items():
        errors = np.array(
            [
                [float(x[m + "_return"]) - float(x["actual_return"]) for m in names]
                for x in rows
            ]
        )
        score = gains((errors**2).sum(axis=0)[:, None])[:, 0]
        scores.append(score)
        yield key, len(rows), dict(zip(names, map(number, score)))
    yield "Median", sum(map(len, by_strategy.values())), dict(
        zip(names, map(number, np.median(scores, axis=0)))
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Directory with forecasts.csv and results.json"
    )
    parser.add_argument(
        "--omit",
        nargs="+",
        default=[],
        help="Omit ISO signal date prefixes (YYYY, YYYY-MM or YYYY-MM-DD)",
    )
    parser.add_argument(
        "--after-edit",
        action="store_true",
        help="Only signals after the strategy's recorded last edit",
    )
    args = parser.parse_args()
    for key, count, values in subset(args.folder, args.omit, args.after_edit):
        print(
            key,
            count,
            json.dumps(
                {k: round(v, 3) if v is not None else None for k, v in values.items()}
            ),
        )
