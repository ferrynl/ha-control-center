import unittest
from control_center.migration_inventory import inventory

class MigrationInventoryTests(unittest.TestCase):
    def test_detects_prefixed_slugs_without_exposing_secrets(self):
        result=inventory(lambda _:{"addons":[{"slug":"abc_ha_bandwidth","version":"0.30.6","options":{"password":"secret"}},{"slug":"abc_security_center_pro_test","version":"candidate-abc"}]})
        self.assertEqual([r["status"] for r in result["sources"]],["detected","detected"])
        self.assertNotIn("secret",str(result))
        self.assertFalse(result["migration_ready"])
    def test_unavailable_not_missing(self):
        self.assertEqual(inventory(lambda _:None)["sources"][0]["status"],"unknown")
    def test_ambiguous_never_selects_source(self):
        result=inventory(lambda _:{"addons":[{"slug":"a_ha_bandwidth"},{"slug":"b_ha_bandwidth"}]})
        self.assertEqual(result["sources"][0]["status"],"ambiguous")
        self.assertEqual(result["sources"][1]["status"],"not_detected")
