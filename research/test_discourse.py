"""Checks of monthly newspaper agreement, with no network or strategy inputs."""

import unittest

import numpy as np

from discourse import association, compare, rank


class Discourse(unittest.TestCase):
    def test_ties_and_constant_series(self):
        np.testing.assert_equal(rank([3, 1, 2, 1]), [4, 1.5, 3, 1.5])
        self.assertAlmostEqual(association([0, 1, 1], [2, 1, 1]), -1)
        self.assertIsNone(association([0, 0], [1, 2]))
        self.assertIsNone(association([], []))

    def test_pair_once_per_month_and_exclude_incomplete_observations(self):
        days = [f"2020-0{m}-{d}" for m in range(1, 6) for d in ("10", "11")]
        ages = dict(
            crisis=np.array([0, 0, 0, 0, 1, 0, 1, 2, 0, 0]),
            volatile=np.array([0, 0, 1, 2, 0, np.nan, 0, 0, 0, 0]),
            newsDriven=np.zeros(10),
        )
        emv = {
            "2020-02": dict(overall=5, crisis=4),
            "2020-03": dict(overall=10, crisis=6),
            "2020-04": dict(overall=20, crisis=8),
        }
        r = compare(days, ages, np.arange(10.0), emv)
        self.assertEqual((r["first"], r["last"]), ("2020-02", "2020-04"))
        self.assertEqual([m["crisis"] for m in r["monthly"]], [0, 0.5, 1])
        self.assertEqual(r["scores"]["volatile"]["months"], 2)
        self.assertEqual(r["scores"]["crisis"]["months"], 3)
        self.assertAlmostEqual(r["scores"]["crisis"]["topicLevel"], 1)
        self.assertAlmostEqual(r["scores"]["crisis"]["topicShare"], -1)
        self.assertIsNone(r["scores"]["newsDriven"]["overall"])
        del emv["2020-03"]
        with self.assertRaisesRegex(ValueError, "coverage"):
            compare(days, ages, np.arange(10.0), emv)
