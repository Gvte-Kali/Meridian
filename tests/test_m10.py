"""Financial acceptance tests. Isolated synthetic data only."""
import io
import sqlite3
import unittest
from datetime import date, timedelta
from decimal import Decimal as D
from types import SimpleNamespace
from portfolio import accounts, banking, budget, journal, schedule, reminders, bank_csv


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""PRAGMA foreign_keys=ON;
          CREATE TABLE profile(id INTEGER PRIMARY KEY, archived INTEGER DEFAULT 0);
          INSERT INTO profile(id) VALUES(1),(2);
          CREATE TABLE login_user(id INTEGER PRIMARY KEY, enabled INTEGER);
          INSERT INTO login_user VALUES(1,1);""")
        for module in (accounts, banking, schedule, reminders, budget):
            module.migrate(self.db)
        self.account()

    def account(self, name="A", **kw):
        fields = dict(name=name, kind="Courant", currency="EUR", balance="640",
                      valued="2024-01-01", share="100")
        accounts.save(self.db, 1, {**fields, **kw})

    def plan(self, action="plan_new", **kw):
        fields = dict(action=action, scope_profile="1", item="1", period="2024-02",
                      starts="2024-01-01", name="Test", account="1", kind="Dépense",
                      category="", note="", due="28", amount="200", enabled="yes")
        schedule.handle(self.db, 1, {**fields, **kw})

    def pay(self, amount, item="1", account="1"):
        journal.manual(self.db, 1, 1, dict(account=account, booked="2024-02-20", amount=amount))
        entry = self.db.execute("SELECT max(id) FROM bank_entry").fetchone()[0]
        self.plan("plan_pay", item=item, entry=str(entry))

    def view(self, period="2024-02"):
        return schedule.calendar_view(self.db,1,period,use_cycle=True)

    def test_cycles(self):
        for mode,day in (("civil",1),("start",3),("middle",15),("end",28),("end",31),("middle",29)):
            settings = dict(mode=mode, day=day)
            for i in range(1500):
                stamp = date(2023,12,1)+timedelta(days=i)
                month = schedule.cycle_month(stamp,settings)
                start,end = schedule.cycle_bounds(month,settings)
                self.assertTrue(start<=stamp<end)
                self.assertEqual(end,schedule.cycle_bounds(schedule.shift_month(month,1),settings)[0])
        self.assertEqual(schedule.cycle_bounds("2027-01",dict(mode="end",day=28)),
                         (date(2026,12,28),date(2027,1,28)))

    def test_fixed(self):
        self.plan(amount="130")
        self.pay("-130")
        self.assertEqual(self.view()["lines"][0]["remaining"],0)
        with self.assertRaises(ValueError):
            self.pay("-120")

    def test_variable(self):
        self.plan(variable="yes")
        for n in (80,35,42):
            self.pay(str(-n))
        r = self.view()["lines"][0]
        self.assertEqual((r["actual_total"], r["remaining"]),(157,43))
        self.pay("-73")
        r = self.view()["lines"][0]
        self.assertEqual((r["actual_total"], r["remaining"], r["overrun"]),(230,0,30))
        self.plan("plan_unpay")
        self.assertEqual(self.view()["lines"][0]["remaining"],200)

    def test_reserves(self):
        for kind,n in (("Dépense",180),("Dépense",120),("Plan d’épargne",150),("Salaire",100)):
            self.plan(kind=kind,amount=str(n),variable="yes" if n==120 else "")
        lines=self.view()["lines"]
        r,=schedule.treasury(self.db,1,lines,"2024-02-01","2024-03-01","2024-02-05")
        self.assertEqual((r["reserved"],r["available"],r["closing"],r["minimum"]),(450,190,290,190))
        self.assertEqual(accounts.overview(self.db,1)["rows"][0]["balance"],640)

    def test_stop_keeps_history(self):
        self.plan(kind="Plan d’épargne")
        self.plan("plan_delete",period="2099-01")
        self.assertEqual(len(self.view()["lines"]),1)
        self.assertFalse(self.view("2099-01")["lines"])

    def test_archive(self):
        self.plan()
        accounts.save(self.db,1,dict(action="account_archive",account="1"))
        self.assertFalse(self.view()["lines"])

    def test_transit(self):
        self.account("B")
        self.plan(kind="Virement interne",destination="2")
        self.pay("-200")
        lines=self.view()["lines"]
        a,b=schedule.treasury(self.db,1,lines,"2024-02-01","2024-03-01","2024-02-21")
        self.assertEqual((a["reserved"],b["income"]),(0,200))

    def test_future_partial(self):
        self.plan(variable="yes")
        self.db.execute("INSERT INTO bank_batch(account,actor,source,state,added,skipped) VALUES(1,1,'test','active',1,0)")
        self.db.execute("INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount) VALUES(1,'x','x','2099-02-03','-3')")
        self.db.execute("INSERT INTO partial_payment VALUES(1,'2099-02',1)")
        with self.assertRaises(ValueError):
            self.plan("plan_version",period="2099-01",amount="500")

    def test_partial_legacy_case(self):
        self.plan(variable="yes",amount="100",due="31")
        self.pay("-92.50")
        total = self.view()["totals"]["EUR"]
        self.assertEqual((total["actual"],total["remaining"],total["variance"]),(D("92.50"),D("7.50"),0))

    def test_received_transfer(self):
        self.account("B")
        self.plan(kind="Virement interne",destination="2")
        self.pay("-200")
        journal.manual(self.db,1,1,dict(account="2",booked="2024-02-20",amount="200"))
        journal.handle(self.db,1,1,dict(action="entry_classify",scope_profile="1",
            entry="1",previous="À classer",category="Virement",partner="2"))
        a,b=schedule.treasury(self.db,1,self.view()["lines"],"2024-02-01","2024-03-01","2024-02-21")
        self.assertEqual((a["reserved"],b["income"],b["closing"]),(0,0,840))

    def test_once_and_future(self):
        self.plan(kind="Plan d’épargne",starts="2099-01-15",ends="2099-04-30")
        self.plan("plan_version",period="2099-02",edit_scope="once",enabled="")
        self.plan("plan_version",period="2099-03",amount="310")
        self.assertFalse(self.view("2099-02")["totals"])
        self.assertEqual(self.view("2099-01")["totals"]["EUR"]["investments"],200)
        self.assertEqual(self.view("2099-04")["totals"]["EUR"]["investments"],310)
        self.assertFalse(self.view("2099-05")["lines"])

    def test_partial_reminder(self):
        from datetime import datetime, UTC
        self.plan(variable="yes")
        self.pay("-80")
        self.db.execute("INSERT INTO reminder_rule(actor,owner,item,enabled,zone,clock,delays) VALUES(1,1,0,1,'Europe/Paris','09:00','0')")
        now=datetime(2024,2,28,12,tzinfo=UTC)
        reminders.tick(self.db,now)
        self.assertEqual(D(self.db.execute("SELECT amount FROM reminder WHERE visible").fetchone()[0]),120)
        self.pay("-120")
        reminders.tick(self.db,now)
        self.assertFalse(self.db.execute("SELECT 1 FROM reminder WHERE visible").fetchall())

    def test_savings_excluded_even_after_manual_classification(self):
        self.plan(kind="Plan d’épargne")
        self.pay("-200")
        self.db.execute("UPDATE bank_entry SET category='Dépense fixe' WHERE id=1")
        result=budget.summary(self.db,1,"2024-02","EUR")
        self.assertEqual((result["expenses"],result["excluded"]),(0,1))
        self.assertEqual(accounts.overview(self.db,1)["rows"][0]["balance"],440)

    def test_suspended_and_wrong_account(self):
        self.account("B")
        self.plan(enabled="")
        with self.assertRaises(ValueError):
            self.pay("-1")
        self.plan()
        with self.assertRaises(ValueError):
            self.pay("-1",item="2",account="2")
        with self.assertRaises(ValueError):
            self.plan("plan_pay",item="2",period="2024-03",entry="1")
        with self.assertRaises(ValueError):
            self.plan("plan_pay",item="2",scope_profile="2",entry="1")

    def test_cash_shortfall_and_distinct_currencies(self):
        self.account("B",currency="USD",balance="-5")
        self.plan(amount="700")
        self.plan(kind="Salaire",amount="100")
        a,b=schedule.treasury(self.db,1,self.view()["lines"],"2024-02-01","2024-03-01","2024-02-28")
        self.assertEqual((a["shortfall"],a["shortfall_date"],a["closing"]),(60,"2024-02-28",40))
        self.assertEqual((b["currency"],b["available"],b["shortfall"]),("USD",-5,5))

    def test_cycle_real_and_forecast(self):
        self.plan("cycle_save",mode="end",cycle_day="28")
        self.plan(starts="2024-12-28",ends="2024-12-28",kind="Salaire",amount="1000")
        self.plan(due="27",starts="2025-01-27",ends="2025-01-27")
        for day in ("2024-12-27","2024-12-28","2025-01-27","2025-01-28"):
            journal.manual(self.db,1,1,dict(account="1",booked=day,amount="-15"))
        self.db.execute("UPDATE bank_entry SET category='Frais'")
        self.assertEqual(budget.view(self.db,1,"2025-01")["groups"][0]["now"]["expenses"],30)
        self.assertEqual([r["when"] for r in self.view("2025-01")["lines"]],["2024-12-28","2025-01-27"])
