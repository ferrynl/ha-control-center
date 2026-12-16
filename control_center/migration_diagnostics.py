"""Safe migration diagnostics: never return arbitrary exception text."""
import sqlite3

SAFE_MESSAGES = frozenset([
    "Source must be a regular backup file within the size limit.",
    "Invalid local traffic hour in HA Bandwidth backup.",
    "Invalid traffic identifier in HA Bandwidth backup.",
    "Invalid byte counts in HA Bandwidth backup.",
    "Use a standalone HA Bandwidth backup without SQLite sidecar files.",
    "Unsupported HA Bandwidth traffic schema.",
    "HA Bandwidth backup failed the SQLite integrity check.",
    "HA Bandwidth backup exceeds the traffic row limit.",
    "Insufficient free disk space for the migration.",
    "Traffic count or byte totals changed during migration.",
    "The new history database failed the SQLite integrity check.",
    "Invalid alert counter",
    "Invalid legacy text",
    "Unsupported legacy history schema",
    "Legacy history limit exceeded",
    "Legacy history verification failed",
    "Invalid health compression",
    "Invalid health payload type",
    "Health payload too large",
    "Unsupported health schema",
    "Invalid health timestamp",
    "Invalid health measurement",
    "Health migration limit exceeded",
    "Health history verification failed",
    "Unsupported destination schema",
    "Invalid destination text",
    "Invalid destination day",
    "Invalid destination counters",
    "Destination row limit exceeded",
    "Destination totals changed",
    "Invalid source or upload size",
    "Insufficient free space for staged migration",
    "Incomplete upload",
    "Snapshot changed since preview",
    "Preview digest required",
    "Invalid local snapshot",
    "Unsupported source"
])


def migration_reason(error):
    if isinstance(error, ValueError) and len(error.args) == 1 and isinstance(error.args[0], str) and error.args[0] in SAFE_MESSAGES:
        return error.args[0]
    if isinstance(error, FileNotFoundError):
        return "Snapshot missing"
    if isinstance(error, PermissionError):
        return "Snapshot permission denied"
    if isinstance(error, sqlite3.Error):
        return "Database validation failed"
    if isinstance(error, OSError):
        return "Snapshot filesystem operation failed"
    return "Snapshot validation or staging failed"
