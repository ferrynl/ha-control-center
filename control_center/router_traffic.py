"""Read device byte totals from OpenWrt's existing bandwidth monitor."""
from datetime import date
import ipaddress
import json
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request

from .openwrt_wan import MAC, AccessDenied, RouterRequestError, ubus_url
from .storage import size

MAX_RESPONSE = 4 * 1024 * 1024
MAX_DEVICES = 2048

# LuCI exposes these two read-only queries through its bandwidth monitor handler.
PERIODS_COMMAND = "/usr/libexec/nlbwmon-action periods"
COUNTERS_COMMAND = "/usr/libexec/nlbwmon-action download -g mac,ip"


def query_bandwidth(opener, url, session, command):
    if command not in (PERIODS_COMMAND, COUNTERS_COMMAND):
        raise ValueError("Unsupported bandwidth query")
    target = urlsplit(url)._replace(path="/cgi-bin/cgi-exec").geturl()
    body = urlencode({"sessionid": session, "command": command, "stderr": 0}).encode()
    request = Request(target, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    stage = "bandwidth_periods" if command == PERIODS_COMMAND else "bandwidth_counters"
    try:
        with opener.open(request, timeout=5) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError
        result = json.loads(raw)
    except HTTPError as error:
        if error.code in (401, 403):
            raise AccessDenied(stage, "http", error.code) from None
        if error.code in (404, 405):
            raise RouterRequestError(stage, "method_missing", "http", error.code) from None
        raise RouterRequestError(stage, "http_error", "http", error.code) from None
    except OSError:
        raise RouterRequestError(stage, "timeout", "transport") from None
    except (ValueError, RecursionError):
        raise RouterRequestError(stage, "invalid_response", "json") from None
    if not isinstance(result, dict):
        raise RouterRequestError(stage, "invalid_response", "json")
    return result


def device_counters(report, hints):
    columns, rows = report.get("columns"), report.get("data")
    if not isinstance(columns, list) or not isinstance(rows, list) or len(rows) > 16_384:
        raise ValueError("Invalid OpenWrt device table")
    required = ("mac", "ip", "rx_bytes", "tx_bytes")
    if any(columns.count(key) != 1 for key in required):
        raise ValueError("Invalid OpenWrt device columns")
    indices = [columns.index(key) for key in required]
    devices = {}
    for row in rows:
        if not isinstance(row, list) or len(row) <= max(indices):
            raise ValueError("Incomplete OpenWrt device row")
        mac, ip, download, upload = (row[index] for index in indices)
        rx, tx = size(download), size(upload)
        if rx is None or tx is None:
            raise ValueError("Invalid OpenWrt device counters")
        try:
            address = ipaddress.ip_address(ip) if isinstance(ip, str) else None
        except ValueError:
            address = None
        mac = mac.lower() if isinstance(mac, str) else ""
        if MAC.fullmatch(mac) and mac != "00:00:00:00:00:00":
            source = mac
        elif address is not None and not address.is_unspecified:
            source = str(address)
        else:
            continue
        if source not in devices and len(devices) >= MAX_DEVICES:
            raise ValueError("Too many OpenWrt devices")
        total = devices.setdefault(source, [0, 0])
        total[0] += rx
        total[1] += tx
    for source, (rx, tx) in devices.items():
        hint = hints.get(source)
        name = hint.get("name") if isinstance(hint, dict) else None
        if size(rx) is None or size(tx) is None:
            raise ValueError("OpenWrt device counter overflow")
        yield source, name.strip()[:120] if isinstance(name, str) and name.strip() else source, rx, tx


def device_readings(client):
    url = ubus_url(client.settings["openwrt_url"])
    if not client.session:
        client.login(url)
    try:
        hosts = client.call(url, client.session, "luci-rpc", "getHostHints", {})
        if not isinstance(hosts, dict):
            hosts = {}
    except (OSError, ValueError):
        hosts = {}
    client.hosts = hosts_by_ip(hosts, client.settings["openwrt_url"])
    def current_period():
        periods = query_bandwidth(client.opener, url, client.session, PERIODS_COMMAND).get("periods")
        if not isinstance(periods, list) or len(periods) > 400:
            raise RouterRequestError("bandwidth_periods", "invalid_response", "json")
        if not periods:
            raise RouterRequestError("bandwidth_periods", "no_period", "json")
        try:
            if any(not isinstance(item, str) or date.fromisoformat(item).isoformat() != item for item in periods):
                raise ValueError
            return max(periods)
        except ValueError:
            raise RouterRequestError("bandwidth_periods", "invalid_response", "json") from None
    def collect():
        period = current_period()
        report = query_bandwidth(client.opener, url, client.session, COUNTERS_COMMAND)
        # The download query returns current counters, not a pinned period.
        # Do not associate them with the wrong generation during rollover.
        if current_period() != period:
            raise RouterRequestError("bandwidth_periods", "period_changed", "json")
        try:
            readings = list(device_counters(report, {key.lower(): value for key, value in hosts.items()}))
        except (ValueError, TypeError):
            raise RouterRequestError("bandwidth_counters", "invalid_counters", "json") from None
        return url, period, readings

    try:
        return collect()
    except AccessDenied:
        # Retry once with a fresh session; persistent ACL failures remain explicit.
        client.login(url)
        return collect()



def hosts_by_ip(hints, router_url):
    addresses = {}
    conflicts = set()
    for raw_mac, info in hints.items():
        mac = raw_mac.lower()
        if not MAC.fullmatch(mac) or mac == "00:00:00:00:00:00" or not isinstance(info, dict):
            continue
        name = info.get("name")
        name = name.strip()[:120] if isinstance(name, str) else ""
        for field in ("ipaddrs", "ip6addrs"):
            values = info.get(field)
            if not isinstance(values, list):
                continue
            for value in values:
                if not isinstance(value, str):
                    continue
                try:
                    ip = ipaddress.ip_address(value)
                except ValueError:
                    continue
                if ip.is_unspecified or ip.is_multicast or getattr(ip, "scope_id", None):
                    continue
                key = str(ip)
                if key in addresses and addresses[key]["mac"] != mac:
                    conflicts.add(key)
                addresses[key] = {"name": name, "mac": mac}
    for key in conflicts:
        addresses.pop(key, None)
    try:
        router = str(ipaddress.ip_address(urlsplit(router_url.strip()).hostname))
    except ValueError:
        pass
    else:
        device = addresses.setdefault(router, {"name": "", "mac": ""})
        if not device["name"]:
            device["name"] = "OpenWrt-router"
    return addresses
