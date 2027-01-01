import unittest
from control_center.local_security_report import export_report
from control_center.cve_trivy import SEVERITIES


class LocalSecurityReportTests(unittest.TestCase):
    def make(self, row):
        return export_report({"status": "partial", "apps": [row]}, version="test",
                             generated_at=100, host_architecture="amd64")["apps"][0]

    def test_matched_complete_redacts_paths(self):
        counts = dict.fromkeys(SEVERITIES, 0)
        counts["high"] = 1
        row = self.make({"slug": "app", "running_identity": "matched", "counts": counts,
                         "status": "findings", "packages": 5, "findings": [{"id": "CVE-test", "package": "x",
                         "installed": "1", "fixed": "2", "severity": "high", "file": "/private/path"}]})
        self.assertEqual(row["counts"]["high"], {"total": 1, "fix_available": 1, "no_fix_reported": 0})
        self.assertNotIn("file", row["findings"][0])
        self.assertIsNone(row["image_architecture"])

    def test_mismatch_and_absent_details(self):
        counts = dict.fromkeys(SEVERITIES, 0)
        row = {"slug": "app", "running_identity": "identity_mismatch", "counts": counts, "packages": 5}
        self.assertIsNone(self.make(row)["counts"])
        row["running_identity"] = "matched"
        self.assertIsNone(self.make(row)["counts"]["critical"]["fix_available"])
        row["packages"] = 0
        self.assertIsNone(self.make(row)["counts"])
        row["packages"] = 5
        row["findings"] = []
        self.assertEqual(self.make(row)["counts"]["critical"]["fix_available"], 0)

    def test_previous_scan_exposes_failure(self):
        row = self.make({"slug": "app", "running_identity": "matched",
                         "counts": dict.fromkeys(SEVERITIES, 0), "last_failure": "scanner_error"})
        self.assertTrue(row["previous_evidence_after_failure"])


if __name__ == "__main__":
    unittest.main()
