"""IPinfo Lite: publieke adressen herkennen en opzoeken."""

import http.client
import ipaddress
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

from .openwrt_wan import NoRedirect


def public_ip(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return None
    if getattr(address, "scope_id", None) or not address.is_global or address.is_multicast or address.is_reserved:
        return None
    return str(address)


def stored_ipinfo(db, addresses):
    if not addresses:
        return {}
    placeholders = ", ".join("?" for _ in addresses)
    # De SQL-tekst bestaat uit vaste stukken en één rij vraagtekens; de adressen gaan als parameters mee.
    # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
    rows = db.execute(
        f"SELECT ip, asn, as_name, as_domain FROM ipinfo_cache WHERE ip IN ({placeholders})",
        tuple(addresses),
    )
    return {row["ip"]: {key: row[key] for key in ("asn", "as_name", "as_domain")} for row in rows}


def fetch_ipinfo(token, address):
    """Vraag IPinfo Lite om het ASN van een publiek adres. Raakt de database niet aan."""
    address = public_ip(address)
    if not address:
        raise ValueError("IPinfo ondersteunt alleen publieke IP-adressen.")
    token = (token or "").strip()
    if not token:
        raise ValueError("Vul je IPinfo-token in bij de IP-info instellingen.")
    query = urlencode({"token": token})
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(f"https://api.ipinfo.io/lite/{address}?{query}", headers={"Accept": "application/json"})
    try:
        with opener.open(request, timeout=5) as response:
            data = json.loads(response.read(16384))
    except HTTPError as error:
        if error.code in (401, 403):
            raise ValueError("IPinfo accepteert het ingestelde token niet.") from None
        raise ValueError(f"IPinfo gaf HTTP {error.code}.") from None
    except (OSError, ValueError, http.client.HTTPException):
        raise ValueError("IPinfo is tijdelijk niet bereikbaar.") from None
    if not isinstance(data, dict):
        raise ValueError("IPinfo gaf een onverwacht antwoord.")
    return {key: data[key][:250] for key in ("asn", "as_name", "as_domain")
            if isinstance(data.get(key), str)}



# Keep the original lookup and cache format, but do not modify validated imports.
from contextlib import closing
from pathlib import Path
import sqlite3
from threading import Lock


class IPInfo:
    @staticmethod
    def prepare(db):
        db.execute("CREATE TABLE IF NOT EXISTS ipinfo_cache (ip TEXT PRIMARY KEY, asn TEXT, as_name TEXT, as_domain TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS token (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)")

    def token(self):
        if not self.path.is_file():
            return ""
        with closing(sqlite3.connect(self.path, timeout=2)) as db:
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='token'").fetchone():
                return ""
            row = db.execute("SELECT value FROM token WHERE id=1").fetchone()
            return row[0] if row else ""

    def save_token(self, value):
        if not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.isascii() or not value.isalnum():
            raise ValueError("Ongeldig IPinfo-token.")
        with self.lock, closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            self.prepare(db)
            db.execute("INSERT OR REPLACE INTO token VALUES (1,?)", (value,))

    def __init__(self, path):
        self.path = Path(path)
        self.lock = Lock()

    def cached(self, addresses, imported=None):
        result = {}
        if addresses and imported and Path(imported).is_file():
            try:
                with closing(sqlite3.connect(Path(imported).absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                    db.row_factory = sqlite3.Row
                    db.execute("PRAGMA trusted_schema=OFF")
                    if db.execute("SELECT 1 FROM sqlite_schema WHERE name='bandwidth_ipinfo_cache' AND type='table'").fetchone():
                        for address in addresses:
                            row = db.execute("SELECT asn,as_name,as_domain FROM bandwidth_ipinfo_cache WHERE ip=?", (address,)).fetchone()
                            if row:
                                result[address] = dict(row)
            except sqlite3.Error:
                pass
        if addresses and self.path.is_file():
            with closing(sqlite3.connect(self.path, timeout=2)) as db:
                db.row_factory = sqlite3.Row
                result.update(stored_ipinfo(db, addresses))
        return result

    def lookup(self, address, token, imported=None):
        address = public_ip(address)
        if not address:
            raise ValueError("IPinfo ondersteunt alleen publieke IP-adressen.")
        with self.lock:
            cached = self.cached((address,), imported).get(address)
            if cached and any(cached.values()):
                return cached
            details = fetch_ipinfo(token, address)
            if any(details.values()):
                with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
                    self.prepare(db)
                    db.execute("INSERT OR REPLACE INTO ipinfo_cache VALUES (?,?,?,?)",
                               (address, *(details.get(key, "") for key in ("asn", "as_name", "as_domain"))))
            return details

    def decorate(self, result, imported=None, peer=False):
        rows = (result.get("rows", []) if peer else []) + result.get("destinations", [])
        addresses = set()
        for row in rows:
            address = public_ip(row.get("ip", row.get("source", "")))
            row["lookup_ip"] = address
            if address:
                addresses.add(address)
        for row in rows:
            if row["lookup_ip"] and row.get("ipinfo"):
                addresses.discard(row["lookup_ip"])
        try:
            cached = self.cached(addresses, imported)
        except sqlite3.Error:
            cached = {}
        for row in rows:
            if row["lookup_ip"] in cached:
                row["ipinfo"] = cached[row["lookup_ip"]]
        return result
