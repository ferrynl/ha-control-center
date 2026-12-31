"""Read OpenWrt WAN byte counters over authenticated ubus JSON-RPC."""

import ipaddress
import json
import re
from urllib.error import HTTPError, URLError
from datetime import date
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

NULL_SESSION = "0" * 32
INTERFACE = re.compile(r"[a-zA-Z0-9_-]{1,64}")
SESSION = re.compile(r"[0-9a-f]{32}")
MAC = re.compile(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}")


class RouterRequestError(ValueError):
    def __init__(self, stage, reason, protocol, code=None):
        super().__init__("OpenWrt request failed")
        self.stage = stage
        self.reason = reason
        self.protocol = protocol
        self.code = code if type(code) is int and -65535 <= code <= 65535 else None


class AccessDenied(RouterRequestError):
    def __init__(self, stage, protocol, code):
        super().__init__(stage, "access_denied", protocol, code)


def request_stage(target, method):
    if (target, method) == ("session", "login"):
        return "login"
    if target.startswith("network.interface."):
        return "wan_interface"
    if target == "network.device":
        return "wan_device"
    if (target, method) == ("luci-rpc", "getHostHints"):
        return "host_hints"
    return "request"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def ubus_url(address):
    url = urlsplit(address.strip())
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.path not in ("", "/", "/ubus", "/ubus/") or url.query or url.fragment):
        raise ValueError("Gebruik het LAN-adres van OpenWrt, zoals http://192.168.1.1.")
    _ = url.port  # Reject invalid ports before attempting a request.
    return urlunsplit((url.scheme, url.netloc, "/ubus", "", ""))


class OpenWrt:
    def __init__(self, settings):
        self.settings = settings
        self.session = ""
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.device = ""
        self.uptime = None
        self.generation = 0
        self.wifi_bands = {}

    def call(self, url, session, obj, method, params):
        payload = {"jsonrpc": "2.0", "id": 1, "method": "call", "params": [session, obj, method, params]}
        request = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        stage = request_stage(obj, method)
        try:
            with self.opener.open(request, timeout=4) as response:
                raw = response.read(65537)
            if len(raw) > 65536:
                raise ValueError
            data = json.loads(raw)
        except HTTPError as error:
            if error.code in (401, 403):
                raise AccessDenied(stage, "http", error.code) from None
            raise RouterRequestError(stage, "http_error", "http", error.code) from None
        except (URLError, OSError):
            raise RouterRequestError(stage, "timeout", "transport") from None
        except (ValueError, RecursionError):
            raise RouterRequestError(stage, "invalid_response", "json") from None
        if not isinstance(data, dict):
            raise RouterRequestError(stage, "invalid_response", "json")
        error = data.get("error")
        result = data.get("result")
        rpc_code = error.get("code") if isinstance(error, dict) else None
        ubus_code = result[0] if isinstance(result, list) and result else None
        if rpc_code in (-32002, -32006):
            raise AccessDenied(stage, "jsonrpc", rpc_code)
        if ubus_code == 6:
            raise AccessDenied(stage, "ubus", ubus_code)
        if rpc_code == -32601:
            raise RouterRequestError(stage, "method_missing", "jsonrpc", rpc_code)
        if ubus_code in (3, 4):
            raise RouterRequestError(stage, "method_missing", "ubus", ubus_code)
        if ubus_code == 8:
            raise RouterRequestError(stage, "timeout", "ubus", ubus_code)
        if type(rpc_code) is int:
            raise RouterRequestError(stage, "invalid_response", "jsonrpc", rpc_code)
        if not isinstance(result, list) or len(result) < 2 or ubus_code != 0 or not isinstance(result[1], dict):
            raise RouterRequestError(stage, "invalid_response", "ubus", ubus_code)
        return result[1]

    def login(self, url):
        user = self.settings.get("openwrt_username", "root").strip()
        password = self.settings.get("openwrt_password", "")
        if not user or not password:
            raise ValueError("Vul de gebruikersnaam en het wachtwoord van OpenWrt in.")
        result = self.call(url, NULL_SESSION, "session", "login", {"username": user, "password": password})
        session = result.get("ubus_rpc_session", "")
        if not isinstance(session, str) or not SESSION.fullmatch(session) or session == NULL_SESSION:
            raise RouterRequestError("login", "invalid_session", "ubus")
        self.session = session

    def counters(self, url, interface):
        status = self.call(url, self.session, f"network.interface.{interface}", "status", {})
        device = status.get("l3_device") or status.get("device")
        if not status.get("up") or not isinstance(device, str) or not device:
            raise RouterRequestError("wan_interface", "interface_down", "ubus")
        details = self.call(url, self.session, "network.device", "status", {"name": device})
        statistics = details.get("statistics") or {}
        rx, tx = statistics.get("rx_bytes"), statistics.get("tx_bytes")
        if any(type(value) is not int or not 0 <= value < 2**63 for value in (rx, tx)):
            raise RouterRequestError("wan_device", "invalid_counters", "ubus")
        uptime = status.get("uptime")
        if device != self.device or (type(uptime) is int and self.uptime is not None and uptime < self.uptime):
            self.generation += 1
        self.device = device
        self.uptime = uptime if type(uptime) is int else None
        source = f"{url}#{interface}"
        return str(self.generation), "openwrt", source, f"OpenWrt WAN ({interface})", rx, tx


    def reading(self):
        url=ubus_url(self.settings.get("openwrt_url",""))
        interface=self.settings.get("openwrt_interface","wan")
        if not INTERFACE.fullmatch(interface): raise ValueError("Invalid interface")
        if not self.session: self.login(url)
        try: return self.counters(url,interface)
        except AccessDenied:
            self.login(url)
            return self.counters(url,interface)
