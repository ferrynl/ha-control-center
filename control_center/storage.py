"""Normalize storage evidence without confusing full backups and app sizes."""
def size(value):
    return value if type(value) is int and 0 <= value <= 2**63-1 else None

def app_storage(data_bytes=None, config_bytes=None, image_bytes=None, app_backup_bytes=None):
    data, config, image, backup = map(size, (data_bytes, config_bytes, image_bytes, app_backup_bytes))
    known = [v for v in (data, config) if v is not None]
    return {"data_bytes": data, "config_bytes": config,
            "reported_bytes": sum(known) if known else None,
            "coverage": "complete" if len(known)==2 else "partial" if known else "unavailable",
            "image_bytes": image, "app_backup_bytes": backup,
            "image_scope": "Image size may include shared layers; not additive across apps"}

def backup_membership(backups, slug):
    """Only explicit membership; never assign entire archive size to an app."""
    candidates = []
    for backup in backups:
        if not isinstance(backup, dict):
            continue
        members = backup.get("addons")
        if isinstance(members, list) and slug in members and isinstance(backup.get("date"), str):
            candidates.append(backup["date"])
    return {"last_backup": max(candidates) if candidates else None,
            "app_backup_bytes": None, "restore_verified": False}
