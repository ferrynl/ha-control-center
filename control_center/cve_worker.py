"""Optional isolated scanner using installed Trivy and explicit Docker image IDs."""
import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from . import VERSION
from .docker_worker import app_slug, collect as docker_inventory, read
from .cve_trivy import DIGEST, convert
from .cve_inventory import MAX_SNAPSHOT_BYTES
from .evidence_io import publish
from .scan_control import SOCKET_NAME, serve

def update_database():
    subprocess.run(["trivy", "image", "--download-db-only", "--timeout", "3m", "--quiet"],
                   check=True, timeout=200, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def scan(digest, skip_db_update=False):
    if not DIGEST.fullmatch(digest):
        raise ValueError("Invalid image ID")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "report.json"
        command = ["trivy", "image", "--image-src", "docker", "--scanners", "vuln", "--format", "json",
                   "--list-all-pkgs", "--output", str(path), "--timeout", "3m", "--quiet"]
        if skip_db_update:
            command.append("--skip-db-update")
        subprocess.run([*command, digest], check=True, timeout=200,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with path.open("rb") as stream:
            limit = 64 * 1024 * 1024
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Report too large")
        return json.loads(raw)


def collect(reader=read, scanner=scan, progress=None, prepare=None):
    if progress is None:
        def progress(phase, **fields):
            pass

    progress("discovery")
    data = reader("/system/df")
    targets = []
    for item in (data.get("Containers") or [])[:256]:
        if not isinstance(item, dict):
            continue
        slug = app_slug(item.get("Names"))
        digest = item.get("ImageID")
        if slug is not None and isinstance(digest, str) and DIGEST.fullmatch(digest):
            targets.append((slug, digest))

    totals = {"apps_total": len(targets), "images_total": len({digest for _, digest in targets})}
    progress("discovery", **totals, apps_done=0, images_done=0, apps=[])
    if targets and prepare is not None:
        progress("database")
        prepare()

    rows = []
    cached = {}
    failures = {}
    apps = []
    # Reserve space for the envelope and count-only summaries before keeping details.
    detail_budget = MAX_SNAPSHOT_BYTES - 256 * 600
    for slug, digest in targets:
        reused = digest in cached or digest in failures
        progress("scan", active_app=slug, cached=reused)
        if not reused:
            try:
                cached[digest] = scanner(digest)
            except subprocess.TimeoutExpired:
                failures[digest] = "timeout"
            except subprocess.CalledProcessError:
                failures[digest] = "scanner_error"
            except (OSError, ValueError):
                failures[digest] = "report_unavailable"
        reason = failures.get(digest)
        if not reason:
            try:
                row = convert(slug, digest, cached[digest], inventory_requested=True)
                size = len(json.dumps(row))
                if size > detail_budget:
                    row.pop("findings")
                else:
                    detail_budget -= size
            except ValueError:
                reason = "invalid_report"
        if reason:
            row = {"slug": slug, "digest": digest, "status": "failed", "counts": None, "reason": reason}
        rows.append(row)
        outcome = {"slug": slug, "state": row["status"], "cached": reused}
        if reason:
            outcome["reason"] = reason
        if "packages" in row:
            outcome["packages"] = row["packages"]
        apps.append(outcome)
        progress("scan", active_app=None, apps_done=len(rows), images_done=len(cached)+len(failures), apps=apps[:])
    return {"sampled_at": time.time(), "worker_version": VERSION, "apps": rows}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--once",action="store_true")
    parser.add_argument("--control",action="store_true",help="Accept local scan requests beside the output file")
    args=parser.parse_args()
    if args.control:
        if args.once:
            parser.error("--control requires a persistent worker")
        output = Path(args.output)
        inventory = output.with_name("docker.json")
        if output.name != "cve.json":
            parser.error("--control requires an output named cve.json")

        def refresh_inventory():
            data = docker_inventory()
            publish(inventory, data)
            return data["status"] == "partial"

        def run_scan(progress):
            data = collect(scanner=lambda digest: scan(digest, skip_db_update=True),
                           progress=progress, prepare=update_database)
            succeeded = sum(row["status"] == "completed" for row in data["apps"])
            failed = len(data["apps"]) - succeeded
            progress("inventory", active_app=None)
            identities_ready = refresh_inventory()
            progress("publishing")
            if data["apps"]:
                publish(output, data)
            if not identities_ready or (failed and not succeeded):
                state = "failed"
            elif not data["apps"]:
                state = "no_apps"
            else:
                state = "partial" if failed else "completed"
            return {"state": state, "scanned": succeeded, "failed": failed,
                    "snapshot_at": data["sampled_at"] if data["apps"] else None}

        serve(output.with_name(SOCKET_NAME), run_scan, refresh_inventory)
        return
    while True:
        try:data=collect()
        except (OSError,ValueError,AttributeError):data={"sampled_at":time.time(),"apps":[]}
        publish(args.output,data)
        if args.once:return
        time.sleep(21600)
if __name__=="__main__":main()
