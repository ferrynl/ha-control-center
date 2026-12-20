"""Opt-in direct NextDNS probes; no arbitrary destinations or profile disclosure."""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from .nextdns_probe import profile_id, ipv4_address, probe, METHODS, IPV4_RANGES

def collect(profile, ipv4=None, runner=probe, *, test_ipv6=True):
    profile=profile_id(profile)
    if not profile:
        return {"status":"not_configured","results":[]}
    targets=[(method,"") for method in METHODS if test_ipv6 or not method.startswith("ipv6_")]
    for method in IPV4_RANGES:
        address=ipv4_address(method,(ipv4 or {}).get(method,""))
        if address:
            targets.append((method,address))
    def sample(target):
        method,address=target
        try:
            row=runner(profile,method,address)
            return {key:row.get(key) for key in ("method","sent","received","avg_ms","max_ms","jitter_ms")}
        except (OSError,ValueError):
            return {"method":method,"sent":None,"received":None,"avg_ms":None,"max_ms":None,"jitter_ms":None}
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows=list(pool.map(sample,targets))
    good=sum(bool(row["received"]) for row in rows)
    return {"status":"reported" if good==len(rows) else "partial" if good else "unavailable","results":rows,
            "checked_at":datetime.now(timezone.utc).isoformat()}

class DNSMonitor:
    def __init__(self,settings=None):
        self.settings=settings
        self.snapshot={"status":"not_configured","results":[]}
    def run(self,stop):
        while not stop.is_set():
            config=self.settings.read() if self.settings else {"profile":os.environ.get("CC_NEXTDNS_PROFILE",""),**{method:os.environ.get("CC_NEXTDNS_"+method.upper(),"") for method in IPV4_RANGES}}
            self.snapshot=collect(config.get("profile",""),config,test_ipv6=config.get("test_ipv6",True))
            stop.wait(300)
