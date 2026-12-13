"""Store reviewed legacy preferences locally without activating collectors."""
import json
import os
import tempfile
from pathlib import Path
from .settings_migration import normalize

class SettingsStore:
    def __init__(self,directory):
        self.path=Path(directory)/"legacy-preferences.json"
    def read(self):
        try:
            with self.path.open("rb") as stream:
                raw=stream.read(65537)
            if len(raw)>65536:
                raise ValueError("Invalid preferences")
            data=normalize(json.loads(raw))
            return {"status":"saved","settings":data["settings"],"activated":False}
        except FileNotFoundError:
            return {"status":"not_configured","settings":{},"activated":False}
        except (OSError,ValueError,RecursionError):
            return {"status":"unavailable","settings":{},"activated":False}
    def save(self,data):
        validated=normalize(data)
        if validated["invalid"] or validated["unsupported_count"] or validated["reconfigure"] or not validated["settings"]:
            raise ValueError("Only reviewed supported preferences can be saved")
        previous=self.read()
        if previous["status"]=="unavailable":
            raise ValueError("Existing preferences unavailable")
        merged={**previous["settings"],**validated["settings"]}
        fd,path=tempfile.mkstemp(prefix=".preferences-",dir=self.path.parent)
        try:
            with os.fdopen(fd,"w") as stream:
                json.dump(merged,stream,sort_keys=True,allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(path,self.path)
        finally:
            if os.path.exists(path):
                os.unlink(path)
        return self.read()
