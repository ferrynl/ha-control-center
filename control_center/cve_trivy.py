"""Convert completed Trivy reports into allowlisted, digest-bound evidence."""
import re

from .storage_inventory import valid_slug

SEVERITIES = ("critical", "high", "medium", "low", "unknown")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")


def text(value, limit):
    if not isinstance(value, str):
        return ""
    return "".join(char for char in value[:limit] if char.isprintable()).strip()


def normalize_finding(finding):
    if not isinstance(finding, dict):
        raise ValueError("Invalid finding")
    identifier = text(finding.get("id"), 100)
    if not identifier:
        raise ValueError("Invalid advisory ID")
    severity = text(finding.get("severity"), 20).lower()
    row = {
        "id": identifier,
        "package": text(finding.get("package"), 240),
        "installed": text(finding.get("installed"), 160),
        "fixed": text(finding.get("fixed"), 240),
        "title": text(finding.get("title"), 240),
        "severity": severity if severity in SEVERITIES else "unknown",
    }
    location = text(finding.get("file"), 240)
    if location:
        row["file"] = location
        line = finding.get("line")
        if type(line) is int and 1 <= line <= 10_000_000:
            row["line"] = line
    return row


def finding_identity(finding):
    return finding["id"], finding["package"], finding["installed"]


def convert(slug, digest, report):
    if not valid_slug(slug) or not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("Invalid image identity")
    if not isinstance(report, dict) or report.get("SchemaVersion") != 2 or not isinstance(report.get("Results"), list) or not report["Results"]:
        raise ValueError("Incomplete report")
    metadata = report.get("Metadata")
    if not isinstance(metadata, dict) or metadata.get("ImageID") != digest:
        raise ValueError("Report image identity mismatch")
    findings = {}
    for result in report["Results"]:
        if not isinstance(result, dict):
            raise ValueError("Invalid result")
        vulnerabilities = result.get("Vulnerabilities")
        if vulnerabilities is None:
            continue
        if not isinstance(vulnerabilities, list):
            raise ValueError("Invalid findings")
        for raw in vulnerabilities:
            if not isinstance(raw, dict):
                raise ValueError("Invalid finding")
            target = text(result.get("Target"), 240)
            package_target = (result.get("Class") == "lang-pkgs" and not any(char.isspace() for char in target)
                              and (target.startswith("/") or "." in target.rsplit("/", 1)[-1]))
            file = raw.get("PkgPath") or (target if package_target else "")
            finding = normalize_finding({
                "id": raw.get("VulnerabilityID"), "package": raw.get("PkgName"),
                "installed": raw.get("InstalledVersion"), "fixed": raw.get("FixedVersion"),
                "title": raw.get("Title"), "severity": raw.get("Severity"),
                "file": file, "line": raw.get("StartLine") if raw.get("PkgPath") else None,
            })
            key = finding_identity(finding)
            previous = findings.get(key)
            if previous is None:
                findings[key] = finding
            else:
                if SEVERITIES.index(finding["severity"]) < SEVERITIES.index(previous["severity"]):
                    previous["severity"] = finding["severity"]
                for field in ("title", "fixed"):
                    if not previous[field]:
                        previous[field] = finding[field]
                if not previous.get("file") and finding.get("file"):
                    previous["file"] = finding["file"]
                    if "line" in finding:
                        previous["line"] = finding["line"]
    counts = dict.fromkeys(SEVERITIES, 0)
    for finding in findings.values():
        counts[finding["severity"]] += 1
    return {"slug": slug, "digest": digest, "status": "completed", "counts": counts,
            "findings": list(findings.values())}
