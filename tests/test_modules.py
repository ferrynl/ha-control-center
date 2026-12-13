import unittest
from control_center.modules import Module, overview, MODULES

class ModuleTests(unittest.TestCase):
    def test_default_modules_are_not_connected(self):
        rows = overview()
        self.assertEqual(len(rows), len(MODULES))
        self.assertTrue(all(row["status"] == "not_connected" for row in rows))
        self.assertEqual(len({row["key"] for row in rows}), len(rows))

    def test_failed_module_does_not_break_other_modules(self):
        def fail():
            raise RuntimeError("private detail")
        rows = overview((Module("a", "A", fail), Module("b", "B", lambda: {"status": "reported"})))
        self.assertEqual([row["status"] for row in rows], ["unavailable", "reported"])
        self.assertNotIn("private detail", str(rows))

    def test_invalid_status_is_unavailable(self):
        self.assertEqual(overview((Module("a", "A", lambda: {"status":"healthy"}),))[0]["status"], "unavailable")
