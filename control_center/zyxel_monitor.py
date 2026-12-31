"""Optional direct Zyxel monitor; never exports credentials or raw modem responses."""
import os
import hashlib
import secrets
import ipaddress
import sqlite3
from threading import Event
from datetime import datetime,timezone
from urllib.parse import urlsplit
from .zyxel_modem import DirectZyxel, read_counter

def config():
    address=os.environ.get("CC_ZYXEL_URL","")
    if not address:return None
    url=urlsplit(address)
    if url.scheme!="https" or url.username is not None or url.path not in ("","/") or url.query or url.fragment:raise ValueError()
    ip=ipaddress.ip_address(url.hostname)
    if not isinstance(ip,ipaddress.IPv4Address) or not any(ip in ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):raise ValueError()
    return {"upstream_modem_ip":address,"zyxel_username":os.environ.get("CC_ZYXEL_USERNAME",""),"zyxel_password":os.environ.get("CC_ZYXEL_PASSWORD","")}
def sample(client, *, diagnostics=True, history=None, generation=""):
    try:
        rows=client.readings(diagnostics=diagnostics)
        now = datetime.now().astimezone()
        snapshot = {"status": "reported", "checked_at": now.isoformat(),
                    "interfaces": [{"name": name, "rx": rx, "tx": tx}
                                   for name, _, _, _, rx, tx in rows],
                    "scope": "Cumulative cellular WAN counters; interfaces are not summed"}
        if history is not None:
            try:
                # The full source is used only as a private baseline key.
                history.record(now, [(name, name, rx, tx, source)
                                     for name, _, source, _, rx, tx in rows], generation)
                snapshot["persistence"] = "recorded"
            except (OSError, sqlite3.Error):
                snapshot["persistence"] = "storage_error"
        return snapshot
    except ImportError:
        return {"status": "dependency_missing", "interfaces": [], "reason": "De Zyxel-client ontbreekt in deze installatie."}
    except ValueError as error:
        return {"status": "unavailable", "interfaces": [], "reason": str(error)}
    except (OSError, TypeError, AttributeError, RecursionError):
        return {"status": "unavailable", "interfaces": [], "reason": "De Zyxel-API kon niet worden uitgelezen."}
class SensorModem:
    def __init__(self, settings, history=None):
        self.settings = settings
        self.history = history
        self.last_success = {}
        # A changed configuration or interrupted observation must not bridge other
        # measurement modes or silently backfill unobserved intervals.
        self.generation = secrets.token_hex(16)

    def sample(self):
        readings = {"name": "Home Assistant WAN-sensoren"}
        errors = {}
        sensors = {}
        for direction, key in (("rx", "modem_download_entity"), ("tx", "modem_upload_entity")):
            entity = self.settings[key]
            try:
                readings[direction] = read_counter(entity)
                self.last_success[direction] = datetime.now(timezone.utc).isoformat()
            except ValueError as error:
                readings[direction] = None
                errors[direction] = str(error)
            sensors[direction] = {
                "entity": entity, "status": "unavailable" if direction in errors else "reported",
                "last_success": self.last_success.get(direction),
                "reason": errors.get(direction),
            }
        now = datetime.now().astimezone()
        result = {
            "status": ("unavailable", "partial", "reported")[2 - len(errors)],
            "checked_at": now.isoformat(),
            "interfaces": [readings] if len(errors) < 2 else [],
            "sensor_errors": errors,
            "sensors": sensors,
        }
        if errors:
            self.generation = secrets.token_hex(16)
            result["persistence"] = "incomplete_sample"
        elif self.history is not None:
            # Hash identifiers for the local baseline; never expose sensor IDs as
            # historical labels or add cumulative counters directly to totals.
            pair = (self.settings["modem_download_entity"], self.settings["modem_upload_entity"])
            identity = hashlib.sha256(repr(pair).encode()).hexdigest()
            try:
                self.history.record(now, [("Home Assistant WAN-sensoren", "Home Assistant WAN-sensoren",
                                           readings["rx"], readings["tx"], identity)], self.generation)
                result["persistence"] = "recorded"
            except (OSError, sqlite3.Error):
                self.generation = secrets.token_hex(16)
                result["persistence"] = "storage_error"
        return result


class ZyxelMonitor:
    def __init__(self, store=None, history=None):
        self.store = store
        self.history = history
        self.refresh = Event()
        self.snapshot = {"status": "not_configured", "interfaces": []}

    def run(self, stop):
        previous = None
        client = None
        while not stop.is_set():
            self.refresh.clear()
            try:
                settings = self.store.collector_config() if self.store else None
                if settings is None:
                    settings = config()
                if not settings or settings.get("mode") == "disabled":
                    client = previous = None
                    self.snapshot = {"status": "not_configured", "interfaces": []}
                else:
                    if client is None or settings != previous:
                        client = (SensorModem(settings, self.history) if "modem_download_entity" in settings
                                  else DirectZyxel(settings))
                        generation = secrets.token_hex(16)
                        previous = settings
                    self.snapshot = (client.sample() if isinstance(client, SensorModem)
                                     else sample(client, history=self.history, generation=generation))
            except (OSError, ValueError, TypeError, RecursionError):
                client = previous = None
                self.snapshot = {"status": "invalid_configuration", "interfaces": []}
            self.refresh.wait(60)
