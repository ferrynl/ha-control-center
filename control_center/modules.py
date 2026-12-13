"""Small, explicit module status contract; no synthetic measurements."""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Module:
    key: str
    label: str
    collect: Callable[[], dict] | None = None

MODULES = (
    Module("network", "Network & devices"),
    Module("bandwidth", "Traffic & bandwidth"),
    Module("security", "Security checks"),
    Module("performance", "Performance"),
    Module("storage", "Storage & SMART"),
    Module("backups", "Backups"),
    Module("health", "Health center"),
    Module("incidents", "Logs & incidents"),
    Module("migration", "Settings · Migration"),
)

def overview(modules=MODULES):
    result = []
    for module in modules:
        status = "not_connected"
        if module.collect is not None:
            try:
                payload = module.collect()
                if isinstance(payload, dict) and payload.get("status") in ("reported", "partial", "unavailable"):
                    status = payload["status"]
                else:
                    status = "unavailable"
            except Exception:
                status = "unavailable"
        result.append({"key": module.key, "label": module.label, "status": status})
    return result
