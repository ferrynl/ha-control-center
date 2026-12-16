"""Read existing HA Bandwidth sensors; no duplicate publishers or router probes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from .bandwidth import state_value
from .supervisor import read_bandwidth_state

PERIODS=("day","week","month","year")
SOURCES=("openwrt","modem")
def collect(reader=read_bandwidth_state,now=None):
    keys=[(s,p,d) for s in SOURCES for p in PERIODS for d in ("rx","tx")]
    entities=[f"sensor.ha_bandwidth_{s}_{p}_{d}" for s,p,d in keys]
    def read_sensor(entity):
        try:
            return reader(entity)
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        payloads=list(pool.map(read_sensor,entities))
    now=now or datetime.now(timezone.utc)
    rows={}
    for (source,period,direction),entity,payload in zip(keys,entities,payloads,strict=True):
        row=rows.setdefault((source,period),{"source":source,"period":period})
        row[direction],row[direction+"_sampled_at"]=state_value(payload,entity,now)
    count=sum(row[d] is not None for row in rows.values() for d in ("rx","tx"))
    return {"status":"reported" if count==len(keys) else "partial" if count else "unavailable",
            "traffic":list(rows.values()),"nextdns_status":"not_connected","checked_at":now.isoformat(),
            "scope":"Existing HA Bandwidth sensors; modem may be Zyxel or another upstream device. No direct router or DNS diagnostics."}

class NetworkMonitor:
    def __init__(self):
        self.snapshot={"status":"unavailable","traffic":[],"nextdns_status":"not_connected","scope":"Waiting for source sensors"}
    def run(self,stop):
        while not stop.is_set():
            self.snapshot=collect()
            stop.wait(60)
