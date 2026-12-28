"""Independent checks for delayed strategy-risk forecasts and scoring."""

import unittest

import numpy as np

from evaluate import FLAGS, PENALTY
from risk import bound, features, forecasts, outcomes, outside_shocks, score


class RiskTests(unittest.TestCase):
    def test_unavailable_flags_only_drop_rows_for_the_affected_comparisons(self):
        rng = np.random.default_rng(76)
        x, raw, y = rng.random((100, 3)), rng.random((100, 3)), rng.random((95, 4))
        ages = {name: np.zeros(100) for name in FLAGS}
        for i, age in enumerate(ages.values()):
            age[60 + i] = np.nan
        rows = {k: t for k, t, *_ in forecasts(x, y, raw, ages, 5, 1, 30)}
        for i in range(60, 60 + len(FLAGS)):
            self.assertIn(i, rows["vixLevel"])
            self.assertIn(i, rows["turbulenceLevel"])
            self.assertNotIn(i, rows["fiveFlags"])
            self.assertNotIn(i, rows["flagsGivenVix"])
        self.assertIn(61, rows[FLAGS[0]])
        self.assertNotIn(60, rows[FLAGS[0]])

    def test_loss_from_entry_and_drawdown_are_distinct(self):
        p = np.array([100.0, 120, 108, 95, 100])
        a = outcomes(p, 2)
        self.assertAlmostEqual(a[0, 0], np.sqrt(252 * 0.1**2 / 2))
        self.assertAlmostEqual(a[0, 1], 0.10)
        self.assertAlmostEqual(a[0, 2], np.std([0.20, -0.10], ddof=1) * np.sqrt(252))
        self.assertEqual(a[0, 3], 0)
        self.assertEqual(outcomes(p, 3)[0, 3], 1)
        self.assertAlmostEqual(a[1, 1], 1 - 95 / 120)
        self.assertEqual(outcomes(np.arange(1.0, 5.0), 3)[0, 0], 0)

    def test_trailing_risk_has_no_future_observations(self):
        prices = np.exp(
            np.random.default_rng(8).normal(size=(900, 3)).cumsum(axis=0) / 100
        )
        for h in (5, 21):
            x, y = features(*prices.T, h, 0)
            self.assertTrue(np.isnan(x[:756]).all())
            np.testing.assert_allclose(x[800, 7:9], y[800 - h, :2])
            changed = prices.copy()
            changed[801:, 0] *= 3
            x2, y2 = features(*changed.T, h, 0)
            np.testing.assert_equal(x[:801], x2[:801])
            self.assertNotEqual(y[800, 2], y2[800, 2])

    def test_delays_maturity_and_direct_ridge(self):
        rng = np.random.default_rng(88)
        x = rng.normal(size=(120, 4))
        raw = rng.random((120, 3))
        y = rng.random((115, 4))
        ages = {k: rng.integers(0, 2, 120).astype(float) for k in FLAGS}
        ages["missing"] = np.ones(120)
        ages["missing"][60] = np.nan
        all_days = []
        for delay in (1, 2, 5):
            pred = {k: v for k, *v in forecasts(x, y, raw, ages, 5, delay, 30)}
            t, n, actual, mean, base, model = pred["flagsGivenVix"]
            all_days.append(t)
            self.assertEqual((t[0], t[-1]), (39, 109))
            self.assertNotIn(60, pred["missing"][0])
            self.assertEqual(pred["missing"][1][-1], n[-1] - 1)
            np.testing.assert_equal(n, t - 5 - delay + 1)
            np.testing.assert_equal(actual, y[t + delay])
            strict = np.column_stack([x, raw[:, 0]])
            flags = np.column_stack([ages[k] for k in FLAGS])
            for a, forecast in [
                (strict, base),
                (np.column_stack([strict, flags]), model),
                (np.column_stack([strict, flags[:, 0]]), pred[FLAGS[0]][-1]),
            ]:
                i = 73
                j = np.searchsorted(t, i)
                train = a[: n[j]]
                z = (a - train.mean(axis=0)) / train.std(axis=0)
                z0 = z[: len(train)]
                target = y[delay : i - 5 + 1]
                mu = target.mean(axis=0)
                beta = np.linalg.solve(
                    z0.T @ z0 + PENALTY * len(train) * np.eye(z.shape[1]),
                    z0.T @ (target - mu),
                )
                np.testing.assert_allclose(mean[j], mu)
                np.testing.assert_allclose(
                    forecast[j], bound(mu + z[i] @ beta), atol=1e-10
                )
        np.testing.assert_equal(all_days[0], all_days[1])
        np.testing.assert_equal(all_days[1], all_days[2])

    def test_future_target_does_not_change_prediction_or_include_entry_jump(self):
        rng = np.random.default_rng(41)
        p = np.ones(90)
        p[51:] = 2
        x, raw = rng.random((90, 3)), rng.random((90, 3))
        ages = {k: rng.integers(0, 2, 90).astype(float) for k in FLAGS}

        def at50():
            out = {k: v for k, *v in forecasts(x, outcomes(p, 5), raw, ages, 5, 1, 20)}
            t, _, actual, mean, base, aug = out["fiveFlags"]
            j = np.searchsorted(t, 50)
            return actual[j], np.stack([mean[j], base[j], aug[j]])

        before, first = at50()
        np.testing.assert_equal(before, np.zeros(4))
        p[52:] = 1
        after, second = at50()
        self.assertEqual(after[3], 1)
        np.testing.assert_equal(first, second)

    def test_established_days_keep_missed_fills_and_zero_error_is_undefined(self):
        age = np.array([0, 1, 2, 0, 1, 2, 3, 0])
        t = np.arange(len(age))
        y = np.zeros((len(age), 4))
        row = list(score(t, y, y, y, y, 5, age, 2, np.ones(len(t), bool)))[0]
        _, stats, dates, _ = row
        np.testing.assert_equal(dates, [2, 5, 6])
        self.assertEqual((stats["starts"], stats["postEditDays"]), (2, 1))
        self.assertIsNone(stats["gain"])

    def test_exclusion_includes_full_holding_period(self):
        dates = [
            "2025-03-28",
            "2025-03-31",
            "2025-04-01",
            "2025-05-01",
            "2025-05-02",
            "2025-05-05",
            "2025-05-06",
        ]
        np.testing.assert_equal(outside_shocks(dates, 2), [False, False, False, True])
