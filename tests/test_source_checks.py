from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from control_center.source_checks import scan


class SourceCheckTests(unittest.TestCase):
    def test_findings_include_locations_and_skip_safe_calls(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "review.py").write_text(
                'cursor.execute("SELECT name FROM apps WHERE id = ?", (app_id,))\n'
                'cursor.execute(f"SELECT name FROM {table}")\n'
                'context.verify_mode = ssl.CERT_REQUIRED\n'
                'context.verify_mode = ssl.CERT_NONE\n'
                'subprocess.run(args, shell=True)\n'
                'os.chmod(path, 0o700)\n'
                'path.chmod(0o777)\n',
                encoding="utf-8",
            )
            (root / "invalid.py").write_text("def !\n", encoding="utf-8")
            (root / "link.py").symlink_to(root / "review.py")
            report = scan(root)
        self.assertEqual(report["scanned"], 1)
        self.assertEqual(report["errors"], ["control_center/invalid.py", "control_center/link.py"])
        self.assertEqual(
            [(row["rule"], row["file"], row["line"]) for row in report["findings"]],
            [
                ("dynamic-sql", "control_center/review.py", 2),
                ("tls-verification-disabled", "control_center/review.py", 4),
                ("subprocess-shell", "control_center/review.py", 5),
                ("world-writable-mode", "control_center/review.py", 7),
            ],
        )
