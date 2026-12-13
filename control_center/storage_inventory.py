"""Read app storage from explicit Supervisor categories, not backup totals."""
import re
from .storage import app_storage, size
from .supervisor import read

SLUG=re.compile(r"[a-zA-Z0-9_]{1,128}")
def valid_slug(value):
    return isinstance(value,str) and SLUG.fullmatch(value) is not None

def collect(reader=read):
    inventory=reader("/addons")
    disk=reader("/host/disks/default/usage?max_depth=2")
    names={}
    if isinstance(inventory,dict) and isinstance(inventory.get("addons"),list):
        for row in inventory["addons"][:256]:
            if isinstance(row,dict) and valid_slug(row.get("slug")):
                name=row.get("name")
                names[row["slug"]]=name[:120] if isinstance(name,str) and name.strip() else row["slug"]
    parts={}
    categories={}
    nodes=disk.get("children") if isinstance(disk,dict) else None
    if isinstance(nodes,list):
        for node in nodes[:64]:
            if not isinstance(node,dict):
                continue
            key=node.get("id")
            if not isinstance(key,str):
                continue
            key={"addons_data":"apps_data","addons_config":"apps_config"}.get(key,key)
            if key not in ("system","apps_data","apps_config","homeassistant","backup","media","share","ssl") or key in categories:
                continue
            categories[key]=size(node.get("used_bytes"))
            children=node.get("children")
            if key not in ("apps_data","apps_config") or not isinstance(children,list):
                continue
            for child in children[:256]:
                if isinstance(child,dict) and valid_slug(child.get("id")):
                    parts.setdefault(child["id"],{}).setdefault(key,size(child.get("used_bytes")))
    rows=[]
    for slug in sorted(set(names)|set(parts))[:256]:
        values=parts.get(slug,{})
        rows.append({"slug":slug,"name":names.get(slug,slug),**app_storage(values.get("apps_data"),values.get("apps_config"))})
    rows.sort(key=lambda r:r["reported_bytes"] if r["reported_bytes"] is not None else -1,reverse=True)
    return {"status":"partial" if any(r["reported_bytes"] is not None for r in rows) or any(v is not None for v in categories.values()) else "unavailable",
            "apps":rows,"categories":categories,
            "scope":"Supervisor data/config only; image and individual backup bytes not yet collected"}
