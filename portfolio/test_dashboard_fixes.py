import unittest
from decimal import Decimal as D
from .ledger import simulate
from .dashboard import allocation
from .eod import url

class FixTests(unittest.TestCase):
    def test_net_goal(self):
        f={"sold":"2","fee":"1","rate":"0","tick":"0.01","goal":"10","unit":"€","goal_tax":"after"}
        for k in ("CTO","PEA"):
            r=simulate({"quantity":D("2"),"cost":D("100"),"kind":k},f)
            self.assertGreaterEqual(r["net_profit"],D("10"))
            if k=="PEA": self.assertEqual(r["tax"],D(0))
    def test_partial(self):
        r=allocation([{"value":D(100)},{"value":None}])
        self.assertIsNone(r["total"])
        self.assertEqual(r["entries"][0]["pct"],D(100))
    def test_url(self):
        self.assertIn("from=2026-01-01",url("eod/TEST","fake",from_="2026-01-01"))
