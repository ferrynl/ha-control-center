"""Convert explicit completed Trivy JSON reports into digest-bound evidence."""
import json
import re
from .storage_inventory import valid_slug

def convert(slug,digest,report):
    if not valid_slug(slug) or not isinstance(digest,str) or not re.fullmatch(r"sha256:[a-f0-9]{64}",digest):
        raise ValueError("Invalid image identity")
    if not isinstance(report,dict) or report.get("SchemaVersion")!=2 or not isinstance(report.get("Results"),list):
        raise ValueError("Incomplete report")
    metadata=report.get("Metadata")
    if not isinstance(metadata,dict) or metadata.get("ImageID")!=digest:
        raise ValueError("Report image identity mismatch")
    counts=dict.fromkeys(("critical","high","medium","low","unknown"),0)
    seen=set()
    for result in report["Results"]:
        if not isinstance(result,dict):raise ValueError("Invalid result")
        findings=result.get("Vulnerabilities") or []
        if not isinstance(findings,list):raise ValueError("Invalid findings")
        for finding in findings:
            if not isinstance(finding,dict) or not isinstance(finding.get("VulnerabilityID"),str):raise ValueError("Invalid finding")
            identity=tuple(str(finding.get(k,"")) for k in ("VulnerabilityID","PkgName","InstalledVersion"))
            if identity in seen:continue
            seen.add(identity)
            severity=str(finding.get("Severity","unknown")).lower()
            counts[severity if severity in counts else "unknown"]+=1
    return {"slug":slug,"digest":digest,"status":"completed","counts":counts}
