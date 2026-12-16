"""Optional isolated Docker inventory worker. Socket access is host-equivalent privilege."""
import argparse
import http.client
import json
import os
import re
import socket
import tempfile
import time
from pathlib import Path
from .storage_inventory import valid_slug

class DockerConnection(http.client.HTTPConnection):
    def __init__(self):
        super().__init__("localhost",timeout=8)
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect("/var/run/docker.sock")

def read(path):
    if path!="/system/df":
        raise ValueError("Unsupported Docker endpoint")
    conn=DockerConnection()
    try:
        conn.request("GET",path)
        response=conn.getresponse()
        if response.status!=200:
            raise OSError("Docker inventory unavailable")
        raw=response.read(8388609)
        if len(raw)>8388608:
            raise ValueError("Docker response exceeds limit")
        return json.loads(raw)
    finally:
        conn.close()

def app_slug(names):
    """Recognize current Supervisor app names and legacy add-on names."""
    if not isinstance(names, list):
        return None
    slugs = set()
    for name in names:
        if not isinstance(name, str):
            continue
        for prefix in ("/app_", "/addon_"):
            if name.startswith(prefix) and valid_slug(name[len(prefix):]):
                slugs.add(name[len(prefix):])
    return slugs.pop() if len(slugs) == 1 else None


def collect(reader=read):
    try:
        data=reader("/system/df")
        if not isinstance(data,dict):
            raise ValueError("Invalid response")
        images={r.get("Id"):r for r in (data.get("Images") or [])[:4096] if isinstance(r,dict) and isinstance(r.get("Id"),str)}
        rows=[]
        for item in (data.get("Containers") or [])[:4096]:
            if not isinstance(item,dict):
                continue
            slug = app_slug(item.get("Names"))
            if slug is None:
                continue
            image=images.get(item.get("ImageID"),{}) if isinstance(item.get("ImageID"),str) else {}
            total,shared=image.get("Size"),image.get("SharedSize")
            unique=total-shared if type(total) is int and type(shared) is int and 0<=shared<=total else None
            row = {"slug": slug, "image_bytes": total,
                   "unique_image_bytes": unique, "writable_bytes": item.get("SizeRw")}
            if item.get("State") in ("created", "exited", "dead"):
                row["stopped"] = True
            image_id = item.get("ImageID")
            if item.get("State") == "running" and isinstance(image_id, str) and re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
                row["running_image_id"] = image_id
            rows.append(row)
        return {"status":"partial","apps":rows[:256],"sampled_at":time.time()}
    except (OSError,ValueError,TypeError,http.client.HTTPException):
        return {"status":"unavailable","apps":[],"sampled_at":time.time()}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    while True:
        fd,name=tempfile.mkstemp(dir=args.output.parent)
        try:
            with os.fdopen(fd,"w") as stream:
                json.dump(collect(),stream,allow_nan=False)
                os.fchmod(stream.fileno(),0o644)
            os.replace(name,args.output)
        finally:
            if os.path.exists(name):os.unlink(name)
        if args.once:return
        time.sleep(3600)

if __name__=="__main__":main()
