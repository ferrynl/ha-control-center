"""Normalize and search local, digest-matched scanner evidence."""
import csv
import io
import json
import re
import time

from .cve_trivy import DIGEST, SEVERITIES, finding_identity, normalize_finding
from .evidence_io import read_evidence
from .storage_inventory import valid_slug

MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024
PAGE_SIZE = 50
SCAN_FAILURES = {"timeout", "scanner_error", "report_unavailable", "invalid_report", "docker_image_unavailable"}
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
        app_stamp = app.get("sampled_at", stamp)
        if type(app_stamp) not in (int, float) or not 0 <= now - app_stamp <= 86400:
            continue
        digest = app.get("digest")
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            continue
        counts = app.get("counts")
        row = {"slug": app["slug"], "digest": digest, "status": "unknown", "counts": None, "sampled_at": app_stamp}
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
        for key in ("reason", "last_failure"):
            if isinstance(app.get(key), str) and app[key] in SCAN_FAILURES:
                row[key] = app[key]
        packages = app.get("packages")
        if type(packages) is int and 0 <= packages <= 1000000:
            row["packages"] = packages
        rows.append(row)
    result = {"status": "partial" if rows else "unavailable", "apps": rows, "sampled_at": stamp}
    version = data.get("worker_version")
    if isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9.+-]{1,48}", version):
        result["worker_version"] = version
    return result


def correlate(scan, inventory):
    """Match scan evidence against fresh, separately collected running image IDs."""
    identities = {}
    stopped = set()
    apps = inventory.get("apps")
    for entry in (apps[:256] if isinstance(apps, list) else []):
        if not isinstance(entry, dict) or not valid_slug(entry.get("slug")):
            continue
        slug = entry["slug"]
        if entry.get("stopped") is True:
            stopped.add(slug)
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
        if state == "identity_unavailable" and row["slug"] in stopped:
            state = "not_running"
        filtered = {key: value for key, value in row.items() if key != "findings"}
        if image_id is not None:
            filtered["running_digest"] = image_id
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


def matching_findings(scan, query="", severity="", apps=(), fix="", sort="severity"):
    """Read the same ordered, filtered result set for paging and CSV."""
    allowed_apps = set(apps)
    terms = query.casefold().split()
    results = []
    available = []
    summaries = []
    for row in scan["apps"]:
        slug = row["slug"]
        details = row.get("findings")
        summaries.append({
            "slug": slug, "status": row["status"], "identity": row["running_identity"],
            "counts": row["counts"], "details_available": details is not None, "packages": row.get("packages"),
            "reason": row.get("reason"), "scanned_digest": row.get("digest"), "running_digest": row.get("running_digest"),
        })
        if details is None:
            continue
        available.append(slug)
        if allowed_apps and slug not in allowed_apps:
            continue
        for item in details:
            if severity and item["severity"] != severity:
                continue
            if (fix == "available" and not item["fixed"]) or (fix == "missing" and item["fixed"]):
                continue
            searchable = " ".join((slug, *(str(value) for value in item.values()))).casefold()
            if all(term in searchable for term in terms):
                results.append({**item, "app": slug, "scanned_digest": row["digest"]})
    order = {"severity": lambda row: SEVERITIES.index(row["severity"]),
             "app": lambda row: row["app"], "advisory": lambda row: row["id"],
             "package": lambda row: row["package"].casefold()}
    results.sort(key=lambda row: (order[sort](row), row["app"], row["id"], row["package"], row["installed"]))
    return results, available, summaries


def search(scan, query="", severity="", app="", fix="", page=1, sort="severity", *, apps=()):
    results, available, summaries = matching_findings(
        scan, query, severity, apps or ((app,) if app else ()), fix, sort,
    )
    start = (page - 1) * PAGE_SIZE
    return {
        "status": scan["status"], "sampled_at": scan.get("sampled_at"), "page": page,
        "page_size": PAGE_SIZE, "total": len(results), "findings": results[start:start + PAGE_SIZE],
        "apps_with_details": sorted(set(available)), "coverage": summaries,
    }


EXPORT_FIELDS = ("app", "id", "severity", "package", "installed", "fixed", "title", "file", "line", "target", "package_id", "purl", "source", "layer", "package_files", "scanned_digest")


def csv_cell(value):
    value = str(value)
    # Prevent advisory and package text from executing as a spreadsheet formula.
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_csv(scan, query="", severity="", apps=(), fix="", sort="severity"):
    results, _, _ = matching_findings(scan, query, severity, apps, fix, sort)
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(("App", "Advies-ID", "Ernst", "Pakket", "Geïnstalleerd", "Fixversie", "Titel", "Bestand", "Regel", "Scandoel", "Pakket-ID", "PURL", "Adviesbron", "Laag", "Pakketbestanden", "Gescande image-ID"))
    writer.writerows(tuple(csv_cell(re.sub(r"^[0-9a-f]{8}_", "", row["app"]) if field == "app"
                                    else ", ".join(row.get(field, [])) if field == "package_files" else row.get(field, "")) for field in EXPORT_FIELDS)
                     for row in results)
    return output.getvalue().encode("utf-8-sig")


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
