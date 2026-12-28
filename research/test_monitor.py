"""Offline regression tests for the descriptive and risk companion."""

import gzip
import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import forward
import monitor
import risk
from evaluate import FLAGS


class Forecasts(unittest.TestCase):
    def test_truncated_histories_match_walk_forward_replay(self):
        rng = np.random.default_rng(75)
        n = 1450
        p, spy, tlt = np.exp(rng.normal(size=(3, n)).cumsum(axis=1) / 100)
        p[:740] = np.nan  # The strategy's inception trails the market.
        raw = rng.random((n, 3))
        ages = {k: np.zeros(n) for k in FLAGS}
        for h in risk.HORIZONS:
            x, y = risk.features(p, spy, tlt, h, 740)
            replay = {k: v for k, *v in risk.forecasts(x, y, raw, ages, h, 1)}
            days, counts = replay["vixLevel"][:2]
            for j in (0, -1):
                end = days[j] + 1
                call = monitor.forecast(p[740:end], spy[:end], tlt[:end], raw[:end], h)
                self.assertEqual(call["trained"], counts[j])
                for key, comparison, col in (
                    ("mean", "vixLevel", 3),
                    ("controls", "vixLevel", 4),
                    ("vix", "vixLevel", 5),
                    ("vixMagnitude", "magnitudeLevel", 5),
                    ("vixTurbulence", "turbulenceLevel", 5),
                ):
                    np.testing.assert_allclose(
                        [call[key][k] for k in risk.TARGETS],
                        replay[comparison][col][j],
                        atol=1e-10,
                        rtol=0,
                    )
            with self.assertRaisesRegex(ValueError, "Insufficient"):
                monitor.forecast(p[740:1100], spy[:1100], tlt[:1100], raw[:1100], h)

    def test_nanuquant_window_risk_matches_numpy(self):
        rng = np.random.default_rng(77)
        p = np.exp(rng.normal(size=70).cumsum() / 50)
        for h in risk.HORIZONS:
            navs = [p[i : i + h + 1].tolist() for i in range(len(p) - h)]
            actual = monitor.node("realized", navs)
            np.testing.assert_allclose(
                [[row[k] for k in risk.TARGETS] for row in actual],
                risk.outcomes(p, h),
                atol=1e-12,
                rtol=0,
            )

    def test_entry_next_close_and_missing_intermediate_marks(self):
        days = list(range(7))
        history = {"fund": [200, 100, 90, 95, 95, 100, 105]}
        model = {k: dict.fromkeys(risk.TARGETS, 0.0) for k in monitor.MODELS}
        model["vix"]["drawdown"] = 0.1
        calls = {0: {"forecasts": {"fund": {"5": model}}}}
        scores = monitor.settle(days, history, set(days), calls)
        self.assertEqual(scores["21"]["pending"], 1)
        self.assertEqual(scores["5"]["settled"], 1)
        result = scores["5"]["strategies"]["fund"]
        self.assertAlmostEqual(result["drawdown"]["mse"]["controls"], 0.01)
        self.assertAlmostEqual(result["drawdown"]["vixVsControls"], 100)
        self.assertEqual(result["breach5"]["mse"]["vix"], 1)
        for gap in (1, 3, 6):
            skipped = monitor.settle(days, history, set(days) - {gap}, calls)
            self.assertEqual(skipped["5"]["missing"], 1)
            self.assertFalse(skipped["5"]["strategies"])

    @patch("monitor.subprocess.check_output")
    def test_vix_requires_exact_positive_observations(self, fetch):
        dates = ["2026-12-24"]
        csv = "DATE,CLOSE\n12/24/2026,14.82\n"
        fetch.return_value = csv
        self.assertEqual(monitor.vix_closes(dates), [14.82])
        fetch.return_value = csv + "12/24/2026,14.82\n"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            monitor.vix_closes(dates)
        for bad in ("12/23/2026,14.82", "12/24/2026,0", "12/24/2026,nan"):
            fetch.return_value = "DATE,CLOSE\n" + bad
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                monitor.vix_closes(dates)


class Recording(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.store = root / "monitor"
        self.source = root / "forward"
        for path in (
            self.store / "risk",
            self.store / "descriptions",
            self.source / "sessions",
        ):
            path.mkdir(parents=True)
        self.now = datetime.fromisoformat("2026-12-24T20:00:00+00:00")
        self.deadline = datetime.fromisoformat("2026-12-28T14:30:00+00:00")
        self.clock = self.mock("forward.now", self.now)
        (self.store / "manifest.json").write_bytes(
            forward.encode({"frozenAt": self.now.isoformat()})
        )
        (self.source / "manifest.json").write_bytes(
            forward.encode(
                {
                    "frozenAt": self.now.isoformat(),
                    "cohort": {"fund": {}},
                }
            )
        )
        self.days = ["2026-12-23", "2026-12-24"]
        self.name = self.days[-1] + ".json.gz"
        self.risk = self.store / "risk" / self.name
        self.description = self.store / "descriptions" / self.name
        self.node = self.mock("monitor.node", {"date": self.days[-1]})
        self.vix = self.mock("monitor.vix_closes", [16.5, 14.82])
        self.project = self.mock(
            "monitor.project",
            {
                "date": self.days[-1],
                "inputs": {"vix": 14.82},
                "forecasts": {"fund": {}},
            },
        )

    def mock(self, name, value):
        mock = patch(name, return_value=value)
        self.addCleanup(mock.stop)
        return mock.start()

    def record_source(self):
        forward.save(
            self.source / "sessions" / self.name,
            dict(
                dates=self.days,
                recordedAt=self.now.isoformat(),
                deadline=self.deadline.isoformat(),
                previous=forward.sha(self.source / "manifest.json"),
                marks={name: [100, 101] for name in ("SPY", "TLT", "fund")},
                states=dict.fromkeys(forward.SIGNALS),
                forecasts={"fund": {}},
            ),
        )

    def record(self):
        monitor.record(self.store, (self.days, self.deadline))

    def report(self):
        monitor.report(self.store)
        return json.loads((self.store / "report.json").read_bytes())

    def test_retry_only_missing_output_then_detect_changed_record(self):
        with self.assertRaisesRegex(ValueError, "Waiting"):
            self.record()
        self.assertTrue(self.description.exists())
        self.assertFalse(self.risk.exists())
        self.record_source()
        self.record()
        self.record()
        self.node.assert_called_once()
        self.project.assert_called_once()
        self.vix.assert_called_once_with(self.days)
        out = self.report()
        self.assertEqual(out["sessions"], 1)
        self.assertEqual(out["description"]["date"], out["risk"]["date"])
        item = json.loads(gzip.decompress(self.risk.read_bytes()))
        item["vix"][0] = 99
        self.risk.write_bytes(gzip.compress(forward.encode(item)))
        with self.assertRaisesRegex(ValueError, "Invalid monitor"):
            self.report()

    def test_source_replacement_breaks_link_even_with_valid_checksum(self):
        self.record_source()
        self.record()
        path = self.source / "sessions" / self.name
        # Same uncompressed record, different bytes in the linked file.
        path.write_bytes(gzip.compress(gzip.decompress(path.read_bytes()), mtime=5))
        with self.assertRaisesRegex(ValueError, "Broken risk"):
            self.report()

    def test_after_gap_extend_history_without_creating_a_missed_call(self):
        self.record_source()
        self.record()
        added = ["2026-12-28", "2026-12-29"]
        for i, day in enumerate(added):
            prior = forward.load(self.source)[0]
            stamp = datetime.fromisoformat(day + "T23:00:00+00:00")
            self.clock.return_value = stamp
            deadline = stamp + timedelta(hours=15, minutes=30)
            forward.save(
                self.source / "sessions" / (day + ".json.gz"),
                dict(
                    dates=[day],
                    recordedAt=stamp.isoformat(),
                    deadline=deadline.isoformat(),
                    previous=prior,
                    marks={k: [103 + i] for k in ("SPY", "TLT", "fund")},
                    states=dict.fromkeys(forward.SIGNALS),
                    forecasts={"fund": {}},
                ),
            )
        self.node.return_value = {"date": added[-1]}
        self.vix.return_value = [15.0, 16.0]
        self.project.return_value = {
            "date": added[-1],
            "inputs": {"vix": 16.0},
            "forecasts": {"fund": {}},
        }
        monitor.record(self.store, (self.days + added, deadline))
        self.vix.assert_called_with(added)
        self.assertEqual(self.project.call_args.args[2], [16.5, 14.82, 15.0, 16.0])
        out = self.report()
        self.assertEqual(out["sessions"], 2)
        self.assertEqual(out["missedRiskOnRecordedCloses"], added[:1])

    def test_deadline_miss_and_no_backfill(self):
        self.record_source()
        self.assertEqual(self.report()["missedRiskOnRecordedCloses"], [])
        self.clock.return_value = self.deadline
        with self.assertRaisesRegex(ValueError, "backdate"):
            self.record()
        self.assertFalse(self.description.exists())
        self.assertFalse(self.risk.exists())
        self.assertEqual(self.report()["missedRiskOnRecordedCloses"], self.days[-1:])

    def test_description_failure_does_not_discard_forecast(self):
        self.record_source()
        self.node.return_value = {"date": self.days[0]}
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.record()
        self.assertTrue(self.risk.exists())
        self.assertFalse(self.description.exists())
        self.clock.return_value = self.now + timedelta(minutes=15)
        self.node.return_value = {"date": self.days[-1]}
        self.record()
        self.project.assert_called_once()
        self.assertTrue(self.description.exists())
