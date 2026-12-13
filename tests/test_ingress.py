import unittest
import threading
import http.client
from http.server import ThreadingHTTPServer
from control_center.server import Handler

class IngressTests(unittest.TestCase):
    def test_direct_and_spoofed_requests_denied(self):
        server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for path in ("/","/api/overview","/api/bandwidth","/api/backups","/api/imported-history","/api/storage","/api/storage/history/app_a","/api/storage/smart","/app.js","/style.css"):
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
