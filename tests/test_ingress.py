import unittest
import threading
import http.client
import json
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from control_center.server import Handler

class IngressTests(unittest.TestCase):
    def test_direct_and_spoofed_requests_denied(self):
        server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for path in ("/","/api/overview","/api/bandwidth","/api/backups","/api/imported-history","/api/storage","/api/storage/history/app_a","/api/storage/smart","/api/security/diagnostics.json","/api/security/source-check","/app.js","/style.css"):
                conn = http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                try:
                    conn.request("GET",path,headers={"X-Forwarded-For":"172.30.32.2"})
                    response=conn.getresponse()
                    self.assertEqual(response.status,403)
                    response.read()
                finally:
                    conn.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(3)

    def test_security_diagnostics_export_contains_aggregates_only(self):
        class IngressHandler(Handler):
            def setup(self):
                super().setup()
                self.client_address = ("172.30.32.2", self.client_address[1])

        server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        scan = {"status": "partial", "apps": [{
            "slug": "private-app-name",
            "running_identity": "matched",
            "packages": 3,
            "counts": {"critical": 0, "high": 1, "medium": 0, "low": 0, "unknown": 0},
        }]}
        try:
            with patch("control_center.server.correlate", return_value=scan):
                connection.request("GET", "/api/security/diagnostics.json")
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertIn("attachment", response.getheader("Content-Disposition"))
                body = response.read()
                self.assertNotIn(b"private-app-name", body)
                coverage = json.loads(body)["scan_coverage"]
                self.assertEqual(coverage["apps_with_matched_evidence"], 1)
                self.assertEqual(coverage["matched_findings_by_severity"]["high"], 1)
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join(3)
