"""Small offline checks for timing, loss attribution, uncertainty and trading costs."""

import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from evaluate import FLAGS, forecast, predict, prepare, read_nav
from inputs import lagged_rates
from scoring import SEED, bootstrap, gains, simulate, summarize
from rescore import subset


FEATURES = {"flags": FLAGS, "squares": ["meanSquare1"]}


def synthetic(cutoff=None):
    """Weekdays of prices, measurements and one NAV. Everything after `cutoff` is replaced."""
    days = [date(2015, 1, 5) + timedelta(days=i) for i in range(2000)]
    days = [d for d in days if d.weekday() < 5]
    n = len(days)
    rng = np.random.default_rng(7)
    r = rng.normal(0.0003, 0.01, size=(4, n - 1))
    known = rng.normal(size=(6, n))
    if cutoff is not None:
        # Return i ends on day i + 1.
        r[:, cutoff:] = np.random.default_rng(8).normal(0, 0.05, size=(4, n - 1 - cutoff))
        r[:, cutoff] = 0.5  # a new high, so that a trailing maximum reading it would show
        known[:, cutoff + 1 :] = 50
    prices = 100 * np.cumprod(np.column_stack([np.ones(4), 1 + r]), axis=1)
    data = {"dates": [str(d) for d in days]}
    for i, name in enumerate(("spy", "tlt", "qqq", "vt", "tip", "gld", "dbc")):
        data[name] = dict(prices=prices[min(i, 2)], returns=r[min(i, 2)])
    rows = [
        dict(
            zip([*FLAGS, "meanSquare1"], [*(known[:5, i] > 0).astype(float), known[5, i]]),
            date=str(d),
            vol21=r[0, i - 21 : i].std(ddof=1) * np.sqrt(252) if i >= 21 else None,
        )
        for i, d in enumerate(days)
    ]
    return data, rows, dict(zip(days, prices[3]))


class Timing(unittest.TestCase):
    def test_forecasts_ignore_everything_after_the_signal_close(self):
        for horizon in (None, 5):
            data, rows, nav = synthetic()
            before = forecast(prepare(data, rows, FEATURES, horizon), nav, None, horizon)
            for k in (10, 60):
                cutoff = data["dates"].index(before["dates"][k])
                data2, rows2, nav2 = synthetic(cutoff)
                after = forecast(prepare(data2, rows2, FEATURES, horizon), nav2, None, horizon)
                np.testing.assert_array_equal(before["pred"][: k + 1], after["pred"][: k + 1])
                self.assertFalse(np.array_equal(before["pred"][k + 1], after["pred"][k + 1]))

    def test_market_features_and_holding_period(self):
        data, rows, nav = synthetic()
        spy, tlt = (np.asarray(data[k]["prices"]) for k in ("spy", "tlt"))
        days, signals, models = prepare(data, rows, FEATURES, None)
        for (t, finish, values), (following, *_) in zip(signals[:30], signals[1:]):
            self.assertEqual(days[t].weekday(), 4)
            self.assertEqual(finish, following + 1)
            a, b = (np.diff(p[t - 21 : t + 1]) / p[t - 21 : t] for p in (spy, tlt))
            expected = [
                np.std(a, ddof=1),
                spy[t] / max(spy[t - 251 : t + 1]) - 1,
                spy[t] / spy[t - 63] - 1,
                np.corrcoef(a, b)[0, 1],
                *[rows[t][k] for k in [*FLAGS, "meanSquare1"]],
            ]
            np.testing.assert_allclose(values, expected, atol=1e-10)
        self.assertEqual(models["squares"], [*range(7), 12])
        curve = forecast((days, signals, models), nav, None, None)
        value = np.array(list(nav.values()))
        for i in (0, 50):
            start, finish = (days.index(date.fromisoformat(curve[k][i])) for k in ("entries", "exits"))
            held = value[start : finish + 1]
            daily = np.diff(held) / held[:-1]
            np.testing.assert_allclose(
                curve["out"][i, :2], [held[-1] / held[0] - 1, np.std(daily, ddof=1) * np.sqrt(252)]
            )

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

    def test_bootstrap_and_joint_band_match_a_plain_loop(self):
        rng = np.random.default_rng(5)
        dates = [str(i).zfill(4) for i in range(50)]
        losses = rng.uniform(size=(50, 4, 1)), rng.uniform(size=(38, 4, 1))
        curves = {
            name: dict(dates=dates[-len(x) :], loss=x, meta={})
            for name, x in zip(("first", "second"), losses)
        }
        draws, block = 100, 13
        rng = np.random.default_rng(SEED)
        starts = np.concatenate([rng.integers(50, size=(k, 4)) for k in (32, 32, 32, 4)])
        samples = np.empty((draws, 2, 4, 1))
        for d in range(draws):
            weeks = [(s + k) % 50 for s in starts[d] for k in range(block)][:50]
            for j, x in enumerate(losses):
                missing = 50 - len(x)
                samples[d, j] = gains(sum(x[w - missing] for w in weeks if w >= missing))
        observed, actual = bootstrap(curves, block, draws)
        np.testing.assert_allclose(actual, samples)
        sd = samples[:, :, 2:, 0].std(axis=0, ddof=1)
        largest = [abs((s[:, 2:, 0] - observed[:, 2:, 0]) / sd).max() for s in samples]
        result = summarize(curves, ["mean", "controls", "a", "b"], ["return"], block, draws)
        critical = np.percentile(largest, 95)
        self.assertAlmostEqual(result["jointReturnCritical"], critical)
        np.testing.assert_allclose(
            result["strategies"]["second"]["scores"]["b"]["return"]["jointInterval"],
            observed[1, 3, 0] + np.array([-1, 1]) * critical * sd[1, 1],
        )

    def test_no_median_interval_when_draws_drop_a_strategy(self):
        # The second strategy's controls miss in one week only, so many draws leave its gain undefined.
        full = np.random.default_rng(6).uniform(size=(60, 3, 1))
        sparse = np.zeros_like(full)
        sparse[30] = 1
        dates = [str(i).zfill(4) for i in range(60)]
        curves = {
            k: dict(dates=dates, loss=x, meta={}) for k, x in dict(full=full, sparse=sparse).items()
        }
        summary = summarize(curves, ["mean", "controls", "extra"], ["return"], 13, 200)["summary"]
        self.assertEqual(summary["extra"]["return"]["defined"], 2)
        self.assertIsNone(summary["extra"]["return"]["interval"])

    def test_rescore_uses_signal_not_exit_date(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results.json").write_text(
                '{"settings":{"features":{"new":[]}},"strategies":{"A":{"lastEdit":"2025-01-03"}}}'
            )
            (root / "forecasts.csv").write_text(
                "strategy,signal,actual_return,mean_return,controls_return,new_return\n"
                "A,2025-01-03,1,0,0,-1\nA,2025-01-10,1,0,0,0.5\nA,2025-02-07,1,0,0,-1\n"
            )
            name, n, gain = next(subset(root, ["2025-02"], True))
            self.assertEqual((name, n, gain["new"]), ("A", 1, 75.0))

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
