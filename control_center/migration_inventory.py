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

def installed_sources(reader=read):
    data=reader("/addons")
    addons=data.get("addons") if isinstance(data,dict) else None
    if not isinstance(addons,list):
        return {"status":"unavailable","addons":[]}
    result=[]
    for addon in addons[:512]:
        if not isinstance(addon,dict):
            continue
        slug=addon.get("slug")
        if not isinstance(slug,str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,128}",slug):
            continue
        version=addon.get("version")
        if not isinstance(version,str) or not re.fullmatch(r"[a-zA-Z0-9.+_-]{1,128}",version):
            version=None
        result.append({"slug":slug,"version":version})
    return {"status":"reported","addons":result}

def check_selection(source,mode,slug="",reader=read):
    if source not in SOURCES or mode not in ("auto","select","manual"):
        raise ValueError("Invalid source selection")
    data=installed_sources(reader)
    if mode=="auto":
        if slug:
            raise ValueError("Unexpected slug")
        suffix=SOURCES[source]
        matches=[a for a in data["addons"] if a["slug"]==suffix or a["slug"].endswith("_"+suffix)]
    else:
        if not isinstance(slug,str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,128}",slug):
            raise ValueError("Invalid addon slug")
        matches=[a for a in data["addons"] if a["slug"]==slug]
    status="unavailable" if data["status"]=="unavailable" else "ambiguous" if len(matches)>1 else "detected" if matches else "not_detected"
    return {"source":source,"mode":mode,"status":status,"addon":matches[0] if len(matches)==1 else None,
            "migration_ready":False,"scope":"Installed identity only; snapshot origin, access and format still require verification."}
