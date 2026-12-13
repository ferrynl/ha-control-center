"""Bounded read-only Supervisor client. No arbitrary destinations or raw logs."""
import http.client
import json
import os

def read(path, token=None):
    token = os.environ.get("SUPERVISOR_TOKEN", "") if token is None else token
    if not token or path not in ("/addons", "/host/disks/default/usage?max_depth=2", "/host/info", "/backups"):
        return None
    conn = http.client.HTTPConnection("supervisor", timeout=3)
    try:
        conn.request("GET", path, headers={"Authorization":"Bearer "+token, "Accept":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            return None
        raw = response.read(262145)
        if len(raw)>262144:
            return None
        payload=json.loads(raw)
        return payload.get("data") if isinstance(payload,dict) and payload.get("result")=="ok" else None
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return None
    finally:
        conn.close()
