"""Opt-in representative destination migration benchmark, not a timing-sensitive unit test."""
import argparse
import json
import sqlite3
import tempfile
from pathlib import Path
from time import monotonic
from contextlib import closing
from control_center.destination_migration import copy_destinations

def run(rows):
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/"source.db"
        output=Path(work)/"output.db"
        with closing(sqlite3.connect(source)) as db,db:
            db.execute("CREATE TABLE app_destinations(app TEXT,day TEXT,ip TEXT,protocol INTEGER,port INTEGER,domain TEXT,evidence TEXT,rx INTEGER,tx INTEGER,PRIMARY KEY(app,day,ip,protocol,port,domain,evidence)) WITHOUT ROWID")
            db.executemany("INSERT INTO app_destinations VALUES (?,?,?,?,?,?,?,?,?)",(
                (f"app-{i%100}",f"2026-12-{i%28+1:02d}",f"2001:db8::{i:x}",6,443,f"service-{i%2000}.example.org","dns",i+1,2*i) for i in range(rows)))
            db.execute("CREATE INDEX app_destinations_day ON app_destinations(day)")
        start=monotonic()
        with closing(sqlite3.connect(output)) as db,db:
            report=copy_destinations(source,db)
            assert report["rows"]==rows and report["rx_bytes"]==rows*(rows+1)//2 and report["tx_bytes"]==rows*(rows-1)
            assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
            migration_seconds=monotonic()-start
            start=monotonic()
            result=db.execute("SELECT SUM(rx),SUM(tx) FROM bandwidth_destinations WHERE app=? AND day BETWEEN ? AND ?",("app-5","2026-12-01","2026-12-28")).fetchone()
            query_seconds=monotonic()-start
        with closing(sqlite3.connect(source)) as db:
            start=monotonic()
            original=db.execute("SELECT SUM(rx),SUM(tx) FROM app_destinations WHERE app=? AND day BETWEEN ? AND ?",("app-5","2026-12-01","2026-12-28")).fetchone()
            original_query_seconds=monotonic()-start
        assert original==result
        return {"rows":rows,"source_bytes":source.stat().st_size,"destination_bytes":output.stat().st_size,"migration_seconds":migration_seconds,"query_seconds":query_seconds,"original_query_seconds":original_query_seconds,"verified":True}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--rows",type=int,default=2500000)
    args=parser.parse_args()
    if not 1<=args.rows<=3000000:
        parser.error("rows out of range")
    print(json.dumps(run(args.rows),sort_keys=True))
