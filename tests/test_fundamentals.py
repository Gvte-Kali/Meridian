import sqlite3
import unittest
from portfolio import fundamentals


class Statements(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""CREATE TABLE instrument_fact(isin TEXT,asset TEXT);
            INSERT INTO instrument_fact VALUES ('SYN','Action');""")
        fundamentals.migrate(self.db)
        self.form = dict(scope_profile="1",isin="SYN",asset="Action",source="Test",
                         currency="EUR",period_end="2024-12-31",asof="2025-01-10",
                         eps="2",shares="120",debt="80",cash="20",earnings="-5",
                         operating="4",sales="100",dividend="1,2")

    def read(self,**change):
        quote = dict(session="2025-01-12",basis="Brut",close="20")
        return fundamentals.history(self.db,dict(facts=dict(asset="Action"),
            rows=[dict(quote,**change)],instrument=dict(isin="SYN")))[0]["computed"]

    def test_derivation(self):
        fundamentals.save(self.db,1,self.form)
        self.assertEqual(self.read(),{"PER historique":"10.00","Marge nette (%)":"-5.00",
            "Dette nette":"60.00","Marge opérationnelle (%)":"4.00",
            "Capitalisation indicative (EUR)":"2400.00","Rendement du dividende (%)":"6.00"})
        self.assertNotIn("PER historique",self.read(basis="Ajusté"))
        self.assertNotIn("PER historique",self.read(session="2025-01-09"))
        fundamentals.save(self.db,1,dict(self.form,currency="USD"))
        self.assertNotIn("PER historique",self.read())

    def test_inputs(self):
        for change in [dict(shares="1.5"),dict(asset="ETF"),dict(asof="2023-01-01"),
                       dict(eps="Inf"),dict(source=""),dict(scope_profile="2")]:
            with self.assertRaises(ValueError):
                fundamentals.save(self.db,1,dict(self.form,**change))
        fundamentals.save(self.db,1,dict(self.form,eps="-1",sales="0"))
        self.assertNotIn("PER historique",self.read())
        self.assertNotIn("Marge nette (%)",self.read())
