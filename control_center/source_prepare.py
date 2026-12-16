"""Resolve an installed source's same-origin HA ingress route, never proxy credentials."""
import re
from .migration_inventory import check_selection
from .supervisor import get_json

HEADERS={"bandwidth":"X-HA-Bandwidth-Migration","security":"X-Security-Center-Migration"}

def source_ingress(source,mode,slug,checker=check_selection,fetch=get_json):
    selection=checker(source,mode,slug)
    if selection["status"]!="detected" or source not in HEADERS:
        raise ValueError("Source not uniquely installed")
    actual=selection["addon"]["slug"]
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,128}",actual):
        raise ValueError("Invalid source identity")
    payload=fetch("/addons/"+actual+"/info",None)
    info=payload.get("data") if isinstance(payload,dict) and payload.get("result")=="ok" else None
    if not isinstance(info,dict) or info.get("slug")!=actual or info.get("state")!="started" or info.get("ingress") is not True:
        raise ValueError("Source ingress unavailable")
    path=info.get("ingress_url")
    if not isinstance(path,str) or not re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{16,128}/?",path):
        raise ValueError("Unsupported ingress path")
    return {"slug": actual, "path": path.rstrip("/")}


def prepare_route(source,mode,slug,checker=check_selection,fetch=get_json):
    ingress = source_ingress(source, mode, slug, checker, fetch)
    return {**ingress, "path": ingress["path"] + "/api/migration/prepare", "header": HEADERS[source]}
