import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.runtime_security import collect

class RuntimeSecurityTests(unittest.TestCase):
    def test_scoped_positive_evidence(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"status"
            p.write_text("CapEff:\t0000000000000000\nNoNewPrivs:\t1\n")
            checks={r["key"]:r["status"] for r in collect(p,10001)["checks"]}
            self.assertEqual(checks,{"non_root":"ok","effective_capabilities":"ok","no_new_privileges":"ok","image_cves":"unknown","other_apps":"unknown"})
    def test_root_and_capabilities_warn(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"status"
            p.write_text("CapEff: 01\nNoNewPrivs: 0\n")
            checks={r["key"]:r["status"] for r in collect(p,0)["checks"]}
            self.assertEqual([checks[k] for k in ("non_root","effective_capabilities","no_new_privileges")],["warning"]*3)
    def test_missing_status_is_unknown(self):
        with TemporaryDirectory() as d:
            checks={r["key"]:r["status"] for r in collect(Path(d)/"missing",10001)["checks"]}
            self.assertEqual(checks["effective_capabilities"],"unknown")
            self.assertEqual(checks["no_new_privileges"],"unknown")
