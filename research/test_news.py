"""Offline tests for timing, missing coverage, matched comparisons and forecasts."""

import json
import unittest
from datetime import date
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evaluate import PENALTY
from inputs import HERE
from news import breakage, forecasts, score, technical_misses, year_interval
from news_inputs import alfred, feed_snapshot, mark, plans, session_closes, timestamp


class CalendarTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("exchange_calendars"), "install news requirements")
    def test_early_close_holiday_and_weekend(self):
        dates = ["2026-12-23", "2026-12-24", "2026-12-28"]
        closes = session_closes(dates)
        self.assertEqual(closes[1], timestamp("2026-12-24T13:00:00-05:00"))
        np.testing.assert_equal(mark(closes, [closes[1]]), [np.nan, 1, 0])
        for stamp in [
            "2026-12-24T18:00:01Z",
            "2026-12-25T08:30-05:00",
            "2026-12-27T10:00Z",
        ]:
            np.testing.assert_equal(mark(closes, [timestamp(stamp)]), [np.nan, 0, 1])
        with self.assertRaises(ValueError):
            session_closes([dates[0], dates[-1]])

    def test_tentative_plan_not_realized_calendar(self):
        dates = [
            "2020-03-12",
            "2020-03-13",
            "2020-03-16",
            "2020-03-17",
            "2020-03-18",
            "2020-03-19",
        ]
        # The Sunday intervention does not erase the originally scheduled Wednesday.
        np.testing.assert_equal(
            plans(dates, HERE / "fomc-plans.csv"), [0, 0, 1, 0, np.nan, np.nan]
        )
        with TemporaryDirectory() as folder:
            path = Path(folder) / "schedule.csv"
            path.write_text(
                "year,published,meetingEnds\n2020,2020-03-16,01-01 02-01 03-18 04-01 05-01 06-01 07-01 08-01\n"
            )
            np.testing.assert_equal(
                plans(dates, path), [np.nan, np.nan, np.nan, 0, np.nan, np.nan]
            )

    def test_date_archive_rejects_stale_or_wrong_releases(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "release.txt"
            path.write_text(
                "Release: Test\nRelease Dates:\n---\n2020-01-02\n2020-02-02\n---"
            )
            self.assertEqual(
                len(alfred(path, "Test", date(2020, 1, 4), date(2020, 1, 30))), 2
            )
            for title, end in [
                ("wrong", date(2020, 1, 30)),
                ("Test", date(2020, 2, 3)),
            ]:
                with self.assertRaises(ValueError):
                    alfred(path, title, date(2020, 1, 4), end)


class FeedTests(unittest.TestCase):
    def setUp(self):
        self.dates = ["2026-05-04", "2026-05-05", "2026-05-06", "2026-05-07"]
        self.closes = [timestamp(d + "T20:00Z") for d in self.dates]
        self.coverage = {d: "complete" for d in self.dates}
        self.row = dict(
            source="example",
            eventId="1",
            scope="US",
            topic="policy",
            score=0.6,
            eventAt="2026-05-05T14:00Z",
            firstPublishedAt="2026-05-05T15:00Z",
            revisionAt="2026-05-05T15:00Z",
            receivedAt="2026-05-05T15:01Z",
            scoredAt="2026-05-05T15:02Z",
        )

    def read(self, *rows):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            path.write_text(
                json.dumps(dict(schema=1, coverage=self.coverage, observations=rows))
            )
            return feed_snapshot(path, self.dates, self.closes)

    def test_late_score_cannot_be_backdated(self):
        before, after = self.read(dict(self.row, scoredAt="2026-05-05T20:01Z"))
        np.testing.assert_equal(before, [np.nan, 1, 0, 0])
        np.testing.assert_equal(after, [np.nan, 0, 1, 0])

    def test_latest_revision_by_first_close_only(self):
        def revision(stamp):
            return dict(
                self.row, revisionAt=stamp, receivedAt=stamp, scoredAt=stamp, score=0
            )

        _, series = self.read(revision("2026-05-05T20:01Z"), self.row)
        np.testing.assert_equal(series, [np.nan, 1, 0, 0])
        _, series = self.read(revision("2026-05-05T19:59Z"), self.row)
        np.testing.assert_equal(series, [np.nan, 0, 0, 0])

    def test_outage_is_not_zero_and_invalid_data_fails(self):
        self.coverage[self.dates[1]] = "partial"
        del self.coverage[self.dates[2]]
        np.testing.assert_equal(self.read()[1], [np.nan, np.nan, np.nan, 0])
        for change in [
            dict(score=True),
            dict(score=2),
            dict(receivedAt="2026-05-04T15:01Z"),
            dict(eventAt="2026-05-05T10:00"),
        ]:
            with self.assertRaises(ValueError):
                self.read(dict(self.row, **change))
        with self.assertRaises(ValueError):
            self.read(self.row, self.row)


class ModelTests(unittest.TestCase):
    def test_direct_ridge_with_gaps_and_unsettled_labels(self):
        rng = np.random.default_rng(18)
        x = rng.normal(size=(70, 4))
        signal = np.arange(70, dtype=float) % 2
        signal[18] = np.nan
        y = rng.normal(size=(64, 1))
        y[21] = np.nan
        days, actual, base, extra = forecasts(x, y, 6, signal, 15)
        self.assertNotIn(18, days)
        self.assertIn(21, days)
        self.assertTrue(np.isnan(actual[days == 21]).all())
        j = 40
        train = np.setdiff1d(np.arange(j - 6 + 1), [18, 21])
        for a, pred in [(x, base), (np.column_stack([x, signal]), extra)]:
            z = (a - a[train].mean(axis=0)) / a[train].std(axis=0)
            mu = y[train].mean(axis=0)
            beta = np.linalg.solve(
                z[train].T @ z[train] + len(train) * PENALTY * np.eye(z.shape[1]),
                z[train].T @ (y[train] - mu),
            )
            np.testing.assert_allclose(pred[days == j][0], mu + z[j] @ beta, atol=1e-10)
        y[j - 5 :] = np.nan
        again = forecasts(x, y, 6, signal, 15)
        np.testing.assert_equal(again[0], days)
        np.testing.assert_allclose(again[3][days <= j], extra[days <= j])

    def test_strict_two_sigma_at_realization(self):
        x = np.ones((60, 3))
        x[:, 1] = 0.01
        r = np.zeros(59)
        r[40] = 0.02
        self.assertEqual(technical_misses(x, r, 20)[41], 0)
        r[40] = -0.021
        misses = technical_misses(x, r, 20)
        self.assertEqual(misses[40], 0)
        self.assertEqual(misses[41], 1)
        x[40, 1] = 0
        self.assertTrue(np.isnan(technical_misses(x, r, 20)[41]))

    def test_matching_excludes_unmatched_and_unknown_outcomes(self):
        days = [date(2024, 1, i) for i in [1, 2, 9, 16, 23, 30]]
        misses = np.array([np.nan, 1, 0, 1, 0, 1])
        tags = {"any": np.array([0, 1, 0, 0, 1, np.nan])}
        row = breakage(misses, days, np.array([18, 19, 17, 30, 15, 15]), tags)["any"]
        self.assertEqual((row["days"], row["matched"]), (2, 1))
        self.assertEqual(row["referenceRate"], 0.5)
        self.assertEqual(row["excessPP"], 50)
        self.assertEqual(year_interval(np.ones(5), np.arange(5)), [100, 100])

    def test_brier_clipping_and_event_day_selection(self):
        t = np.arange(10, 14)
        pair = (
            t,
            np.array([[0.0], [1.0], [np.nan], [1.0]]),
            np.zeros((4, 1)),
            np.array([[2.0], [2.0], [0.0], [-1.0]]),
        )
        signal = np.zeros(14)
        signal[11:13] = 1
        row = score(pair, signal, ("miss",), [])
        self.assertEqual((row["events"], row["days"]), (1, 3))
        self.assertEqual(row["targets"]["miss"]["gain"], 100)
        self.assertEqual(row["targets"]["miss"]["allDaysGain"], 0)
