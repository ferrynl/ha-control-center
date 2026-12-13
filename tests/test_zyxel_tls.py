import unittest
from control_center.zyxel_modem import VerifiedRequestOptions

class ZyxelTLS(unittest.TestCase):
    def test_upstream_cannot_disable_verification_by_assignment(self):
        options = VerifiedRequestOptions(verify=True, timeout=5)
        options["verify"] = False
        self.assertIs(options["verify"], True)
        options["timeout"] = 10
        self.assertEqual(options["timeout"], 10)
