"""Timing and independent numerical checks for the daily episode study."""

import unittest
import numpy as np

from daily import assess, attribution, compare, predictions, ridge_forecasts, status
from episodes import (
    continuation,
    episodes,
    exposure_test,
    qualify,
    reference_capture,
    timing,
    trades,
)
from evaluate import PENALTY
from inputs import lag_archived_m2


class EpisodeTiming(unittest.TestCase):
    def test_delay_and_censoring(self):
        age = np.array([4, 5, 0, 1, 0, 1, 2, 3, 4, 5, 6, 7, 0, 1, np.nan, 1, 2, 0, 1])
        r = timing(age)
        self.assertEqual(
            (r["complete"], r["leftCensored"], r["rightCensored"]), (2, 2, 2)
        )
        self.assertEqual(r["delays"][1]["atLeastFive"], 0.5)
        self.assertEqual(r["delays"][2]["atLeastFive"], 0)
        self.assertEqual(r["delays"][1]["totalRemaining"], 5)
        self.assertEqual(len(list(episodes(age))), 6)

    def test_exit_costs_and_short_lived_signals(self):
        age = np.array([0, 1, 0, 1, 2, 3, 0, 0])
        p = np.array([100, 80, 100, 90, 110, 121, 100, 99], float)
        events = list(trades(age, p, list(range(8)), fee=0.001))
        fast, slow = events
        self.assertEqual(
            (fast["entry"], fast["off"], fast["exit"], fast["remaining"]), (2, 2, 3, 0)
        )
        self.assertAlmostEqual(fast["gross"], -0.10)
        self.assertAlmostEqual(slow["insideReturn"], 0.10)
        self.assertAlmostEqual(slow["net"], 0.9 * 0.999 / 1.001 - 1)
        path = exposure_test(age, p, fee=0.001)["holdWhenOn"]
        net = np.prod([1 + e["net"] for e in events])
        self.assertAlmostEqual((1 + path["timed"]["cagr"]) ** (6 / 252), net, 10)
        self.assertEqual(path["exposure"], 4 / 6)
        self.assertIsNone(exposure_test(np.array([0, np.nan, 0, 0]), p[:4]))

    def test_open_position_marked_and_liquidated(self):
        ages = np.ones(254)
        nav = np.linspace(100, 104, 254)
        self.assertEqual(list(trades(ages, nav, list(range(len(nav))))), [])
        stats = exposure_test(ages, nav, fee=0.001)["holdWhenOn"]
        self.assertEqual(stats["timed"], stats["fixed"])
        self.assertAlmostEqual(
            stats["timed"]["cagr"], nav[-1] / nav[1] * 0.999 / 1.001 - 1
        )

    def test_maturity_age_and_restarts(self):
        ages = np.array([0, 1, 2, 0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 5, 6, 7, 8.0])
        outcome, prior, by_age = continuation(ages, delay=1, hold=2, min_history=1)
        self.assertEqual(outcome[1], 0)  # restart within horizon
        self.assertEqual(outcome[4], 1)
        self.assertTrue(np.isnan(prior[2]))
        self.assertAlmostEqual(prior[4], 1 / 3)
        self.assertAlmostEqual(by_age[9], 2 / 4)
        self.assertTrue(np.isnan(outcome[-1]))
        for n in range(3, len(ages)):
            _, a, b = continuation(ages[:n], delay=1, hold=2, min_history=1)
            np.testing.assert_equal(a, prior[:n])
            np.testing.assert_equal(b, by_age[:n])
        prob = np.array([0, 0, 0.49, 0.5, 0.3, 0.8, 0.0])
        np.testing.assert_equal(
            qualify(np.array([0, 1, 2, 3, 4, 0, 1]), prob), [0, 0, 0, 3, 4, 0, 0]
        )

    def test_external_capture_counts_only_held_intervals(self):
        age = np.array([0, 0, 0, 1, 2, 3, 4, 0, 0, 0])
        days = [f"2020-01-{i+1:02}" for i in range(10)]
        report = reference_capture(days, age, [dict(start=days[2], end=days[6])])
        window = report["windows"][0]
        self.assertEqual(
            (window["entryLag"], window["held"], window["lateIntervals"]), (2, 2, 2)
        )
        self.assertAlmostEqual(report["heldOutside"], 0.5)

    def test_m2_uses_observation_month_two_months_earlier(self):
        data = dict(values=[10, 20, 30, 40], yoyGrowth=[0.1, 0.2, 0.3, 0.4])
        shifted = lag_archived_m2(
            ["2019-12-31", "2020-01-15", "2020-02-03", "2020-04-20"], data
        )
        self.assertEqual(shifted["values"], [None, None, 10, 30])


class DailyForecasts(unittest.TestCase):
    def test_vectorized_matches_separate_expanding_ridge_fits(self):
        rng = np.random.default_rng(77)
        x = rng.normal(size=(75, 7))
        flags = (rng.random((75, 4)) > 0.7).astype(float)
        flags[:45, 1] = 0
        y = np.column_stack([x[:, 0] + flags[:, 0], abs(x[:, 3])])
        test = np.array([35, 60, 74])
        n = test - 1
        _, base, aug = ridge_forecasts(x, flags, y, test, n)
        for k, i in enumerate(test):
            for j in range(-1, 4):
                a = x if j < 0 else np.column_stack([x, flags[:, j]])
                train = a[: n[k]]
                sd = train.std(axis=0)
                sd[sd < 1e-10] = 1
                z = (train - train.mean(axis=0)) / sd
                my = y[: n[k]].mean(axis=0)
                coeff = np.linalg.solve(
                    z.T @ z + np.eye(a.shape[1]) * PENALTY * n[k],
                    z.T @ (y[: n[k]] - my),
                )
                expected = my + ((a[i] - train.mean(axis=0)) / sd) @ coeff
                expected[1] = max(0, expected[1])
                np.testing.assert_allclose(
                    base[k] if j < 0 else aug[k, j], expected, atol=1e-11
                )

    def test_no_leakage_from_later_closes_or_incomplete_intervals(self):
        rng = np.random.default_rng(54)
        p = np.exp(rng.normal(size=180) * 0.02)
        x = rng.normal(size=(180, 7))
        age = np.tile([0, 0, 1, 2, 3, 4], 30).astype(float)
        age[19] = np.nan

        def forecast(delay):
            return next(predictions(p, x, {"state": age}, delay, 40, 5))

        short = forecast(1)
        long = forecast(5)
        np.testing.assert_array_equal(short[1], long[1])
        self.assertEqual(long[2][0], 40)
        self.assertEqual(short[2][0], 44)
        p[101:] *= np.arange(1, 80) + 20
        age[101:] = 0
        x[101:] = 100
        changed = forecast(1)
        for j in [4, 5, 6]:
            np.testing.assert_allclose(
                short[j][short[1] <= 100], changed[j][changed[1] <= 100]
            )
        self.assertFalse(
            np.allclose(short[3][short[1] == 100], changed[3][changed[1] == 100])
        )

    def test_loss_partition_keeps_exits_and_one_day_signals(self):
        age = np.array([0, 1, 2, 3, 0, 1, 0, 0, 0])
        t = np.arange(7)
        y = np.ones((7, 2))
        base = np.zeros_like(y)
        row, days, loss = compare(t, age, y, base, base, base + 0.25, None, age[t] > 0)
        attribution(row, days, age, loss)
        parts = row["attribution"]
        self.assertEqual(
            [parts[k]["days"] for k in ("inside", "exit", "after")], [1, 1, 2]
        )
        self.assertEqual(row["days"], 4)
        self.assertEqual(row["starts"], 2)
        self.assertAlmostEqual(
            sum(v["return"] for v in parts.values()), row["return"]["gain"]
        )

    def test_bootstrap_screen_requires_consistency(self):
        rng = np.random.default_rng(123)
        b = np.ones(500)
        m = rng.uniform(0.3, 0.7, 500)
        report = dict(gain=100 * (1 - m.mean()), halves=[1, 3], vsMean=10, delay2=2)
        assess([(report, np.arange(500), np.column_stack([b, m]))], 500, draws=150)
        self.assertEqual(status(report), "supported")
        self.assertEqual(status(dict(report, delay2=-1)), "descriptive")
        self.assertEqual(status(dict(report, jointInterval=[-1, 55])), "candidate")
        self.assertEqual(status({}), "insufficient")


if __name__ == "__main__":
    unittest.main()
