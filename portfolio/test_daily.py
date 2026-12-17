import unittest
from datetime import date
from decimal import Decimal as D
from .eod import select_listing,closing_price
from .dashboard import savings_summary
from .ledger import simulate

class DailyTests(unittest.TestCase):
    def test_exact(self):
        rows=[{"ISIN":"EXAMPLE","Currency":"USD","Exchange":"PA","Code":"A"},{"ISIN":"EXAMPLE","Currency":"EUR","Exchange":"PA","Code":"B"}]
        self.assertEqual(select_listing(rows,"EXAMPLE"),("B","PA","XPAR"))
    def test_close(self):
        self.assertEqual(closing_price([{"date":"2026-01-02","close":"10","adjusted_close":"5"},{"date":"2026-01-05","close":"11"}],date(2026,1,5)),("10","2026-01-02"))
    def test_missing(self):
        self.assertIsNone(savings_summary([{"book":{"kind":"PEA"},"value":None}])["total"])
    def test_margin(self):
        result=simulate({"quantity":D("2"),"cost":D("100"),"kind":"CTO"},{"sold":"2","fee":"1","rate":"0","tick":"0.01","goal":"10","unit":"€","margin":"0.50"})
        self.assertEqual(result["result"].target,D("55.75"))
