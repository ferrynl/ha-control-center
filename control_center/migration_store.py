"""Versioned, separate imported histories; atomic publication and reversible visibility."""
from pathlib import Path
import os
import hashlib
import hmac
import sqlite3
from contextlib import closing
from tempfile import TemporaryDirectory
from .migration_upload import receive_upload
from .migrate_history import migrate
from .imported_history import read_import

SOURCES=("bandwidth","security")

class MigrationStore:
    def __init__(self, directory):
        self.directory=Path(directory)
        self._previews = {}

    def path(self, source, archived=False):
        if source not in SOURCES:
            raise ValueError("Invalid source")
        return self.directory / ("import-"+source+("-archived" if archived else "")+".sqlite3")

    def status(self):
        return {source:{"active":self.path(source).is_file(),
                        "archived":self.path(source,True).is_file()} for source in SOURCES}

    def import_upload(self, stream, length, source, expected_digest=None):
        target=self.path(source)
        if target.exists() or self.path(source,True).exists():
            raise FileExistsError("An import already exists for this source")
        with TemporaryDirectory(prefix=".import-",dir=self.directory) as work:
            path=receive_upload(stream,length,source,work,expected_digest)
            return migrate(target, **{source:path})

    def _candidate(self, source):
        self.path(source)  # Validate the identifier.
        return self.directory / (".validated-preview-" + source + ".sqlite3")

    def preview_local(self, stream, length, source):
        candidate = self._candidate(source)
        self._previews.pop(source, None)
        candidate.unlink(missing_ok=True)
        with TemporaryDirectory(prefix=".preview-input-", dir=self.directory) as work:
            path = receive_upload(stream, length, source, work)
            with path.open("rb") as staged:
                digest = hashlib.file_digest(staged, "sha256").hexdigest()
            result = migrate(candidate, **{source: path})
        result["snapshot_sha256"] = digest
        self._previews[source] = (digest, dict(result))
        return result

    def import_local(self, stream, length, source, expected_digest):
        target = self.path(source)
        if target.exists() or self.path(source, True).exists():
            raise FileExistsError("An import already exists for this source")
        candidate = self._candidate(source)
        cached = self._previews.get(source)
        if cached is None or not candidate.is_file():
            candidate.unlink(missing_ok=True)
            return self.import_upload(stream, length, source, expected_digest)
        digest, result = cached
        if not hmac.compare_digest(digest, expected_digest):
            raise ValueError("Snapshot changed since preview")
        # Hash the current open snapshot without creating another on-disk input.
        current = hashlib.sha256()
        remaining = length
        while remaining:
            chunk = stream.read(min(remaining, 65536))
            if not chunk:
                raise ValueError("Incomplete upload")
            current.update(chunk)
            remaining -= len(chunk)
        if not hmac.compare_digest(current.hexdigest(), digest):
            raise ValueError("Snapshot changed since preview")
        # Candidate is private and was already fully validated by migrate().
        os.link(candidate, target)
        candidate.unlink()
        self._previews.pop(source, None)
        return dict(result)

    def toggle(self, source, restore=False):
        origin=self.path(source,not restore)
        target=self.path(source,restore)
        # Rollback hides the import, restore exposes it again. No data deletion.
        if restore:
            origin,target=self.path(source,True),self.path(source)
        else:
            origin,target=self.path(source),self.path(source,True)
        if not origin.is_file() or target.exists():
            raise ValueError("Cannot change import state")
        os.rename(origin,target)

    def read(self):
        result={"status":"not_configured","bandwidth":[],"performance":[]}
        for source,key in (("bandwidth","bandwidth"),("security","performance")):
            path=self.path(source)
            if not path.exists():
                continue
            data=read_import(path)
            if data["status"]!="reported":
                result["status"]="unavailable"
                return result
            result[key]=data[key]
            if source == "security" and "security_observations" in data:
                result["security_observations"] = data["security_observations"]
            result["status"]="reported"
        return result
