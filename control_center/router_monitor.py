"""Optional direct WAN readings restricted to private IPv4 LAN addresses."""
import os
import ipaddress
from urllib.parse import urlsplit
from datetime import datetime,timezone
from .openwrt_wan import OpenWrt,ubus_url

def settings():
    url=os.environ.get("CC_OPENWRT_URL","")
    if not url:return None
    address=ipaddress.ip_address(urlsplit(ubus_url(url)).hostname)
    if not isinstance(address,ipaddress.IPv4Address) or not any(address in ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):raise ValueError("Private LAN address required")
    return {"openwrt_url":url,"openwrt_username":os.environ.get("CC_OPENWRT_USERNAME",""),"openwrt_password":os.environ.get("CC_OPENWRT_PASSWORD",""),"openwrt_interface":os.environ.get("CC_OPENWRT_INTERFACE","wan")}
def sample(client):
    try:
        _,_,_,_,rx,tx=client.reading()
        return {"status":"reported","rx":rx,"tx":tx,"checked_at":datetime.now(timezone.utc).isoformat(),"scope":"Cumulative WAN device counters, not daily totals"}
    except (OSError,ValueError,TypeError,AttributeError,RecursionError):
        return {"status":"unavailable","rx":None,"tx":None}
class RouterMonitor:
    def __init__(self, store=None):
        self.store = store
        self.snapshot = {"status": "not_configured"}

    def run(self, stop):
        previous = None
        client = None
        while not stop.is_set():
            try:
                config = self.store.collector_config() if self.store else None
                if config is None:
                    config = settings()
                if not config or config.get("mode") == "disabled":
                    client = previous = None
                    self.snapshot = {"status": "not_configured"}
                else:
                    if client is None or config != previous:
                        client = OpenWrt(config)
                        previous = config
                    self.snapshot = sample(client)
            except (OSError, ValueError, TypeError, RecursionError):
                client = previous = None
                self.snapshot = {"status": "invalid_configuration"}
            stop.wait(60)
