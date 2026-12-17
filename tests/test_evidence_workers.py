import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from control_center.app_database_worker import collect
from control_center.database_snapshot import read
from control_center.evidence_io import publish
from control_center.cve_worker import DockerImageUnavailable, merge_snapshot
from control_center.cve_worker import collect as scan
class Tests(unittest.TestCase):
    def test_database_worker(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            app=root/"app_a"
            app.mkdir()
            (app/"data.db").write_bytes(b"123")
            (app/"data.db-wal").write_bytes(b"12")
            (app/"other.txt").write_bytes(b"12345")
            data=collect(root)
            self.assertEqual(data["apps"][0]["database_bytes"],5)
            path=root/"snapshot"
            publish(path,data)
            self.assertEqual(read(path)[0]["database_bytes"],5)
            self.assertEqual(read(path,data["sampled_at"]+7201),[])
    def test_scan_reuse_and_failure(self):
        digest="sha256:"+"a"*64
        items=[{"Names":[name],"ImageID":digest} for name in ("/addon_a","/app_b","/supervisor")]
        calls=[]
        def scanner(identity):
            calls.append(identity)
            raise OSError()
        result=scan(lambda _:{"Containers":items},scanner)
        self.assertEqual(len(calls),1)
        self.assertEqual([r["slug"] for r in result["apps"]], ["a", "b"])
        self.assertEqual([r["status"] for r in result["apps"]],["failed","failed"])
        self.assertEqual([r["reason"] for r in result["apps"]],["report_unavailable","report_unavailable"])

    def test_scan_reports_real_progress_and_reuse(self):
        digest = "sha256:" + "a" * 64
        items = [{"Names": ["/app_" + name], "ImageID": digest} for name in ("one", "two")]
        events = []
        calls = []

        def scanner(identity):
            calls.append(identity)
            return {"SchemaVersion": 2, "Metadata": {"ImageID": identity}, "Results": [{}]}

        scan(lambda _: {"Containers": items}, scanner,
             progress=lambda phase, **fields: events.append((phase, fields)),
             prepare=lambda: calls.append("database"))
        self.assertEqual(calls, ["database", digest])
        self.assertEqual([phase for phase, _ in events], ["discovery", "discovery", "database", "scan", "scan", "scan", "scan"])
        _, final = events[-1]
        self.assertEqual((final["images_done"], final["apps_done"]), (1, 2))
        self.assertEqual([app["cached"] for app in final["apps"]], [False, True])
        self.assertEqual([app["packages"] for app in final["apps"]], [0, 0])


    def test_failed_rescan_preserves_fresh_evidence_only_for_the_same_image(self):
        digest = "sha256:" + "a" * 64
        with TemporaryDirectory() as directory:
            output = Path(directory) / "cve.json"
            old = {"slug": "one", "digest": digest, "status": "completed", "packages": 5}
            publish(output, {"sampled_at": 200, "apps": [old]})
            failed = {"slug": "one", "digest": digest, "status": "failed", "reason": "docker_image_unavailable"}
            current = {"sampled_at": 300, "apps": [failed]}
            merge_snapshot(output, current, keep_unselected=False)
            self.assertEqual(current["apps"], [{**old, "sampled_at": 200, "last_failure": failed["reason"]}])
            for new_stamp, new_digest in ((300, "sha256:" + "b" * 64), (90000, digest)):
                current = {"sampled_at": new_stamp, "apps": [{**failed, "digest": new_digest}]}
                merge_snapshot(output, current)
                self.assertEqual(current["apps"][0]["status"], "failed")

    def test_local_image_access_failure_is_reported_without_raw_docker_errors(self):
        digest = "sha256:" + "a" * 64
        def scanner(_):
            raise DockerImageUnavailable("private Docker response")

        result = scan(lambda _: {"Containers": [{"Names": ["/app_one"], "ImageID": digest}]}, scanner)
        self.assertEqual(result["apps"][0]["reason"], "docker_image_unavailable")
        self.assertNotIn("private Docker response", str(result))
