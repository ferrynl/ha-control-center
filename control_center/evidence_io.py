"""Atomic publication of bounded local evidence."""
import json
import os
import tempfile
from pathlib import Path
def publish(path,data):
    path=Path(path)
    fd,name=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"w") as stream:
            json.dump(data,stream,allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(),0o644)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
