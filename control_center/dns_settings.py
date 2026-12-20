"""Private local DNS configuration."""
import json
import os
import tempfile
from pathlib import Path
from .nextdns_probe import profile_id,ipv4_address,IPV4_RANGES

class DNSSettings:
    def __init__(self,directory): self.path=Path(directory)/"nextdns.json"
    @staticmethod
    def validate(data):
        if not isinstance(data,dict) or set(data)-{"profile","test_ipv6",*IPV4_RANGES}: raise ValueError("Invalid settings")
        test_ipv6 = data.get("test_ipv6", True)
        if type(test_ipv6) is not bool:
            raise ValueError("Invalid IPv6 setting")
        result={"profile":profile_id(data.get("profile","")), "test_ipv6":test_ipv6}
        if data.get("profile","") and not result["profile"]: raise ValueError("Invalid profile")
        for key in IPV4_RANGES:
            result[key]=ipv4_address(key,data.get(key,""))
            if data.get(key,"") and not result[key]: raise ValueError("Invalid resolver")
        return result
    def read(self):
        try:
            with self.path.open("rb") as stream: raw=stream.read(4097)
            if len(raw)>4096: raise ValueError()
            return self.validate(json.loads(raw))
        except FileNotFoundError:
            return {"profile":profile_id(os.environ.get("CC_NEXTDNS_PROFILE","")),"test_ipv6":True,**{k:ipv4_address(k,os.environ.get("CC_NEXTDNS_"+k.upper(),"")) for k in IPV4_RANGES}}
        except (OSError,ValueError,RecursionError): return {"profile":""}
    def public(self):
        data=self.read()
        return {"configured":bool(data["profile"]),"test_ipv6":data.get("test_ipv6",True),**{k:data.get(k,"") for k in IPV4_RANGES}}
    def save(self,data):
        if isinstance(data, dict) and "profile" not in data:
            data = {**data, "profile": self.read()["profile"]}
        data=self.validate(data)
        fd,name=tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd,"w") as stream:
                json.dump(data,stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name): os.unlink(name)
        return self.public()
