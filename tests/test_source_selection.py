import unittest
from control_center.migration_inventory import check_selection,installed_sources

class SourceSelectionTests(unittest.TestCase):
    def reader(self,path):
        self.assertEqual(path,"/addons")
        return {"addons":[{"slug":"abc_ha_bandwidth","version":"0.30.9","options":{"token":"secret"}},{"slug":"custom_security","version":"1"},{"slug":"../bad"}]}
    def test_auto_and_manual(self):
        self.assertEqual(check_selection("bandwidth","auto",reader=self.reader)["addon"]["slug"],"abc_ha_bandwidth")
        result=check_selection("security","manual","custom_security",reader=self.reader)
        self.assertEqual(result["status"],"detected")
        self.assertFalse(result["migration_ready"])
        self.assertNotIn("options",installed_sources(self.reader)["addons"][0])
    def test_reject_paths_and_unknown_sources(self):
        for source,mode,slug in [("security","manual","../bad"),("other","auto",""),("security","auto","custom_security")]:
            with self.assertRaises(ValueError):
                check_selection(source,mode,slug,reader=self.reader)
        self.assertEqual(check_selection("security","manual","missing",reader=self.reader)["status"],"not_detected")
