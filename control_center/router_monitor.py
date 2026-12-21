"""Optional direct WAN readings restricted to private IPv4 LAN addresses."""
import os
import hashlib
import sqlite3
import ipaddress
from threading import Event
from urllib.parse import urlsplit
from datetime import datetime,timezone
from .openwrt_wan import AccessDenied, OpenWrt, Unreachable, ubus_url
from .router_traffic import device_readings

def settings():
    url=os.environ.get("CC_OPENWRT_URL","")
    if not url:return None
    address=ipaddress.ip_address(urlsplit(ubus_url(url)).hostname)
    if not isinstance(address,ipaddress.IPv4Address) or not any(address in ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):raise ValueError("Private LAN address required")
    return {"openwrt_url":url,"openwrt_username":os.environ.get("CC_OPENWRT_USERNAME",""),"openwrt_password":os.environ.get("CC_OPENWRT_PASSWORD",""),"openwrt_interface":os.environ.get("CC_OPENWRT_INTERFACE","wan")}
def sample(client, history=None):
    try:
        generation,_,source,_,rx,tx=client.reading()
        now = datetime.now(timezone.utc)
        if history is not None:
            identity = hashlib.sha256(repr((source, client.device, generation)).encode()).hexdigest()
            try:
                history.record(now.timestamp(), identity, client.uptime, rx, tx)
            except sqlite3.Error:
                # A history write failure does not invalidate the current counters.
                pass
        return {"status":"reported","rx":rx,"tx":tx,"checked_at":now.isoformat(),"scope":"Cumulative WAN device counters, not daily totals"}
    except AccessDenied as error:
        return {"status": "unavailable", "rx": None, "tx": None,
                "reason": "access_denied", "access_stage": error.stage}
    except (OSError, Unreachable):
        reason = "timeout"
    except (ValueError, TypeError, AttributeError, RecursionError):
        reason = "invalid_response"
    return {"status": "unavailable", "rx": None, "tx": None, "reason": reason}
class RouterMonitor:
    def __init__(self, store=None, history=None, device_history=None):
        self.refresh = Event()
        self.store = store
        self.history = history
        self.device_history = device_history
        self.device_status = "not_configured"
        self.snapshot = {"status": "not_configured"}

    def run(self, stop):
        previous = None
        client = None
        while not stop.is_set():
            self.refresh.clear()
            try:
                config = self.store.collector_config() if self.store else None
                if config is None:
                    config = settings()
                if not config or config.get("mode") == "disabled":
                    client = previous = None
                    self.snapshot = {"status": "not_configured"}
                    self.device_status = "not_configured"
                else:
                    if client is None or config != previous:
                        client = OpenWrt(config)
                        previous = config
                    self.snapshot = sample(client, self.history)
                    if self.snapshot["status"] != "reported":
                        client.session = ""
                    if self.device_history is not None:
                        try:
                            url, period, readings = device_readings(client)
                            identity = hashlib.sha256(f"{url}/{period}".encode()).hexdigest()
                            self.device_history.record(datetime.now().astimezone(), readings, identity)
                            self.device_status = "reported" if readings else "no_devices"
                        except (OSError, ValueError, TypeError, AttributeError, RecursionError, sqlite3.Error):
                            self.device_status = "unavailable"
            except (OSError, ValueError, TypeError, RecursionError):
                client = previous = None
                self.snapshot = {"status": "invalid_configuration"}
                self.device_status = "invalid_configuration"
            self.refresh.wait(60)
