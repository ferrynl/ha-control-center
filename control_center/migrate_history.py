"""Import supported legacy measurements from offline copies into a new database."""
import argparse
from contextlib import closing
from datetime import datetime
import json
import os
import re
from pathlib import Path
import shutil
import sqlite3
import tempfile
from time import monotonic

from .destination_migration import copy_destinations
from .health_migration import copy_health
from .extra_migration import copy_extra
from .security_migration import copy_security

MAX_SOURCE_BYTES = 1024 * 1024 * 1024
MAX_EXPORT_BYTES = 16 * 1024 * 1024
MAX_TRAFFIC_ROWS = 1_000_000
MAX_PERFORMANCE_ROWS = 2160
FORMAT_VERSION = 1
TRAFFIC_COLUMNS = ("hour", "kind", "source", "label", "rx", "tx")


def source_file(path, limit):
    path = Path(path).absolute()
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Source must be a regular backup file within the size limit.")
    return path


def validate_traffic(row):
    hour, kind, source, label, rx, tx = row
    if not isinstance(hour, str) or len(hour) != 13:
        raise ValueError("Invalid local traffic hour in HA Bandwidth backup.")
    try:
        normalized = datetime.strptime(hour, "%Y-%m-%dT%H").isoformat(timespec="hours")
    except ValueError:
        raise ValueError("Invalid local traffic hour in HA Bandwidth backup.") from None
    if normalized != hour:
        raise ValueError("Invalid local traffic hour in HA Bandwidth backup.")
    text_fields = ((kind, 32), (source, 250), (label, 250))
    if any(not isinstance(value, str) or len(value) > limit for value, limit in text_fields):
        raise ValueError("Invalid traffic identifier in HA Bandwidth backup.")
    if any(type(value) is not int or value < 0 for value in (rx, tx)):
        raise ValueError("Invalid byte counts in HA Bandwidth backup.")
    return row


def traffic_rows(path):
    if any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("Use a standalone HA Bandwidth backup without SQLite sidecar files.")

    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as source:
        source.execute("PRAGMA trusted_schema = OFF")
        source.execute("PRAGMA query_only = ON")
        deadline = monotonic() + 120
        source.set_progress_handler(lambda: monotonic() >= deadline, 1000)
        metadata = source.execute(
            "SELECT type FROM pragma_table_list WHERE schema = 'main' AND name = 'traffic'"
        ).fetchone()
        columns = source.execute("PRAGMA main.table_xinfo(traffic)").fetchall()
        if metadata != ("table",) or tuple(row[1] for row in columns) != TRAFFIC_COLUMNS or any(row[6] for row in columns):
            raise ValueError("Unsupported HA Bandwidth traffic schema.")
        if source.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
            raise ValueError("HA Bandwidth backup failed the SQLite integrity check.")

        for number, row in enumerate(source.execute("SELECT hour, kind, source, label, rx, tx FROM traffic"), 1):
            if number > MAX_TRAFFIC_ROWS:
                raise ValueError("HA Bandwidth backup exceeds the traffic row limit.")
            yield validate_traffic(row)


def bandwidth_coverage(path, imported):
    """Report source tables without reading the data in unsupported tables."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        names = {
            name for (name,) in db.execute(
                "SELECT name FROM pragma_table_list WHERE schema='main' "
                "AND type IN ('table', 'virtual') AND name NOT GLOB 'sqlite_*'"
            )
        }
    unknown = names - imported.keys()
    return {
        "imported_tables": imported,
        "unsupported_table_count": len(unknown),
        "unsupported_tables": sorted(name for name in unknown if re.fullmatch(r"[A-Za-z0-9_]{1,80}", name))[:50],
    }


def performance_rows(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_EXPORT_BYTES + 1)
    if len(raw) > MAX_EXPORT_BYTES:
        raise ValueError("Security Center export exceeds the size limit.")
    export = json.loads(raw)
    if not isinstance(export, dict) or type(export.get("schema_version")) is not int or export["schema_version"] != 3:
        raise ValueError("Expected a Security Center Pro schema 3 diagnostics export.")
    history = export.get("history")
    if not isinstance(history, list) or len(history) > MAX_PERFORMANCE_ROWS:
        raise ValueError("Unsupported Security Center performance history.")

    samples = {}
    for entry in history:
        if not isinstance(entry, dict):
            raise ValueError("Invalid Security Center performance sample.")
        stamp = entry.get("sampled_at")
        if type(stamp) not in (int, float) or not 0 < stamp <= 253402300799:
            raise ValueError("Invalid Security Center sample timestamp.")
        values = tuple(entry.get(key) for key in ("cpu", "ram", "swap"))
        if any(value is not None and (type(value) not in (int, float) or not 0 <= value <= 100) for value in values):
            raise ValueError("Invalid Security Center performance percentage.")
        if stamp in samples and samples[stamp] != values:
            raise ValueError("Conflicting Security Center samples share a timestamp.")
        samples[stamp] = values
    return [(stamp, *values) for stamp, values in sorted(samples.items())]


def migrate(output, bandwidth=None, security=None):
    if bandwidth is None and security is None:
        raise ValueError("Provide at least one supported source backup.")
    output = Path(output).absolute()
    if output.exists():
        raise FileExistsError("Choose a new migration database filename.")
    inputs = []
    if bandwidth is not None:
        bandwidth = source_file(bandwidth, MAX_SOURCE_BYTES)
        inputs.append(bandwidth)
    if security is not None:
        security = source_file(security, MAX_EXPORT_BYTES)
        inputs.append(security)
    reserve = 16 * 1024 * 1024 + sum(path.stat().st_size * 2 for path in inputs)
    if shutil.disk_usage(output.parent).free < reserve:
        raise ValueError("Insufficient free disk space for the migration.")

    with tempfile.TemporaryDirectory(prefix=".history-import-", dir=output.parent) as directory:
        staged = Path(directory) / "measurements.sqlite3"
        with closing(sqlite3.connect(staged)) as target, target:
            target.execute(f"PRAGMA user_version = {FORMAT_VERSION}")
            target.execute("""
                CREATE TABLE bandwidth_traffic (
                    hour TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL,
                    label TEXT NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
                    PRIMARY KEY (hour, kind, source)
                ) WITHOUT ROWID
            """)
            target.execute("""
                CREATE TABLE security_performance (
                    sampled_at REAL PRIMARY KEY NOT NULL, cpu REAL, ram REAL, swap REAL
                ) WITHOUT ROWID
            """)
            traffic_totals = [0, 0, 0]
            if bandwidth is not None:
                def checked_rows(rows):
                    for row in rows:
                        traffic_totals[0] += 1
                        traffic_totals[1] += row[4]
                        traffic_totals[2] += row[5]
                        yield row
                with closing(traffic_rows(bandwidth)) as rows:
                    target.executemany("INSERT INTO bandwidth_traffic VALUES (?, ?, ?, ?, ?, ?)", checked_rows(rows))
                actual = [0, 0, 0]
                for rx, tx in target.execute("SELECT rx,tx FROM bandwidth_traffic"):
                    actual[0] += 1
                    actual[1] += rx
                    actual[2] += tx
                if actual != traffic_totals:
                    raise ValueError("Traffic count or byte totals changed during migration.")
            if security is not None:
                target.executemany("INSERT INTO security_performance VALUES (?, ?, ?, ?)", performance_rows(security))
            security_history = copy_security(security,target) if security is not None else None
            destinations = copy_destinations(bandwidth,target) if bandwidth is not None else None
            health = copy_health(bandwidth,target) if bandwidth is not None else {}
            extra = copy_extra(bandwidth,target) if bandwidth is not None else {}
            summary = {
                "format_version": FORMAT_VERSION,
                "traffic_verified": bandwidth is not None,
                "traffic_rx_bytes": traffic_totals[1] if bandwidth is not None else None,
                "traffic_tx_bytes": traffic_totals[2] if bandwidth is not None else None,
                "scope": "Traffic and performance only; other source tables are not imported.",
                "bandwidth_rows": target.execute("SELECT count(*) FROM bandwidth_traffic").fetchone()[0],
                "performance_rows": target.execute("SELECT count(*) FROM security_performance").fetchone()[0],
            }
            if destinations is not None:
                summary["destinations"] = destinations
                summary["scope"] = "Traffic, app destinations and performance only; other source tables are not imported."
            if health:
                summary["health"] = health
                summary["scope"] = "Traffic, available destinations, health and performance only; other source tables are not imported."
            if extra:
                summary["extra"] = extra
                summary["scope"] = "Known bandwidth tables and supported performance history; unknown tables excluded."
            if bandwidth is not None:
                imported = {"traffic": summary["bandwidth_rows"]}
                if destinations is not None:
                    imported["app_destinations"] = destinations["rows"]
                imported.update({name: report["rows"] for name, report in (health | extra).items()})
                summary["bandwidth_coverage"] = bandwidth_coverage(bandwidth, imported)
            if security_history is not None:
                summary["security_history"] = security_history
                summary["scope"] += " Security observations included."
            if target.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                raise ValueError("The new history database failed the SQLite integrity check.")

        summary["source_bytes"] = sum(path.stat().st_size for path in inputs)
        summary["imported_bytes"] = staged.stat().st_size

        # Both paths are on the same filesystem. The destination appears only after
        # validation and commit, and a concurrent import cannot replace it.
        if os.name == "nt":
            staged.rename(output)  # On Windows, rename fails if the destination exists.
        else:
            os.link(staged, output)
    return summary


def preview(directory, bandwidth=None, security=None):
    """Run the same validation and integrity checks in a disposable directory."""
    with tempfile.TemporaryDirectory(prefix=".migration-preview-", dir=directory) as work:
        return migrate(Path(work) / "preview.sqlite3", bandwidth=bandwidth, security=security)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bandwidth", type=Path, help="Standalone HA Bandwidth SQLite backup")
    parser.add_argument("--security", type=Path, help="Security Center Pro schema 3 diagnostics export")
    parser.add_argument("--output", required=True, type=Path, help="New history database in an existing directory")
    parser.add_argument("--dry-run", action="store_true", help="Validate and count supported records without publishing a database")
    args = parser.parse_args()
    try:
        summary = (preview(args.output.parent, args.bandwidth, args.security) if args.dry_run else
                   migrate(args.output, bandwidth=args.bandwidth, security=args.security))
    except (OSError, ValueError, sqlite3.Error, RecursionError) as error:
        parser.exit(1, f"History import failed: {error}\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
