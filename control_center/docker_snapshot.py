"""Read bounded, fresh Docker collector snapshots, never connect to its socket."""
import json
import time
from .evidence_io import read_evidence

def read_snapshot(path,now=None):
    try:
        raw=read_evidence(path,"docker.json",262144)
        if raw is None or len(raw)>262144:return {}
        data=json.loads(raw)
        if not isinstance(data,dict):return {}
        stamp=data.get("sampled_at")
        now=time.time() if now is None else now
        if type(stamp) not in (int,float) or not 0<=now-stamp<=7200:return {}
        if data.get("status")!="partial":return {}
        return data
    except (OSError,ValueError,RecursionError):return {}
