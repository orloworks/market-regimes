"""Offline checks of the flag versus single-rule comparisons."""

import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import aggregate, agreement, compare, paired, references, simple_rules
from evaluate import PENALTY
from risk import bound, outcomes


def market():
    return {
        k: {"prices": np.full(300, 100.0), "opens": np.full(300, 100.0)}
        for k in ("spy", "qqq", "tlt", "tip")
    }


class RuleTests(unittest.TestCase):
    def test_drawdown_cutoffs_and_momentum(self):
        data = market()
        data["spy"]["prices"][-4:] = [90, 85, 84, 110]
        data["tip"]["prices"][-2:] = [102, 103]
        rules = simple_rules(data)
        self.assertTrue(np.isnan(rules["trendDrawdown"][:251]).all())
        np.testing.assert_equal(rules["trendDrawdown"][-4:], [1, 1, 1, 0])
        np.testing.assert_equal(rules["crisis"][-4:], [0, 0, 1, 0])
        np.testing.assert_equal(rules["qe"][-4:], [0, 0, 0, 1])
        np.testing.assert_equal(rules["inflationary"][-2:], [0, 1])
        self.assertEqual(rules["volatile"][-1], 1)
        self.assertEqual(rules["volatile"][-5], 0)

    def test_crossings_and_opening_window(self):
        data = market()
        data["spy"]["prices"][-3:] = [101, 99, 99]
        for k in ("spy", "qqq"):
            data[k]["opens"][-21:-16] = 102
        rules = simple_rules(data)
        np.testing.assert_equal(rules["choppy"][-3:], [0, 1, 1])
        self.assertEqual(rules["newsDriven"][-1], 1)
        data["qqq"]["opens"][-21] = 101.5
        self.assertEqual(simple_rules(data)["newsDriven"][-1], 0)
        data["qqq"]["opens"][-21] = np.nan
        self.assertTrue(np.isnan(simple_rules(data)["newsDriven"][-1]))

    def test_future_data_cannot_change_rules(self):
        data = market()
        before = simple_rules(data)
        for asset in data.values():
            asset["prices"][275:] *= 2
            asset["opens"][275:] *= 3
        for key, values in simple_rules(data).items():
            np.testing.assert_equal(values[:275], before[key][:275])

    def test_reference_and_pair_have_separate_matched_denominators(self):
        age = np.array([1, 0, 1, np.nan, 0])
        rule = np.array([1, 1, 0, 1, np.nan])
        reference = np.array([1, np.nan, 0, 1, 1])
        row = agreement(age, rule, ("test", reference))
        self.assertEqual(row["days"], 3)
        self.assertEqual(row["jaccard"], 1 / 3)
        ref = row["reference"]
        self.assertEqual(ref["flag"]["observations"], 2)
        self.assertEqual(ref["flag"]["shareInside"], 0.5)
        self.assertEqual(ref["rule"]["shareInside"], 1.0)
        self.assertIsNone(agreement(age * 0, rule * 0)["jaccard"])

    @patch("benchmarks.stress_levels", return_value={"2008-11-25": 1})
    def test_description_references_include_an_unshifted_first_policy_window(self, _):
        dates = np.arange("2008-11-24", "2009-02-01", dtype="datetime64[D]").astype(str)
        prices = np.ones(len(dates))
        prices[1:63:2] = 2
        data = dict(
            dates=dates,
            spy=dict(prices=prices),
            vix={dates[0]: 30},
            breakeven10y={dates[0]: 2, dates[63]: 2.1},
        )
        refs = references(data, {})
        np.testing.assert_equal(refs["qe"][1][:2], [False, True])
        np.testing.assert_equal(refs["volatile"][1][:2], [0, np.nan])
        np.testing.assert_equal(refs["crisis"][1][:2], [np.nan, 1])
        self.assertEqual(refs["choppy"][1][63], 1)
        self.assertEqual(refs["inflationary"][1][63], 1)
        self.assertTrue(np.isnan(refs["inflationary"][1][64]))
        self.assertNotIn("newsDriven", refs)


class PairTests(unittest.TestCase):
    def test_same_decisions_and_direct_ridge_using_only_settled_outcomes(self):
        rng = np.random.default_rng(6)
        x = rng.normal(size=(100, 3))
        age = np.arange(100, dtype=float) % 3
        rule = np.arange(100, dtype=float) % 2
        rule[10] = age[58] = np.nan
        risk = rng.random((95, 4))
        for delay, days, actual, _, simple, flag in paired(x, risk, age, rule, 30):
            self.assertEqual((days[0], days[-1]), (40, 89))
            self.assertNotIn(58, days)
            np.testing.assert_equal(actual, risk[days + delay])
            i = 70
            train = np.setdiff1d(np.arange(i - delay - 5 + 1), [10, 58])
            y = risk[train + delay]
            for variable, pred in [(rule, simple), (age > 0, flag)]:
                z = np.column_stack([x, variable])
                z = (z - z[train].mean(axis=0)) / z[train].std(axis=0)
                beta = np.linalg.solve(
                    z[train].T @ z[train] + len(train) * PENALTY * np.eye(4),
                    z[train].T @ (y - y.mean(axis=0)),
                )
                np.testing.assert_allclose(
                    pred[np.searchsorted(days, i)],
                    bound(y.mean(axis=0) + z[i] @ beta),
                    atol=1e-10,
                )

    def test_future_nav_only_changes_realization(self):
        x = np.random.default_rng(62).normal(size=(100, 3))
        age, rule = np.arange(100) % 4, np.arange(100) % 2
        nav = np.ones(100)
        nav[51:] = 2

        def at50():
            _, days, *pred = next(paired(x, outcomes(nav, 5), age, rule, 20))
            return np.stack([p[np.searchsorted(days, 50)] for p in pred])

        before = at50()
        np.testing.assert_equal(before[0], np.zeros(4))
        nav[52:] = 1
        after = at50()
        self.assertEqual(after[0, 1], 0.5)
        np.testing.assert_equal(before[1:], after[1:])

    def test_equal_inputs_tie_and_unknown_starts_do_not_qualify(self):
        x = np.random.default_rng(5).normal(size=(1000, 3))
        age = np.arange(1000, dtype=float) % 2
        risk = np.random.default_rng(4).random((995, 4))
        cases = []
        result = compare(x, risk, age, age, cases)
        self.assertEqual(len(cases), 3)
        self.assertTrue(result["eligible"])
        for row, _, _ in cases:
            self.assertEqual(row["gain"], 0)
            self.assertEqual(row["delay5"], 0)
        # Repeated gaps before observed runs cannot establish transitions.
        broken = np.tile([np.nan, 1, 2, 0], 250)
        result = compare(x, risk, broken, age, cases)
        self.assertGreaterEqual(result["active"], 100)
        self.assertEqual(result["starts"], 0)
        self.assertFalse(result["eligible"])
        summary = aggregate({"sample": {"flag": result}}, "flag")
        self.assertIsNone(summary["volatility"]["medianGain"])
        self.assertEqual(compare(x, risk, age * 0, age, cases)["targets"], {})
        self.assertEqual(len(cases), 3)
