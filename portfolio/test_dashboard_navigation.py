import unittest
from decimal import Decimal as D
from .dashboard import savings_summary, portfolio_summary
from .display import transaction_label

class DashboardNavigationTests(unittest.TestCase):
    def test_multiple_books(self):
        groups=[dict(book=dict(kind="CTO",name="A"),value=D(100)),dict(book=dict(kind="CTO",name="B"),value=D(50)),dict(book=dict(kind="CURRENT",name="Cash"),value=D(500))]
        result=savings_summary(groups)
        self.assertEqual(result["total"],D(150))
        self.assertEqual([x["label"] for x in result["entries"]],["A","B"])
    def test_closed_excluded(self):
        group=dict(book=dict(kind="CTO",name="Example"),cash=False,value=D(40),rows=[dict(name="A",quantity=D(2),cost=D(30),value=D(40),gain=D(10),fees=D(-1),realized=D(0)),dict(name="B",quantity=D(0),cost=D(0),fees=D(-2),realized=D(5))])
        result=portfolio_summary(group)
        self.assertEqual(result["active"],1)
        self.assertEqual(result["closed"],1)
        self.assertEqual(result["allocation"]["total"],D(40))
        self.assertEqual(result["realized"],D(5))
    def test_labels(self):
        self.assertEqual(transaction_label("CARD_TRANSACTION"),"Paiement par carte")
        self.assertEqual(transaction_label("UNKNOWN"),"UNKNOWN")
