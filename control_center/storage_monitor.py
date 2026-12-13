"""Refresh Supervisor measurements independently of browser requests."""
from datetime import datetime, timezone
import logging
import sqlite3

from .storage_inventory import collect

LOGGER = logging.getLogger(__name__)
REFRESH_SECONDS = 3600


class StorageMonitor:
    def __init__(self, history, collector=collect):
        self.history = history
        self.collector = collector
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

        self.snapshot = {
            **inventory,
            "checked_at": now.isoformat(timespec="seconds"),
            "history_status": history_status,
        }

    def run(self, stop):
        while not stop.is_set():
            self.refresh()
            stop.wait(REFRESH_SECONDS)
