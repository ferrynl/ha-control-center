import unittest
import io
from control_center.settings_migration import normalize,preview_settings

class SettingsMigrationTests(unittest.TestCase):
    def test_only_allowlisted_values_returned(self):
        result=normalize({"track_peers":True,"smart_enabled":False,"openwrt_password":"secret","openwrt_url":"private","unknown":"hidden"})
        self.assertEqual(result["settings"],{"track_peers":True,"smart_enabled":False})
        self.assertEqual(set(result["reconfigure"]),{"openwrt_password","openwrt_url"})
        self.assertEqual(result["unsupported_count"],1)
        for value in ("secret","private","hidden"):
            self.assertNotIn(value,str(result))
        self.assertFalse(result["applied"])
    def test_invalid_values_rejected(self):
        result=normalize({"track_peers":"true","data_budget_reset_day":True,"data_budget_warn_percent":100,"data_budget_source":"invalid"})
        self.assertEqual(result["settings"],{})
        self.assertEqual(len(result["invalid"]),4)
    def test_size_and_shape(self):
        for raw in (b"[]",b""):
            with self.assertRaises(ValueError):preview_settings(io.BytesIO(raw),len(raw))
        with self.assertRaises(ValueError):preview_settings(io.BytesIO(b"{}"),3)
