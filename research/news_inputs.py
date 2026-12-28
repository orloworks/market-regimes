"""Offline event adapters. Keep publication, arrival and advance schedules distinct."""

import csv
import json
from bisect import bisect_left
from datetime import date, datetime, timedelta, timezone

import numpy as np

from forward_feed import NY
from inputs import HERE, public_file, sha


def session_closes(dates):
    import exchange_calendars as xc

    cal = xc.get_calendar("XNYS", start=dates[0], end=dates[-1])
    if cal.sessions.strftime("%Y-%m-%d").tolist() != dates:
        raise ValueError("Expected complete XNYS benchmark history")
    return [x.to_pydatetime() for x in cal.closes]


def mark(closes, times):
    """An after-close, weekend or holiday release belongs to the following close."""
    result = np.zeros(len(closes))
    for stamp in times:
        i = bisect_left(closes, stamp)
        if 0 < i < len(closes):
            result[i] = 1
    result[0] = np.nan  # unknown left boundary
    return result


def plans(dates, path):
    """At close t, is a meeting scheduled to end on the day of the t+1 to t+2 return?"""
    by_year = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            year = row["year"]
            ends = {
                date.fromisoformat(f"{year}-{s}").isoformat()
                for s in row["meetingEnds"].split()
            }
            if year in by_year or len(ends) != 8:
                raise ValueError("Expected one eight-meeting schedule per year")
            by_year[year] = date.fromisoformat(row["published"]), ends
    known = np.full(len(dates), np.nan)
    for i, day in enumerate(dates[2:]):
        plan = by_year.get(day[:4])
        # Conservative with date-only publications. Never look at actual statement dates.
        if plan and plan[0] < date.fromisoformat(dates[i]):
            known[i] = float(day in plan[1])
    return known


def validate_span(days, first, last, max_gap):
    if not days or days != sorted(set(days)) or days[0] > first or days[-1] < last:
        raise ValueError("Incomplete or unordered event archive")
    if any(
        b - a > timedelta(days=max_gap)
        for a, b in zip(days, days[1:])
        if a <= last and b >= first
    ):
        raise ValueError("Gap in event archive")


def fed(path, first, last):
    from openpyxl import load_workbook

    result = {"scheduled": [], "unscheduled": [], "minutes": []}
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for key in ("Statements", "Minutes"):
            sheet = book[key]
            sheet.reset_dimensions()
            rows = iter(sheet.values)
            header = next(rows)
            index = header.index("date_time")
            surprise = header.index("Unscheduled") if key == "Statements" else None
            days = []
            for row in rows:
                stamp = row[index].replace(tzinfo=NY)
                if stamp.date() != row[0].date():
                    raise ValueError("USMPD release date mismatch")
                days.append(stamp.date())
                kind = "minutes"
                if surprise is not None:
                    if row[surprise] not in (0, 1):
                        raise ValueError("Missing USMPD scheduling status")
                    kind = "unscheduled" if row[surprise] else "scheduled"
                result[kind].append(stamp)
            validate_span(days, first, last, 110)
    finally:
        book.close()
    return result


def alfred(path, title, first, last):
    """Dates can include revisions. Use only as retrospective outcome labels."""
    text = path.read_text()
    if f"Release: {title}\n" not in text:
        raise ValueError("Unexpected ALFRED release")
    raw = text.split("\nRelease Dates:\n")[-1].splitlines()
    days = [date.fromisoformat(line) for line in raw if line.strip("- ")]
    validate_span(days, first, last, 80)
    return days


def archives(dates, closes):
    hashes = {}

    def source(name):
        path = public_file(name)
        hashes[name] = sha(path)
        return path

    first, last = (date.fromisoformat(dates[i]) for i in (0, -1))
    times = fed(source("USMPD.xlsx"), first, last)
    tags = {name: mark(closes, stamps) for name, stamps in times.items()}
    known = np.maximum.reduce(list(tags.values()))
    for name, rid, title in [
        ("cpi", 10, "Consumer Price Index"),
        ("jobs", 50, "Employment Situation"),
    ]:
        days = alfred(source(f"release_dates_{rid}.txt"), title, first, last)
        # Midnight assigns the calendar date for attribution only. No assumed release time enters a model.
        tags[name] = mark(
            closes, (datetime.combine(day, datetime.min.time(), NY) for day in days)
        )
    tags["any"] = np.maximum.reduce(list(tags.values()))
    path = HERE / "fomc-plans.csv"
    hashes[path.name] = sha(path)
    return tags, known, plans(dates, path), hashes


def timestamp(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("News timestamps must include an offset")
    return stamp.astimezone(timezone.utc)


def feed_snapshot(path, dates, closes):
    """Use the latest version at the first usable close. Never recycle old news as a new event."""
    doc = json.loads(path.read_text())
    if doc["schema"] != 1 or not isinstance(doc["coverage"], dict):
        raise ValueError("Expected news schema 1 and explicit session coverage")
    coverage = doc["coverage"]
    if any(
        date.fromisoformat(day).isoformat() != day or v not in ("complete", "partial")
        for day, v in coverage.items()
    ):
        raise ValueError("Invalid coverage")
    grouped = {}
    for row in doc["observations"]:
        if any(
            not isinstance(row[k], str) or not row[k].strip()
            for k in ("source", "eventId", "scope", "topic")
        ):
            raise ValueError("Expected labeled event")
        event = (row["source"], row["eventId"])
        occurrence, publication, revision, receipt, scored = (
            timestamp(row[k])
            for k in (
                "eventAt",
                "firstPublishedAt",
                "revisionAt",
                "receivedAt",
                "scoredAt",
            )
        )
        if (
            not publication <= revision <= receipt <= scored
            or type(row["score"]) not in (int, float)
            or not 0 <= row["score"] <= 1
        ):
            raise ValueError("Invalid news chronology or relevance score")
        versions = grouped.setdefault(event, {})
        if revision in versions or (
            versions and next(iter(versions.values()))[:2] != (occurrence, publication)
        ):
            raise ValueError("Duplicate or inconsistent event revision")
        versions[revision] = (
            occurrence,
            publication,
            max(occurrence, scored),
            row["score"],
        )
    published, observed = [], []
    for versions in grouped.values():
        i = bisect_left(closes, min(v[2] for v in versions.values()))
        if not 0 < i < len(closes):
            continue
        version = max(r for r, v in versions.items() if v[2] <= closes[i])
        occurrence, publication, available, score = versions[version]
        if score >= 0.5:
            published.append(max(occurrence, publication))
            observed.append(available)
    visible = np.array([coverage.get(day) == "complete" for day in dates])
    return tuple(
        np.where(visible, mark(closes, ts), np.nan) for ts in (published, observed)
    )
