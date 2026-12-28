import unittest
from decimal import Decimal as D
from portfolio.dashboard import portfolio_summary, position_history


class Positions(unittest.TestCase):
    def test_mixed_fees_and_history(self):
        manual = dict(
            isin="A",
            name="A",
            manual=True,
            quantity=D(1),
            value=D(12),
            cost=D(10),
            gain=D(2),
            fees=D(2),
            dividend=D(1),
            realized=D(0),
        )
        imported = dict(
            isin="B", name="B", manual=False, quantity=D(0), fees=D(-1), realized=D(3)
        )
        group = dict(book=dict(id=1, name="PEA"), rows=[manual, imported], cash=False)
        result = portfolio_summary(group)
        self.assertEqual(result["fees"], 3)
        self.assertIsNone(result["dividends"])
        event = dict(
            isin="B",
            classification="security",
            date="2025-01-01",
            type="SELL",
            shares="-1",
            amount="50",
            fee="-1",
        )
        position_history(group, [], [(1, event), (2, event)])
        self.assertEqual(len(imported["history"]), 1)
        self.assertEqual(manual["open_return"], 20)
