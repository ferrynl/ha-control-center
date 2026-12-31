import http.client
from http.server import ThreadingHTTPServer
import json
from threading import Thread
import unittest
from unittest.mock import patch

from control_center.server import Handler


class CollectorActionTests(unittest.TestCase):
    def test_fixed_ingress_only_actions_and_rate_limit(self):
        class IngressHandler(Handler):
            collector_action_at = {}
            def setup(self):
                super().setup()
                self.client_address = ("172.30.32.2", self.client_address[1])

        for handler in (Handler, IngressHandler):
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                def request(action, body=None):
                    connection.request("POST", "/api/network/collector-action", body=body,
                                       headers={"X-CC-Network": action})
                    response = connection.getresponse()
                    return response.status, response.read()
                with patch.object(Handler.router.refresh, "set") as router, patch.object(
                    Handler.zyxel.refresh, "set"
                ) as modem, patch("control_center.server.discover_sensors", return_value={
                    "status": "reported", "rx": [], "tx": []
                }) as discover:
                    if handler is Handler:
                        self.assertEqual(request("refresh")[0], 403)
                        self.assertEqual(request("discover-sensors")[0], 403)
                        router.assert_not_called()
                        modem.assert_not_called()
                        discover.assert_not_called()
                    else:
                        self.assertEqual(request("arbitrary-command")[0], 400)
                        self.assertEqual(request("refresh", "unexpected")[0], 400)
                        status, data = request("refresh")
                        self.assertEqual(status, 202)
                        self.assertEqual(json.loads(data)["status"], "requested")
                        self.assertEqual(request("refresh")[0], 429)
                        router.assert_called_once()
                        modem.assert_called_once()
                        status, data = request("discover-sensors")
                        self.assertEqual(status, 200)
                        self.assertEqual(json.loads(data)["rx"], [])
                        self.assertEqual(request("discover-sensors")[0], 429)
                        discover.assert_called_once()
            finally:
                connection.close()
                server.shutdown()
                server.server_close()
                thread.join(3)
