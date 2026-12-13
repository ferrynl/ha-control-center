import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from control_center.extra_migration import copy_extra,SPECS

class ExtraMigrationTests(unittest.TestCase):
    def test_exact_copy_and_unknown_tables_excluded(self):
        rows=[("2026-12-01T10:00:00","host","eth0","Host",12,3,"peak",None,"{}"),("1.2.3.4","AS1","Example","example.org")]
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"source.db"
            with closing(sqlite3.connect(path)) as db,db:
                for (name,columns,schema,_),row in zip(SPECS,rows):
                    db.execute("CREATE TABLE "+name+" ("+schema+") WITHOUT ROWID")
                    db.execute("INSERT INTO "+name+" VALUES ("+",".join("?" for _ in columns)+")",row)
                db.execute("CREATE TABLE secret (token TEXT)")
            before=path.read_bytes()
            with closing(sqlite3.connect(":memory:")) as target:
                report=copy_extra(path,target)
                for (name,columns,schema,_),row in zip(SPECS,rows):
                    self.assertEqual(report[name],{"rows":1,"verified":True})
                    self.assertEqual(target.execute("SELECT * FROM bandwidth_"+name).fetchone(),row)
                self.assertIsNone(target.execute("SELECT name FROM sqlite_schema WHERE name='secret'").fetchone())
            self.assertEqual(path.read_bytes(),before)
