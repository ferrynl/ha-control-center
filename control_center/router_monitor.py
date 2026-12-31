"""Optional direct WAN readings restricted to private IPv4 LAN addresses."""
import os
import hashlib
import sqlite3
import ipaddress
import logging
from threading import Event
from urllib.parse import urlsplit
from datetime import datetime,timezone
from .openwrt_wan import OpenWrt, RouterRequestError, ubus_url
from .router_traffic import device_readings

LOGGER = logging.getLogger(__name__)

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
        persistence = "not_configured"
        if history is not None:
            identity = hashlib.sha256(repr((source, client.device, generation)).encode()).hexdigest()
            try:
                history.record(now.timestamp(), identity, client.uptime, rx, tx)
                persistence = "recorded"
            except (OSError, sqlite3.Error):
                # Live counters are valid, but history must not appear healthy.
                persistence = "storage_error"
        return {"status":"reported","rx":rx,"tx":tx,"checked_at":now.isoformat(),
                "persistence":persistence,"scope":"Cumulative WAN device counters, not daily totals"}
    except RouterRequestError as error:
        return {"status": "unavailable", "rx": None, "tx": None,
                "reason": error.reason, "access_stage": error.stage,
                "protocol": error.protocol, "code": error.code,
                "checked_at": datetime.now(timezone.utc).isoformat()}
    except OSError:
        reason = "timeout"
    except (ValueError, TypeError, AttributeError, RecursionError):
        reason = "invalid_response"
    return {"status": "unavailable", "rx": None, "tx": None, "reason": reason,
            "checked_at": datetime.now(timezone.utc).isoformat()}

def report_failure(previous, stream, failure):
    if failure == previous:
        return failure
    if failure is None:
        if previous is not None:
            LOGGER.info("OpenWrt %s meting hersteld", stream)
        return None
    stage, reason, protocol, code = failure
    LOGGER.warning(
        "OpenWrt %s meting mislukt | stap=%s reden=%s protocol=%s code=%s",
        stream, stage, reason, protocol, code if code is not None else "-",
    )
    return failure


class RouterMonitor:
    def __init__(self, store=None, history=None, device_history=None):
        self.refresh = Event()
        self.store = store
        self.history = history
        self.device_history = device_history
        self.hosts = {}
        self.device_status = "not_configured"
        self.device_diagnostics = {"status": "not_configured"}
        self.snapshot = {"status": "not_configured"}

    def run(self, stop):
        previous = None
        client = None
        wan_failure = devices_failure = None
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
                    self.device_diagnostics = {"status": "not_configured"}
                    self.hosts = {}
                    wan_failure = devices_failure = None
                else:
                    if client is None or config != previous:
                        client = OpenWrt(config)
                        previous = config
                        self.device_diagnostics = {"status": "not_configured"}
                        wan_failure = devices_failure = None
                    self.snapshot = sample(client, self.history)
                    failure = None
                    if self.snapshot["status"] != "reported":
                        failure = (
                            self.snapshot.get("access_stage", "wan"),
                            self.snapshot["reason"],
                            self.snapshot.get("protocol", "-"),
                            self.snapshot.get("code"),
                        )
                        client.session = ""
                    elif self.snapshot.get("persistence") == "storage_error":
                        failure = ("history", "history_write", "-", None)
                    wan_failure = report_failure(wan_failure, "WAN", failure)
                    if self.device_history is not None:
                        checked_at = datetime.now(timezone.utc).isoformat()
                        prior = self.device_diagnostics
                        diagnostics = {"checked_at": checked_at, "last_success": prior.get("last_success"),
                                       "last_recorded": prior.get("last_recorded"), "period": prior.get("period")}
                        try:
                            url, period, readings = device_readings(client)
                            identity = hashlib.sha256(f"{url}/{period}".encode()).hexdigest()
                            self.device_history.record(datetime.now().astimezone(), readings, identity)
                            self.device_status = "reported" if readings else "no_devices"
                            diagnostics.update(status=self.device_status, last_success=checked_at, period=period,
                                               device_count=len(readings))
                            if readings:
                                diagnostics["last_recorded"] = checked_at
                            devices_failure = report_failure(devices_failure, "apparaten", None)
                        except RouterRequestError as error:
                            self.device_status = "unavailable"
                            diagnostics.update(status=self.device_status, reason=error.reason,
                                               access_stage=error.stage, protocol=error.protocol, code=error.code)
                            devices_failure = report_failure(
                                devices_failure, "apparaten",
                                (error.stage, error.reason, error.protocol, error.code),
                            )
                        except (OSError, ValueError, TypeError, AttributeError, RecursionError, sqlite3.Error) as error:
                            self.device_status = "unavailable"
                            reason = "history_write" if isinstance(error, (sqlite3.Error, OSError)) else "invalid_response"
                            diagnostics.update(status=self.device_status, reason=reason, access_stage="bandwidth_monitor")
                            devices_failure = report_failure(
                                devices_failure, "apparaten", ("bandwidth_monitor", reason, "-", None),
                            )
                        self.device_diagnostics = diagnostics
                    self.snapshot = {**self.snapshot, "device_diagnostics": self.device_diagnostics}
                    self.hosts = getattr(client, "hosts", {})
            except (OSError, ValueError, TypeError, RecursionError):
                client = previous = None
                self.snapshot = {"status": "invalid_configuration"}
                self.device_status = "invalid_configuration"
                self.device_diagnostics = {"status": "invalid_configuration"}
                wan_failure = report_failure(
                    wan_failure, "WAN", ("configuration", "invalid_configuration", "-", None),
                )
            self.refresh.wait(60)
