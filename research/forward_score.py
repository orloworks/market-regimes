"""Settle only predictions actually made, without generating any new forecasts."""

import numpy as np
from daily import MIN_DAYS, MIN_EPISODES, TARGETS, assess, attribution, gain
from episodes import DELAYS, trades

MIN_AGE = 2


def eligible_dates(records, signal, delay, last):
    active = sorted(
        i for i, item in records.items() if item["states"][signal]["age"] >= MIN_AGE
    )
    mature = [i for i in active if i + delay + 1 <= last]
    scored = [i for i in mature if i + delay in records and i + delay + 1 in records]
    return scored, {
        "qualified": len(active),
        "pending": len(active) - len(mature),
        "missing": len(mature) - len(scored),
        "settled": len(scored),
    }


def first_review(records, signal, scored):
    """One primary look. Freeze the prefix as soon as both sample requirements hold."""
    runs = set()
    for n, t in enumerate(scored, 1):
        start = t - records[t]["states"][signal]["age"] + 1
        # A reconstructed start in a gap or before launch isn't an observed run.
        if (
            start in records
            and start - 1 in records
            and records[start - 1]["states"][signal]["age"] == 0
        ):
            runs.add(start)
        if n >= MIN_DAYS and len(runs) >= MIN_EPISODES:
            return scored[:n], len(runs), True
    return scored, len(runs), False


def losses(records, p, name, key, delay, days):
    if not days:
        return {}
    t = np.asarray(days)
    r = p[t + delay + 1] / p[t + delay] - 1
    actual = np.column_stack([r, abs(r)])
    predictions = [records[i]["forecasts"][name][str(delay)] for i in days]
    return {
        model: (actual - np.array([q[model] for q in predictions])) ** 2
        for model in ("mean", "controls", key)
    }


def summarize(dates, history, records):
    first = min(records)
    last = max(records)
    initial = records[first]
    names = list(initial["forecasts"])
    recorded = {dates[i] for i in records}
    curves = {}
    for name in names:
        p = np.full(len(dates), np.nan)
        p[-len(history[name]) :] = history[name]
        curves[name] = p
    result = {
        "first": dates[first],
        "latest": dates[last],
        "sessions": len(records),
        "skipped": last - first + 1 - len(records),
        "skippedDates": [dates[i] for i in range(first, last + 1) if i not in records],
        "signals": {},
        "strategies": {n: {} for n in names},
    }
    cases = []
    primary_ready = True
    for key in initial["states"]:
        age = np.full(last + 1, np.nan)
        for t, item in records.items():
            age[t] = item["states"][key]["age"]
        signal = {"current": records[last]["states"][key], "delays": {}}
        result["signals"][key] = signal
        # Forecast scoring never uses future age. Execution diagnostics use
        # observed off signals and censor gaps, including a missing exit fill.
        gate = np.maximum(0, age - MIN_AGE + 1)
        for name, p in curves.items():
            events = [e for e in trades(gate, p, dates) if e["exit"] in recorded]
            result["strategies"][name][key] = {"trades": events, "delays": {}}
        for delay in DELAYS:
            days, counts = eligible_dates(records, key, delay, last)
            window, runs, ready = first_review(records, key, days)
            if delay == 1:
                primary_ready &= ready
            counts.update(
                reviewThrough=dates[window[-1] + delay + 1] if ready else None,
                reviewRuns=runs,
                reviewDays=len(window),
            )
            signal["delays"][str(delay)] = counts
            for name, p in curves.items():
                errors = losses(records, p, name, key, delay, window)
                scores = {}
                result["strategies"][name][key]["delays"][str(delay)] = scores
                if delay == 1 and errors:
                    # Partition only after scoring all calls, including early reversals.
                    attribution(
                        scores,
                        np.array(window),
                        age,
                        np.stack([errors["controls"], errors[key]], axis=-1),
                    )
                for j, target in enumerate(TARGETS):
                    row = {"gain": None, "vsMean": None}
                    scores[target] = row
                    if not errors:
                        continue
                    b, m = errors["controls"][:, j], errors[key][:, j]
                    row.update(gain=gain(b, m), vsMean=gain(errors["mean"][:, j], m))
                    if ready and delay == 1 and j == 0 and row["gain"] is not None:
                        cases.append((row, np.array(window), np.column_stack([b, m])))
    # Test the primary family together only after both signals have accrued
    # their fixed sample. The inference calendar also stops at that review.
    result["primaryReview"] = "collecting"
    if primary_ready:
        result["primaryReview"] = "inconclusive"
    if primary_ready and len(cases) == len(names) * len(result["signals"]):
        end = max(days[-1] for _, days, _ in cases)
        critical = assess(cases, end + 1)
        complete = critical is not None and all(
            "jointInterval" in row for row, _, _ in cases
        )
        if complete:
            result["primaryReview"] = "complete"
        for row, _, _ in cases:
            row["supported"] = bool(
                complete and row["jointInterval"][0] > 0 and (row["vsMean"] or 0) > 0
            )
    return result
