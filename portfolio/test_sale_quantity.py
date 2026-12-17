import unittest
from decimal import Decimal as D
from .ledger import sale_quantity, simulate

class SaleQuantityTests(unittest.TestCase):
    def test_fraction(self):
        self.assertEqual(sale_quantity(D("0.8"),"25","percent"),D("0.2"))
    def test_full(self):
        self.assertEqual(sale_quantity(D("0.123456789123"),"100","percent"),D("0.123456789123"))
    def test_invalid(self):
        for value in ("0","101"):
            with self.assertRaises(ValueError):
                sale_quantity(D("4"),value,"percent")
    def test_simulation(self):
        r=simulate({"quantity":D("4"),"cost":D("100"),"kind":"CTO"},{"sold":"50","sold_unit":"percent","fee":"1","rate":"0","tick":"0.01","goal":"10","unit":"%","margin":"0.50"})
        self.assertEqual(r["sold"],D("2"))
        self.assertEqual(r["remaining"],D("2"))
        self.assertEqual(r["basis"],D("50"))
        self.assertEqual(r["result"].target,D("28.25"))
