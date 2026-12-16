"""Optional direct Zyxel monitor; never exports credentials or raw modem responses."""
import os
import ipaddress
from datetime import datetime,timezone
from urllib.parse import urlsplit
from .zyxel_modem import DirectZyxel, modem_reading

def config():
    address=os.environ.get("CC_ZYXEL_URL","")
    if not address:return None
    url=urlsplit(address)
    if url.scheme!="https" or url.username is not None or url.path not in ("","/") or url.query or url.fragment:raise ValueError()
    ip=ipaddress.ip_address(url.hostname)
    if not isinstance(ip,ipaddress.IPv4Address) or not any(ip in ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):raise ValueError()
    return {"upstream_modem_ip":address,"zyxel_username":os.environ.get("CC_ZYXEL_USERNAME",""),"zyxel_password":os.environ.get("CC_ZYXEL_PASSWORD","")}
def sample(client):
    try:
        rows=client.readings(diagnostics=True)
        return {"status":"reported","checked_at":datetime.now(timezone.utc).isoformat(),"interfaces":[{"name":r[0],"rx":r[4],"tx":r[5]} for r in rows],"scope":"Cumulative cellular WAN counters; interfaces are not summed"}
    except ImportError:return {"status":"dependency_missing","interfaces":[]}
    except (OSError,ValueError,TypeError,AttributeError,RecursionError):return {"status":"unavailable","interfaces":[]}
class SensorModem:
    def __init__(self, settings):
        self.settings = settings

    def readings(self, *, diagnostics=False):
        reading = modem_reading(self.settings)
        return [("Home Assistant WAN-sensoren", *reading[1:])]


class ZyxelMonitor:
    def __init__(self, store=None):
        self.store = store
        self.snapshot = {"status": "not_configured", "interfaces": []}

    def run(self, stop):
        previous = None
        client = None
        while not stop.is_set():
            try:
                settings = self.store.collector_config() if self.store else None
                if settings is None:
                    settings = config()
                if not settings or settings.get("mode") == "disabled":
                    client = previous = None
                    self.snapshot = {"status": "not_configured", "interfaces": []}
                else:
                    if client is None or settings != previous:
                        factory = SensorModem if "modem_download_entity" in settings else DirectZyxel
                        client = factory(settings)
                        previous = settings
                    self.snapshot = sample(client)
            except (OSError, ValueError, TypeError, RecursionError):
                client = previous = None
                self.snapshot = {"status": "invalid_configuration", "interfaces": []}
            stop.wait(60)
