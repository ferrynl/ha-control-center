import unittest
from control_center.dns_monitor import collect
from control_center.docker_storage import normalize,merge

class Tests(unittest.TestCase):
    def test_dns_disabled(self):
        self.assertEqual(collect("invalid")["status"],"not_configured")
    def test_only_allowed_resolvers_and_no_profile_leak(self):
        calls=[]
        def runner(profile,method,address):
            calls.append((method,address))
            return {"method":method,"received":2,"sent":2,"avg_ms":10,"profile":profile}
        result=collect("abcdef",{"ipv4_primary":"127.0.0.1","ipv4_secondary":"45.90.30.1"},runner)
        self.assertEqual(len(calls),5)
        self.assertNotIn("abcdef",str(result))
        self.assertNotIn(("ipv4_primary","127.0.0.1"),calls)
    def test_ipv6_probes_can_be_skipped_without_affecting_status(self):
        calls = set()

        def runner(profile, method, address):
            calls.add(method)
            return {"method": method, "sent": 2, "received": 2}

        result = collect("abcdef", {"ipv4_primary": "45.90.28.1"}, runner, test_ipv6=False)
        self.assertEqual(calls, {"doh", "dot", "ipv4_primary"})
        self.assertEqual(result["status"], "reported")
        self.assertEqual({row["method"] for row in result["results"]}, calls)
    def test_docker_unknown_not_zero_and_shared_not_added(self):
        result=merge({"apps":[{"slug":"app_a","reported_bytes":100}]},{"apps":[{"slug":"app_a","image_bytes":200,"unique_image_bytes":80,"writable_bytes":0}]})
        self.assertEqual(result["apps"][0]["reported_bytes"],100)
        self.assertEqual(result["apps"][0]["writable_bytes"],0)
        self.assertEqual(result["apps"][0]["unique_image_bytes"],80)
    def test_invalid_and_duplicate_sizes(self):
        self.assertIsNone(normalize({"apps":[{"slug":"a","image_bytes":10,"unique_image_bytes":20}]})["a"]["unique_image_bytes"])
        self.assertIsNone(normalize({"apps":[{"slug":"a","image_bytes":10},{"slug":"a","image_bytes":20}]})["a"]["image_bytes"])
