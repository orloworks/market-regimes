"""Offline checks for the forward-only recorder, settlement and single review."""

import gzip
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import forward
import forward_feed as feed
import forward_setup
import numpy as np
from daily import controls, predictions
from episodes import DELAYS, FEE
from forward import SIGNALS, WARMUP
from forward_score import eligible_dates, first_review, summarize


class Inputs(unittest.TestCase):
    @unittest.skipUnless(
        find_spec("exchange_calendars"), "install forward requirements"
    )
    def test_exchange_window(self):
        def window(stamp):
            return feed.session_dates(datetime.fromisoformat(stamp + "+00:00"))

        self.assertIsNone(window("2026-12-24T18:59"))
        dates, deadline = window("2026-12-24T19:00")
        self.assertEqual(dates[-1], "2026-12-24")
        self.assertEqual(deadline.isoformat(), "2026-12-28T14:30:00+00:00")
        self.assertEqual(window("2026-12-25T22:30"), (dates, deadline))
        self.assertEqual(window("2026-12-28T14:29"), (dates, deadline))
        self.assertIsNone(window("2026-12-28T14:30"))
        self.assertIsNone(window("2026-12-28T21:59"))
        self.assertEqual(window("2026-12-28T22:00")[0][-1], "2026-12-28")
        self.assertEqual(window("2026-06-01T21:00")[1].hour, 13)

    def test_splice_revisions_and_gap(self):
        old = {"fund": [10, 12]}
        latest = {"fund": [4, 6, 7, 5]}
        self.assertEqual(feed.append_marks(old, latest, 2)["fund"], [10, 12, 14, 10])
        self.assertEqual(old["fund"], [10, 12])
        for bad, added in [(latest, 1), (latest, 0), ({"other": [3]}, 1)]:
            with self.assertRaises(ValueError):
                feed.append_marks(old, bad, added)

    def test_reject_stale_invalid_and_incomplete_data(self):
        days = ["a", "b", "c"]
        self.assertEqual(feed.validate({"b": 10, "c": 9}, days, "fund"), [10, 9])
        with self.assertRaises(ValueError):
            feed.validate({"b": 10, "c": 9}, days, "SPY", market=True)
        for bad in [
            {},
            {"a": 4},
            {"a": 1, "c": 1},
            {"d": 2},
            {"c": 0},
            {"c": None},
            {"c": float("nan")},
            {"c": True},
        ]:
            with self.assertRaises(ValueError):
                feed.validate(bad, days, "fund")

    def test_retry_simulation_but_reject_wrong_strategy(self):
        score = {"id": "frozen"}
        response = io.BytesIO(b'{"dvm_capital":{"frozen":{"1":42}}}')
        url = "https://example.invalid"
        with patch.object(feed.time, "sleep"), patch.object(
            feed, "urlopen", side_effect=[TimeoutError(), response]
        ) as send:
            self.assertEqual(feed.backtest(score, "1970-01-02"), {"1970-01-02": 42})
            self.assertEqual(send.call_count, 2)
            body = json.loads(send.call_args.args[0].data)
            self.assertEqual(body["symphony"]["raw_value"], score)
            self.assertEqual(body["end_date"], "1970-01-02")
        with patch.object(
            feed, "download", return_value={"dvm_capital": {"other": {}}}
        ), self.assertRaises(ValueError):
            feed.backtest(score, "1970-01-02")
        with patch.object(
            feed, "urlopen", side_effect=HTTPError(url, 400, "", {}, None)
        ) as send:
            with self.assertRaises(HTTPError):
                feed.download(url)
            self.assertEqual(send.call_count, 1)


class Model(unittest.TestCase):
    def test_forward_matches_replay_for_every_delay(self):
        rng = np.random.default_rng(93)
        t = 1450
        nav, spy, tlt = 100 * np.exp(rng.normal(0, 0.01, (3, t + 9)).cumsum(axis=1))
        start = 780
        nav[:start] = np.nan
        age = rng.integers(0, 3, (len(nav), len(SIGNALS)))
        fitted = forward.forecast(
            nav[start : t + 1], spy[: t + 1], tlt[: t + 1], age[: t + 1]
        )
        # Deliberately corrupt only future labels in the historical evaluator.
        nav[t + 1 :] *= 3
        x = controls(nav, spy, tlt)
        x[: max(WARMUP, start + 63)] = np.nan
        ages = dict(zip(SIGNALS, age.T))
        for delay in DELAYS:
            row = fitted[str(delay)]
            for key, days, counts, _, mean, base, model in predictions(
                nav, x, ages, delay, common_delay=max(DELAYS)
            ):
                i = list(days).index(t)
                self.assertEqual(row["trained"], counts[i])
                self.assertEqual(row["trained"], t - delay - start - 63)
                for field, expected in [
                    ("mean", mean),
                    ("controls", base),
                    (key, model),
                ]:
                    np.testing.assert_allclose(row[field], expected[i], atol=1e-13)
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            forward.forecast(nav[start:1100], spy[:1100], tlt[:1100], age[:1100])

    def test_signal_bridge_uses_strict_previous_ranks(self):
        rng = np.random.default_rng(310)
        prices = {
            ticker: np.exp(rng.normal(0, 0.01, 800).cumsum()).tolist()
            for ticker in ("SPY", "TLT")
        }
        dates = [(date(2020, 1, 1) + timedelta(days=i)).isoformat() for i in range(800)]
        ages, last = forward.signals(dates, prices)
        r = np.diff(np.log([prices["SPY"], prices["TLT"]]))
        values = []
        for i in range(252, r.shape[1]):
            x = r[:, i - 252 : i]
            v = r[:, i] - x.mean(axis=1)
            values.append(
                [
                    v @ np.linalg.solve(np.cov(x), v),
                    ((v / x.std(axis=1, ddof=1)) ** 2).mean(),
                ]
            )
        values = np.array(values)
        for j, k in enumerate(SIGNALS):
            self.assertAlmostEqual(last[k]["reading"], values[-1, j], 10)
            for i in range(WARMUP, len(dates)):
                pos = i - 253
                active = (values[pos - 252 : pos, j] < values[pos, j]).sum() >= 202
                self.assertEqual(ages[i, j], ages[i - 1, j] + 1 if active else 0)


def session(ages):
    pred = {
        "mean": [0, 0],
        "controls": [0.01, 0.01],
        "turbulence": [0.02, 0.02],
        "magnitudeSurprise": [0.03, 0.03],
    }
    return {
        "states": {k: {"age": a} for k, a in zip(SIGNALS, ages)},
        "forecasts": {"fund": {str(d): pred for d in DELAYS}},
    }


class Recorder(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.store = base / "study"
        self.bt = base / "bt"
        self.bt.mkdir()
        (base / "sources").mkdir()
        (base / "sources/fund.json").write_text('{"id":"one","step":"root"}')
        (self.bt / "fund.json").write_text(
            '{"dvm_capital":{"one":{"1":1}},"last_semantic_update_at":"2026-01-01"}'
        )
        self.stamp = datetime.fromisoformat("2026-12-24T22:00:00+00:00")
        self.deadline = self.stamp + timedelta(hours=12)
        self.days = ["2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29"]
        self.output = self.store / "sessions"
        self.mock("dependencies", return_value={})
        self.clock = self.mock("now", return_value=self.stamp)
        self.window = self.mock(
            "session_dates", return_value=(self.days[:2], self.deadline)
        )
        self.download = self.mock(
            "collect", return_value={n: [100, 110] for n in ("SPY", "TLT", "fund")}
        )
        self.mock("signals", return_value=(None, session([2, 1])["states"]))
        self.mock("forecast", return_value=session([2, 1])["forecasts"]["fund"])
        stdout = redirect_stdout(io.StringIO())
        stdout.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)
        forward.freeze(self.store, self.bt)

    def mock(self, name, **kw):
        p = patch.object(forward, name, **kw)
        self.addCleanup(p.stop)
        return p.start()

    def test_optional_pilot_hash_guard(self):
        weekly = self.bt.parent / "weekly.json"
        weekly.write_text('{"settings":{"navHashes":{"fund.json":"different"}}}')
        other = self.bt.parent / "other"
        with self.assertRaisesRegex(ValueError, "weekly archive"):
            forward.freeze(other, self.bt, weekly)
        self.assertFalse(other.exists())

    def test_wait_for_exact_archives_and_initialize_only_once(self):
        pilot = self.bt.parent
        output = pilot / "output"
        setup = output / "forward-setup"
        nav = (self.bt / "fund.json").read_bytes()
        expected = {}
        for i in range(10):
            name = f"fund{i or ''}.json"
            (self.bt / name).write_bytes(nav)
            expected[name] = forward.sha(self.bt / name)
        for study in ("reaction", "weekly"):
            (output / study).mkdir(parents=True)
            (output / study / "results.json").write_bytes(
                forward.encode({"settings": {"navHashes": expected}})
            )
        forward_setup.arm(setup)
        self.assertFalse(forward_setup.ready(setup, pilot))
        self.assertFalse((output / "forward").exists())
        for name in expected:
            (pilot / "sources" / name).write_text('{"id":"one","step":"root"}')
        with patch.object(forward, "ROOT", setup):
            self.assertTrue(forward_setup.ready(setup, pilot))
            store = output / "forward"
            self.assertEqual(len(forward.verify(store)), 10)
            self.assertTrue(forward_setup.ready(setup, pilot))
            store.rename(output / "moved")
            with self.assertRaises(FileNotFoundError):
                forward_setup.ready(setup, pilot)

    def test_frozen_artifacts_and_no_reinit(self):
        with self.assertRaises(FileExistsError):
            forward.freeze(self.store, self.bt)
        frozen = self.store / "runtime"
        with patch.object(forward, "ROOT", frozen):
            self.assertEqual(forward.verify(self.store)["fund"]["id"], "one")
            (frozen / "research/shocks.mjs").write_text("changed")
            with self.assertRaisesRegex(ValueError, "code changed"):
                forward.verify(self.store)
        (self.store / "scores/fund.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "Definition changed"):
            forward.verify(self.store)

    def test_no_backfill_or_overwrite(self):
        forward.record(self.store)
        prior = forward.load(self.store)[0]
        forward.record(self.store)
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(forward.load(self.store)[0], prior)
        self.clock.return_value += timedelta(days=5)
        self.window.return_value = self.days, self.deadline + timedelta(days=5)
        self.download.return_value = {
            n: [50, 55, 60, 65] for n in ("SPY", "TLT", "fund")
        }
        forward.record(self.store)
        _, dates, history, records = forward.load(self.store)
        self.assertEqual(list(records), [1, 3])
        self.assertEqual(records[3]["previous"], prior)
        self.assertEqual(history["fund"], [100, 110, 120, 130])
        self.assertEqual(records[3]["asReported"]["fund"], [55, 60, 65])
        report = summarize(dates, history, records)
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(report["skippedDates"], ["2026-12-28"])
        self.assertEqual(report["signals"]["turbulence"]["delays"]["1"]["missing"], 1)
        first, second = sorted(self.output.glob("*.json.gz"))
        with self.assertRaises(FileExistsError):
            forward.save(second, records[3])
        first.unlink()
        with self.assertRaisesRegex(ValueError, "chain"):
            forward.load(self.store)

    def test_reject_late_and_stale_no_partial_writes(self):
        self.window.return_value = None
        forward.record(self.store)
        self.download.assert_not_called()
        self.window.return_value = self.days[:2], self.deadline
        self.download.side_effect = ValueError("stale")
        with self.assertRaisesRegex(ValueError, "stale"):
            forward.record(self.store)
        self.download.side_effect = None
        self.clock.side_effect = [
            self.stamp,
            self.deadline - timedelta(seconds=1),
            self.deadline,
        ]
        with self.assertRaisesRegex(ValueError, "backdate"):
            forward.record(self.store)
        self.assertFalse(list(self.output.iterdir()))

    def test_reject_edited_latest_session(self):
        forward.record(self.store)
        (file,) = self.output.glob("*.json.gz")
        item = json.loads(gzip.decompress(file.read_bytes()))
        item["marks"]["fund"][1] = 700
        file.write_bytes(gzip.compress(forward.encode(item)))
        with self.assertRaisesRegex(ValueError, "chain"):
            forward.report(self.store)


class Settlement(unittest.TestCase):
    def test_early_reversal_counts_and_fill_costs(self):
        records = {i: session([a, 0]) for i, a in enumerate([0, 1, 2, 0, 0])}
        result = summarize(list("abcde"), {"fund": [50, 90, 110, 100, 102]}, records)
        row = result["strategies"]["fund"]["turbulence"]
        decision = row["delays"]["1"]
        self.assertAlmostEqual(decision["return"]["gain"], 100)
        self.assertEqual(decision["attribution"]["after"]["days"], 1)
        (event,) = row["trades"]
        self.assertEqual(
            [event[k] for k in ("signal", "entry", "off", "exit")], list("cdde")
        )
        self.assertEqual(event["remaining"], 0)
        self.assertAlmostEqual(event["net"], 1.02 * (1 - FEE) / (1 + FEE) - 1)
        self.assertIsNone(row["delays"]["2"]["return"]["gain"])
        self.assertEqual(result["primaryReview"], "collecting")

    def test_censor_missing_exit_fill_and_separate_pending_from_missed(self):
        records = {
            i: session([a, 0])
            for i, a in enumerate([0, 1, 2, 3, 4, 0, 0, 1, 2])
            if i != 6
        }
        result = summarize(list("abcdefghi"), {"fund": [100] * 9}, records)
        row = result["strategies"]["fund"]["turbulence"]
        self.assertEqual(row["trades"], [])
        self.assertEqual(row["delays"]["1"]["attribution"]["inside"]["days"], 1)
        self.assertEqual(row["delays"]["1"]["attribution"]["exit"]["days"], 1)
        days, counts = eligible_dates(records, "turbulence", 1, 8)
        self.assertEqual(days, [2, 3])
        self.assertEqual(
            counts, {"qualified": 4, "settled": 2, "pending": 1, "missing": 1}
        )
        self.assertEqual(eligible_dates(records, "turbulence", 5, 8)[0], [2])

    def test_observed_starts_required_even_for_long_runs(self):
        records = {i: session([i + 2, 0]) for i in range(150)}
        _, runs, ready = first_review(records, "turbulence", list(records))
        self.assertEqual(runs, 0)
        self.assertFalse(ready)
        records = {i: session([i % 9, 0]) for i in range(180)}
        active = [t for t in records if t % 9 >= 2]
        window, runs, ready = first_review(records, "turbulence", active)
        self.assertTrue(ready)
        self.assertGreater(len(window), 100)
        self.assertEqual((runs, window[-1]), (20, 173))

    def test_joint_review_waits_for_both_and_freezes(self):
        rng = np.random.default_rng(282)
        nav = np.exp(rng.normal(0.004, 0.01, 500).cumsum())
        records = {i: session([i % 4, max(0, i - 40) % 4]) for i in range(500)}

        def run(n):
            return summarize(
                list(range(n)), {"fund": nav[:n]}, {i: records[i] for i in range(n)}
            )

        def primary(data, signal):
            return data["strategies"]["fund"][signal]["delays"]["1"]["return"]

        earlier, review, later = run(225), run(300), run(500)
        self.assertEqual(earlier["primaryReview"], "collecting")
        self.assertNotIn("interval", primary(earlier, "turbulence"))
        self.assertEqual(review["primaryReview"], "complete")
        for key in SIGNALS:
            self.assertEqual(review["signals"][key]["delays"]["1"]["reviewDays"], 100)
            self.assertIn("jointInterval", primary(review, key))
            self.assertFalse(primary(review, key)["supported"])
            self.assertEqual(primary(review, key), primary(later, key))
        flat = summarize(list(range(500)), {"fund": np.ones(500)}, records)
        self.assertEqual(flat["primaryReview"], "inconclusive")
