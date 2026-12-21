"""Measure database file metadata in read-only mounted app directories."""
import argparse
import os
from pathlib import Path
import stat
import time

from .evidence_io import publish_owned
from .storage_inventory import valid_slug

MAX_APPS = 256
MAX_ENTRIES = 20_000
SQLITE_EXTENSIONS = (".sqlite", ".sqlite3", ".db")
SQLITE_SIDECARS = ("-wal", "-shm", "-journal")
POSTGRES_DIRS = {"base", "global"}
SCOPE = "Recognized SQLite files and sidecars, and PostgreSQL base/global files within the configured mount"


def file_metadata(directory, name):
    return os.stat(name, dir_fd=directory, follow_symlinks=False)


def measure_app(app):
    complete = True
    visited = 0
    sqlite_files = {}
    postgres_files = {}
    postgres = set()

    def on_error(_):
        nonlocal complete
        complete = False

    for folder, directories, names, descriptor in os.fwalk(app, onerror=on_error):
        visited += 1 + len(directories) + len(names)
        if visited > MAX_ENTRIES:
            return None, None
        relative = Path(folder).relative_to(app).parts
        directories[:] = [
            name for name in directories
            if stat.S_ISDIR(file_metadata(descriptor, name).st_mode)
        ]
        if "PG_VERSION" in names and POSTGRES_DIRS <= set(directories) and stat.S_ISREG(
            file_metadata(descriptor, "PG_VERSION").st_mode
        ):
            postgres.add(relative)
            directories[:] = [name for name in directories if name in POSTGRES_DIRS]
            continue
        if any(relative[:len(cluster)] == cluster for cluster in postgres):
            selected = names
            files = postgres_files
        else:
            files = sqlite_files
            sqlite = {name for name in names if name.lower().endswith(SQLITE_EXTENSIONS)}
            names_set = set(names)
            selected = sqlite | {
                name + suffix for name in sqlite for suffix in SQLITE_SIDECARS if name + suffix in names_set
            }
        for name in selected:
            metadata = file_metadata(descriptor, name)
            if not stat.S_ISREG(metadata.st_mode):
                return None, None
            files[(metadata.st_dev, metadata.st_ino)] = metadata.st_size
    if not complete:
        return None, None
    if postgres:
        return (sum(postgres_files.values()), "postgresql") if postgres_files else (None, None)
    if sqlite_files:
        return sum(sqlite_files.values()), "sqlite_candidates"
    return None, None


def collect(root):
    rows = []
    for app in sorted(Path(root).iterdir())[:MAX_APPS]:
        if not valid_slug(app.name) or app.is_symlink() or not app.is_dir():
            continue
        try:
            value, scope = measure_app(app)
        except OSError:
            value, scope = None, None
        row = {"slug": app.name, "database_bytes": value}
        if scope is not None:
            row["database_scope"] = scope
        rows.append(row)
    return {"sampled_at": time.time(), "apps": rows, "scope": SCOPE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    while True:
        try:
            data = collect(args.root)
        except OSError:
            data = {"sampled_at": time.time(), "apps": [], "scope": SCOPE}
        publish_owned(args.output, data)
        if args.once:
            return
        time.sleep(3600)


if __name__ == "__main__":
    main()
