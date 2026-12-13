"""Versioned, separate imported histories; atomic publication and reversible visibility."""
from pathlib import Path
import os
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
            result["status"]="reported"
        return result
