"""Refresh Supervisor measurements independently of browser requests."""
from datetime import datetime, timezone
import logging
import os
import sqlite3

from .backup_inventory import collect_backups
from .storage_inventory import collect
from .database_collector import collect as collect_databases
from .database_snapshot import HAOS_DATABASE_DIRECTORY, read as read_database_snapshot

LOGGER = logging.getLogger(__name__)
REFRESH_SECONDS = 3600


class StorageMonitor:
    def __init__(self, history, collector=collect, backup_collector=collect_backups, database_history=None):
        self.history = history
        self.database_history = database_history
        self.collector = collector
        self.backup_collector = backup_collector
        self.backups = {"status": "unavailable", "backups": [], "checked_at": None}
        self.snapshot = {
            "status": "unavailable",
            "apps": [],
            "categories": {},
            "checked_at": None,
            "history_status": "pending",
        }

    def refresh(self):
        try:
            inventory = self.collector()
        except (OSError, ValueError):
            LOGGER.warning("Supervisor storage collection failed")
            inventory = {"status": "unavailable", "apps": [], "categories": {}}

        now = datetime.now(timezone.utc)
        try:
            self.history.record(inventory["apps"], now)
            history_status = "available"
        except (OSError, sqlite3.Error):
            LOGGER.warning("Storage history could not be written")
            history_status = "unavailable"

        if self.database_history is not None:
            try:
                rows={r['slug']:r for r in read_database_snapshot(
                    os.environ.get('CC_DATABASE_SNAPSHOT'), managed_directory=HAOS_DATABASE_DIRECTORY,
                )}
                rows.update({r['slug']:r for r in collect_databases()})
                self.database_history.record(rows.values(),now.date())
            except (OSError, sqlite3.Error):
                LOGGER.warning('Database measurements unavailable')
        self.snapshot = {
            **inventory,
            "checked_at": now.isoformat(timespec="seconds"),
            "history_status": history_status,
        }
        try:
            backups = self.backup_collector()
        except (OSError, ValueError):
            LOGGER.warning("Supervisor backup inventory failed")
            backups = {"status": "unavailable", "backups": []}
        self.backups = {**backups, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    def run(self, stop):
        while not stop.is_set():
            self.refresh()
            stop.wait(REFRESH_SECONDS)
