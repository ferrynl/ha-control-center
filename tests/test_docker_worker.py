import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.docker_worker import app_slug, collect
from control_center.docker_snapshot import read_snapshot

class DockerWorkerTests(unittest.TestCase):
    def test_scoped_attribution(self):
        data={"Images":[{"Id":"x","Size":100,"SharedSize":60}],"Containers":[{"Names":["/addon_app_a"],"ImageID":"x","SizeRw":0},{"Names":["/supervisor"],"ImageID":"x","SizeRw":20}]}
        result=collect(lambda path:data)
        self.assertEqual(result["apps"],[{"slug":"app_a","image_bytes":100,"unique_image_bytes":40,"writable_bytes":0}])
    def test_current_supervisor_app_name_and_running_image(self):
        digest = "sha256:" + "a" * 64
        data = {"Containers": [{"Names": ["/app_example"], "ImageID": digest, "State": "running"}]}
        self.assertEqual(collect(lambda _: data)["apps"][0]["running_image_id"], digest)
        self.assertEqual(collect(lambda _: data)["apps"][0]["slug"], "example")
        self.assertEqual(app_slug(["/app_example", "/addon_example"]), "example")
        self.assertIsNone(app_slug(["/app_example", "/addon_other"]))
        self.assertIsNone(app_slug(["/homeassistant"]))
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
