"""Allowlisted legacy settings preview. Credentials and endpoints never enter the export."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from .migration_upload import receive_upload

BOOL_KEYS=("local_scheduled_backups","create_ha_dashboard","publish_to_ha","publish_ip_entities","track_peers","track_app_destinations","track_self_traffic","zyxel_direct","smart_enabled")
ENUMS={"data_budget_source":("modem","openwrt","host")}
INT_RANGES={"data_budget_reset_day":(1,28),"data_budget_warn_percent":(1,99)}
RECONFIGURE=("openwrt_url","openwrt_username","openwrt_password","zyxel_username","zyxel_password","upstream_modem_ip","ipinfo_token","adguard_url","adguard_username","adguard_password","nextdns_profile","nextdns_ipv4")

def normalize(data):
    if not isinstance(data,dict):
        raise ValueError("Expected settings object")
    accepted={}
    invalid=[]
    for key in BOOL_KEYS+tuple(ENUMS)+tuple(INT_RANGES):
        if key not in data:
            continue
        value=data[key]
        if key in BOOL_KEYS:
            valid=type(value) is bool
        elif key in ENUMS:
            valid=isinstance(value,str) and value in ENUMS[key]
        else:
            lo,hi=INT_RANGES[key]
            valid=type(value) is int and lo<=value<=hi
        if valid:
            accepted[key]=value
        else:
            invalid.append(key)
    return {"settings":accepted,"invalid":invalid,
            "reconfigure":[key for key in RECONFIGURE if key in data],
            "unsupported_count":len(set(data)-set(BOOL_KEYS)-set(ENUMS)-set(INT_RANGES)-set(RECONFIGURE)),
            "applied":False}

def preview_settings(stream,length):
    if type(length) is not int or not 0<length<=65536:
        raise ValueError("Invalid settings size")
    raw=stream.read(length)
    if len(raw)!=length:
        raise ValueError("Incomplete settings")
    return normalize(json.loads(raw))
