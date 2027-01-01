"""Portable, allowlisted local CVE summary; no network or upload."""
from .cve_trivy import SEVERITIES


def export_report(scan, *, version, generated_at, host_architecture):
    rows = []
    for app in scan["apps"]:
        matched = app.get("running_identity") == "matched" and app.get("counts") is not None
        row = {
            "app": app["slug"],
            "status": app.get("status", "unknown"),
            "running_identity": app.get("running_identity"),
            "image_id": app.get("running_digest"),
            "scanned_image_id": app.get("digest"),
            "sampled_at": app.get("sampled_at"),
            "image_architecture": None,  # Host architecture is not per-image evidence.
            "version": None,
            "packages": app.get("packages") if matched else None,
            "counts": None,
            "findings": None,
        }
        if app.get("last_failure"):
            row["previous_evidence_after_failure"] = True
            row["last_failure"] = app["last_failure"]
        if matched and not (type(row["packages"]) is int and row["packages"] > 0):
            row["status"] = "package_inventory_unavailable"
        if matched and type(row["packages"]) is int and row["packages"] > 0:
            counts = {s: {"total": app["counts"][s], "fix_available": None,
                          "no_fix_reported": None} for s in SEVERITIES}
            details = app.get("findings")
            if details is not None:
                # The inventory normalizer has already reconciled totals and identities.
                observed = {s: 0 for s in SEVERITIES}
                fixable = observed.copy()
                safe = []
                for item in details:
                    severity = item["severity"]
                    observed[severity] += 1
                    fixable[severity] += bool(item["fixed"])
                    safe.append({k: item[k] for k in ("id", "package", "installed", "fixed", "severity")})
                if observed == app["counts"]:
                    for severity in SEVERITIES:
                        counts[severity]["fix_available"] = fixable[severity]
                        counts[severity]["no_fix_reported"] = observed[severity] - fixable[severity]
                    row["findings"] = safe
            row["counts"] = counts
        rows.append(row)
    return {
        "schema_version": 1,
        "scope": "local_running_image_ids_only",
        "status": scan["status"], "generated_at": generated_at,
        "snapshot_at": scan.get("sampled_at"),
        "worker_version": scan.get("worker_version"),
        "control_center_version": version, "host_architecture": host_architecture,
        "apps": rows,
    }
