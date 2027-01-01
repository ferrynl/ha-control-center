import io
import json
import unittest
from unittest.mock import Mock, patch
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


    def test_ingress_only_download_and_no_cache(self):
        from control_center.server import Handler
        for ip, expected in (("127.0.0.1", 403), ("172.30.32.2", 200)):
            handler = Handler.__new__(Handler)
            handler.client_address = (ip, 12345)
            handler.path = "/api/security/report.json"
            handler.wfile = io.BytesIO()
            handler.send_error = Mock()
            handler.send_response = Mock()
            handler.send_header = Mock()
            handler.end_headers = Mock()
            with patch("control_center.server.read_cves", return_value={"status": "unavailable", "apps": []}), \
                 patch("control_center.server.read_docker", return_value={"apps": []}):
                handler.do_GET()
            if expected == 403:
                handler.send_error.assert_called_once_with(403)
                self.assertEqual(handler.wfile.getvalue(), b"")
            else:
                handler.send_response.assert_called_once_with(200)
                handler.send_header.assert_any_call("Cache-Control", "no-store")
                handler.send_header.assert_any_call("Content-Disposition", 'attachment; filename="control-center-local-cve-report.json"')
                report = json.loads(handler.wfile.getvalue())
                self.assertEqual(report["scope"], "local_running_image_ids_only")
                self.assertEqual(report["apps"], [])
                self.assertEqual(report["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
