"""Import bounded security observations without copying arbitrary report fields."""
import json
import re

CHECKS=("non_root","effective_capabilities","no_new_privileges","private_data_directory")
APP_KEYS=("reported","no_checks_reported","version_mismatch","not_imported","stale","attention")
CVE_STATES=("matched_build","identity_mismatch","identity_unavailable","unavailable","stale")
def count(value,maximum=2**63-1):
    if value is None:
        return None
    if type(value) is not int or not 0<=value<=maximum:
        raise ValueError("Invalid security count")
    return value

def copy_security(path,target):
    with path.open("rb") as stream:
        raw=stream.read(16*1024*1024+1)
    if len(raw)>16*1024*1024:
        raise ValueError("Security export too large")
    export=json.loads(raw)
    if "security_history" not in export:
        return None
    rows=export["security_history"]
    if not isinstance(rows,list) or len(rows)>720:
        raise ValueError("Invalid security history")
    target.execute("CREATE TABLE security_observations (sampled_at INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
    expected=[]
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Invalid security observation")
        stamp=count(row.get("sampled_at"),253402300799)
        if stamp is None or stamp==0:
            raise ValueError("Invalid timestamp")
        build,checks,cve,apps=(row.get(k) for k in ("build","checks","cve","apps"))
        if not all(isinstance(v,dict) for v in (build,checks,cve,apps)):
            raise ValueError("Invalid security fields")
        if set(checks)-set(CHECKS) or any(v not in ("ok","warning","error","unknown","info","unavailable","not_applicable","pass","fail") for v in checks.values()):
            raise ValueError("Unsupported check status")
        version=build.get("version")
        sha=build.get("sha")
        digest=cve.get("digest")
        for value,pattern in ((version,r"[A-Za-z0-9.+_-]{1,128}"),(sha,r"[a-fA-F0-9]{40,64}"),(digest,r"sha256:[a-f0-9]{64}")):
            if value is not None and (not isinstance(value,str) or not re.fullmatch(pattern,value)):
                raise ValueError("Invalid build identity")
        if cve.get("status") not in CVE_STATES or row.get("inventory_status") not in ("available","unavailable"):
            raise ValueError("Invalid security state")
        payload={"build":{"version":version,"sha":sha},"checks":checks,"cve":{"status":cve["status"],"digest":digest,**{k:count(cve.get(k)) for k in ("scanned_at","total","fixable")}},"apps":{k:count(apps.get(k),128) for k in APP_KEYS},"inventory_status":row["inventory_status"]}
        text=json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False)
        expected.append((stamp,text))
        target.execute("INSERT INTO security_observations VALUES (?,?)",(stamp,text))
    if target.execute("SELECT sampled_at,payload FROM security_observations ORDER BY sampled_at").fetchall()!=sorted(expected):
        raise ValueError("Security history verification failed")
    return {"rows":len(expected),"verified":True}
