"""Offline checks of reference boundaries and delayed classification."""

import unittest

import numpy as np

from label_audit import (
    gate,
    overlap,
    remaining,
    shock_states,
    stress_agreement,
    sustained,
    table,
    volatility_check,
)


class LabelAudit(unittest.TestCase):
    def test_stress_uses_matching_dates_and_strictly_positive_index(self):
        age = np.array([0, 1, 2, 0, np.nan, 1])
        result = stress_agreement(
            list(range(6)), {"flag": age}, {0: 0, 1: 2, 3: 1, 4: 5, 5: -1}
        )
        self.assertEqual(result["missing"], [2])
        row = result["states"]["flag"]
        self.assertEqual((row["observations"], row["hits"]), (4, 1))
        self.assertEqual((row["stressWhenOff"], row["shareInside"]), (0.5, 0.5))
        self.assertAlmostEqual(row["phi"], 0)

    def test_source_runs_use_strict_threshold_and_available_observations(self):
        values = {0: 31, 1: 31, 3: 30, 4: 32, 6: 33, 7: 34, 8: 29}
        self.assertEqual(sustained(values, 30, 2, 1, 6), [dict(start=4, end=6)])
        self.assertEqual(sustained(values, 30, 3, 0, 8), [dict(start=4, end=7)])

    def test_closes_and_intervals_have_different_endpoints(self):
        days = list(range(16))
        age = np.zeros(16)
        age[6:10] = [1, 2, 3, 4]
        r = overlap(days, age, [dict(start=6, end=9)])
        self.assertEqual(r["closes"]["hits"], 4)
        d = r["delays"][1]
        self.assertEqual((d["hits"], d["marked"], d["active"]), (2, 3, 4))
        self.assertAlmostEqual(d["coverage"], 2 / 3)
        self.assertEqual(d["shareInside"], 0.5)
        self.assertAlmostEqual(d["outsideRate"], 2 / 11)
        self.assertEqual(d["windows"][0]["lateIntervals"], 2)
        self.assertEqual(r["delays"][5]["hits"], 0)

    def test_unknown_and_duplicate_reference_intervals_are_not_scored(self):
        age = np.zeros(15)
        days = list(range(15))
        w = dict(start=7, end=10)
        with self.assertRaises(ValueError):
            overlap(days, age, [w, w])
        age[6] = np.nan
        with self.assertRaises(ValueError):
            overlap(days, age, [w])
        result = table(np.array([np.nan, 0]), np.array([True, False]))
        self.assertIsNone(result["coverage"])
        self.assertIsNone(result["shareInside"])
        self.assertEqual(result["observations"], 1)

    def test_crisis_anchor_and_separate_entry_only_tier(self):
        days = list(range(40))
        spy = np.r_[np.ones(15) * 100, np.ones(25) * 85]
        w = dict(start=0, end=39)
        age = np.zeros(40)
        age[15:25] = np.arange(1, 11)
        r = gate("crisis", days, age, spy, w)
        self.assertEqual(
            (r["anchor"], r["lag"], r["coverage"], r["passed"]), (15, 0, 0.4, True)
        )
        age[16:] = 0
        self.assertFalse(gate("crisis", days, age, spy, w)["passed"])
        self.assertTrue(
            gate("crisis", days, age, spy, dict(w, tier="nber-silent"))["passed"]
        )

    def test_first_established_date_counts_exits_and_excludes_restarts_and_gaps(self):
        age = np.array(
            [0, 1, 2, 3, 4, 0, 1, 2, 3, 0, 1, 2, 0, 1, 2, np.nan, 1, 2, 3, 4, 0, 1, 2]
        )
        r = remaining(age)[1]["dayTwo"]
        self.assertEqual(
            r, dict(decisions=3, censored=2, activeAtFill=2, fullInterval=1)
        )
        self.assertEqual(remaining(age)[2]["dayTwo"]["fullInterval"], 0)

    def test_shock_warmup_and_unchanged_prefix(self):
        rng = np.random.default_rng(123)
        prices = np.exp(rng.normal(0, 0.01, (550, 2)).cumsum(axis=0))
        prices[505] *= 2
        active = shock_states(prices)
        self.assertTrue(np.isnan(active[:505]).all())
        np.testing.assert_equal(active[505], [1, 1])
        np.testing.assert_equal(active[:531], shock_states(prices[:531]))

    def test_volatility_starts_after_fill_and_requires_a_full_horizon(self):
        prices = np.ones(14)
        prices[4:] = 2
        # Signal at close 3, fill at 4. A jump into the fill cannot count.
        signals = {"flag": np.arange(14) == 3}
        ref = np.arange(13) == 4
        r = volatility_check(prices, signals, ref, 2)[1]["flag"]
        self.assertEqual((r["all"]["hits"], r["all"]["active"]), (0, 1))
        self.assertEqual(r["all"]["observations"], 9)
        self.assertEqual(r["outside"]["active"], 0)
        prices[5:] = 3
        self.assertEqual(
            volatility_check(prices, signals, ref, 2)[1]["flag"]["all"]["hits"], 1
        )
