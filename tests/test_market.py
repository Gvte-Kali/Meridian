import sqlite3
import unittest
from datetime import date
from portfolio import market

class Market(unittest.TestCase):
    def test_series(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        market.migrate(db)
        row=dict(date="2024-01-02",close="12",high="14",low="10",volume="100",adjusted_close="6")
        for mic in ("XPAR","XETR","XPAR"):
            market.eod_bars(db,"TEST","T",mic,[row],"2024-01-03",date(2024,1,3))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM market_bar").fetchone()[0],4)
        self.assertEqual(db.execute("SELECT close,high FROM market_bar WHERE basis='Ajusté'").fetchone(),('6',None))
        with self.assertRaises(ValueError):
            market.record(db,"TEST","Demo","T","XPAR","Brut","2024-01-02",dict(row,close='NaN'),"2024-01-03")
