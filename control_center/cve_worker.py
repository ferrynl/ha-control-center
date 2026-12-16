"""Optional isolated scanner using installed Trivy and explicit Docker image IDs."""
import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path
from .docker_worker import collect as docker_inventory, read
from .cve_trivy import DIGEST, convert
from .cve_inventory import MAX_SNAPSHOT_BYTES
from .storage_inventory import valid_slug
from .evidence_io import publish
from .scan_control import SOCKET_NAME, serve

def scan(digest):
    if not DIGEST.fullmatch(digest):raise ValueError("Invalid image ID")
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"report.json"
        subprocess.run(["trivy","image","--image-src","docker","--scanners","vuln","--format","json","--output",str(path),"--timeout","3m","--quiet",digest],check=True,timeout=200,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with path.open("rb") as stream:raw=stream.read(16777217)
        if len(raw)>16777216:raise ValueError("Report too large")
        return json.loads(raw)
def collect(reader=read,scanner=scan):
    data=reader("/system/df")
    rows=[]
    cached={}
    # Reserve space for the envelope and count-only summaries before keeping details.
    detail_budget = MAX_SNAPSHOT_BYTES - 256 * 600
    for item in (data.get("Containers") or [])[:256]:
        if not isinstance(item,dict) or not isinstance(item.get("Names"),list):continue
        names=[n[7:] for n in item["Names"] if isinstance(n,str) and n.startswith("/addon_") and valid_slug(n[7:])]
        digest=item.get("ImageID")
        if len(names)!=1 or not isinstance(digest,str) or not DIGEST.fullmatch(digest):continue
        slug=names[0]
        if digest not in cached:
            try:cached[digest]=scanner(digest)
            except (OSError,ValueError,subprocess.SubprocessError):cached[digest]=None
        try:
            row = convert(slug, digest, cached[digest])
            size = len(json.dumps(row))
            if size > detail_budget:
                row.pop("findings")
            else:
                detail_budget -= size
            rows.append(row)
        except ValueError:
            rows.append({"slug":slug,"digest":digest,"status":"failed","counts":None})
    return {"sampled_at":time.time(),"apps":rows}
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

        def run_scan():
            data = collect()
            succeeded = sum(row["status"] == "completed" for row in data["apps"])
            failed = len(data["apps"]) - succeeded
            identities_ready = refresh_inventory()
            if succeeded or not data["apps"]:
                publish(output, data)
            state = "failed" if not identities_ready or (failed and not succeeded) else (
                "partial" if failed else "completed"
            )
            return {"state": state, "scanned": succeeded, "failed": failed}

        serve(output.with_name(SOCKET_NAME), run_scan, refresh_inventory)
        return
    while True:
        try:data=collect()
        except (OSError,ValueError,AttributeError):data={"sampled_at":time.time(),"apps":[]}
        publish(args.output,data)
        if args.once:return
        time.sleep(21600)
if __name__=="__main__":main()
