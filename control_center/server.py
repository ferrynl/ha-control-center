"""Administrator ingress-only development shell."""
import logging
import json
import re
import os
import platform
import sqlite3
from datetime import date, datetime, timezone
from urllib.parse import parse_qs
from threading import Event, Thread, Lock
from time import monotonic
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import VERSION
from .app_traffic import AppTraffic
from .native_traffic import NativeTrafficHistory
from .peer_traffic_worker import report_peers, trusted_history, EMBEDDED_SHARE, SHARE, DATABASE
from .ipinfo import IPInfo
from .bandwidth import BandwidthMonitor
from .bandwidth_report import KINDS, PERIODS, report as bandwidth_report
from .imported_history import read_import
from .modules import overview
from .monitor_history import MonitorHistory, RETENTION_SECONDS
from .database_history import DatabaseHistory
from .cve_inventory import correlate, export_csv, read as read_cves, search as search_cves
from .cve_trivy import SEVERITIES
from .local_security_report import export_report
from .scan_control import MAX_COMMAND_BYTES, ask_managed_worker, valid_selection
from .docker_storage import merge as merge_docker
from .docker_snapshot import read_snapshot as read_docker
from .network_bridge import NetworkMonitor
from .network_settings import NetworkSettings
from .dns_monitor import DNSMonitor
from .dns_settings import DNSSettings
from .router_monitor import RouterMonitor
from .wan_history import WanHistory
from .zyxel_monitor import ZyxelMonitor, sample as sample_zyxel
from .zyxel_modem import DirectZyxel, discover_sensors
from .active_preferences import status as preference_status
from .migration_upload import preview_upload
from .migration_store import MigrationStore
from .local_migration import open_source, availability
from .migration_http import empty_request
from .migration_diagnostics import migration_reason
from .settings_migration import preview_settings
from .settings_store import SettingsStore
from .migration_inventory import inventory as migration_inventory, installed_sources, check_selection
from .performance import PerformanceMonitor
from .source_prepare import prepare_route, source_ingress
from .runtime_security import collect as runtime_security
from .source_checks import scan as scan_source
from .smart_snapshot import HAOS_SMART_DIRECTORY, read_snapshot
from .storage_history import StorageHistory
from .storage_inventory import valid_slug
from .storage_monitor import StorageMonitor
from .traffic_diagnostics import diagnostics as traffic_diagnostics

ROOT = Path(__file__).parent
ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}

class Handler(BaseHTTPRequestHandler):
    migration_lock = Lock()
    collector_action_lock = Lock()
    collector_action_at = {}
    database_history = DatabaseHistory('/data/control-center/database-history.sqlite3')
    settings_store = SettingsStore('/data/control-center')
    migration_store = MigrationStore('/data/control-center')
    bandwidth = BandwidthMonitor()
    ipinfo = IPInfo("/data/control-center/ipinfo.sqlite3")
    app_traffic = AppTraffic("/data/control-center/app-traffic-docker.sqlite3")
    previous_app_traffic = Path("/data/control-center/app-traffic.sqlite3")
    network = NetworkMonitor()
    dns_settings = DNSSettings('/data/control-center')
    dns = DNSMonitor(dns_settings)
    connection_settings = {
        "/api/network/router/settings": NetworkSettings("/data/control-center/openwrt.json", "router"),
        "/api/network/modem/settings": NetworkSettings("/data/control-center/modem.json", "modem"),
    }
    wan_history = WanHistory("/data/control-center/wan-history.sqlite3")
    modem_history = NativeTrafficHistory("/data/control-center/modem-wan-history.sqlite3", "modem")
    device_traffic = NativeTrafficHistory("/data/control-center/router-device-traffic.sqlite3", "device")
    router = RouterMonitor(connection_settings["/api/network/router/settings"], wan_history, device_traffic)
    zyxel = ZyxelMonitor(connection_settings["/api/network/modem/settings"], modem_history)
    performance = PerformanceMonitor()
    storage = StorageMonitor(StorageHistory(os.environ.get(
        "CONTROL_CENTER_HISTORY_PATH", "/data/storage-history.sqlite3"
    )), database_history=database_history)

    def do_POST(self):
        if self.client_address[0] != "172.30.32.2":
            self.send_error(403)
            return
        if self.path == "/api/network/collector-action":
            self.close_connection = True
            action = self.headers.get("X-CC-Network")
            if action not in ("discover-sensors", "refresh") or not empty_request(self):
                self.send_error(400, "Invalid collector action")
                return
            with self.collector_action_lock:
                now = monotonic()
                previous = self.collector_action_at.get(action)
                if previous is not None and now - previous < 60:
                    self.send_error(429, "Collector action rate limited")
                    return
                self.collector_action_at[action] = now
            if action == "discover-sensors":
                result = discover_sensors()
                code = 200
            else:
                # The existing single collector threads perform the work, not
                # a second concurrent collector or a direct database write.
                self.router.refresh.set()
                self.zyxel.refresh.set()
                result = {"status": "requested", "sources": ["OpenWrt", "Zyxel"]}
                code = 202
            body = self.encode_json(result)
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/ipinfo/settings":
            self.close_connection = True
            try:
                lengths = self.headers.get_all("Content-Length", [])
                if (self.headers.get("X-CC-IPInfo") != "save"
                        or self.headers.get("Content-Type") != "application/json"
                        or self.headers.get("Transfer-Encoding") or len(lengths) != 1):
                    raise ValueError
                length = int(lengths[0])
                if not 0 < length <= 1024:
                    raise ValueError
                self.connection.settimeout(5)
                raw = self.rfile.read(length)
                data = json.loads(raw)
                if len(raw) != length or not isinstance(data, dict) or set(data) != {"token"}:
                    raise ValueError
                self.ipinfo.save_token(data["token"])
            except (OSError, ValueError, sqlite3.Error, RecursionError):
                self.send_error(400, "Invalid IPinfo settings")
                return
            body = self.encode_json({"configured": True})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/security/scan":
            action = self.headers.get("X-CC-Scan")
            apps = None
            self.close_connection = True
            try:
                if action == "select":
                    lengths = self.headers.get_all("Content-Length", [])
                    if (len(lengths) != 1 or self.headers.get("Transfer-Encoding")
                            or self.headers.get("Content-Type") != "application/json"):
                        raise ValueError
                    length = int(lengths[0])
                    if not 0 < length < MAX_COMMAND_BYTES - 8:
                        raise ValueError
                    self.connection.settimeout(5)
                    raw = self.rfile.read(length)
                    apps = json.loads(raw)
                    if len(raw) != length or not valid_selection(apps):
                        raise ValueError
                elif action not in ("stop", "clear") or not empty_request(self):
                    raise ValueError
            except (OSError, ValueError, RecursionError):
                self.send_error(400, "Invalid scan request")
                return
            result = ask_managed_worker(action, apps)
            status = 202 if result.get("accepted") else (503 if result["state"] == "unavailable" else 409)
            body = self.encode_json(result)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in self.connection_settings:
            self.close_connection = True
            try:
                action = self.headers.get("X-CC-Network")
                modem_settings = self.path == "/api/network/modem/settings"
                lengths = self.headers.get_all("Content-Length", [])
                if ((action != "save" and not (modem_settings and action == "test"))
                        or self.headers.get("Content-Type") != "application/json"
                        or self.headers.get("Transfer-Encoding") or len(lengths) != 1):
                    raise ValueError
                length = int(lengths[0])
                if not 0 < length <= 4096:
                    raise ValueError
                self.connection.settimeout(10)
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError
                store = self.connection_settings[self.path]
                data = json.loads(raw)
                if action == "test":
                    try:
                        client = DirectZyxel(store.test_config(data))
                    except ValueError:
                        saved = {"status": "invalid_configuration", "interfaces": [],
                                 "reason": "Controleer het lokale HTTPS-adres en de inloggegevens."}
                    else:
                        saved = sample_zyxel(client, diagnostics=False)
                else:
                    saved = store.save(data)
                if action == "save" and modem_settings:
                    self.zyxel.refresh.set()
                elif action == "save":
                    self.router.refresh.set()
            except (OSError, ValueError, RecursionError):
                self.send_error(400, "Invalid network settings")
                return
            body = self.encode_json(saved)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/network/dns/settings":
            if self.headers.get("X-CC-Migration")!="dns-save" or self.headers.get("Content-Type")!="application/octet-stream" or self.headers.get("Transfer-Encoding"):
                self.send_error(400)
                return
            if not self.migration_lock.acquire(blocking=False):
                self.send_error(409)
                return
            try:
                self.connection.settimeout(10)
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=4096:raise ValueError()
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError()
                body=self.encode_json(self.dns_settings.save(json.loads(raw)))
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Cache-Control","no-store")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError,ValueError,RecursionError):self.send_error(400,"Invalid DNS settings")
            finally:self.migration_lock.release()
            return
        if self.path in ("/api/migration/source/check","/api/migration/source/prepare"):
            preparing=self.path.endswith("/prepare")
            if self.headers.get("X-CC-Migration") != ("source-prepare" if preparing else "source-check") or self.headers.get("Content-Type") != "application/json" or self.headers.get("Transfer-Encoding"):
                self.send_error(400)
                return
            try:
                self.connection.settimeout(10)
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=1024:
                    raise ValueError("Invalid body length")
                raw=self.rfile.read(length)
                if len(raw)!=length:
                    raise ValueError("Incomplete body")
                request=json.loads(raw)
                if not isinstance(request,dict) or set(request)!={"source","mode","slug"}:
                    raise ValueError("Invalid selection")
                result=(prepare_route if preparing else check_selection)(request["source"],request["mode"],request["slug"])
                body=self.encode_json(result)
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError,ValueError,TypeError,RecursionError):
                self.send_error(400,"Invalid source selection")
            return
        if self.path in ("/api/migration/settings/preview", "/api/migration/settings/save", "/api/migration/settings/local-preview"):
            action = self.path.rsplit("/",1)[1]
            if self.headers.get("X-CC-Migration") != "settings-"+action or self.headers.get("Content-Type") != "application/octet-stream" or self.headers.get("Transfer-Encoding"):
                self.send_error(400)
                return
            if not self.migration_lock.acquire(blocking=False):
                self.send_error(409)
                return
            try:
                self.connection.settimeout(15)
                length=int(self.headers.get("Content-Length","0"))
                if action=="local-preview":
                    if length not in (8,9):
                        raise ValueError("Invalid source length")
                    raw=self.rfile.read(length)
                    if raw not in (b"bandwidth",b"security"):
                        raise ValueError("Invalid source")
                    with open_source(raw.decode()+"-settings") as (stream,size):
                        result=preview_settings(stream,size)
                elif action=="preview":
                    result=preview_settings(self.rfile,length)
                else:
                    if not 0<length<=65536:
                        raise ValueError("Invalid length")
                    raw=self.rfile.read(length)
                    if len(raw)!=length:
                        raise ValueError("Incomplete body")
                    result=self.settings_store.save(json.loads(raw))
                body=self.encode_json(result)
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Cache-Control","no-store")
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError,ValueError,RecursionError):
                self.send_error(400,"Settings preview failed")
            finally:
                self.migration_lock.release()
            return
        parts=self.path.split("/")
        if len(parts)!=5 or parts[:3]!=["","api","migration"] or parts[3] not in ("preview","import","rollback","restore","local-preview","local-import") or parts[4] not in ("bandwidth","security"):

            self.send_error(404)
            return
        action, source = parts[3:]
        if self.headers.get("X-CC-Migration") != action or self.headers.get("Content-Type") != "application/octet-stream":
            self.close_connection = True
            self.send_error(400,"Invalid migration headers")
            return
        if action in ("local-preview","local-import","rollback","restore"):
            if not empty_request(self):
                self.close_connection = True
                self.send_error(400,"Invalid empty migration body")
                return
        elif self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            self.send_error(400,"Invalid upload framing")
            return
        if not self.migration_lock.acquire(blocking=False):
            self.send_error(409)
            return
        try:
            self.connection.settimeout(15)
            length=int(self.headers.get("Content-Length","0"))
            if action in ("local-preview","local-import"):
                if length != 0:
                    raise ValueError("Unexpected body")
                digest=self.headers.get("X-CC-Snapshot-SHA256", "")
                if action=="local-import" and not re.fullmatch(r"[a-f0-9]{64}",digest):
                    raise ValueError("Preview digest required")
                with open_source(source) as (stream, size):
                    result = (self.migration_store.preview_local(stream,size,source) if action=="local-preview" else
                              self.migration_store.import_local(stream,size,source,digest))
            elif action=="preview":
                result=preview_upload(self.rfile,length,source,"/data/control-center")
            elif action=="import":
                digest = self.headers.get("X-CC-Snapshot-SHA256", "")
                if not re.fullmatch(r"[a-f0-9]{64}", digest):
                    raise ValueError("Preview digest required")
                result=self.migration_store.import_upload(self.rfile,length,source,digest)
            else:
                if length!=0:
                    raise ValueError("Unexpected body")
                self.migration_store.toggle(source,restore=action=="restore")
                result={"status":"ok"}
            result["imports"]=self.migration_store.status()
            body=self.encode_json(result)
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (OSError,ValueError,sqlite3.Error,RecursionError) as error:
            reason = migration_reason(error)
            print("Migration operation failed:", action, source, type(error).__name__, reason, flush=True)
            body = self.encode_json({"error": reason})
            self.send_response(400)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        finally:
            self.migration_lock.release()

    def do_GET(self):
        if self.client_address[0] != "172.30.32.2":
            self.send_error(403)
            return
        path = self.path.partition("?")[0]
        if path == "/api/overview":
            modules = overview()
            for module in modules:
                if module["key"] == "storage":
                    module["status"] = self.storage.snapshot["status"]
                elif module["key"] == "network":
                    module["status"] = self.network.snapshot["status"]
                elif module["key"] == "bandwidth":
                    module["status"] = self.bandwidth.snapshot["status"]
                elif module["key"] == "performance":
                    module["status"] = self.performance.snapshot["status"]
                elif module["key"] == "security":
                    module["status"] = "partial"
                elif module["key"] in ("health", "incidents"):
                    module["status"] = "partial"
                elif module["key"] == "backups":
                    module["status"] = self.storage.backups["status"]
            body = self.encode_json({"version": VERSION, "modules": modules})
            kind = "application/json"
        elif path == "/api/incidents":
            body = self.encode_json({
                "entries": self.monitor_history.current(),
                "history": self.monitor_history.read("incident:*", RETENTION_SECONDS, 200),
                "scope": "Collector status and sanitized diagnostic changes only",
                "bandwidth_import_active": self.migration_store.status()["bandwidth"]["active"],
            })
            kind = "application/json"
        elif path == "/api/network/health-history":
            body = self.encode_json(self.monitor_history.read("health:*", 86400, 864))
            kind = "application/json"
        elif path == "/api/performance/history":
            history = self.monitor_history.read("performance", 3600, 720)
            persisted = history["samples"]
            recent = self.performance.history.read()
            samples = {row["checked_at"]: row for row in (*persisted, *recent)}
            history["samples"] = sorted(samples.values(), key=lambda row: row["checked_at"])[-720:]
            body = self.encode_json(history)
            kind = "application/json"
        elif path == "/api/performance":
            body = self.encode_json(self.performance.snapshot)
            kind = "application/json"
        elif path == "/api/security/source-check":
            body = self.encode_json(scan_source(ROOT))
            kind = "application/json"
        elif path == "/api/security/scan":
            body = self.encode_json(ask_managed_worker())
            kind = "application/json"
        elif path in ("/api/security/findings", "/api/security/findings.csv"):
            try:
                params = parse_qs(self.path.partition("?")[2], max_num_fields=261)
                query = params.get("q", [""])[0]
                severity = params.get("severity", [""])[0]
                apps = params.get("app", [])
                fix = params.get("fix", [""])[0]
                page = int(params.get("page", ["1"])[0])
                sort = params.get("sort", ["severity"])[0]
                if (len(query) > 160 or severity not in ("", *SEVERITIES) or
                        len(apps) > 256 or any(not valid_slug(app) for app in apps) or
                        fix not in ("", "available", "missing") or
                        not 1 <= page <= 100000 or sort not in ("severity", "advisory", "app", "package")):
                    raise ValueError
            except ValueError:
                self.send_error(400, "Invalid vulnerability search parameters")
                return
            scan = correlate(read_cves(os.environ.get("CC_CVE_SNAPSHOT"), details=True),
                             read_docker(os.environ.get("CC_DOCKER_SNAPSHOT")))
            if path.endswith(".csv"):
                body = export_csv(scan, query, severity, apps, fix, sort)
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="control-center-kwetsbaarheden.csv"')
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = self.encode_json(search_cves(scan, query, severity, fix=fix, page=page, sort=sort, apps=apps))
            kind = "application/json"
        elif path == "/api/security/cves":
            body = self.encode_json(correlate(
                read_cves(os.environ.get("CC_CVE_SNAPSHOT")), read_docker(os.environ.get("CC_DOCKER_SNAPSHOT"))
            ))
            kind = "application/json"
        elif path == "/api/security/report.json":
            scan = correlate(
                read_cves(os.environ.get("CC_CVE_SNAPSHOT"), details=True),
                read_docker(os.environ.get("CC_DOCKER_SNAPSHOT")),
            )
            body = self.encode_json(export_report(
                scan, version=VERSION, generated_at=datetime.now(timezone.utc).isoformat(),
                host_architecture=platform.machine(),
            ))
            kind = "application/json"
        elif path == "/api/security/diagnostics.json":
            runtime = runtime_security()
            scan = correlate(
                read_cves(os.environ.get("CC_CVE_SNAPSHOT")),
                read_docker(os.environ.get("CC_DOCKER_SNAPSHOT")),
            )
            matched = [row for row in scan["apps"]
                       if row.get("running_identity") == "matched" and row.get("counts") is not None]
            body = self.encode_json({
                "schema_version": 1,
                "control_center_version": VERSION,
                "runtime": runtime,
                "scan_coverage": {
                    "status": scan["status"],
                    "snapshot_at": scan.get("sampled_at"),
                    "worker_version": scan.get("worker_version"),
                    "apps_in_inventory": len(scan["apps"]),
                    "apps_with_matched_evidence": len(matched),
                    "apps_with_package_inventory": sum(bool(row.get("packages")) for row in matched),
                    "matched_findings_by_severity": {
                        key: sum(row["counts"][key] for row in matched) for key in SEVERITIES
                    } if matched else None,
                },
            })
            kind = "application/json"
        elif path == "/api/security":
            body = self.encode_json(runtime_security())
            kind = "application/json"
        elif path == "/api/migration/sources":
            body = self.encode_json(installed_sources())
            kind = "application/json"
        elif path == "/api/migration/settings":
            body = self.encode_json(self.settings_store.read())
            kind = "application/json"
        elif path == "/api/migration":
            body = self.encode_json({**migration_inventory(), "imports":self.migration_store.status(), "local_sources":availability()})
            kind = "application/json"
        elif path == "/api/imported-history":
            body = self.encode_json(self.migration_store.read() if not os.environ.get("CONTROL_CENTER_IMPORTED_HISTORY_PATH") else read_import(os.environ["CONTROL_CENTER_IMPORTED_HISTORY_PATH"]))
            kind = "application/json"
        elif path == "/api/network/dns/settings":
            body = self.encode_json(self.dns_settings.public())
            kind = "application/json"
        elif path in self.connection_settings:
            try:
                body = self.encode_json(self.connection_settings[path].public())
            except (OSError, ValueError, RecursionError):
                self.send_error(503, "Network settings unavailable")
                return
            kind = "application/json"
        elif path == "/api/network/zyxel":
            body = self.encode_json(self.zyxel.snapshot)
            kind = "application/json"
        elif path == "/api/network/router":
            body = self.encode_json(self.router.snapshot)
            kind = "application/json"
        elif path == "/api/network/dns":
            body = self.encode_json(self.dns.snapshot)
            kind = "application/json"
        elif path == "/api/network":
            body = self.encode_json({**self.network.snapshot,"preferences":preference_status(self.settings_store.read()["settings"])})
            kind = "application/json"
        elif path == "/api/bandwidth/diagnostics.json":
            database = os.environ.get("CONTROL_CENTER_IMPORTED_HISTORY_PATH") or self.migration_store.path("bandwidth")
            host = trusted_history(EMBEDDED_SHARE, "host.sqlite3") or trusted_history(SHARE, "host.sqlite3")
            peer = trusted_history(EMBEDDED_SHARE, DATABASE) or trusted_history(SHARE, DATABASE)
            evidence = traffic_diagnostics([
                ("Imported server", database, "host", True),
                ("Imported apps", database, "app", True),
                ("Previous apps", self.previous_app_traffic, "app", True),
                ("Server", host, "host", False),
                ("IP addresses", peer, "peer", False),
                ("Docker apps", self.app_traffic.path, "app", False),
                ("OpenWrt devices", self.device_traffic.path, "device", False),
                ("OpenWrt WAN", self.wan_history.path, "openwrt", False),
                ("Modem WAN", self.modem_history.path, "modem", False),
            ])
            evidence["wan_persistence"] = self.router.snapshot.get("persistence")
            evidence["modem_persistence"] = self.zyxel.snapshot.get("persistence")
            evidence["collectors"] = self.monitor_history.current()
            body = self.encode_json(evidence)
            kind = "application/json"
        elif path == "/api/bandwidth/source":
            try:
                source = source_ingress("bandwidth", "auto", "")
            except ValueError:
                source = {"status": "unavailable", "reason": "legacy_ingress_unavailable", "path": None}
            else:
                source = {**source, "status": "available"}
            body = self.encode_json(source)
            kind = "application/json"
        elif path == "/api/ipinfo":
            try:
                query = parse_qs(self.path.partition("?")[2], max_num_fields=1)
                database = os.environ.get("CONTROL_CENTER_IMPORTED_HISTORY_PATH") or self.migration_store.path("bandwidth")
                result = self.ipinfo.lookup(query.get("ip", [""])[0], self.ipinfo.token(), database)
            except ValueError as error:
                result = {"error": str(error)}
            except (OSError, sqlite3.Error):
                result = {"error": "IPinfo-opslag niet beschikbaar."}
            body = self.encode_json(result)
            kind = "application/json"
        elif path == "/api/bandwidth/report":
            try:
                query = parse_qs(self.path.partition("?")[2], max_num_fields=6)
                period = query.get("period", ["day"])[0]
                view = query.get("kind", ["host"])[0]
                source = query.get("source", [""])[0]
                day = date.fromisoformat(query["date"][0])
                page = int(query.get("page", ["1"])[0])
                if period not in PERIODS or view not in (*KINDS, "wan") or len(source) > 250 or not 1 <= page <= 100_000:
                    raise ValueError
                database = os.environ.get("CONTROL_CENTER_IMPORTED_HISTORY_PATH") or self.migration_store.path("bandwidth")
                source_mode = query.get("mode", ["auto"])[0]
                if source_mode not in ("import", "native", "auto", "unverified") or source_mode == "native" and view not in ("app", "peer", "device"):
                    raise ValueError
                if source_mode == "unverified":
                    if view != "app":
                        raise ValueError
                    result = bandwidth_report(self.previous_app_traffic, day, period, "app", source, page)
                    result["unverified"] = True
                elif source_mode == "auto":
                    host = trusted_history(EMBEDDED_SHARE, "host.sqlite3") or trusted_history(SHARE, "host.sqlite3")
                    peer = trusted_history(EMBEDDED_SHARE, DATABASE) or trusted_history(SHARE, DATABASE)
                    overlays = [(host, "host"), (peer, "peer_host"), (peer, "peer"), (self.previous_app_traffic, "previous_app"),
                                (self.app_traffic.path, "app"),
                                (self.device_traffic.path, "device"), (self.wan_history.path, "openwrt"),
                                (self.modem_history.path, "modem")]
                    result = bandwidth_report(database, day, period, "openwrt" if view == "wan" else view,
                                              source, page, overlays=overlays)
                    if view == "app":
                        result["collector"] = self.app_traffic.collector
                        # Context only: app counters include internal traffic and
                        # cannot be subtracted from host traffic or assigned to an app.
                        host_report = bandwidth_report(database, day, period, "host", overlays=overlays)
                        if host_report.get("buckets"):
                            result["server_context"] = {
                                "rx": sum(row["rx"] for row in host_report["buckets"]),
                                "tx": sum(row["tx"] for row in host_report["buckets"]),
                                "estimated_hours": host_report.get("estimated_host_hours", 0),
                            }
                    if view == "wan":
                        result["native_wan"] = True
                        result["collector_active"] = self.router.snapshot["status"] == "reported"
                elif source_mode == "native":
                    if view == "peer":
                        result = report_peers(day, period, source, page)
                    elif view == "device":
                        result = self.device_traffic.report(day, period, source, page)
                        result["collector_active"] = self.router.device_status == "reported"
                    else:
                        result = self.app_traffic.report(day, period, source, page)
                elif view == "wan":
                    result = bandwidth_report(database, day, period, "openwrt", source, page)
                else:
                    result = bandwidth_report(database, day, period, view, source, page)

            except (KeyError, ValueError, OverflowError):
                self.send_error(400, "Invalid bandwidth report selection")
                return
            hints = self.router.hosts
            for row in (result.get("rows", []) if view == "peer" else []) + result.get("destinations", []):
                address = row.get("ip", row.get("source"))
                if address in hints:
                    row["router_host"] = hints[address]
            body = self.encode_json(self.ipinfo.decorate(result, database, peer=view == "peer"))
            kind = "application/json"
        elif path == "/api/bandwidth":
            body = self.encode_json(self.bandwidth.snapshot)
            kind = "application/json"
        elif path == "/api/backups":
            body = self.encode_json(self.storage.backups)
            kind = "application/json"
        elif path == "/api/storage/smart":
            body = self.encode_json(read_snapshot(
                os.environ.get("CONTROL_CENTER_SMART_SNAPSHOT") or None,
                managed_directory=HAOS_SMART_DIRECTORY,
            ))
            kind = "application/json"
        elif path == "/api/storage":
            body = self.encode_json(merge_docker(self.storage.snapshot,read_docker(os.environ.get('CC_DOCKER_SNAPSHOT'))))
            kind = "application/json"
        elif path.startswith("/api/storage/history/"):
            slug = path.removeprefix("/api/storage/history/")
            if not valid_slug(slug):
                self.send_error(404)
                return
            try:
                daily = self.storage.history.daily(slug, datetime.now(timezone.utc))
            except (OSError, sqlite3.Error):
                self.send_error(503)
                return
            try:
                database = self.database_history.read(slug, datetime.now(timezone.utc).date())
            except (OSError, sqlite3.Error):
                database = {"daily": [], "growth": {}}
            body = self.encode_json({"daily": daily, "database": database})
            kind = "application/json"
        elif self.path in ASSETS:
            filename, kind = ASSETS[self.path]
            body = (ROOT / filename).read_bytes()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        if path == "/api/security/diagnostics.json":
            self.send_header("Content-Disposition", 'attachment; filename="control-center-security-diagnostics.json"')
        elif path == "/api/security/report.json":
            self.send_header("Content-Disposition", 'attachment; filename="control-center-local-cve-report.json"')
        elif path == "/api/bandwidth/diagnostics.json":
            self.send_header("Content-Disposition", 'attachment; filename="control-center-traffic-diagnostics.json"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def encode_json(payload):
        return json.dumps(payload).encode()


Handler.monitor_history = MonitorHistory(
    Path(os.environ.get("CONTROL_CENTER_HISTORY_PATH", "/data/control-center/storage-history.sqlite3"))
    .with_name("monitor-history.sqlite3"),
    {
        "Bandwidth": lambda: Handler.bandwidth.snapshot,
        "App traffic": lambda: Handler.app_traffic.collector,
        "Network": lambda: Handler.network.snapshot,
        "NextDNS": lambda: Handler.dns.snapshot,
        "OpenWrt": lambda: Handler.router.snapshot,
        "Zyxel": lambda: Handler.zyxel.snapshot,
        "Performance": lambda: Handler.performance.snapshot,
        "Storage": lambda: Handler.storage.snapshot,
        "Backups": lambda: Handler.storage.backups,
    },
)


if __name__ == "__main__":
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("control_center.router_monitor").setLevel(logging.INFO)
    stop = Event()
    collectors = [
        Thread(target=monitor.run, args=(stop,), daemon=True)
        for monitor in (Handler.storage, Handler.bandwidth, Handler.app_traffic, Handler.performance, Handler.network, Handler.dns, Handler.router, Handler.zyxel, Handler.monitor_history)
    ]
    with ThreadingHTTPServer(("0.0.0.0", 8099), Handler) as server:
        for collector in collectors:
            collector.start()
        try:
            server.serve_forever()
        finally:
            stop.set()
            Handler.zyxel.refresh.set()
            Handler.router.refresh.set()
            for collector in collectors:
                collector.join(12)

