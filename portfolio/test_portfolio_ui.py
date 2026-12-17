import unittest
from decimal import Decimal as D
from .ledger import simulate
from .registry import previous_close_value

class PortfolioSimulationTests(unittest.TestCase):
    def test_cto(self):
        result=simulate({"quantity":D("2"),"cost":D("100"),"kind":"CTO"},{"sold":"2","fee":"1","rate":"0","tick":"0.01","goal":"10","unit":"€"})
        self.assertEqual(result["result"].target,D("55.50"))
        self.assertEqual(result["gross_profit"],D("10"))
        self.assertEqual(result["tax"],D("3.140"))
        self.assertEqual(result["net_profit"],D("6.860"))
    def test_pea(self):
        result=simulate({"quantity":D("2"),"cost":D("100"),"kind":"PEA"},{"sold":"2","fee":"1","rate":"0","tick":"0.01","goal":"10","unit":"%"})
        self.assertEqual(result["tax"],D(0))
        self.assertGreaterEqual(result["net_profit"],D("10"))
    def test_previous_close(self):
        self.assertEqual(previous_close_value({"previous_close":"12.34","datetime":"2026-01-05"}),("12.34","2026-01-05"))
        self.assertIsNone(previous_close_value({"previous_close":"NaN","datetime":"2026-01-05"}))
