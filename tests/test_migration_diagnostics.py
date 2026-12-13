import unittest
from control_center.migration_diagnostics import migration_reason

class MigrationDiagnosticsTests(unittest.TestCase):
    def test_known_reason(self):
        reason = "HA Bandwidth backup exceeds the traffic row limit."
        self.assertEqual(migration_reason(ValueError(reason)), reason)
    def test_unknown_reason_redacted(self):
        self.assertEqual(migration_reason(ValueError("secret data")), "Snapshot validation or staging failed")
    def test_space_reason(self):
        reason = "Insufficient free space for staged migration"
        self.assertEqual(migration_reason(ValueError(reason)), reason)
