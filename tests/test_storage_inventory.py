import unittest
from control_center.storage_inventory import collect
from control_center.smart_diagnostics import diagnostic

class InventoryTests(unittest.TestCase):
    def test_inventory_preserves_missing_and_real_zero(self):
        def read(path):
            if path=="/addons":
                return {"addons":[{"slug":"app_a","name":"App A"},{"slug":"app_b","name":"App B"}]}
            return {"children":[{"id":"addons_data","used_bytes":1024,"children":[{"id":"app_a","used_bytes":1024}]},
                {"id":"addons_config","used_bytes":0,"children":[{"id":"app_a","used_bytes":0}]}]}
        result=collect(read)
        a,b=result["apps"]
        self.assertEqual(a["name"],"App A")
        self.assertEqual(a["reported_bytes"],1024)
        self.assertEqual(a["coverage"],"complete")
        self.assertEqual(a["config_bytes"],0)
        self.assertIsNone(a["app_backup_bytes"])
        self.assertIsNone(b["reported_bytes"])
        self.assertEqual(b["coverage"],"unavailable")
    def test_unknown_when_supervisor_unavailable(self):
        self.assertEqual(collect(lambda _:None)["status"],"unavailable")
    def test_bad_categories_and_slug_ignored(self):
        result=collect(lambda p: {"children":[{"id":[]},{"id":"apps_data","children":[{"id":"../x","used_bytes":1}]}]})
        self.assertEqual(result["apps"],[])
    def test_partial_total_remains_partial(self):
        result=collect(lambda p: {"children":[{"id":"apps_data","children":[{"id":"a","used_bytes":500}]}]})
        self.assertEqual(result["apps"][0]["coverage"],"partial")
        self.assertIsNone(result["apps"][0]["config_bytes"])

class SmartTests(unittest.TestCase):
    def test_failures_never_healthy(self):
        for reason in ("permission_denied","timeout","unsupported","invalid_output","command_failed"):
            self.assertEqual(diagnostic(True,True,True,1,reason)["status"],"unavailable")
    def test_disabled_and_missing_worker(self):
        self.assertEqual(diagnostic(False,True,True,1,"reported")["reason"],"disabled")
        self.assertEqual(diagnostic(True,False)["reason"],"worker_missing")
        self.assertEqual(diagnostic(True,True,False)["reason"],"binary_missing")
    def test_no_devices(self):
        self.assertEqual(diagnostic(True,True,True,0)["reason"],"no_devices")
    def test_raw_errors_not_exposed(self):
        self.assertIsNone(diagnostic(True,True,True,1,"secret-token")["reason"])
    def test_reported_requires_positive_evidence(self):
        self.assertEqual(diagnostic(True,True,True,1,"reported")["status"],"partial")
        self.assertEqual(diagnostic(True,None,True,1,"reported")["status"],"unavailable")
