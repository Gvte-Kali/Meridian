"""Synthetic budget acceptance and global journal tests."""
import io
import time
import unittest
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from portfolio import accounts, banking, envelopes, journal, merchant_rules, schedule
from tests import test_m10


class BudgetValidation(unittest.TestCase):
    plan = test_m10.Acceptance.plan
    account = test_m10.Acceptance.account

    def setUp(self):
        test_m10.Acceptance.setUp(self)
        self.today = date.today().isoformat()
        self.month = self.today[:7]
        self.mark("680.60")
        self.form = dict(scope_profile="1", account="1", period=self.month, starts=self.month+"-01")
        for i, name, amount in [(1,"Courses","200"),(2,"Carburant","100")]:
            journal.category_handle(self.db,1,dict(self.form,action="expense_category_new",name=name))
            envelopes.handle(self.db,1,dict(self.form,action="envelope_new",category=str(i),amount=amount,reserve="yes"))
        self.plan(**self.form,name="Abonnement",amount="23")
        self.plan(**self.form,name="Plan",kind="Plan d’épargne",amount="150")

    def mark(self, amount):
        self.account(account="1",balance=amount,valued=self.today)

    def expense(self, **kw):
        fields=dict(self.form,action="expense_new",booked=self.today,envelope="1",amount="80",after_mark="yes")
        envelopes.declare(self.db,1,{**fields,**kw})

    def upload(self, amount="-80"):
        data=f"date;montant;devise;libellé\n{self.today};{amount};EUR;Marché test\n"
        ctx={}
        banking.handle(self.db,1,1,dict(self.form,action="bank_preview",statement=SimpleNamespace(file=io.BytesIO(data.encode()))),ctx)
        banking.handle(self.db,1,1,dict(self.form,action="bank_confirm",review=ctx["bank_preview"]["token"]),{})

    def check(self, known, estimated, reserve, available="207.60"):
        row=schedule.calendar_view(self.db,1,self.month,use_cycle=True)["treasury"][0]
        self.assertEqual(tuple(row[k] for k in ("bank_balance","balance","reserved","available")),
                         tuple(map(D,(known,estimated,reserve,available))))

    def test_roundtrip(self):
        self.check("680.60","680.60","473")
        self.expense()
        self.check("680.60","600.60","393")
        merchant_rules.remember(self.db,1,"Marché test",2)
        self.upload()
        self.check("600.60","600.60","393")
        row,=journal.page(self.db,1,"0")["rows"]
        self.assertEqual((row["source"],row["expense_category"]),("bank",1))
        self.assertEqual(next(x for x in envelopes.view(self.db,1,self.month)["rows"] if x["id"]==1)["remaining"],120)
        banking.handle(self.db,1,1,dict(self.form,action="bank_void",batch="1",agree="yes"),{})
        self.check("680.60","600.60","393")
        self.mark("600.60")
        self.check("600.60","600.60","393")
        self.assertFalse(self.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_included_edit_delete(self):
        self.expense(after_mark="")
        self.check("680.60","680.60","393","287.60")
        self.expense(action="expense_edit",expense="1",amount="220")
        self.check("680.60","460.60","273","187.60")
        self.expense(action="expense_delete",expense="1")
        self.check("680.60","680.60","473")
        envelopes.handle(self.db,1,dict(self.form,envelope="1",amount="200",action="envelope_edit"))
        self.check("680.60","680.60","273","407.60")

    def test_rules(self):
        merchant_rules.remember(self.db,1," Marché   TEST ",1)
        merchant_rules.remember(self.db,1,"marché test",2)
        self.assertFalse(merchant_rules.rules(self.db,2))
        with self.assertRaises(ValueError):
            merchant_rules.handle(self.db,2,dict(action="merchant_delete",rule="1",scope_profile="2"))
        self.upload()
        self.assertEqual(journal.entries(self.db,1)[0]["expense_category"],2)
        self.db.execute("UPDATE bank_entry SET category='Frais',expense_category=NULL")
        merchant_rules.apply(self.db,1,1)
        self.assertEqual(journal.entries(self.db,1)[0]["category"],"Frais")
        for action in ("merchant_toggle","merchant_delete"):
            merchant_rules.handle(self.db,1,dict(self.form,action=action,rule="1"))
        self.assertFalse(merchant_rules.rules(self.db,1))

    def test_journal_scale(self):
        self.expense()
        self.db.execute("INSERT INTO bank_batch(account,actor,source,state,added,skipped) VALUES(1,1,'test','active',10000,0)")
        self.db.executemany("INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount,label) VALUES(1,?,'x',?,?,?)",
                            ((i,self.today,str(-i),f'Test {i}') for i in range(1,10001)))
        start=time.perf_counter()
        page=journal.page(self.db,1,"200",filters=dict(sort="amount",dir="asc",account="1"))
        self.assertEqual((page["total"],page["rows"][0]["amount"]),(10001,"-1"))
        self.assertEqual(journal.page(self.db,1,"0",filters=dict(q="test 9876",source="bank"))["total"],1)
        print("Journal 10k, deep page + search, seconds",round(time.perf_counter()-start,3))
        self.assertEqual(journal.page(self.db,2,"0")["total"],0)
        self.assertEqual(journal.page(self.db,1,"0",filters=dict(state="declared"))["total"],1)

    def test_favorite_and_archive(self):
        accounts.save(self.db,1,dict(action="account_payment_default",account="1"))
        self.assertEqual(accounts.payment_default(self.db,1)[0],1)
        self.assertIsNone(accounts.payment_default(self.db,2))
        with self.assertRaises(ValueError):
            accounts.save(self.db,2,dict(action="account_archive",account="1"))
        accounts.save(self.db,1,dict(action="account_archive",account="1"))
        self.assertIsNone(accounts.payment_default(self.db,1))
        with self.assertRaises(ValueError):
            self.expense()

    def test_archive_rule_and_recover_missing_label(self):
        merchant_rules.remember(self.db,1,"Marché test",1)
        journal.category_handle(self.db,1,dict(self.form,action="expense_category_toggle",category_id="1"))
        self.upload()
        self.assertIsNone(journal.entries(self.db,1)[0]["expense_category"])
        self.db.execute("UPDATE bank_entry SET label=''")
        self.upload()
        row,=journal.entries(self.db,1)
        self.assertEqual(row["label"],"Marché test")
        self.assertEqual(row["category"],"À classer")

    def test_ambiguous_matches(self):
        self.expense()
        self.expense()
        self.upload()
        self.assertEqual(journal.page(self.db,1,"0")["total"],3)
        self.assertEqual(journal.page(self.db,1,"0",filters=dict(source="declared"))["total"],2)

    def test_manual_confirmation_and_salary(self):
        self.plan(kind="Salaire",amount="1980",due="1",starts="2024-01-01")
        self.plan("plan_confirm",item="3",period="2024-02")
        self.assertFalse(journal.entries(self.db,1))
        from unittest.mock import patch
        class December(date):
            @classmethod
            def today(cls):
                return cls(2026,12,28)
        with patch.object(schedule,"date",December):
            self.plan("plan_version",item="3",period="2027-03",amount="2100",due="1")
        for period,amount in [("2027-02","1980"),("2027-03","2100")]:
            line=next(x for x in schedule.calendar_view(self.db,1,period)["lines"] if x["id"]==3)
            self.assertEqual(line["amount"],amount)
        self.assertTrue(schedule.calendar_view(self.db,1,"2024-02")["lines"][0]["confirmed"])

    def test_cycle_transition(self):
        settings=dict(mode="end",day=28,versions=[dict(mode="end",day=25,period="2027-03")])
        self.assertEqual(schedule.cycle_bounds("2027-02",settings),(date(2027,1,28),date(2027,2,25)))
        self.assertEqual(schedule.cycle_month(date(2027,2,25),settings),"2027-03")
        self.assertEqual(schedule.cycle_month(date(2027,2,24),settings),"2027-02")
