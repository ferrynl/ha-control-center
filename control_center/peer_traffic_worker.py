"""Count IP bytes on one host interface without saving packets or payloads."""
import argparse
from datetime import datetime
import ipaddress
import json
import os
import re
import socket
import sqlite3
import stat
from pathlib import Path
import time
from threading import Thread

from .bandwidth_report import report
from .docker_traffic import run as collect_apps
from .evidence_io import publish_owned, read_evidence
from .native_traffic import NativeTrafficHistory

SHARE = Path("/share/control-center-peers")
DATABASE = "traffic.sqlite3"
STATUS = "status.json"
MAX_PEERS = 4096
OUTGOING = 4
ETH_P_ALL = 3
INTERFACE = re.compile(r"[a-zA-Z0-9_.-]{1,15}")


def packet_counter(frame, direction):
    """Return a peer and the declared IPv4 or IPv6 packet length."""
    if len(frame) < 14:
        return None
    protocol = int.from_bytes(frame[12:14], "big")
    start = 14
    for _ in range(2):
        if protocol not in (0x8100, 0x88A8):
            break
        if len(frame) < start + 4:
            return None
        protocol = int.from_bytes(frame[start+2:start+4], "big")
        start += 4
    if protocol == 0x0800 and len(frame) >= start + 20 and frame[start] >> 4 == 4:
        header_length = (frame[start] & 15) * 4
        length = int.from_bytes(frame[start+2:start+4], "big")
        if header_length < 20 or length < header_length:
            return None
        peer = start + (16 if direction == OUTGOING else 12)
        address = ipaddress.IPv4Address(bytes(frame[peer:peer+4]))
    elif protocol == 0x86DD and len(frame) >= start + 40 and frame[start] >> 4 == 6:
        length = int.from_bytes(frame[start+4:start+6], "big") + 40
        peer = start + (24 if direction == OUTGOING else 8)
        address = ipaddress.IPv6Address(bytes(frame[peer:peer+16]))
    else:
        return None
    if address.is_unspecified or address.is_multicast or address.is_loopback or address == ipaddress.IPv4Address("255.255.255.255"):
        return None
    return str(address), length


def select_interface(configured):
    if configured != "auto":
        if not INTERFACE.fullmatch(configured) or configured == "lo":
            raise ValueError("Invalid host interface")
        socket.if_nametoindex(configured)
        return configured
    routes = Path("/proc/net/route").read_text(encoding="ascii").splitlines()[1:]
    defaults = []
    for line in routes:
        fields = line.split()
        if len(fields) >= 8 and fields[1] == fields[7] == "00000000" and int(fields[3], 16) & 1:
            if INTERFACE.fullmatch(fields[0]) and fields[0] != "lo":
                defaults.append((int(fields[6]), fields[0]))
    if defaults:
        return min(defaults)[1]
    raise ValueError("No default IPv4 route. Configure a physical interface in the app options.")


def report_peers(day, period, source="", page=1):
    try:
        # A root-owned, non-writable directory and regular database are required.
        raw = read_evidence(None, STATUS, 4096, directory_path=SHARE, owner=0)
        state = json.loads(raw) if raw is not None and len(raw) <= 4096 else {}
        metadata = (SHARE / DATABASE).lstat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
            raise PermissionError("Untrusted peer database")
        if raw is None:
            raise FileNotFoundError
        data = NativeTrafficHistory(SHARE / DATABASE, "peer").report(day, period, source, page)
        stamp = state.get("checked_at")
        data["collector_active"] = type(stamp) in (float, int) and 0 <= time.time()-stamp <= 150
        return data
    except (OSError, ValueError, AttributeError, RecursionError):
        return {**report(None, day, period, "peer"), "native_peer": True, "collector_active": False}


def collect(interface):
    os.umask(0o022)
    SHARE.mkdir(mode=0o755, exist_ok=True)
    metadata = SHARE.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
        raise PermissionError("Untrusted peer evidence directory")
    path = SHARE / DATABASE
    try:
        metadata = path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & 0o022:
            raise PermissionError("Untrusted peer database")
    except FileNotFoundError:
        pass
    history = NativeTrafficHistory(path, "peer")
    totals = {}
    next_write = time.monotonic()
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETH_P_ALL)) as listener:
        listener.bind((interface, ETH_P_ALL))
        listener.settimeout(1)
        while True:
            if time.monotonic() >= next_write:
                try:
                    history.record_deltas(totals)
                    totals.clear()
                    publish_owned(SHARE / STATUS, {"checked_at": time.time()})
                except (OSError, sqlite3.Error):
                    print("Could not write live IP counters.", flush=True)
                next_write = time.monotonic() + 30
            try:
                frame, address = listener.recvfrom(96)
            except TimeoutError:
                continue
            direction = address[2]
            if direction not in (0, OUTGOING):
                continue
            counter = packet_counter(frame, direction)
            if counter is None:
                continue
            peer, length = counter
            key = datetime.now().astimezone().strftime("%Y-%m-%dT%H"), peer
            if key not in totals and len(totals) >= MAX_PEERS:
                continue
            totals.setdefault(key, [0, 0])[int(direction == OUTGOING)] += length


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interface", default="auto")
    args = parser.parse_args()
    configured = args.interface
    options = Path("/data/options.json")
    if configured == "auto" and options.is_file():
        with options.open("rb") as stream:
            data = json.loads(stream.read(4097))
        configured = data.get("interface", "auto")
    if not isinstance(configured, str):
        raise SystemExit("Invalid configured interface")
    Thread(target=collect_apps, daemon=True).start()
    while True:
        try:
            collect(select_interface(configured))
        except (OSError, ValueError) as error:
            print(f"Cannot start IP measurement: {error}", flush=True)
            time.sleep(30)


if __name__ == "__main__":
    main()
