"""Small offline checks for timing, loss attribution, uncertainty and trading costs."""

import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from evaluate import forecast, predict, read_nav
from inputs import lagged_rates
from scoring import gains, simulate, summarize
from rescore import subset


class Timing(unittest.TestCase):
    def test_lagged_macro(self):
        known = {"2024-04-01": 2.1, "2024-04-05": 2.2}
        self.assertEqual(
            lagged_rates(
                ["2024-04-01", "2024-04-05", "2024-04-08", "2024-04-13"], known
            ),
            {"2024-04-05": 2.1, "2024-04-08": 2.2},
        )

    def test_no_training_on_open_labels_or_future_features(self):
        rng = np.random.default_rng(4)
        x = rng.normal(size=(130, 3))
        y = np.column_stack([x[:, 2], abs(x[:, 0]), (x[:, 1] < 0).astype(float)])
        signals = 5 * np.arange(len(x))
        exits = signals + 22
        models = {"controls": [0, 1], "extra": [0, 1, 2]}
        for bound in (False, True):
            test, pred, completed = predict(x, y, signals, exits, models, bound)
            self.assertEqual((test[0], completed[0]), (108, 104))
            i = test[6]
            n = completed[6]
            self.assertLessEqual(exits[n - 1], signals[i])
            self.assertGreater(exits[n], signals[i])
            changed_x, changed_y = x.copy(), y.copy()
            changed_x[i + 1 :] = 1e4
            changed_y[n:] = 99
            changed = predict(changed_x, changed_y, signals, exits, models, bound)[1]
            np.testing.assert_array_equal(pred[:7], changed[:7])
            self.assertLess(
                np.mean((pred[:, 2, 0] - y[test, 0]) ** 2),
                np.mean((pred[:, 1, 0] - y[test, 0]) ** 2),
            )
            self.assertTrue(((pred[:, :, -1] >= 0) & (pred[:, :, -1] <= 1)).all())

    def test_entry_exit_and_breach(self):
        days = [date(2000, 1, 1) + timedelta(days=i) for i in range(670)]
        signals = [(t, t + 6, np.zeros(9)) for t in range(64, 664, 5)]
        models = {"controls": list(range(7)), "flags": list(range(12))}
        prepared = days, signals, models
        values = np.full(len(days), 100.0)
        t = signals[105][0]
        values[t : t + 7] = [70, 100, 95, 101, 99, 100, 102]
        nav = dict(zip(days, values))
        curve = forecast(prepared, nav, days[t], None)
        self.assertEqual(curve["dates"][0], str(days[t]))
        self.assertEqual(curve["entries"][0], str(days[t + 1]))
        self.assertEqual(curve["exits"][0], str(days[t + 6]))
        self.assertAlmostEqual(curve["out"][0, 0], 0.02)
        self.assertEqual(curve["out"][0, -1], 1)
        self.assertEqual(curve["meta"]["weeksAfterEdit"], len(curve["dates"]) - 1)
        del nav[days[70]]
        with self.assertRaisesRegex(ValueError, "Missing benchmark"):
            forecast(prepared, nav, None, None)

    def test_duplicate_csv_dates(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "strategy.csv"
            path.write_text("date,nav\n2020-01-01,100\n2020-01-01,101\n")
            with self.assertRaises(ValueError):
                read_nav(path)


class Evaluation(unittest.TestCase):
    def test_paired_bootstrap_and_undefined_reference(self):
        a = np.random.default_rng(2).uniform(size=(100, 3, 2))
        a[:, 2, 0] = 0.75 * a[:, 1, 0]
        a[:, :, 1] = 0
        dates = [str(i).zfill(4) for i in range(len(a))]
        c = dict(dates=dates, loss=a, meta={})
        curves = {"first": c, "second": dict(dates=dates[15:], loss=a[15:], meta={})}
        args = (
            curves,
            ["mean", "controls", "extra"],
            ["return", "volatility"],
            13,
            100,
        )
        result = summarize(*args)
        self.assertEqual(result, summarize(*args))
        self.assertAlmostEqual(gains(a.sum(axis=0))[2, 0], 25)
        summary = result["summary"]["extra"]
        np.testing.assert_allclose(summary["return"]["interval"], [25, 25])
        self.assertIsNone(summary["volatility"]["median"])
        self.assertEqual(summary["volatility"]["defined"], 0)

    def test_rescore_uses_signal_not_exit_date(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results.json").write_text(
                '{"settings":{"features":{"new":[]}},"strategies":{"A":{"lastEdit":"2025-01-03"}}}'
            )
            (root / "forecasts.csv").write_text(
                "strategy,signal,actual_return,mean_return,controls_return,new_return\n"
                "A,2025-01-03,1,0,0,-1\nA,2025-01-10,1,0,0,1\nA,2025-02-07,1,0,0,-1\n"
            )
            name, n, gain = next(subset(root, ["2025-02"], True))
            self.assertEqual((name, n, gain["new"]), ("A", 1, 100.0))

    def test_drift_fees_and_terminal_sale(self):
        entries, exits = np.array([0, 126]), np.array([126, 252])
        rates = np.array([[0.15, 0.30], [0.15, 0.30]])
        nav = np.r_[np.linspace(100, 200, 127), np.linspace(200, 100, 127)[1:]]
        stats = simulate(nav, entries, exits, rates, ["all", "half"], fee=0)
        self.assertAlmostEqual(stats["half"]["cagr"], 1.5 * 0.75 - 1)
        self.assertAlmostEqual(stats["half"]["annualTurnover"], 0.5 + 1 / 6 + 1 / 3)
        self.assertEqual(stats["full"], stats["all"])
        self.assertEqual(stats["half"], stats["fixed_half"])
        charged = simulate(nav, entries, exits, rates, ["all", "half"], fee=0.001)
        self.assertAlmostEqual(charged["full"]["cagr"], 0.999 / 1.001 - 1)
        self.assertLess(charged["half"]["cagr"], stats["half"]["cagr"])


if __name__ == "__main__":
    unittest.main()
