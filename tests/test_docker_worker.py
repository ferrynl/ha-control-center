import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.docker_worker import collect
from control_center.docker_snapshot import read_snapshot

class DockerWorkerTests(unittest.TestCase):
    def test_scoped_attribution(self):
        data={"Images":[{"Id":"x","Size":100,"SharedSize":60}],"Containers":[{"Names":["/addon_app_a"],"ImageID":"x","SizeRw":0},{"Names":["/supervisor"],"ImageID":"x","SizeRw":20}]}
        result=collect(lambda path:data)
        self.assertEqual(result["apps"],[{"slug":"app_a","image_bytes":100,"unique_image_bytes":40,"writable_bytes":0}])
    def test_missing_and_stale(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"snapshot"
            path.write_text(json.dumps({"status":"partial","sampled_at":1,"apps":[]}))
            self.assertEqual(read_snapshot(path,9000),{})
            self.assertEqual(read_snapshot(path,2)["apps"],[])
            self.assertEqual(read_snapshot(None),{})
    def test_error_not_zero(self):
        def fail(path):raise OSError()
        self.assertEqual(collect(fail)["status"],"unavailable")
