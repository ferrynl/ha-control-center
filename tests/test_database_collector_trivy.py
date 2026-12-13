import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.database_collector import measure
from control_center.cve_trivy import convert
class Tests(unittest.TestCase):
    def test_database_and_wal(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"db"
            p.write_bytes(b"123")
            Path(str(p)+"-wal").write_bytes(b"12")
            self.assertEqual(measure([p,p]),5)
            self.assertIsNone(measure([Path(d)/"missing"]))
    def test_no_symlinks(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"db"
            p.write_bytes(b"123")
            q=Path(d)/"link"
            q.symlink_to(p)
            self.assertIsNone(measure([q]))
    def test_digest_and_duplicates(self):
        digest="sha256:"+"a"*64
        finding={"VulnerabilityID":"CVE-2026-1","PkgName":"x","InstalledVersion":"1","Severity":"HIGH"}
        report={"SchemaVersion":2,"Metadata":{"ImageID":digest},"Results":[{"Vulnerabilities":[finding,finding]}]}
        self.assertEqual(convert("app",digest,report)["counts"]["high"],1)
        with self.assertRaises(ValueError):convert("app","sha256:"+"b"*64,report)
