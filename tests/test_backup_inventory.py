import unittest

from control_center.backup_inventory import DISPLAY_LIMIT, collect_backups
from control_center.storage_inventory import collect


class BackupInventoryTests(unittest.TestCase):
    def test_whole_backup_size_is_kept_separate_from_app_measurements(self):
        def read(path):
            if path == "/backups":
                return {"backups": [
                    {"date": "2026-12-12T11:00:00+01:00", "size": 14136.2, "type": "full"},
                    {"date": "2026-12-12T10:15:00+00:00", "size": 5351.6, "type": "partial"},
                ]}
            if path == "/addons":
                return {"addons": [{"slug": "one"}, {"slug": "two"}]}
            return None

        backups = collect_backups(read)
        self.assertEqual(backups["status"], "reported")
        self.assertEqual([row["size_mb"] for row in backups["backups"]], [5351.6, 14136.2])
        for app in collect(read)["apps"]:
            self.assertIsNone(app["reported_bytes"])
            self.assertIsNone(app["app_backup_bytes"])

    def test_missing_sizes_and_naive_dates_mark_partial_coverage(self):
        data = {"backups": [
            {"date": "2026-12-12T09:00:00", "size": 1, "type": "full"},
            {"date": "2026-12-12T09:00:00+00:00", "size": True, "type": "partial"},
        ]}
        result = collect_backups(lambda _: data)
        row, = result["backups"]
        self.assertIsNone(row["size_mb"])
        self.assertEqual(result["status"], "partial")

    def test_result_is_bounded_and_distinguishes_empty_from_unavailable(self):
        entry = {"date": "2026-12-12T09:00:00+00:00", "size": 0, "type": "partial"}
        result = collect_backups(lambda _: {"backups": [entry] * (DISPLAY_LIMIT + 1)})
        self.assertEqual(len(result["backups"]), DISPLAY_LIMIT)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(collect_backups(lambda _: {"backups": []})["status"], "reported")
        self.assertEqual(collect_backups(lambda _: None)["status"], "unavailable")
