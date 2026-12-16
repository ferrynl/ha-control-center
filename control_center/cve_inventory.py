"""Normalize and search local, digest-matched scanner evidence."""
import json
import time

from .cve_trivy import DIGEST, SEVERITIES, finding_identity, normalize_finding
from .evidence_io import read_evidence
from .storage_inventory import valid_slug

MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024
PAGE_SIZE = 50
SCOPE = "Only scans that match the running app image are shown."


def normalize(data, now, details=False):
    if not isinstance(data, dict) or not isinstance(data.get("apps"), list):
        return {"status": "unavailable", "apps": []}
    stamp = data.get("sampled_at")
    if type(stamp) not in (int, float) or not 0 <= now - stamp <= 86400:
        return {"status": "stale", "apps": []}
    rows = []
    for app in data["apps"][:256]:
        if not isinstance(app, dict) or not valid_slug(app.get("slug")):
            continue
        digest = app.get("digest")
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            continue
        counts = app.get("counts")
        row = {"slug": app["slug"], "digest": digest, "status": "unknown", "counts": None}
        if (app.get("status") == "completed" and isinstance(counts, dict)
                and all(type(counts.get(k)) is int and 0 <= counts[k] <= 1000000 for k in SEVERITIES)):
            row["counts"] = {key: counts[key] for key in SEVERITIES}
            row["status"] = "findings" if any(row["counts"].values()) else "no_findings_reported"
            if details:
                findings = app.get("findings")
                if isinstance(findings, list):
                    try:
                        actual = dict.fromkeys(SEVERITIES, 0)
                        unique = {}
                        for raw in findings:
                            finding = normalize_finding(raw)
                            key = finding_identity(finding)
                            if key in unique:
                                raise ValueError("Duplicate finding")
                            unique[key] = finding
                            actual[finding["severity"]] += 1
                        if actual == row["counts"]:
                            row["findings"] = list(unique.values())
                    except ValueError:
                        pass
                elif not any(row["counts"].values()):
                    row["findings"] = []
        rows.append(row)
    return {"status": "partial" if rows else "unavailable", "apps": rows, "sampled_at": stamp}


def correlate(scan, inventory):
    """Match scan evidence against fresh, separately collected running image IDs."""
    identities = {}
    apps = inventory.get("apps")
    for entry in (apps[:256] if isinstance(apps, list) else []):
        if not isinstance(entry, dict) or not valid_slug(entry.get("slug")):
            continue
        slug = entry["slug"]
        image_id = entry.get("running_image_id")
        if slug in identities or not isinstance(image_id, str) or not DIGEST.fullmatch(image_id):
            identities[slug] = None
        else:
            identities[slug] = image_id
    rows = []
    seen = set()
    duplicates = set()
    for row in scan["apps"]:
        slug = row["slug"]
        if slug in seen:
            duplicates.add(slug)
        seen.add(slug)
    for row in scan["apps"]:
        image_id = identities.get(row["slug"])
        state = "identity_unavailable" if image_id is None or row["slug"] in duplicates else (
            "matched" if image_id == row["digest"] else "identity_mismatch"
        )
        filtered = {key: value for key, value in row.items() if key != "findings"}
        if state == "matched" and "findings" in row:
            filtered["findings"] = row["findings"]
        rows.append({**filtered, "running_identity": state,
                     "counts": row["counts"] if state == "matched" else None,
                     "status": row["status"] if state == "matched" else "unknown"})
    for slug, image_id in identities.items():
        if image_id and slug not in seen:
            rows.append({"slug": slug, "status": "unscanned", "running_identity": "unscanned",
                         "counts": None, "digest": None})
    return {**scan, "apps": rows, "scope": SCOPE}


def search(scan, query="", severity="", app="", fix="", page=1, sort="severity"):
    terms = query.casefold().split()
    results = []
    available = []
    summaries = []
    for row in scan["apps"]:
        slug = row["slug"]
        details = row.get("findings")
        summaries.append({
            "slug": slug, "status": row["status"], "identity": row["running_identity"],
            "counts": row["counts"], "details_available": details is not None,
        })
        if details is None:
            continue
        available.append(slug)
        if app and slug != app:
            continue
        for item in details:
            if severity and item["severity"] != severity:
                continue
            if (fix == "available" and not item["fixed"]) or (fix == "missing" and item["fixed"]):
                continue
            searchable = " ".join((slug, *item.values())).casefold()
            if all(term in searchable for term in terms):
                results.append({**item, "app": slug})
    order = {"severity": lambda row: SEVERITIES.index(row["severity"]),
             "app": lambda row: row["app"], "advisory": lambda row: row["id"],
             "package": lambda row: row["package"].casefold()}
    results.sort(key=lambda row: (order[sort](row), row["app"], row["id"], row["package"], row["installed"]))
    start = (page - 1) * PAGE_SIZE
    return {
        "status": scan["status"], "sampled_at": scan.get("sampled_at"), "page": page,
        "page_size": PAGE_SIZE, "total": len(results), "findings": results[start:start + PAGE_SIZE],
        "apps_with_details": sorted(set(available)), "coverage": summaries,
    }


def read(path, details=False):
    try:
        raw = read_evidence(path, "cve.json", MAX_SNAPSHOT_BYTES)
        if raw is None:
            return {"status": "not_configured", "apps": []}
        if len(raw) > MAX_SNAPSHOT_BYTES:
            raise ValueError("Oversized CVE snapshot")
        return normalize(json.loads(raw), time.time(), details)
    except (OSError, ValueError, RecursionError):
        return {"status": "unavailable", "apps": []}
