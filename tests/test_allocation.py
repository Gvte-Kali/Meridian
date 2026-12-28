from decimal import Decimal as D
import unittest
import sqlite3
from portfolio import allocation, catalog


class Allocation(unittest.TestCase):
    def test_partial(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        allocation.migrate(db)
        catalog.migrate(db)
        db.execute(
            "INSERT INTO instrument_fact VALUES('A','ETF','','FR','','Inconnu','','')"
        )
        row = dict(
            quantity=1, isin="A", kind="PEA", name="Test", price=D(20), value=D(20)
        )
        data = allocation.view(
            db,
            1,
            [
                row,
                dict(row, kind="CTO"),
                dict(row, isin="B"),
                dict(row, isin="C", value=None),
            ],
        )
        self.assertEqual(data["total"], 60)
        self.assertEqual(data["assets"][0]["weight"], D("66.67"))
        self.assertEqual(data["breakdown"]["Pays"]["coverage"], D("66.67"))
        self.assertEqual(data["missing"], ["C"])

    def test_rebalance(self):
        data = dict(
            total=D(100),
            assigned=D(100),
            missing=[],
            assets=[
                dict(isin="A", value=D(90), target=D(50), price=D(30)),
                dict(isin="B", value=D(10), target=D(50), price=D(10)),
            ],
        )
        for fractional, qty, left in [(set(), 2, 5), ({"B"}, D("2.5"), 0)]:
            sim = allocation.rebalance(data, D(26), D(1), fractional)
            self.assertEqual(sim["left"], left)
            self.assertEqual(sim["fees"], 1)
            self.assertEqual(sim["lines"][0]["qty"], 0)
            self.assertEqual(sim["lines"][1]["qty"], qty)
        small = allocation.rebalance(data, D("0.50"), D(1), set())
        self.assertEqual(small["fees"], 0)
        self.assertEqual(small["left"], D("0.50"))
        for invalid in [dict(missing=["A"]), dict(assigned=99)]:
            with self.assertRaises(ValueError):
                allocation.rebalance(dict(data, **invalid), D(26), D(1), set())
