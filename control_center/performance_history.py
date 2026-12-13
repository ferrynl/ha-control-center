"""Bounded in-memory live history; missing values are gaps, not zeros."""
from collections import deque
from threading import Lock
from math import isfinite

class PerformanceHistory:
    def __init__(self, limit=720):
        self._rows=deque(maxlen=limit)
        self._lock=Lock()

    def record(self,snapshot):
        def percent(value):
            return value if type(value) in (int,float) and isfinite(value) and 0<=value<=100 else None
        row={"checked_at":snapshot.get("checked_at"),"cpu":percent(snapshot.get("cpu"))}
        for key in ("ram","swap"):
            metric=snapshot.get(key)
            row[key]=percent(metric.get("percent")) if isinstance(metric,dict) else None
        if not isinstance(row["checked_at"],str):
            return
        with self._lock:
            self._rows.append(row)

    def read(self):
        with self._lock:
            return [dict(row) for row in self._rows]
