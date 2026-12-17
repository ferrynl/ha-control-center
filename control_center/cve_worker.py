"""Optional isolated scanner using installed Trivy and explicit Docker image IDs."""
import argparse
import http.client
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from . import VERSION
from .docker_worker import DockerConnection, app_slug, collect as docker_inventory, read
from .cve_trivy import DIGEST, convert
from .cve_inventory import MAX_SNAPSHOT_BYTES
from .storage_inventory import valid_slug
from .evidence_io import publish
from .scan_control import SOCKET_NAME, ScanCancelled, serve

def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise ScanCancelled


def run_trivy(command, cancel=None):
    check_cancel(cancel)
    with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
        deadline = time.monotonic() + 200
        try:
            while True:
                check_cancel(cancel)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, 200)
                try:
                    code = process.wait(timeout=min(remaining, 0.25))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
        if code:
            raise subprocess.CalledProcessError(code, command)


def update_database(cancel=None):
    run_trivy(["trivy", "image", "--download-db-only", "--timeout", "3m", "--quiet"], cancel)


class DockerImageUnavailable(OSError):
    pass


def scan(digest, skip_db_update=False, cancel=None):
    if not DIGEST.fullmatch(digest):
        raise ValueError("Invalid image ID")
    check_cancel(cancel)
    connection = DockerConnection()
    try:
        connection.request("GET", f"/images/{digest}/json")
        if connection.getresponse().status != 200:
            raise OSError("Docker image unavailable")
    except (OSError, http.client.HTTPException) as exc:
        raise DockerImageUnavailable("Docker image unavailable") from exc
    finally:
        connection.close()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "report.json"
        command = ["trivy", "image", "--image-src", "docker", "--scanners", "vuln", "--format", "json",
                   "--list-all-pkgs", "--output", str(path), "--timeout", "3m", "--quiet"]
        if skip_db_update:
            command.append("--skip-db-update")
        run_trivy([*command, digest], cancel)
        with path.open("rb") as stream:
            limit = 64 * 1024 * 1024
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Report too large")
        return json.loads(raw)


def collect(reader=read, scanner=scan, progress=None, prepare=None, *, selected=None, cancel=None):
    if progress is None:
        def progress(phase, **fields):
            pass

    check_cancel(cancel)
    progress("discovery")
    data = reader("/system/df")
    targets = []
    for item in (data.get("Containers") or [])[:256]:
        if not isinstance(item, dict):
            continue
        slug = app_slug(item.get("Names"))
        digest = item.get("ImageID")
        eligible = selected is None or (slug in selected and item.get("State") == "running")
        if eligible and slug is not None and isinstance(digest, str) and DIGEST.fullmatch(digest):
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
        check_cancel(cancel)
        reused = digest in cached or digest in failures
        progress("scan", active_app=slug, cached=reused)
        if not reused:
            try:
                cached[digest] = scanner(digest)
            except subprocess.TimeoutExpired:
                failures[digest] = "timeout"
            except subprocess.CalledProcessError:
                failures[digest] = "scanner_error"
            except DockerImageUnavailable:
                failures[digest] = "docker_image_unavailable"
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
    check_cancel(cancel)
    return {"sampled_at": time.time(), "worker_version": VERSION, "apps": rows}


def merge_snapshot(output, data, keep_unselected=True):
    """Keep fresh evidence after a failed rescan of the same image."""
    try:
        with output.open("rb") as stream:
            raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
        if len(raw) > MAX_SNAPSHOT_BYTES:
            return
        previous = json.loads(raw)
        saved = previous["sampled_at"]
        if not isinstance(previous["apps"], list) or type(saved) not in (int, float):
            return
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return
    now = data["sampled_at"]
    indexes = {row["slug"]: index for index, row in enumerate(data["apps"])}
    seen = set()
    size = len(json.dumps(data))
    for row in previous["apps"][:256]:
        if not isinstance(row, dict):
            continue
        slug = row.get("slug")
        stamp = row.get("sampled_at", saved)
        if (not valid_slug(slug) or slug in seen
                or type(stamp) not in (int, float) or not 0 <= now - stamp <= 86400):
            continue
        index = indexes.get(slug)
        if index is None and (not keep_unselected or len(data["apps"]) >= 256):
            continue
        row["sampled_at"] = stamp
        previous_cost = 0
        if index is not None:
            current = data["apps"][index]
            if (current["status"] != "failed" or row.get("status") != "completed"
                    or row.get("digest") != current["digest"]):
                continue
            row["last_failure"] = current["reason"]
            previous_cost = len(json.dumps(current)) + 2
        cost = len(json.dumps(row)) + 2 - previous_cost
        if size + cost > MAX_SNAPSHOT_BYTES:
            row.pop("findings", None)
            cost = len(json.dumps(row)) + 2 - previous_cost
        if size + cost <= MAX_SNAPSHOT_BYTES:
            if index is None:
                data["apps"].append(row)
            else:
                data["apps"][index] = row
            seen.add(slug)
            size += cost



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

        def run_scan(progress, selected=None, cancel=None):
            data = collect(scanner=lambda digest: scan(digest, skip_db_update=True, cancel=cancel),
                           progress=progress, prepare=lambda: update_database(cancel),
                           selected=selected, cancel=cancel)
            succeeded = sum(row["status"] == "completed" for row in data["apps"])
            failed = len(data["apps"]) - succeeded
            progress("inventory", active_app=None)
            identities_ready = refresh_inventory()
            progress("publishing")
            check_cancel(cancel)
            target_count = len(data["apps"])
            if target_count:
                merge_snapshot(output, data, keep_unselected=selected is not None)
                publish(output, data)
            if not identities_ready or (failed and not succeeded):
                state = "failed"
            elif not target_count:
                state = "no_apps"
            else:
                state = "partial" if failed else "completed"
            return {"state": state, "scanned": succeeded, "failed": failed,
                    "snapshot_at": data["sampled_at"] if target_count else None}

        def clear_results():
            stamp = time.time()
            publish(output, {"sampled_at": stamp, "worker_version": VERSION, "apps": []})
            return stamp

        managed = os.environ.get("CC_SUPERVISOR_MANAGED") == "1"
        serve(output.with_name(SOCKET_NAME), run_scan, refresh_inventory,
              clear=clear_results if managed else None)
        return
    while True:
        try:data=collect()
        except (OSError,ValueError,AttributeError):data={"sampled_at":time.time(),"apps":[]}
        publish(args.output,data)
        if args.once:return
        time.sleep(21600)
if __name__=="__main__":main()
