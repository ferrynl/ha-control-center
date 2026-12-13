"""Copy remaining known HA Bandwidth history and cache tables, never source SQL."""
from contextlib import closing
import sqlite3
from time import monotonic
import hashlib
import json

SPECS=(
    ("traffic_alerts",("timestamp","kind","source","label","bps","baseline_bps","reason","interval_start","leaders"),
     "timestamp TEXT NOT NULL,kind TEXT NOT NULL,source TEXT NOT NULL,label TEXT NOT NULL,bps INTEGER NOT NULL,baseline_bps INTEGER NOT NULL,reason TEXT NOT NULL,interval_start TEXT,leaders TEXT NOT NULL,PRIMARY KEY(timestamp,kind,source)",3),
    ("ipinfo_cache",("ip","asn","as_name","as_domain"),
     "ip TEXT PRIMARY KEY,asn TEXT NOT NULL,as_name TEXT NOT NULL,as_domain TEXT NOT NULL",1),
)

def validate(table,row):
    for index,value in enumerate(row):
        if table=="traffic_alerts" and index in (4,5):
            if type(value) is not int or value<0:
                raise ValueError("Invalid alert counter")
        elif table=="traffic_alerts" and index==7 and value is None:
            continue
        elif not isinstance(value,str) or len(value.encode("utf-8"))>131072:
            raise ValueError("Invalid legacy text")

def copy_extra(path,target):
    reports={}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as source:
        source.execute("PRAGMA trusted_schema=OFF")
        source.execute("PRAGMA query_only=ON")
        deadline=monotonic()+120
        source.set_progress_handler(lambda: monotonic()>=deadline,1000)
        for table,columns,schema,key_count in SPECS:
            metadata=source.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name=?",(table,)).fetchone()
            if metadata is None:
                continue
            actual=source.execute("PRAGMA main.table_xinfo("+table+")").fetchall()
            if metadata!=("table",) or tuple(row[1] for row in actual)!=columns or any(row[6] for row in actual):
                raise ValueError("Unsupported legacy history schema")
            name="bandwidth_"+table
            target.execute("CREATE TABLE "+name+" ("+schema+") WITHOUT ROWID")
            order=",".join(columns[:key_count])
            query="SELECT "+",".join(columns)+" FROM "
            expected=hashlib.sha256()
            count=0
            for row in source.execute(query+table+" ORDER BY "+order):
                validate(table,row)
                count+=1
                if count>2_000_000 or monotonic()>=deadline:
                    raise ValueError("Legacy history limit exceeded")
                expected.update(json.dumps(row,ensure_ascii=True,separators=(",",":")).encode()+b"\n")
                target.execute("INSERT INTO "+name+" VALUES ("+",".join("?" for _ in columns)+")",row)
            verified=hashlib.sha256()
            actual_count=0
            for row in target.execute(query+name+" ORDER BY "+order):
                verified.update(json.dumps(row,ensure_ascii=True,separators=(",",":")).encode()+b"\n")
                actual_count+=1
            if count!=actual_count or expected.digest()!=verified.digest():
                raise ValueError("Legacy history verification failed")
            reports[table]={"rows":count,"verified":True}
    return reports
