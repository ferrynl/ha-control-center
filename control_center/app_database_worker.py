"""Isolated optional metadata collector for read-only mounted app directories."""
import argparse
import os
import time
from pathlib import Path
from .database_collector import measure
from .storage_inventory import valid_slug
from .evidence_io import publish

def collect(root):
    rows=[]
    for app in sorted(Path(root).iterdir())[:256]:
        if app.is_symlink() or not app.is_dir() or not valid_slug(app.name):continue
        paths=[]
        complete=True
        visited=0
        def error(_):
            nonlocal complete
            complete=False
        for parent,dirs,names in os.walk(app,followlinks=False,onerror=error):
            dirs[:]=[d for d in dirs if not (Path(parent)/d).is_symlink()]
            visited+=len(dirs)+len(names)+1
            if visited>20000:
                complete=False
                break
            for name in names:
                if name.lower().endswith((".sqlite",".sqlite3",".db")):
                    paths.append(Path(parent)/name)
                    if len(paths)>512:
                        complete=False
                        break
            if not complete:break
        value=measure(paths) if complete else None
        rows.append({"slug":app.name,"database_bytes":value})
    return {"sampled_at":time.time(),"apps":rows,"scope":"Recognized database file extensions and sidecars only; not SQL server storage"}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    while True:
        try:data=collect(args.root)
        except OSError:data={"sampled_at":time.time(),"apps":[]}
        publish(args.output,data)
        if args.once:return
        time.sleep(3600)
if __name__=="__main__":main()
