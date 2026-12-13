"""Lossless destination import with compact day access via a day-first primary key."""
from contextlib import closing
import sqlite3
from datetime import date
from time import monotonic

COLUMNS=("app","day","ip","protocol","port","domain","evidence","rx","tx")
LIMIT=10_000_000

def copy_destinations(path,target):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as source:
        source.execute("PRAGMA trusted_schema=OFF")
        source.execute("PRAGMA query_only=ON")
        deadline=monotonic()+180
        source.set_progress_handler(lambda: monotonic()>=deadline,1000)
        metadata=source.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name='app_destinations'").fetchone()
        if metadata is None:
            return None
        columns=source.execute("PRAGMA main.table_xinfo(app_destinations)").fetchall()
        if metadata!=("table",) or tuple(row[1] for row in columns)!=COLUMNS or any(row[6] for row in columns):
            raise ValueError("Unsupported destination schema")
        target.execute("""CREATE TABLE bandwidth_destinations (
            app TEXT NOT NULL, day TEXT NOT NULL, ip TEXT NOT NULL,
            protocol INTEGER NOT NULL, port INTEGER NOT NULL, domain TEXT NOT NULL,
            evidence TEXT NOT NULL, rx INTEGER NOT NULL, tx INTEGER NOT NULL,
            PRIMARY KEY(day,app,ip,protocol,port,domain,evidence)
        ) WITHOUT ROWID""")
        expected=[0,0,0]
        def checked():
            for row in source.execute("SELECT app,day,ip,protocol,port,domain,evidence,rx,tx FROM app_destinations"):
                app,day,ip,protocol,port,domain,evidence,rx,tx=row
                if any(not isinstance(v,str) or len(v)>1024 for v in (app,day,ip,domain,evidence)):
                    raise ValueError("Invalid destination text")
                if len(day)!=10 or date.fromisoformat(day).isoformat()!=day:
                    raise ValueError("Invalid destination day")
                if any(type(v) is not int for v in (protocol,port,rx,tx)) or not 0<=protocol<=255 or not -1<=port<=65535 or rx<0 or tx<0:
                    raise ValueError("Invalid destination counters")
                expected[0]+=1
                expected[1]+=rx
                expected[2]+=tx
                if expected[0]>LIMIT:
                    raise ValueError("Destination row limit exceeded")
                yield row
        target.executemany("INSERT INTO bandwidth_destinations VALUES (?,?,?,?,?,?,?,?,?)",checked())
        actual=[0,0,0]
        for rx,tx in target.execute("SELECT rx,tx FROM bandwidth_destinations"):
            actual[0]+=1
            actual[1]+=rx
            actual[2]+=tx
        if actual!=expected:
            raise ValueError("Destination totals changed")
        return {"rows":actual[0],"rx_bytes":actual[1],"tx_bytes":actual[2],"verified":True}
