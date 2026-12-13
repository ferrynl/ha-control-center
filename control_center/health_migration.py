"""Preserve original health JSON byte-for-byte, with bounded lossless compression."""
from contextlib import closing
import hashlib
import json
import sqlite3
import zlib
from time import monotonic

MAGIC=b"HBZ1"
TABLES=(("router_health",98304),("modem_health",32768))

def unpack(value,limit):
    if isinstance(value,str):
        raw=value.encode("utf-8")
    elif isinstance(value,bytes) and value.startswith(MAGIC) and len(value)<=limit:
        decoder=zlib.decompressobj()
        try:
            raw=decoder.decompress(value[len(MAGIC):],limit+1)
        except zlib.error as error:
            raise ValueError("Invalid health compression") from error
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
            raise ValueError("Invalid health compression")
    else:
        raise ValueError("Invalid health payload type")
    if len(raw)>limit:
        raise ValueError("Health payload too large")
    return raw

def pack(raw):
    packed=MAGIC+zlib.compress(raw,6)
    return packed if len(packed)<len(raw) else raw.decode("utf-8")

def update_digest(digest,stamp,raw):
    digest.update(stamp.to_bytes(8,"big"))
    digest.update(len(raw).to_bytes(8,"big"))
    digest.update(raw)

def copy_health(path,target):
    reports={}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as source:
        source.execute("PRAGMA trusted_schema=OFF")
        source.execute("PRAGMA query_only=ON")
        deadline=monotonic()+120
        source.set_progress_handler(lambda: monotonic()>=deadline,1000)
        for table,limit in TABLES:
            metadata=source.execute("SELECT type FROM pragma_table_list WHERE schema='main' AND name=?",(table,)).fetchone()
            if metadata is None:
                continue
            # Identifiers come only from the fixed TABLES constant.
            columns=source.execute("PRAGMA main.table_xinfo("+table+")").fetchall()
            if metadata!=("table",) or tuple(row[1] for row in columns)!=("timestamp","payload") or any(row[6] for row in columns):
                raise ValueError("Unsupported health schema")
            name="bandwidth_"+table
            target.execute("CREATE TABLE "+name+" (timestamp INTEGER PRIMARY KEY,payload NOT NULL)")
            original=hashlib.sha256()
            count=raw_bytes=stored_bytes=0
            for stamp,value in source.execute("SELECT timestamp,payload FROM "+table+" ORDER BY timestamp"):
                if type(stamp) is not int or not 0<=stamp<=253402300799:
                    raise ValueError("Invalid health timestamp")
                raw=unpack(value,limit)
                obj=json.loads(raw)
                if not isinstance(obj,dict) or obj.get("timestamp")!=stamp:
                    raise ValueError("Invalid health measurement")
                packed=pack(raw)
                update_digest(original,stamp,raw)
                count+=1
                if count>2_000_000 or monotonic()>=deadline:
                    raise ValueError("Health migration limit exceeded")
                raw_bytes+=len(raw)
                stored_bytes+=len(packed.encode("utf-8") if isinstance(packed,str) else packed)
                target.execute("INSERT INTO "+name+" VALUES (?,?)",(stamp,packed))
            verified=hashlib.sha256()
            actual=0
            for stamp,value in target.execute("SELECT timestamp,payload FROM "+name+" ORDER BY timestamp"):
                update_digest(verified,stamp,unpack(value,limit))
                actual+=1
            if count!=actual or original.digest()!=verified.digest():
                raise ValueError("Health history verification failed")
            reports[table]={"rows":count,"raw_payload_bytes":raw_bytes,"stored_payload_bytes":stored_bytes,"verified":True}
    return reports
