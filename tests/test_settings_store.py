import unittest
from tempfile import TemporaryDirectory
from control_center.settings_store import SettingsStore

class StoreTests(unittest.TestCase):
    def test_persistence_and_merge_without_activation(self):
        with TemporaryDirectory() as d:
            store=SettingsStore(d)
            store.save({"track_peers":True})
            store.save({"smart_enabled":False})
            result=SettingsStore(d).read()
            self.assertEqual(result["settings"],{"track_peers":True,"smart_enabled":False})
            self.assertFalse(result["activated"])
    def test_invalid_or_secret_rejected_without_overwrite(self):
        with TemporaryDirectory() as d:
            store=SettingsStore(d)
            store.save({"track_peers":True})
            for value in ({"openwrt_password":"secret"},{"track_peers":"yes"},{"other":1},{}):
                with self.assertRaises(ValueError): store.save(value)
            self.assertEqual(store.read()["settings"],{"track_peers":True})
    def test_corrupt_file_not_overwritten(self):
        with TemporaryDirectory() as d:
            store=SettingsStore(d)
            store.path.write_text("invalid")
            with self.assertRaises(ValueError):store.save({"track_peers":True})
            self.assertEqual(store.path.read_text(),"invalid")
