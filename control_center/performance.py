"""Local Linux resource measurements; scope is the visible kernel, not app attribution."""
from pathlib import Path
from .performance_history import PerformanceHistory
from datetime import datetime, timezone

def memory(path=Path("/proc/meminfo")):
    values={}
    try:
        for line in path.read_text().splitlines():
            key, _, raw=line.partition(":")
            if key in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
                parts=raw.split()
                if len(parts)==2 and parts[1]=="kB" and parts[0].isdigit():
                    values[key]=int(parts[0])*1024
    except (OSError,ValueError):
        pass
    def usage(total,free):
        t,f=values.get(total),values.get(free)
        if t is None or f is None or not 0<=f<=t:
            return {"total_bytes":None,"used_bytes":None,"percent":None}
        return {"total_bytes":t,"used_bytes":t-f,"percent":round(100*(t-f)/t,2) if t else None}
    return {"ram":usage("MemTotal","MemAvailable"),"swap":usage("SwapTotal","SwapFree")}

def cpu_ticks(path=Path("/proc/stat")):
    try:
        row=path.read_text().splitlines()[0].split()
        if row[0]!="cpu" or len(row)<5:
            return None
        ticks=[int(x) for x in row[1:9]]
        if any(x<0 for x in ticks):
            return None
        return sum(ticks),ticks[3]+(ticks[4] if len(ticks)>4 else 0)
    except (OSError,ValueError,IndexError):
        return None

def cpu_percent(previous,current):
    if previous is None or current is None:
        return None
    total=current[0]-previous[0]
    idle=current[1]-previous[1]
    return round(100*(total-idle)/total,2) if total>0 and 0<=idle<=total else None

class PerformanceMonitor:
    def __init__(self):
        self.history=PerformanceHistory()
        self.snapshot={"status":"unavailable","cpu":None,"ram":None,"swap":None,"checked_at":None}
    def run(self,stop):
        previous=cpu_ticks()
        while not stop.wait(5):
            current=cpu_ticks()
            cpu=cpu_percent(previous,current)
            previous=current
            mem=memory()
            available = cpu is not None or any(row["total_bytes"] is not None for row in mem.values())
            complete = cpu is not None and all(row["total_bytes"] is not None for row in mem.values())
            self.snapshot={"status":"reported" if complete else "partial" if available else "unavailable",
                "cpu":cpu,**mem,"checked_at":datetime.now(timezone.utc).isoformat(),
                "scope":"Visible Linux kernel counters; not per-app or container-limit measurements"}
            self.history.record(self.snapshot)
