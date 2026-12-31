"""Bounded read-only Supervisor client. No arbitrary destinations or raw logs."""
import http.client
import json
import os
import re
from urllib.error import HTTPError

BANDWIDTH_ENTITY = re.compile(r"sensor\.ha_bandwidth_(?:host|openwrt|modem)_(?:day|week|month|year)_(?:rx|tx)")

def read(path, token=None):
    if path not in ("/addons", "/host/disks/default/usage?max_depth=2", "/host/info", "/backups"):
        return None
    payload = get_json(path, token)
    return payload.get("data") if isinstance(payload, dict) and payload.get("result") == "ok" else None


def read_bandwidth_state(entity, token=None):
    if BANDWIDTH_ENTITY.fullmatch(entity) is None:
        return None
    return get_json("/core/api/states/" + entity, token)


def get_json(path, token, *, report_http_error=False, max_bytes=262144):
    token = os.environ.get("SUPERVISOR_TOKEN", "") if token is None else token
    if not token:
        return None
    conn = http.client.HTTPConnection("supervisor", timeout=3)
    try:
        conn.request("GET", path, headers={"Authorization":"Bearer "+token, "Accept":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            if report_http_error:
                raise HTTPError(path, response.status, "Supervisor request failed", None, None)
            return None
        raw = response.read(max_bytes + 1)
        if len(raw) > max_bytes:
            return None
        return json.loads(raw)
    except HTTPError:
        raise
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return None
    finally:
        conn.close()
