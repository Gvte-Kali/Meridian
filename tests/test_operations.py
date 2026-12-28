from decimal import Decimal as D
import unittest
from portfolio import operations,ledger


class ManualOperations(unittest.TestCase):
    def test_fx(self):
        form = dict(currency="USD",effective="2025-01-15",evidence="Fictif",fx="0,91")
        euros,note = operations.conversion(form,D("100"))
        self.assertEqual(euros,91)
        self.assertEqual(note[0],"USD")
        pos = dict(manual=True,cost=D(80),quantity=D(2),whole=True)
        result = ledger.manual_change(pos,dict(side="vente",quantity="1",fees="2"),converted=euros)
        self.assertEqual(result[5],49)
        with self.assertRaises(ValueError):
            ledger.manual_change(pos,dict(side="vente",quantity="0.5",fees="2"),converted=euros)
        for change in (dict(currency="EUR"),dict(fx="0"),dict(fx="NaN"),dict(evidence="")):
            with self.assertRaises(ValueError):
                operations.conversion(dict(form,**change),D(1))
