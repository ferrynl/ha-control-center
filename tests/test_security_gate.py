import unittest
from control_center.security_gate import evaluate, WRAPPER


def report(rule="DS-0002", path="Dockerfile.haos", line=4):
    return {"runs": [{"results": [{"ruleId": rule, "locations": [
        {"physicalLocation": {"artifactLocation": {"uri": path},
                              "region": {"startLine": line}}}]}]}]}


class GateTests(unittest.TestCase):
    def test_exact_approved_finding(self):
        accepted, blocked = evaluate(report(), WRAPPER)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(blocked, [])

    def test_other_findings_block(self):
        for r in (report(path="Dockerfile"), report(rule="OTHER"), report(line=5)):
            self.assertTrue(evaluate(r, WRAPPER)[1])

    def test_modified_wrapper_blocks(self):
        self.assertTrue(evaluate(report(), WRAPPER + "# changed")[1])

    def test_multiple_findings_block(self):
        r = report()
        r["runs"][0]["results"] *= 2
        self.assertTrue(evaluate(r, WRAPPER)[1])

    def test_failed_scanner_blocks(self):
        r = report()
        r["runs"][0]["invocations"] = [{"executionSuccessful": False}]
        with self.assertRaises(ValueError):
            evaluate(r, WRAPPER)

    def test_missing_runs_blocks(self):
        with self.assertRaises(ValueError):
            evaluate({"runs": []}, WRAPPER)
