"""Manual ISIN catalogue regression tests. No network or personal data."""
import sqlite3
import unittest

from .admin import SCHEMA
from .registry import add_instrument, known_codes


class ManualInstrumentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA + """
            CREATE TABLE instrument(isin TEXT PRIMARY KEY, name TEXT NOT NULL,
                ticker TEXT NOT NULL DEFAULT '', logo TEXT NOT NULL DEFAULT '');
        """)

    def test_isin_available_without_holding(self):
        code = add_instrument(self.db, " nl0010273215 ", "  ASML   Holding  ", " asml ")
        self.assertEqual(code, "NL0010273215")
        self.assertIn(code, known_codes(self.db))
        row = self.db.execute("SELECT name,ticker FROM instrument WHERE isin=?", (code,)).fetchone()
        self.assertEqual(tuple(row), ("ASML Holding", "ASML"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM holding").fetchone()[0], 0)

    def test_duplicate_does_not_modify_existing_record(self):
        add_instrument(self.db, "FR0013412012", "S&P 500", "")
        with self.assertRaisesRegex(ValueError, "déjà présent"):
            add_instrument(self.db, "FR0013412012", "Autre nom", "TEST")
        row = self.db.execute("SELECT name,ticker FROM instrument WHERE isin='FR0013412012'").fetchone()
        self.assertEqual(tuple(row), ("S&P 500", ""))

    def test_invalid_isin_name_and_ticker_are_rejected(self):
        for isin, name, ticker in (
            ("FR0013412013", "Test", ""),
            ("INVALID", "Test", ""),
            ("NL0010273215", "", ""),
            ("NL0010273215", "Test", "BAD<TICKER"),
        ):
            with self.subTest(isin=isin, name=name, ticker=ticker):
                with self.assertRaises(ValueError):
                    add_instrument(self.db, isin, name, ticker)
        self.assertEqual(self.db.execute("SELECT count(*) FROM instrument").fetchone()[0], 0)

    def test_existing_holding_still_listed(self):
        self.db.execute("INSERT INTO holding(book,isin,name,units,cost,created) VALUES(1,?,?,?,?,?)",
                        ("US0378331005", "Apple", "1", "100", "2026-01-01"))
        add_instrument(self.db, "NL0010273215", "ASML")
        self.assertEqual(known_codes(self.db), ["NL0010273215", "US0378331005"])


if __name__ == "__main__":
    unittest.main()
