import sqlite3
import unittest
from decimal import Decimal
from portfolio import composition
from portfolio.ledger import valid_isin


def synthetic(n):
    base = f"FR{n:09d}"
    return next(base+str(k) for k in range(10) if valid_isin(base+str(k)))


class Composition(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""PRAGMA foreign_keys=ON;
          CREATE TABLE instrument(isin TEXT PRIMARY KEY);
          CREATE TABLE instrument_fact(isin TEXT,asset TEXT);""")
        composition.migrate(self.db)
        self.a,self.b,self.x,self.y = map(synthetic,range(1,5))
        for isin in (self.a,self.b):
            self.db.execute("INSERT INTO instrument VALUES(?)",(isin,))
            self.db.execute("INSERT INTO instrument_fact VALUES(?,'ETF')",(isin,))

    def save(self,isin,lines,asof="2025-01-31"):
        composition.save(self.db,1,dict(scope_profile="1",isin=isin,components=lines,
                                       asof=asof,source="Fictif"))

    def test_partial(self):
        self.save(self.a,f"{self.x};20,75;France;Test;EUR\n{self.y};25")
        self.save(self.b,f"{self.x};50\n{self.y};10","2024-12-31")
        self.save(self.a,f"{self.x};100","2023-01-31")
        data = composition.overlap(self.db,[dict(isin=c,quantity=1) for c in (self.a,self.b,self.a)])
        self.assertEqual(len(data["pairs"]),1)
        pair = data["pairs"][0]
        self.assertEqual(pair["weight"],Decimal("30.75"))
        self.assertFalse(pair["same_day"])
        self.assertFalse(pair["complete"])
        self.assertEqual(data["funds"][self.a]["coverage"],Decimal("45.75"))
        self.assertEqual(data["funds"][self.a]["groups"]["Pays"]["France"],Decimal("20.75"))

    def test_reject(self):
        for text in ("",f"{self.x};NaN",f"{self.a};1",f"{self.x};1\n{self.x};1",
                     f"{self.x};80\n{self.y};21",f"{self.y};10;;;INVALID"):
            with self.assertRaises(ValueError):
                self.save(self.a,text)
        self.assertIsNone(composition.latest(self.db,self.a))
