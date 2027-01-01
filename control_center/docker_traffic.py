"""Publish bounded app network counters from the local Docker API."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
from pathlib import Path
import re
import time

from .docker_worker import DockerConnection, app_slug
from .evidence_io import publish_owned, read_evidence
from .storage import size

DIRECTORY = Path("/share/control-center-app-traffic")
EMBEDDED_DIRECTORY = Path("/data/control-center-live/apps")
SNAPSHOT = "counters.json"
LIMIT = 1048576
CONTAINERS = "/containers/json"
SOURCE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")
CONTAINER_ID = re.compile(r"[0-9a-f]{64}")
DOCKER_ERRORS = (OSError, ValueError, http.client.HTTPException, RecursionError)


class DockerHTTPError(OSError):
    def __init__(self, status):
        super().__init__("Docker traffic request failed")
        self.status = status


def error_reason(error):
    # Fixed categories only: never disclose a socket path, response body or credentials.
    if isinstance(error, DockerHTTPError):
        return "docker_http_" + str(error.status)
    if isinstance(error, FileNotFoundError):
        return "socket_missing"
    if isinstance(error, PermissionError):
        return "socket_permission_denied"
    if isinstance(error, TimeoutError):
        return "docker_timeout"
    if isinstance(error, ConnectionError):
        return "docker_connection_failed"
    if isinstance(error, ValueError):
        return "invalid_docker_response"
    return "docker_request_failed"


def docker_get(path):
    if path != CONTAINERS and not re.fullmatch(
        r"/containers/[0-9a-f]{64}/(?:json|stats\?stream=false(?:&one-shot=true)?)", path
    ):
        raise ValueError("Unsupported Docker traffic endpoint")
    connection = DockerConnection()
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status != 200:
            raise DockerHTTPError(response.status)
        raw = response.read(2_097_153)
        if len(raw) > 2_097_152:
            raise ValueError("Docker traffic response exceeds limit")
        return json.loads(raw)
    finally:
        connection.close()


def read_container(container_id, slug, request):
    try:
        path = f"/containers/{container_id}"
        metadata = request(path + "/json")
        if not isinstance(metadata, dict):
            return "unavailable", None
        state = metadata.get("State")
        if not isinstance(state, dict) or state.get("Running") is not True:
            return "unavailable", None
        started = state.get("StartedAt")
        if not isinstance(started, str) or not started or len(started) > 64:
            return "unavailable", None
        config = metadata.get("Config")
        labels = config.get("Labels") if isinstance(config, dict) else None
        label = labels.get("io.hass.name") if isinstance(labels, dict) else None
        try:
            stats = request(path + "/stats?stream=false&one-shot=true")
        except DockerHTTPError as error:
            if error.status not in (400, 404, 422):
                raise
            stats = request(path + "/stats?stream=false")
        networks = stats.get("networks") if isinstance(stats, dict) else None
        if not isinstance(networks, dict) or not networks:
            return "unavailable", None
        rx = tx = 0
        interface_rows = []
        for interface, counters in networks.items():
            if not isinstance(interface, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", interface) or not isinstance(counters, dict):
                return "unavailable", None
            received, sent = size(counters.get("rx_bytes")), size(counters.get("tx_bytes"))
            if received is None or sent is None:
                return "unavailable", None
            rx += received
            tx += sent
            identity = hashlib.sha256(json.dumps([container_id, started, interface]).encode()).hexdigest()
            interface_rows.append([slug, label[:120] if isinstance(label, str) and label.strip() else slug,
                                   received, sent, identity, interface])
        if size(rx) is None or size(tx) is None:
            return "unavailable", None
        generation = hashlib.sha256(
            json.dumps([container_id, started, sorted(networks)]).encode()
        ).hexdigest()
        return "sampled", ([slug, label[:120] if isinstance(label, str) and label.strip() else slug,
                           rx, tx, generation], interface_rows)
    except DOCKER_ERRORS as error:
        return error_reason(error), None


def collect(pool, request=docker_get):
    try:
        containers = request(CONTAINERS)
        if not isinstance(containers, list):
            raise ValueError("Invalid Docker container list")
    except DOCKER_ERRORS as error:
        return {"status": "docker_unavailable", "reason": error_reason(error), "checked_at": time.time()}

    running, shared, jobs = set(), 0, []
    for container in containers[:4096]:
        if not isinstance(container, dict) or container.get("State") != "running":
            continue
        names = container.get("Names")
        slug = app_slug(names)
        if not slug and isinstance(names, list) and names and isinstance(names[0], str):
            name = names[0].lstrip("/")
            slug = name if SOURCE.fullmatch(name) else None
        identifier = container.get("Id")
        if not slug or slug in running or not isinstance(identifier, str) or not CONTAINER_ID.fullmatch(identifier):
            continue
        running.add(slug)
        host = container.get("HostConfig")
        mode = host.get("NetworkMode") if isinstance(host, dict) else None
        if isinstance(mode, str) and (mode in ("host", "none") or mode.startswith("container:")):
            shared += 1
        else:
            jobs.append(pool.submit(read_container, identifier, slug, request))
        if len(running) >= 256:
            break

    results = [job.result() for job in jobs]
    rows = [row[0] for _, row in results if row is not None]
    interfaces = [interface for _, row in results if row is not None for interface in row[1]]
    failures = sorted({status for status, row in results if row is None})
    return {"status": "checked", "failures": failures, "checked_at": time.time(), "rows": rows, "interfaces": interfaces,
            "running": len(running), "shared": shared, "unavailable": len(results) - len(rows)}


def run(directory=DIRECTORY):
    with ThreadPoolExecutor(max_workers=8) as pool:
        previous = None
        while True:
            try:
                data = collect(pool)
                current = (data.get("status"), data.get("reason"), tuple(data.get("failures", [])))
                if current != previous:
                    print("Docker app traffic: " + " / ".join(str(item) for item in current if item), flush=True)
                    previous = current
                publish_owned(directory / SNAPSHOT, data)
            except OSError:
                print("Could not publish Docker app traffic counters.", flush=True)
            except Exception:
                # A malformed response or unexpected worker failure must not
                # terminate the independent Docker collector. The old snapshot
                # expires naturally rather than publishing invented counters.
                print("Docker app traffic collector failed; retrying.", flush=True)
            time.sleep(30)


def read_snapshot(directory):
    try:
        raw = read_evidence(None, SNAPSHOT, LIMIT, directory_path=directory, owner=0)
        if raw is None or len(raw) > LIMIT:
            return None
        data = json.loads(raw)
        stamp = data.get("checked_at") if isinstance(data, dict) else None
        if type(stamp) not in (int, float) or not 0 <= time.time() - stamp <= 150:
            return None
        return data
    except (OSError, ValueError, RecursionError):
        return None

def snapshot():
    embedded = read_snapshot(EMBEDDED_DIRECTORY)
    if embedded and embedded.get("status") == "checked":
        return embedded
    companion = read_snapshot(DIRECTORY)
    if companion and companion.get("status") == "checked":
        return companion
    return embedded or companion
