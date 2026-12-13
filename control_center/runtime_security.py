"""Local read-only security observations. Never represents a full host audit."""
from pathlib import Path
import os

def collect(status_path=Path("/proc/self/status"), uid=None):
    uid=os.geteuid() if uid is None else uid
    values={}
    try:
        for line in status_path.read_text().splitlines():
            key, sep, value=line.partition(":")
            if sep and key in ("CapEff","NoNewPrivs"):
                values[key]=value.strip()
    except OSError:
        pass
    def check(key, passed):
        return {"key":key,"status":"unknown" if passed is None else "ok" if passed else "warning"}
    caps=values.get("CapEff")
    try:
        empty=int(caps,16)==0 if caps is not None else None
    except ValueError:
        empty=None
    nnp=values.get("NoNewPrivs")
    return {"status":"partial","scope":"Control Center web process only; no CVE scan or host audit",
            "checks":[check("non_root",uid!=0),check("effective_capabilities",empty),
                      check("no_new_privileges",nnp=="1" if nnp in ("0","1") else None),
                      check("image_cves",None),check("other_apps",None)]}
