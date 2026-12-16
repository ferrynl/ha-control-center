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
    for field in ("target", "package_id", "purl", "source", "layer"):
        value = text(finding.get(field), 240)
        if value:
            row[field] = value
    files = finding.get("package_files")
    if isinstance(files, list):
        paths = list(dict.fromkeys(text(path, 240) for path in files[:3]))
        if any(paths):
            row["package_files"] = [path for path in paths if path]
    location = text(finding.get("file"), 240)
    if location:
        row["file"] = location
        line = finding.get("line")
        if type(line) is int and 1 <= line <= 10_000_000:
            row["line"] = line
    return row


def finding_identity(finding):
    return finding["id"], finding["package"], finding["installed"]


def package_location(result, raw, packages):
    path = text(raw.get("PkgPath"), 240)
    line = raw.get("StartLine") if path else None
    target = text(result.get("Target"), 240)
    if result.get("Class") != "lang-pkgs":
        return path, line
    if not target or ("/" not in target and "." not in target) or any(c.isspace() for c in target):
        return path, line
    package_id = raw.get("PkgID")
    locations = packages.get(package_id, ()) if isinstance(package_id, str) else ()
    if len(locations) == 1 and not line:
        return target, next(iter(locations))
    return path or target, line


def package_lines(packages):
    by_id = {}
    for package in packages:
        identifier = package.get("ID")
        if not isinstance(identifier, str):
            continue
        lines = by_id.setdefault(identifier, set())
        locations = package.get("Locations")
        if not isinstance(locations, list):
            continue
        for location in locations:
            line = location.get("StartLine") if isinstance(location, dict) else None
            if type(line) is int and line > 0:
                lines.add(line)
    return by_id


def convert(slug, digest, report, *, inventory_requested=False):
    if not valid_slug(slug) or not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("Invalid image identity")
    if not isinstance(report, dict) or report.get("SchemaVersion") != 2 or not isinstance(report.get("Results"), list) or not report["Results"]:
        raise ValueError("Incomplete report")
    metadata = report.get("Metadata")
    if not isinstance(metadata, dict) or metadata.get("ImageID") != digest:
        raise ValueError("Report image identity mismatch")
    findings = {}
    package_count = 0
    inventory_reported = False
    for result in report["Results"]:
        if not isinstance(result, dict):
            raise ValueError("Invalid result")
        packages = result.get("Packages")
        if packages is not None and (not isinstance(packages, list) or not all(isinstance(p, dict) for p in packages)):
            raise ValueError("Invalid package inventory")
        if packages is not None:
            inventory_reported = True
            package_count += sum(bool(text(p.get("Name"), 240) and text(p.get("Version"), 160)) for p in packages)
        by_id = package_lines(packages or ())
        package_records = {}
        for package in packages or ():
            identifier = package.get("ID")
            if isinstance(identifier, str) and identifier:
                package_records[identifier] = package if identifier not in package_records else {}
        vulnerabilities = result.get("Vulnerabilities")
        if vulnerabilities is None:
            continue
        if not isinstance(vulnerabilities, list):
            raise ValueError("Invalid findings")
        for raw in vulnerabilities:
            if not isinstance(raw, dict):
                raise ValueError("Invalid finding")
            file, line = package_location(result, raw, by_id)
            package_id = text(raw.get("PkgID"), 240)
            pkg = package_records.get(package_id, {})
            identifier = raw.get("PkgIdentifier") or pkg.get("Identifier")
            source = raw.get("DataSource")
            layer = raw.get("Layer") or pkg.get("Layer")
            finding = normalize_finding({
                "id": raw.get("VulnerabilityID"), "package": raw.get("PkgName"),
                "installed": raw.get("InstalledVersion"), "fixed": raw.get("FixedVersion"),
                "title": raw.get("Title"), "severity": raw.get("Severity"),
                "file": file, "line": line,
                "target": result.get("Target"), "package_id": package_id,
                "package_files": pkg.get("InstalledFiles"),
                "purl": identifier.get("PURL") if isinstance(identifier, dict) else "",
                "source": source.get("Name") if isinstance(source, dict) else "",
                "layer": layer.get("Digest") if isinstance(layer, dict) else "",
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
                if finding.get("file") and (not previous.get("file") or ("line" in finding and "line" not in previous)):
                    previous["file"] = finding["file"]
                    if "line" in finding:
                        previous["line"] = finding["line"]
    counts = dict.fromkeys(SEVERITIES, 0)
    for finding in findings.values():
        counts[finding["severity"]] += 1
    row = {"slug": slug, "digest": digest, "status": "completed", "counts": counts,
           "findings": list(findings.values())}
    if inventory_reported or inventory_requested:
        row["packages"] = package_count
    return row
