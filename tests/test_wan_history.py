from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from control_center.wan_history import WanHistory


class WanHistoryTest(unittest.TestCase):
    def test_persistence_period_totals_and_discontinuities(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "wan.sqlite"
            moment = datetime(2026, 12, 18, 8)
            start = moment.timestamp()
            day = moment.date()
            history = WanHistory(path)
            history.record(start, "a", 900, 200_000, 100_000)
            self.assertEqual(history.report(day, "day")["buckets"], [])
            history = WanHistory(path)
            history.record(start+60, "a", 960, 200_800, 100_100)
            history.record(start+60, "a", 960, 200_801, 100_102)
            history.record(start+120, "a", 20, 200_900, 100_300)  # Router reboot.
            history.record(start+180, "a", 80, 200_901, 100_302)
            history.record(start+240, "a", 140, 50, 20)  # Counter reset.
            history.record(start+500, "a", 400, 250, 40)  # Missing samples.
            history.record(start+560, "b", 900, 900, 200)  # Different source.
            history.record(start+620, "b", 960, 905, 210)
            for period, label in (("day", "2026-12-18T08"), ("month", "2026-12-18"), ("year", "2026-12")):
                self.assertEqual(history.report(day, period)["buckets"], [{"bucket": label, "rx": 806, "tx": 112}])
