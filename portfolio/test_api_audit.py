import unittest,sqlite3
from datetime import datetime,UTC
from .api_audit import record,classify
from .eod import due,valid_hour

class ApiAuditTests(unittest.TestCase):
    def test_limit(self):
        db=sqlite3.connect(":memory:")
        db.execute("CREATE TABLE api_log(id INTEGER PRIMARY KEY,provider,at,operation,status,detail,ms)")
        for i in range(13):
            record(db,"EODHD","Clôture","ok","HTTP 200",i)
        record(db,"OpenFIGI","Identification","error","HTTP 429",1)
        self.assertEqual(db.execute("SELECT count(*) FROM api_log WHERE provider='EODHD'").fetchone()[0],10)
        self.assertEqual(db.execute("SELECT count(*) FROM api_log").fetchone()[0],11)
    def test_no_query_in_classification(self):
        self.assertEqual(classify("https://eodhd.com/api/eod/EXAMPLE?api_token=fake"),("EODHD","Clôture"))
    def test_schedule(self):
        now=datetime(2026,1,1,6,30,tzinfo=UTC)
        self.assertTrue(due(now,"","07:30"))
        self.assertFalse(due(now,"","07:31"))
        self.assertFalse(due(now,"2026-01-01","07:00"))
        self.assertFalse(valid_hour("25:00"))
