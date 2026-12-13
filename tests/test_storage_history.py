import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from control_center.storage_history import StorageHistory
from control_center.storage_monitor import StorageMonitor


class StorageHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "measurements.sqlite3"
        self.history = StorageHistory(self.path)
        self.now = datetime(2026, 12, 13, 18, tzinfo=timezone.utc)

    def app(self, data=None, config=None, slug="app_a"):
        return {"slug": slug, "data_bytes": data, "config_bytes": config,
                "image_bytes": 1000, "app_backup_bytes": 2000}

    def test_daily_storage_survives_restart_and_keeps_real_zero(self):
        self.history.record([self.app(0), self.app(slug="missing")], self.now)
        sample, = StorageHistory(self.path).daily("app_a", self.now)
        self.assertEqual(sample["reported_bytes"], 0)
        self.assertEqual(sample["coverage"], "partial")
        self.assertIsNone(sample["config_bytes"])
        self.assertIsNone(sample["image_bytes"])
        self.assertIsNone(sample["app_backup_bytes"])
        self.assertEqual(self.history.daily("missing", self.now), [])

    def test_complete_row_replaces_partial_and_is_preserved(self):
        self.history.record([self.app(10)], self.now)
        self.history.record([self.app(20, 0)], self.now + timedelta(hours=1))
        self.history.record([self.app(30)], self.now + timedelta(hours=2))
        self.history.record([self.app(99, 99)], self.now)
        sample, = self.history.daily("app_a", self.now)
        self.assertEqual((sample["reported_bytes"], sample["coverage"]), (20, "complete"))

    def test_retention_uses_utc_boundaries_and_prunes_without_data(self):
        previous_day = self.now - timedelta(days=89)
        self.history.record([self.app(1)], previous_day - timedelta(days=1))
        self.history.record([self.app(2)], previous_day)
        self.history.record([], self.now)
        self.assertEqual([row["reported_bytes"] for row in self.history.daily("app_a", self.now)], [2])
        self.assertEqual(self.history.daily("app_a", previous_day - timedelta(days=1)), [])

    def test_concurrent_updates_keep_the_latest_complete_sample(self):
        with ThreadPoolExecutor(max_workers=4) as worker:
            list(worker.map(
                lambda second: self.history.record([self.app(second, 0)], self.now + timedelta(seconds=second)),
                range(8, -1, -1),
            ))
        sample, = self.history.daily("app_a", self.now)
        self.assertEqual(sample["reported_bytes"], 8)

    def test_monitor_reports_write_failure_without_losing_inventory(self):
        self.path.mkdir()
        inventory = {"status": "partial", "apps": [self.app(4)], "categories": {}}
        monitor = StorageMonitor(
            self.history, collector=lambda: inventory,
            backup_collector=lambda: {"status": "reported", "backups": []},
        )
        self.assertIsNone(monitor.snapshot["checked_at"])
        with self.assertLogs("control_center.storage_monitor", level="WARNING"):
            monitor.refresh()
        self.assertEqual(monitor.snapshot["apps"], inventory["apps"])
        self.assertEqual(monitor.snapshot["history_status"], "unavailable")
        self.assertIsNotNone(monitor.snapshot["checked_at"])
        self.assertEqual(monitor.backups["status"], "reported")
