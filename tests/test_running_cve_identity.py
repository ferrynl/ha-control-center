import unittest

from control_center.cve_inventory import correlate


class RunningCveIdentityTests(unittest.TestCase):
    def test_only_unique_matching_running_image_reports_counts(self):
        digest = "sha256:" + "a" * 64
        sample = {"apps": [{"slug": "one", "digest": digest, "counts": {"high": 0},
                            "status": "no_findings_reported"}]}
        current = {"slug": "one", "running_image_id": digest}
        cases = [
            ([current], "matched", {"high": 0}),
            ([], "identity_unavailable", None),
            ([current, current], "identity_unavailable", None),
            ([{"slug": "one", "running_image_id": "sha256:" + "b" * 64}], "identity_mismatch", None),
        ]
        for apps, identity, counts in cases:
            with self.subTest(identity=identity):
                row, = correlate(sample, {"apps": apps})["apps"]
                self.assertEqual(row["running_identity"], identity)
                self.assertEqual(row["counts"], counts)
