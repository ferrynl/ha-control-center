"""Normalize trusted scanner snapshots. Missing or stale scans never indicate safety."""
import json
import re
import time
from pathlib import Path
from .storage_inventory import valid_slug

def normalize(data,now):
    if not isinstance(data,dict) or not isinstance(data.get("apps"),list):return {"status":"unavailable","apps":[]}
    stamp=data.get("sampled_at")
    if type(stamp) not in (int,float) or not 0<=now-stamp<=86400:return {"status":"stale","apps":[]}
    rows=[]
    for app in data["apps"][:256]:
        if not isinstance(app,dict) or not valid_slug(app.get("slug")):continue
        digest=app.get("digest")
        if not isinstance(digest,str) or not re.fullmatch(r"sha256:[a-f0-9]{64}",digest):continue
        counts=app.get("counts")
        keys=("critical","high","medium","low","unknown")
        if app.get("status")!="completed" or not isinstance(counts,dict) or any(type(counts.get(k)) is not int or not 0<=counts[k]<=1000000 for k in keys):
            rows.append({"slug":app["slug"],"digest":digest,"status":"unknown","counts":None})
        else:
            rows.append({"slug":app["slug"],"digest":digest,"status":"findings" if any(counts[k] for k in keys) else "no_findings_reported","counts":{k:counts[k] for k in keys}})
    return {"status":"partial" if rows else "unavailable","apps":rows,"scope":"Scanner snapshot only; running image digest and full host coverage not verified"}

def correlate(scan, inventory):
    """Match scan evidence against fresh, separately collected running image IDs."""
    identities = {}
    apps = inventory.get("apps")
    for entry in (apps[:256] if isinstance(apps, list) else []):
        if not isinstance(entry, dict) or not valid_slug(entry.get("slug")):
            continue
        slug = entry["slug"]
        image_id = entry.get("running_image_id")
        if slug in identities or not isinstance(image_id, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
            identities[slug] = None
        else:
            identities[slug] = image_id
    rows = []
    for row in scan["apps"]:
        image_id = identities.get(row["slug"])
        state = "identity_unavailable" if image_id is None else (
            "matched" if image_id == row["digest"] else "identity_mismatch"
        )
        rows.append({**row, "running_identity": state,
                     "counts": row["counts"] if state == "matched" else None,
                     "status": row["status"] if state == "matched" else "unknown"})
    return {**scan, "apps": rows,
            "scope": "Scan counts are shown only when the latest Docker inventory matches the scanned image ID."}


def read(path):
    if not path:return {"status":"not_configured","apps":[]}
    try:
        with Path(path).open("rb") as stream:raw=stream.read(262145)
        if len(raw)>262144:raise ValueError()
        return normalize(json.loads(raw),time.time())
    except (OSError,ValueError,RecursionError):return {"status":"unavailable","apps":[]}
