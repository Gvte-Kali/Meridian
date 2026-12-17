import unittest
from decimal import Decimal as D
from pathlib import Path

from .ledger import hypothetical, manual_change, projection, simulate, valid_isin
from .admin import ensure_books
import sqlite3
from .trade import parse, reconstruct


class Lite(unittest.TestCase):
    def test_partial(self):
        row = {"manual": True, "quantity": D(10), "cost": D(101)}
        sale = {"side": "vente", "amount": "12", "fees": "1", "quantity": "5"}
        self.assertEqual(manual_change(row, sale)[:2], (5, D("50.5")))
        self.assertEqual(manual_change(row, sale)[5], D("8.5"))
        with self.assertRaises(ValueError):
            manual_change(row, sale | {"quantity": "11"})

    def test_plans(self):
        baseline = projection(
            {
                "initial": "100",
                "monthly": "10",
                "years": "2",
                "annual": "5",
                "inflation": "0",
                "capital_goal": "200",
            }
        )[0]
        self.assertEqual(baseline["balance"], 340)
        self.assertEqual(baseline["reached"], 10)

    def test_csv(self):
        source = Path("tests/fixtures/trade_republic_fr.csv").read_text()
        entries, issues = parse(source, valid_isin)
        self.assertFalse(issues)
        self.assertEqual(len(entries), 10)
        self.assertNotIn("PRIVATE-FAKE", str(entries))
        self.assertEqual(reconstruct(entries)["matched_pairs"], 1)

    def test_new_cash_types(self):
        from .trade import TYPES
        self.assertEqual(TYPES["PEA_MARKETING"], ("CASH", "reward"))
        self.assertEqual(TYPES["TRANSFER_INSTANT_OUTBOUND"], ("CASH", "transfer"))

    def test_required_books(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE book(id INTEGER PRIMARY KEY, owner INTEGER, name TEXT, kind TEXT, UNIQUE(owner,name))")
        db.execute("INSERT INTO book VALUES (7,1,'Compte principal','DEFAULT')")
        ensure_books(db, 1)
        ensure_books(db, 1)
        self.assertEqual(db.execute("SELECT kind FROM book WHERE id=7").fetchone()[0], "CTO")
        self.assertEqual({r[0] for r in db.execute("SELECT kind FROM book")}, {"CTO", "PEA", "LIVRET_A"})
        self.assertEqual(db.execute("SELECT count(*) FROM book").fetchone()[0], 3)
        db.close()

    def test_free_simulation(self):
        form = dict(hyp_units="10", hyp_price="10", hyp_fee="1", sold="10", fee="1", rate="0", tick="0.01", goal="10", unit="€")
        self.assertEqual(simulate(hypothetical(form), form)["result"].target, D("11.20"))
