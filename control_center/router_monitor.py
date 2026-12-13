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
    def __init__(self):self.snapshot={"status":"not_configured"}
    def run(self,stop):
        try:
            config=settings()
            if not config:return
            client=OpenWrt(config)
        except ValueError:
            self.snapshot={"status":"invalid_configuration"}
            return
        while not stop.is_set():
            self.snapshot=sample(client)
            stop.wait(60)
