"""Private, administrator-managed LAN collector settings."""
import ipaddress
import json
import os
from pathlib import Path
import tempfile
from threading import Lock
from urllib.parse import urlsplit

from .openwrt_wan import INTERFACE, ubus_url
from .zyxel_modem import normalize_entity
from .zyxel_tls import normalize_fingerprint

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
FIELDS = {"mode", "url", "username", "password", "interface", "download", "upload", "fingerprint"}


def validate(kind, data, previous):
    if not isinstance(data, dict) or set(data) - FIELDS:
        raise ValueError("Invalid network settings")
    if any(not isinstance(value, str) or len(value) > 512 or any(ord(c) < 32 for c in value)
           for value in data.values()):
        raise ValueError("Invalid network setting value")
    mode = data.get("mode")
    if mode == "disabled":
        return {"mode": "disabled"}
    if mode == "sensors" and kind == "modem":
        download = normalize_entity(data.get("download", ""), "Download")
        upload = normalize_entity(data.get("upload", ""), "Upload")
        if download == upload:
            raise ValueError("Use two distinct sensors")
        return {"mode": mode, "download": download, "upload": upload}
    if mode != "direct":
        raise ValueError("Invalid connection mode")
    raw_url = data.get("url", "").strip()
    username = data.get("username", "").strip()
    address = urlsplit(ubus_url(raw_url) if kind == "router" else raw_url)
    _ = address.port
    if kind == "modem" and (address.scheme != "https" or address.username is not None
                            or address.path not in ("", "/") or address.query or address.fragment):
        raise ValueError("Use the local Zyxel HTTPS address")
    ip = ipaddress.ip_address(address.hostname)
    if ip.version != 4 or not any(ip in network for network in PRIVATE_NETWORKS):
        raise ValueError("Use a private local IPv4 address")
    password = data.get("password", "")
    if not password and previous.get("url") == raw_url and previous.get("username") == username:
        password = previous.get("password", "")
    if not username or not password:
        raise ValueError("Provide credentials")
    result = {"mode": mode, "url": raw_url, "username": username, "password": password}
    if kind == "router":
        interface = data.get("interface", "wan")
        if not INTERFACE.fullmatch(interface):
            raise ValueError("Invalid WAN interface")
        result["interface"] = interface
    elif kind == "modem":
        fingerprint = normalize_fingerprint(data.get("fingerprint", ""))
        if fingerprint:
            result["fingerprint"] = fingerprint
    return result


class NetworkSettings:
    def __init__(self, path, kind):
        self.path = Path(path)
        self.kind = kind
        self.lock = Lock()

    def read(self):
        try:
            with self.path.open("rb") as stream:
                raw = stream.read(4097)
            if len(raw) > 4096:
                raise ValueError("Invalid saved LAN configuration")
            return validate(self.kind, json.loads(raw), {})
        except FileNotFoundError:
            return None

    def public(self):
        saved = self.read()
        if saved is None:
            return {"mode": "environment"}
        return {key: value for key, value in saved.items() if key != "password"}

    def save(self, data):
        with self.lock:
            validated = validate(self.kind, data, self.read() or {})
            fd, stage = tempfile.mkstemp(dir=self.path.parent)
            try:
                with os.fdopen(fd, "w") as stream:
                    json.dump(validated, stream, ensure_ascii=False)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(stage, self.path)
            finally:
                Path(stage).unlink(missing_ok=True)
        return self.public()

    def collector_config(self):
        return self._collector_config(self.read())

    def test_config(self, data):
        validated = validate(self.kind, data, self.read() or {})
        if self.kind != "modem" or validated["mode"] != "direct":
            raise ValueError("Selecteer de directe Zyxel-verbinding.")
        return self._collector_config(validated)

    def _collector_config(self, data):
        if data is None or data["mode"] == "disabled":
            return data
        if data["mode"] == "sensors":
            return {"modem_download_entity": data["download"], "modem_upload_entity": data["upload"]}
        if self.kind == "router":
            return {"openwrt_url": data["url"], "openwrt_username": data["username"],
                    "openwrt_password": data["password"], "openwrt_interface": data["interface"]}
        return {"upstream_modem_ip": data["url"], "zyxel_username": data["username"],
                "zyxel_password": data["password"], "zyxel_fingerprint": data.get("fingerprint", "")}
