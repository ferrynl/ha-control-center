from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from control_center.app_traffic import AppTraffic, app_reading


class AppTrafficTests(unittest.TestCase):
    def test_supervisor_counter_response(self):
        def request(path, token):
            self.assertEqual(path, "/addons/app_example/stats?one_shot")
            self.assertIsNone(token)
            return {"result": "ok", "data": {"network_rx": 1024, "network_tx": 21}}

        self.assertEqual(app_reading({"slug": "app_example", "name": "Example"}, request),
                         ("app_example", "Example", 1024, 21))
        self.assertIsNone(app_reading({"slug": "app_example"},
                                     lambda *_: {"result": "ok", "data": {"network_rx": 0, "network_tx": 0}}))

    def test_recovers_live_hourly_deltas_after_restart_and_skips_resets(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "traffic.sqlite3"
            stamp = datetime(2026, 12, 21, 10, tzinfo=timezone.utc)
            history = AppTraffic(path)
            history.record(stamp, [("app_a", "Example", 100, 40)])
            self.assertEqual(history.report(stamp.date(), "day")["buckets"], [])
            history.record(stamp + timedelta(minutes=1), [("app_a", "Example", 155, 55)])
            reopened = AppTraffic(path)
            reopened.record(stamp + timedelta(minutes=2), [("app_a", "Example", 5, 1)])
            reopened.record(stamp + timedelta(minutes=3), [("app_a", "Example", 15, 5)])
            reopened.record(stamp + timedelta(minutes=12), [("app_a", "Example", 99, 99)])
            report = reopened.report(stamp.date(), "day", "app_a")
            self.assertEqual(report["buckets"], [{"bucket": "2026-12-21T10", "rx": 65, "tx": 19}])
            self.assertEqual(report["rows"][0]["label"], "Example")
