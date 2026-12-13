"""Read-only migration readiness inventory. Never returns options or credentials."""
import re
from .supervisor import read

SOURCES={"bandwidth":"ha_bandwidth","security":"security_center_pro_test"}
def inventory(reader=read):
    data=reader("/addons")
    addons=data.get("addons") if isinstance(data,dict) else None
    rows=[]
    for key,slug in SOURCES.items():
        matches=[] if not isinstance(addons,list) else [
            a for a in addons[:512] if isinstance(a,dict)
            and isinstance(a.get("slug"),str)
            and (a["slug"]==slug or a["slug"].endswith("_"+slug))
            and re.fullmatch(r"[a-zA-Z0-9_]{1,128}",a["slug"])]
        version=None
        if len(matches)==1:
            raw=matches[0].get("version")
            if isinstance(raw,str) and re.fullmatch(r"[a-zA-Z0-9.+_-]{1,128}",raw):
                version=raw
        state="unknown" if not isinstance(addons,list) else "ambiguous" if len(matches)>1 else "detected" if matches else "not_detected"
        rows.append({"source":key,"status":state,"version":version})
    return {"status":"partial" if isinstance(addons,list) else "unavailable","sources":rows,
            "migration_ready":False,"scope":"Source detection only; backup verification, settings transfer and import approval required"}
