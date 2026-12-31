"""Read period reports from the active, validated HA Bandwidth import."""
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import ipaddress
import sqlite3
from time import monotonic

from .migrate_history import FORMAT_VERSION

PERIODS = {"day": 13, "week": 10, "month": 10, "year": 7}
KINDS = ("host", "app", "peer", "device", "compare")
PROTOCOLS = {1: "ICMP", 6: "TCP", 17: "UDP", 58: "ICMPv6"}


def bounds(day, period):
    if period == "day":
        return day, day + timedelta(days=1)
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=7)
    if period == "month":
        start = day.replace(day=1)
        return start, (start + timedelta(days=32)).replace(day=1)
    return day.replace(month=1, day=1), date(day.year + 1, 1, 1)


def calendar_coverage(start, stop, observed, today=None):
    """Report dates containing stored rows, not inferred zero-traffic days.

    A row (including a compacted imported day) does not establish full-hour
    coverage. Future dates have not elapsed and are never called missing.
    """
    today = date.today() if today is None else today
    end = min(stop, today + timedelta(days=1))
    elapsed = [(start + timedelta(days=i)).isoformat() for i in range(max(0, (end-start).days))]
    present = set(observed)
    return {"scope": "Dates with stored measurements; not complete hourly coverage",
            "observed_days": sum(day in present for day in elapsed),
            "elapsed_days": len(elapsed),
            "missing_dates": [day for day in elapsed if day not in present]}


def coverage_from_buckets(db, start, stop, period, kind, source, buckets):
    # Day/week/month buckets already identify each observed date. The yearly
    # chart aggregates months, so read the actual distinct dates separately.
    if period == "year":
        try:
            days = [row[0] for row in db.execute(
                "SELECT DISTINCT substr(hour,1,10) FROM report_traffic "
                "WHERE hour>=? AND hour<? AND kind=? AND (?='' OR source=?)",
                (start.isoformat(), stop.isoformat(), kind, source, source),
            )]
        except sqlite3.Error:
            return {"status": "unavailable"}
    else:
        days = [row["bucket"][:10] for row in buckets]
    return calendar_coverage(start, stop, days)


def address_scope(address):
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "Onbekend"
    return "Publiek IP" if ip.is_global and not ip.is_multicast and not ip.is_reserved else "Lokaal / speciaal IP"


def add_ipinfo(db, rows, address_key):
    """Attach the imported ASN cache to the displayed public addresses."""
    addresses = sorted({row[address_key] for row in rows
                        if address_scope(row[address_key]) == "Publiek IP"})
    if not addresses or not db.execute(
        "SELECT 1 FROM sqlite_schema WHERE name='bandwidth_ipinfo_cache' AND type='table'"
    ).fetchone():
        return
    placeholders = ",".join("?" for _ in addresses)
    # The statement uses only generated placeholders. Address values are bound separately.
    # nosemgrep: python.sqlalchemy.security.sqlalchemy-execute-raw-query.sqlalchemy-execute-raw-query
    cached = db.execute(
        f"SELECT ip, asn, as_name, as_domain FROM bandwidth_ipinfo_cache WHERE ip IN ({placeholders})",
        addresses,
    )
    by_ip = {row["ip"]: {key: row[key][:255] for key in ("asn", "as_name", "as_domain")}
             for row in cached}
    for row in rows:
        info = by_ip.get(row[address_key])
        if info and any(info.values()):
            row["ipinfo"] = info


def normalized_traffic(table):
    """Match legacy addon/app names to the canonical Docker app slug."""
    return f"""SELECT hour,kind,CASE WHEN kind='app' AND source GLOB 'addon_*' THEN substr(source,7)
        WHEN kind='app' AND source GLOB 'app_*' THEN substr(source,5) ELSE source END AS source,
        label,rx,tx FROM ({table})"""


def create_combined_view(db, imported, overlays, kind):
    """Read stores without editing them, preferring imported then saved app hours.

    Previous app hours are historical estimates, not verified Docker deltas.
    They fill gaps; an overlapping hour is selected once per canonical app.
    A compacted imported day takes precedence over all hourly rows for that day.
    """
    base = "SELECT hour,kind,source,label,rx,tx FROM main.bandwidth_traffic"
    if not imported:
        base = "SELECT '' hour,'' kind,'' source,'' label,0 rx,0 tx WHERE 0"
    db.execute("CREATE TEMP VIEW legacy_traffic AS " + normalized_traffic(base))
    parts = ["SELECT *, 'imported' AS origin FROM legacy_traffic"]
    earlier_apps = None
    host_hours = None
    # Fixed alias names and SQL fragments only; actual paths are bound.
    for index, (path, native_kind) in enumerate(overlays):
        previous_app = native_kind == "previous_app"
        effective_kind = "app" if previous_app else "host" if native_kind == "peer_host" else native_kind
        if effective_kind != kind and not (kind == "compare" and effective_kind in ("host", "openwrt", "modem")):
            continue
        if not path or not Path(path).is_file():
            continue
        alias = "native_" + str(index)
        try:
            db.execute("ATTACH DATABASE ? AS " + alias,
                       (Path(path).absolute().as_uri() + "?mode=ro",))
            if native_kind == "openwrt":
                table = f"SELECT hour,'openwrt' kind,'wan' source,'OpenWrt WAN' label,rx,tx FROM {alias}.traffic"
                db.execute(f"SELECT 1 FROM {alias}.traffic LIMIT 1").fetchone()
            else:
                if db.execute(f"PRAGMA {alias}.user_version").fetchone() != (FORMAT_VERSION,):
                    continue
                table = f"SELECT hour,kind,source,label,rx,tx FROM {alias}.bandwidth_traffic"
                db.execute(f"SELECT 1 FROM {alias}.bandwidth_traffic LIMIT 1").fetchone()
            if native_kind == "peer_host":
                # Only locally captured IP traffic, never router/WAN or imported peer rows.
                # This is an observed subset of interface traffic, not a byte-exact host counter.
                table = f"""SELECT hour,'host' kind,'observed-ip' source,
                    'Gemeten IP-verkeer (schatting server)' label,SUM(rx) rx,SUM(tx) tx
                    FROM {alias}.bandwidth_traffic WHERE kind='peer' GROUP BY hour"""
            if effective_kind == "app":
                table = normalized_traffic(table + " WHERE kind='app'")
            match_source = " AND l.source=n.source" if effective_kind == "app" else ""
            selected = f"""SELECT n.* FROM ({table}) n WHERE NOT EXISTS (
                SELECT 1 FROM legacy_traffic l WHERE l.kind=n.kind
                AND ((l.hour=n.hour{match_source}) OR (l.hour=substr(n.hour,1,10)||'T00'
                AND substr(n.hour,1,10)<(SELECT substr(MAX(hour),1,10) FROM legacy_traffic WHERE kind=n.kind)
                AND NOT EXISTS (SELECT 1 FROM legacy_traffic d WHERE d.kind=n.kind
                    AND d.hour>l.hour AND d.hour<substr(n.hour,1,10)||'U'))))"""
            if previous_app:
                # The older file holds hourly measurements, including the
                # partial cutover hour. Do not add a second counter to that hour.
                earlier_apps = "previous_app_hours"
                db.execute("CREATE TEMP VIEW previous_app_hours AS " + table)
            elif effective_kind == "app" and earlier_apps:
                selected += """ AND NOT EXISTS (SELECT 1 FROM previous_app_hours p
                    WHERE p.hour=n.hour AND p.kind=n.kind AND p.source=n.source)"""
            if native_kind == "host":
                db.execute("CREATE TEMP VIEW direct_host_hours AS " + selected)
                host_hours = len(parts)
                parts.append("SELECT *, 'native' AS origin FROM direct_host_hours")
                continue
            if native_kind == "peer_host":
                db.execute("CREATE TEMP VIEW observed_host_hours AS " + selected)
                if host_hours is not None:
                    # For the initial (potentially partial) direct hour, prefer the
                    # observed IP hour only when its combined bytes are greater.
                    db.execute("""CREATE TEMP VIEW host_cutover AS
                        SELECT p.hour FROM observed_host_hours p
                        WHERE p.hour=(SELECT MIN(hour) FROM direct_host_hours)
                        AND p.rx+p.tx > (SELECT SUM(h.rx+h.tx) FROM direct_host_hours h WHERE h.hour=p.hour)""")
                    parts[host_hours] += " WHERE hour NOT IN (SELECT hour FROM host_cutover)"
                    selected = """SELECT p.* FROM observed_host_hours p
                        WHERE p.hour IN (SELECT hour FROM host_cutover)
                        OR NOT EXISTS (SELECT 1 FROM direct_host_hours h WHERE h.hour=p.hour)"""
                else:
                    selected = "SELECT * FROM observed_host_hours"
            origin = "previous_app" if previous_app else "observed_ip" if native_kind == "peer_host" else "native"
            parts.append(f"SELECT *, '{origin}' AS origin FROM ({selected})")
        except sqlite3.Error:
            continue
    if not imported and len(parts) == 1:
        return False
    union = " UNION ALL ".join(parts)
    db.execute("CREATE TEMP VIEW report_traffic AS " + union)
    return True


def report(path, day, period, kind, source="", page=1, *, overlays=None):
    start, stop = bounds(day, period)
    result = {
        "status": "unavailable", "start": start.isoformat(),
        "end": (stop - timedelta(days=1)).isoformat(), "buckets": [], "rows": [],
        "first": None, "last": None, "destinations": [], "destinations_status": "unavailable",
    }
    if not path and not overlays:
        return result

    def without_import(reason):
        # Only automatic mode may fall back to the remaining read-only sources.
        # Keep the original file untouched and report explicitly that history is incomplete.
        if overlays is None:
            return {**result, "import_error": reason}
        fallback = report(None, day, period, kind, source, page, overlays=overlays)
        return {**fallback, "import_error": reason}

    begin, end = start.isoformat(), stop.isoformat()
    where = (begin, end, kind)
    try:
        imported = bool(path and Path(path).is_file())
        uri = Path(path).absolute().as_uri() + "?mode=ro" if imported else ":memory:"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            db.execute("PRAGMA trusted_schema = OFF")
            deadline = monotonic() + 3
            db.set_progress_handler(lambda: monotonic() >= deadline, 2000)
            if imported:
                if db.execute("PRAGMA user_version").fetchone() != (FORMAT_VERSION,):
                    return without_import("invalid_format")
                # Validate the expected table/columns before deriving the combined view.
                db.execute("SELECT hour,kind,source,label,rx,tx FROM bandwidth_traffic LIMIT 0")
            if overlays is not None:
                if not create_combined_view(db, imported, overlays, kind):
                    return result
                result["combined"] = True
                result["import_available"] = imported
            elif not imported:
                return result
            else:
                db.execute("CREATE TEMP VIEW report_traffic AS SELECT * FROM main.bandwidth_traffic")
            db.execute("PRAGMA query_only = ON")
            db.row_factory = sqlite3.Row
            metadata = db.execute("""
                SELECT MIN(hour), MAX(hour) FROM report_traffic
                WHERE kind = ? AND (? = '' OR source = ?)
            """, (kind, source, source)).fetchone() if kind != "compare" else db.execute("""
                SELECT MIN(hour), MAX(hour) FROM report_traffic
                WHERE kind IN ('host', 'openwrt', 'modem')
            """).fetchone()
            result["first"], result["last"] = metadata
            if kind in ("host", "compare") and overlays is not None:
                result["estimated_host_hours"] = db.execute("""
                    SELECT COUNT(DISTINCT hour) FROM report_traffic
                    WHERE kind='host' AND origin='observed_ip' AND hour>=? AND hour<?
                        AND (?='' OR source=?)
                """, (begin, end, source, source)).fetchone()[0]
            if kind == "compare":
                result["buckets"], result["router_buckets"], result["modem_buckets"] = [], [], []
                series = {"host": "buckets", "openwrt": "router_buckets", "modem": "modem_buckets"}
                for row in db.execute("""
                    SELECT substr(hour, 1, ?) AS bucket, kind, SUM(rx) AS rx, SUM(tx) AS tx
                    FROM report_traffic WHERE hour >= ? AND hour < ?
                        AND kind IN ('host', 'openwrt', 'modem')
                    GROUP BY bucket, kind ORDER BY bucket
                """, (PERIODS[period], begin, end)):
                    result[series[row["kind"]]].append({key: row[key] for key in ("bucket", "rx", "tx")})
                result["status"] = "reported"
                result["date_coverage_by_source"] = {
                    stream: coverage_from_buckets(db, start, stop, period, stream, "", result[key])
                    for stream, key in series.items()
                }
                return result
            result["rows"] = [dict(row) for row in db.execute("""
                SELECT source, MAX(label) AS label, SUM(rx) AS rx, SUM(tx) AS tx
                FROM report_traffic WHERE hour >= ? AND hour < ? AND kind = ?
                GROUP BY source ORDER BY SUM(rx + tx) DESC, source LIMIT 100
            """, where)]
            result["buckets"] = [dict(row) for row in db.execute("""
                SELECT substr(hour, 1, ?) AS bucket, SUM(rx) AS rx, SUM(tx) AS tx
                FROM report_traffic WHERE hour >= ? AND hour < ? AND kind = ?
                    AND (? = '' OR source = ?)
                GROUP BY bucket ORDER BY bucket
            """, (PERIODS[period], *where, source, source))]
            result["status"] = "reported"
            if kind == "app" and overlays is not None:
                result["app_history_sources"] = {row["origin"]: {
                    "rx": row["rx"], "tx": row["tx"], "hours": row["hours"]}
                    for row in db.execute("""
                        SELECT origin, SUM(rx) AS rx, SUM(tx) AS tx, COUNT(DISTINCT hour) AS hours
                        FROM report_traffic WHERE hour >= ? AND hour < ? AND kind = ?
                        AND (? = '' OR source = ?) GROUP BY origin
                    """, (*where, source, source))}
            if kind == "peer":
                add_ipinfo(db, result["rows"], "source")
            def add_date_coverage():
                # Do this after the existing report queries. If the yearly
                # distinct-day read times out, don't sacrifice valid totals,
                # source attribution or destination detail.
                result["date_coverage"] = coverage_from_buckets(db, start, stop, period, kind, source, result["buckets"])
            if kind != "host" and (kind != "app" or not source):
                add_date_coverage()
                return result
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='bandwidth_destinations' AND type='table'").fetchone():
                add_date_coverage()
                return result
            owner = "@host:" + source if kind == "host" else source
            all_host = kind == "host" and not source
            rows = db.execute("""
                SELECT ip, protocol, port, domain, evidence, SUM(rx) AS rx, SUM(tx) AS tx
                FROM bandwidth_destinations WHERE day >= ? AND day < ?
                    AND (app = ? OR (? AND app IN ('addon_' || ?, 'app_' || ?)) OR (? AND app GLOB '@host:*'))
                GROUP BY ip, protocol, port, domain, evidence
                ORDER BY SUM(rx + tx) DESC, ip, protocol, port, domain, evidence LIMIT 101 OFFSET ?
            """, (begin, end, owner, kind == "app" and overlays is not None, owner, owner, all_host, (page - 1) * 100)).fetchall()
            result["destinations"] = [
                {**dict(row), "scope": address_scope(row["ip"]),
                 "protocol": PROTOCOLS.get(row["protocol"], f"IP {row['protocol']}")}
                for row in rows[:100]
            ]
            result["destinations_status"] = "reported"
            result["destinations_limited"] = len(rows) > 100
            result["destinations_page"] = page
            add_ipinfo(db, result["destinations"], "ip")
            add_date_coverage()
    except (OSError, sqlite3.Error):
        # Destination queries may time out on large imports; keep available period totals.
        # If the read failed before any period results, prefer available native data
        # rather than returning an apparently empty timeline.
        if path and not any(result.get(key) for key in ("buckets", "rows", "router_buckets", "modem_buckets")):
            return without_import("read_error")
        return result
    return result
