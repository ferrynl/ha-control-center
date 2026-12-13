import unittest
from control_center.storage import app_storage, backup_membership

class StorageTests(unittest.TestCase):
    def test_partial_total_is_lower_bound(self):
        row = app_storage(6*1024**3, None)
        self.assertEqual(row["reported_bytes"], 6*1024**3)
        self.assertEqual(row["coverage"], "partial")
        self.assertIsNone(row["config_bytes"])

    def test_zero_and_unknown_are_distinct(self):
        self.assertEqual(app_storage(0, 0)["reported_bytes"], 0)
        self.assertIsNone(app_storage()["reported_bytes"])
        self.assertEqual(app_storage()["coverage"], "unavailable")

    def test_invalid_sizes_rejected(self):
        for value in (True, -1, float("nan"), "100", 2**63):
            self.assertIsNone(app_storage(value)["data_bytes"])

    def test_full_backup_size_never_assigned_to_apps(self):
        backups = [{"date":"2026-12-11","size":14136.2,"addons":["a","b"]},
                   {"date":"2026-12-10","size":5351.6,"addons":["c"]}]
        for slug in ("a","b","c"):
            row = backup_membership(backups, slug)
            self.assertIsNotNone(row["last_backup"])
            self.assertIsNone(row["app_backup_bytes"])
            self.assertFalse(row["restore_verified"])
        self.assertIsNone(backup_membership(backups,"d")["last_backup"])

    def test_image_not_added_to_app_data(self):
        row = app_storage(10,20,100,5)
        self.assertEqual(row["reported_bytes"],30)
        self.assertEqual(row["image_bytes"],100)
        self.assertEqual(row["app_backup_bytes"],5)
