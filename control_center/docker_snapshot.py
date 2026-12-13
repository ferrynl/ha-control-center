"""Read bounded, fresh Docker collector snapshots, never connect to its socket."""
import json
import time
from pathlib import Path

def read_snapshot(path,now=None):
    if not path:return {}
    try:
        with Path(path).open("rb") as stream:
            raw=stream.read(262145)
        if len(raw)>262144:return {}
        data=json.loads(raw)
        if not isinstance(data,dict):return {}
        stamp=data.get("sampled_at")
        now=time.time() if now is None else now
        if type(stamp) not in (int,float) or not 0<=now-stamp<=7200:return {}
        if data.get("status")!="partial":return {}
        return data
    except (OSError,ValueError,RecursionError):return {}
