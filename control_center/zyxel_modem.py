"""Read cumulative WAN sensors from Home Assistant Core."""

import json
import math
import os
import time
import re
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .supervisor import get_json
from .zyxel_tls import normalize_fingerprint, pinned_client

def supervisor_get(path):
    return get_json(path, None, report_http_error=True)

UNITS = {"B": 1, "kB": 1000, "MB": 1000**2, "GB": 1000**3, "TB": 1000**4,
         "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "TiB": 1024**4}
ENTITY = re.compile(r"sensor\.[a-z0-9_]+")


def counter_bytes(state, entity):
    if not isinstance(state, dict):
        raise ValueError(f"Home Assistant geeft geen geldige status voor {entity}.")
    attributes = state.get("attributes")
    if not isinstance(attributes, dict):
        attributes = {}
    unit = attributes.get("unit_of_measurement")
    if not isinstance(unit, str) or unit not in UNITS:
        raise ValueError(f"{entity} moet een cumulatieve datateller zijn met een eenheid zoals B, MB of GiB.")
    try:
        value = Decimal(state.get("state", "unavailable"))
        if not value.is_finite() or not 0 <= value < Decimal(2**63) / UNITS[unit]:
            raise ValueError
        return int(value * UNITS[unit])
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{entity} is tijdelijk niet beschikbaar.") from None


def normalize_entity(value, field):
    entity = value.strip().lower()
    if entity and "." not in entity:
        entity = "sensor." + entity
    if not ENTITY.fullmatch(entity):
        raise ValueError(f"{field}: vul alleen het sensor-ID in, bijvoorbeeld sensor.modem_bytes_received.")
    return entity


def read_counter(entity):
    if not ENTITY.fullmatch(entity):
        raise ValueError("Vul een geldig Home Assistant sensor-ID in.")
    if not os.environ.get("SUPERVISOR_TOKEN"):
        raise ValueError("De Home Assistant API is niet beschikbaar.")
    try:
        state = supervisor_get(f"/core/api/states/{entity}")
    except HTTPError as error:
        if error.code == 404:
            raise ValueError(f"Sensor {entity} bestaat niet in Home Assistant.") from None
        if error.code in (401, 403):
            raise ValueError(f"Home Assistant weigert toegang tot {entity} (HTTP {error.code}).") from None
        raise ValueError(f"Home Assistant kan {entity} niet uitlezen (HTTP {error.code}).") from None
    except (URLError, TimeoutError, KeyError):
        raise ValueError(f"Home Assistant API is niet bereikbaar bij uitlezen van {entity}.") from None
    return counter_bytes(state, entity)


DISCOVERY_LIMIT = 4 * 1024 * 1024
DIRECTION_WORDS = {"rx": {"rx", "download", "received", "receive", "downstream"},
                   "tx": {"tx", "upload", "sent", "transmit", "upstream"}}
WAN_WORDS = {"wan", "modem", "router", "zyxel", "cellular"}


def sensor_candidates(states):
    """Suggest likely cumulative WAN sensors; never return raw states/attributes."""
    if not isinstance(states, list) or len(states) > 50_000:
        return {"status": "unavailable", "rx": [], "tx": []}
    candidates = {"rx": [], "tx": []}
    seen = set()
    for state in states:
        if not isinstance(state, dict):
            continue
        entity = state.get("entity_id")
        attributes = state.get("attributes")
        if (not isinstance(entity, str) or len(entity) > 160 or not ENTITY.fullmatch(entity)
                or entity in seen or not isinstance(attributes, dict)):
            continue
        unit = attributes.get("unit_of_measurement")
        if not isinstance(unit, str) or unit not in UNITS:
            continue
        if attributes.get("state_class") not in ("total", "total_increasing"):
            continue
        words = set(entity.removeprefix("sensor.").split("_"))
        if not words & WAN_WORDS:
            continue
        directions = [direction for direction, markers in DIRECTION_WORDS.items() if words & markers]
        if len(directions) != 1:
            continue
        direction = directions[0]
        if len(candidates[direction]) >= 64:
            continue
        seen.add(entity)
        try:
            counter_bytes(state, entity)
            status = "reported"
        except ValueError:
            status = "unavailable"
        candidates[direction].append({"entity": entity, "unit": unit, "status": status})
    return {"status": "reported", **{direction: sorted(rows, key=lambda row: row["entity"])
                                      for direction, rows in candidates.items()}}


def discover_sensors():
    try:
        # Fixed HA Core endpoint, bounded response. No raw state values or names exposed.
        states = get_json("/core/api/states", None, max_bytes=DISCOVERY_LIMIT)
    except (OSError, ValueError, RecursionError):
        states = None
    return sensor_candidates(states)


def modem_reading(settings):
    download = normalize_entity(settings.get("modem_download_entity", ""), "modem_download_entity")
    upload = normalize_entity(settings.get("modem_upload_entity", ""), "modem_upload_entity")
    if download == upload:
        raise ValueError("Stel twee verschillende cumulatieve tellers voor modemdownload en modemupload in.")
    source = f"{download}/{upload}"
    return source, "modem", source, "Modem/router WAN", read_counter(download), read_counter(upload)



CELLULAR_INTERFACES = {"Cellular WAN 1", "Cellular WAN 2"}


def cellular_counters(data):
    if not isinstance(data, dict):
        raise ValueError("Zyxel gaf geen geldige Traffic_Status-gegevens.")
    interfaces, statistics = data.get("ipIface"), data.get("ipIfaceSt")
    if not isinstance(interfaces, list) or not isinstance(statistics, list) or len(interfaces) != len(statistics):
        raise ValueError("Zyxel-interfacegegevens en tellers komen niet overeen.")
    counters = {}
    for interface, stats in zip(interfaces, statistics):
        if not isinstance(interface, dict):
            continue
        name = interface.get("X_ZYXEL_SrvName")
        if name not in CELLULAR_INTERFACES or interface.get("Name") != "WAN":
            continue
        if name in counters or not isinstance(stats, dict):
            raise ValueError(f"Zyxel geeft ongeldige of dubbele gegevens voor {name}.")
        rx, tx = stats.get("BytesReceived"), stats.get("BytesSent")
        if any(type(value) is not int or not 0 <= value < 2**63 for value in (rx, tx)):
            raise ValueError(f"Zyxel geeft geen geldige bytetellers voor {name}.")
        counters[name] = rx, tx
    if counters.keys() != CELLULAR_INTERFACES:
        raise ValueError("Zyxel Traffic_Status bevat niet beide Cellular WAN-tellers.")
    return counters


# Only export operational fields, never SIM identifiers or raw modem responses.
RADIO_TEXT = {"status": "Status", "technology": "Current_Access_Technology",
              "band": "Current_Band", "module_firmware": "Module_Software_Version"}
RADIO_NUMBERS = {
    "rssi": "RSSI", "rsrp": "RSRP", "rsrq": "RSRQ", "sinr": "SINR",
    "cell_id": "Cell_ID", "pci": "PhyCell_ID", "channel": "RFCN",
    "uplink_mhz": "Uplink_Bandwidth", "downlink_mhz": "Downlink_Bandwidth", "cqi": "CQI",
    "mcs": "MCS", "ri": "RI", "pmi": "PMI", "rscp": "RSCP", "ecno": "EcNo",
}
WAN_STATS = ("PacketsReceived", "PacketsSent", "ErrorsReceived", "ErrorsSent",
             "DiscardPacketsReceived", "DiscardPacketsSent")


def radio_number(value):
    try:
        if type(value) not in (int, float, str):
            return None
        parsed = float(value)
        return parsed if math.isfinite(parsed) and abs(parsed) < 2**53 else None
    except (ValueError, OverflowError):
        return None


def cellular_health(data):
    if not isinstance(data, dict):
        return {}
    details = {}
    for key, field in RADIO_TEXT.items():
        value = data.get("INTF_" + field)
        if isinstance(value, str) and value.strip() not in ("", "---", "N/A"):
            details[key] = value.strip()[:96]
    for key, field in RADIO_NUMBERS.items():
        value = radio_number(data.get("INTF_" + field))
        if value is not None and (key not in ("rssi", "rsrp", "rsrq") or value < 0):
            details[key] = value
    if data.get("NSA_Enable") is True:
        nsa = {}
        for key, field in {"rssi": "RSSI", "rsrp": "RSRP", "rsrq": "RSRQ",
                           "pci": "PCI", "channel": "RFCN"}.items():
            value = radio_number(data.get("NSA_" + field))
            if value is not None and (key not in ("rssi", "rsrp", "rsrq") or value < 0):
                nsa[key] = value
        band = data.get("NSA_Band")
        if isinstance(band, str) and band.strip() not in ("", "---", "N/A"):
            nsa["band"] = band.strip()[:96]
        if nsa:
            details["nsa"] = nsa
    for key, field in (("roaming_enabled", "CELL_Roaming_Enable"), ("passthrough", "Passthru_Enable")):
        if type(data.get(field)) is bool:
            details[key] = data[field]
    return details


def modem_wan_stats(data):
    result = {}
    for interface, stats in zip(data["ipIface"], data["ipIfaceSt"]):
        if not isinstance(interface, dict) or not isinstance(stats, dict):
            continue
        name = interface.get("X_ZYXEL_SrvName")
        if isinstance(name, str) and name in CELLULAR_INTERFACES and interface.get("Name") == "WAN":
            result[name] = {key: stats[key] for key in WAN_STATS
                            if type(stats.get(key)) is int and 0 <= stats[key] < 2**63}
    return result


def initialize_health(db):
    db.execute("CREATE TABLE IF NOT EXISTS modem_health (timestamp INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    db.commit()


def store_health(db, sample):
    with db:
        db.execute("INSERT OR REPLACE INTO modem_health VALUES (?, ?)", (sample["timestamp"], json.dumps(sample)))
        db.execute("DELETE FROM modem_health WHERE timestamp < ?", (sample["timestamp"] - 90 * 86400,))


def health_history(db, hours):
    now = int(time.time())
    rows = db.execute("SELECT payload FROM modem_health WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp",
                      (now - hours * 3600, now))
    return [json.loads(row[0]) for row in rows]


class VerifiedRequestOptions(dict):
    def __setitem__(self, key, value):
        # nr7101 sets verify=False before its first request. Always retain certificate verification.
        if key != "verify":
            super().__setitem__(key, value)


class DirectZyxel:
    def __init__(self, settings):
        self.settings = settings
        self.router = None
        self.login_status = None
        self.login_result = ""
        self.health = {}

    def observe_login(self, response, **_kwargs):
        if urlsplit(response.url).path != "/UserLogin":
            return
        self.login_status = response.status_code
        try:
            payload = response.json()
        except ValueError:
            return
        result = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(result, str) and re.fullmatch(r"ZCFG_[A-Z0-9_]{1,48}", result):
            self.login_result = result

    def login_error(self):
        if self.login_status is None:
            return "De Zyxel gaf geen HTTP-antwoord op /UserLogin."
        result = f", {self.login_result}" if self.login_result else ""
        return f"Zyxel-inloggen mislukt: /UserLogin HTTP {self.login_status}{result}; geen geldige sessiesleutel."

    def readings(self, *, diagnostics=False):
        from nr7101 import nr7101
        from requests.exceptions import SSLError, Timeout

        address = self.settings.get("upstream_modem_ip", "").strip()
        if "://" not in address:
            address = "https://" + address
        url = urlsplit(address)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("Vul bij upstream_modem_ip het HTTPS-beheeradres van de Zyxel in.")
        username = self.settings.get("zyxel_username", "").strip()
        password = self.settings.get("zyxel_password", "")
        fingerprint = normalize_fingerprint(self.settings.get("zyxel_fingerprint", ""))
        if not username or not password:
            raise ValueError("Vul zyxel_username en zyxel_password in bij de app-configuratie.")
        for attempt in range(2):
            try:
                if self.router is None:
                    self.login_status = None
                    self.login_result = ""
                    options = VerifiedRequestOptions(
                        verify=True, timeout=5, allow_redirects=False,
                        hooks={"response": self.observe_login},
                    )
                    if fingerprint:
                        self.router = pinned_client(nr7101, address.rstrip("/"), fingerprint,
                                                   username, password, options)
                    else:
                        self.router = nr7101.NR7101(address.rstrip("/"), username, password, options)
                    try:
                        logged_in = self.router.login()
                    except (KeyError, ValueError) as error:
                        raise PermissionError(self.login_error()) from error
                    if not logged_in or not self.router.sessionkey:
                        raise PermissionError(self.login_error())
                data = self.router.get_json_object("Traffic_Status")
                if data is not None:
                    break
            except SSLError:
                self.router = None
                if fingerprint:
                    raise ValueError("Zyxel HTTPS-controle mislukt. Controleer het certificaat en de SHA-256-vingerafdruk.") from None
                raise ValueError("Het HTTPS-certificaat van de Zyxel wordt niet vertrouwd.") from None
            except Timeout:
                self.router = None
                raise ValueError("De Zyxel-API reageert niet op tijd.") from None
            except PermissionError as error:
                self.router = None
                raise ValueError(str(error)) from None
            except Exception:
                if attempt:
                    self.router = None
                    raise ValueError("De Zyxel-API kon Traffic_Status niet uitlezen.") from None
            self.router = None
        else:
            raise ValueError("De Zyxel-API gaf na opnieuw inloggen geen Traffic_Status terug.")

        counters = cellular_counters(data)
        if diagnostics:
            self.health = {"wan_stats": modem_wan_stats(data)}
            try:
                self.health["radio"] = cellular_health(self.router.get_json_object("cellwan_status"))
            except Exception:
                # The optional endpoint varies by firmware. WAN counters are already available.
                self.health["radio"] = {}
        return [(name, "modem", f"zyxel:{url.netloc}/{name}", name, rx, tx)
                for name, (rx, tx) in counters.items()]
