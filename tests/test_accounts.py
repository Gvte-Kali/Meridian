import sqlite3
import unittest
from decimal import Decimal
from portfolio import accounts


class Accounts(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""PRAGMA foreign_keys=ON;
            CREATE TABLE profile(id INTEGER PRIMARY KEY);
            INSERT INTO profile VALUES(1),(2);""")
        accounts.migrate(self.db)
        from portfolio import banking
        banking.migrate(self.db)
        from portfolio import schedule
        schedule.migrate(self.db)
        self.form = dict(name="Test",bank="Banque",kind="Joint",currency="EUR",
                         balance="100,01",share="50",valued="2025-01-31")

    def save(self, **kwargs):
        accounts.save(self.db,1,{**self.form,**kwargs})

    def test_share_debt_and_currency(self):
        self.save()
        self.save(name="Dette",kind="Dette",balance="20",share="100")
        self.save(name="USD",currency="USD")
        totals = accounts.overview(self.db,1)["totals"]
        self.assertEqual(totals["EUR"],dict(gross=Decimal("50.01"),debt=20,net=Decimal("30.01")))
        self.assertEqual(totals["USD"]["net"],Decimal("50.01"))

    def test_history_and_scope(self):
        self.save()
        self.save(account="1",balance="30")
        self.save(account="1",balance="5",valued="2024-01-01")
        result = accounts.overview(self.db,1)
        self.assertEqual(result["totals"]["EUR"]["net"],15)
        self.assertEqual(len(result["rows"][0]["history"]),3)
        self.assertFalse(accounts.overview(self.db,2)["rows"])
        archive = dict(action="account_archive",account="1")
        with self.assertRaises(ValueError):
            accounts.save(self.db,2,archive)
        self.save(**archive)
        self.assertFalse(accounts.overview(self.db,1)["totals"])
        self.assertEqual(len(accounts.overview(self.db,1)["rows"][0]["history"]),3)

    def test_invalid_inputs(self):
        for args in [dict(balance="NaN"),dict(share="101"),dict(kind="Dette",balance="-3"),
                     dict(currency="E"),dict(valued="2025-02-29")]:
            with self.assertRaises(ValueError):
                self.save(**args)
        self.assertFalse(accounts.overview(self.db,1)["rows"])

    def test_wealth(self):
        from portfolio import wealth
        self.db.executescript("""CREATE TABLE book(id INTEGER PRIMARY KEY,owner INTEGER,kind TEXT,name TEXT);
            CREATE TABLE cash_balance(book INTEGER, amount TEXT);
            INSERT INTO book VALUES(1,1,'CURRENT','Compte'),(2,2,'CURRENT','Autre');
            INSERT INTO cash_balance VALUES(1,'25'),(2,'500');""")
        self.save()
        self.save(name="Dette",kind="Dette",balance="20",share="100")
        self.save(name="USD",currency="USD")
        pos = dict(quantity=1,kind="PEA",isin="SYNTH",cost=Decimal(500))
        data = wealth.totals(self.db,1,[pos,dict(pos,value=Decimal(40))])
        self.assertEqual(data["EUR"]["gross"],Decimal("115.01"))
        self.assertEqual(data["EUR"]["net"],Decimal("95.01"))
        self.assertEqual(data["EUR"]["missing"],["SYNTH"])
        self.assertEqual(data["USD"]["net"],Decimal("50.01"))
