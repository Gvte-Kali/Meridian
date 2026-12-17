import unittest
from decimal import Decimal as D
from pathlib import Path

from .ledger import manual_change, projection, valid_isin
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
