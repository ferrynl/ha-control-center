"""Normalize separately collected Docker sizes; shared layers are never summed."""
from .storage import size
from .storage_inventory import valid_slug

def normalize(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("apps"),list):
        return {}
    result={}
    for row in payload["apps"][:256]:
        if not isinstance(row,dict) or not valid_slug(row.get("slug")):
            continue
        slug=row["slug"]
        if slug in result:
            result[slug]={"image_bytes":None,"writable_bytes":None,"unique_image_bytes":None}
            continue
        image,unique,writable=map(size,(row.get("image_bytes"),row.get("unique_image_bytes"),row.get("writable_bytes")))
        if unique is not None and (image is None or unique>image):
            unique=None
        result[slug]={"image_bytes":image,"unique_image_bytes":unique,"writable_bytes":writable}
    return result

def merge(inventory,payload):
    sizes=normalize(payload)
    return {**inventory,"apps":[{**row,**sizes.get(row["slug"],{"image_bytes":None,"unique_image_bytes":None,"writable_bytes":None})} for row in inventory["apps"]],
            "docker_scope":"Image sizes may include shared layers; unique image bytes are not exclusive per-app usage."}
