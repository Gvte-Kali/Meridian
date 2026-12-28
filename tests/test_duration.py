"""Civil term boundaries, independent of salary periods."""
from datetime import date
import unittest
from portfolio import schedule, plans
from tests import test_m10


class Duration(unittest.TestCase):
    plan = test_m10.Acceptance.plan
    account = test_m10.Acceptance.account
    view = test_m10.Acceptance.view
    setUp = test_m10.Acceptance.setUp

    def test_end_month(self):
        for kind in schedule.KINDS:
            if kind=="Virement interne":
                self.account(name="B")
            self.plan(kind=kind,starts="2026-12-01",due="15",end_month="2027-03",
                      destination="2" if kind=="Virement interne" else "")
        self.assertEqual([x["when"] for x in self.view("2027-03")["lines"]],["2027-03-15"]*6)
        self.assertFalse(self.view("2027-04")["lines"])

    def test_leap_year_and_salary(self):
        self.db.execute("INSERT INTO budget_cycle VALUES(1,'end',28)")
        for day in ("29","30","31"):
            self.plan(due=day,end_month="2027-02")
            self.plan(due=day,end_month="2028-02")
        self.assertEqual([x["when"] for x in self.view("2027-03")["lines"]],["2027-02-28"]*6)
        self.assertEqual([x["when"] for x in self.view("2028-03")["lines"]],["2028-02-29"]*3)
        self.assertFalse(self.view("2028-04")["lines"])
        self.plan(due="31",end_month="2026-12")
        self.assertEqual(self.view("2027-01")["lines"][-1]["when"],"2026-12-31")

    def test_extension_preserves_salary_versions(self):
        self.plan(kind="Salaire",amount="1980",end_month="2099-04")
        self.plan("plan_version",period="2099-03",amount="2100")
        self.plan("plan_version",period="2099-04",amount="2200",edit_scope="once")
        self.plan("plan_duration",previous_end="2099-04-30",end_month="2099-06")
        for month,value in [("02","1980"),("03","2100"),("04","2200"),("06","2100")]:
            line,=self.view("2099-"+month)["lines"]
            self.assertEqual((line["id"],line["amount"]),(1,value))
        self.assertFalse(self.view("2099-07")["lines"])
        self.plan("plan_duration",previous_end="2099-06-30",unlimited="yes")
        self.assertTrue(self.view("2100-01")["lines"])

    def test_protection(self):
        self.plan()
        self.db.execute("INSERT INTO confirmed_occurrence VALUES(1,'2099-05')")
        with self.assertRaises(ValueError):
            self.plan("plan_duration",end_month="2099-04")
        with self.assertRaises(ValueError):
            self.plan("plan_duration",end_month="2024-01")
        with self.assertRaises(ValueError):
            schedule.handle(self.db,2,dict(scope_profile="2",item="1",action="plan_duration",end_month="2099-09"))
        self.assertTrue(self.view("2099-05")["lines"][0]["confirmed"])

    def test_migration(self):
        self.plan(due="31")
        self.db.execute("UPDATE recurring SET ends='2028-02-10'")
        self.db.execute("DROP TABLE recurring_end_migration")
        for _ in range(2):
            schedule.migrate(self.db)
        self.assertEqual(tuple(self.db.execute("SELECT * FROM recurring_end_migration").fetchone()),
                         (1,"2028-02-10","2028-02-29","2028-02-29"))
        self.assertTrue(self.view("2028-02")["lines"])
        self.assertFalse(self.view("2028-03")["lines"])

    def test_investment_plan(self):
        self.db.executescript("""CREATE TABLE book(id INTEGER PRIMARY KEY,owner,name,kind);
           INSERT INTO book VALUES(1,1,'test','PEA');
           CREATE TABLE instrument(isin TEXT PRIMARY KEY);
           INSERT INTO instrument VALUES('TEST');""")
        plans.migrate(self.db)
        plans.save(self.db,1,dict(action="saving_create",scope_profile="1",starts="2099-01-31",
                   end_month="2099-02",kind="Programmé",frequency="Mensuel",amount="50",book="1",isin="TEST",enabled="yes"))
        self.assertEqual(list(plans.dates(plans.portfolio(self.db,1)[0],date(2099,2,1),date(2099,3,31))),["2099-02-28"])
        self.db.execute("INSERT INTO plan_fill VALUES(1,'2099-02-28','synthetic')")
        form=dict(action="saving_duration",scope_profile="1",plan="1",previous_end="2099-02-28")
        with self.assertRaises(ValueError):
            plans.save(self.db,1,dict(form,end_month="2099-01"))
        plans.save(self.db,1,dict(form,end_month="2099-04"))
        self.assertEqual(plans.portfolio(self.db,1)[0]["ends"],"2099-04-30")

    def test_partial_and_full_links(self):
        for variable in ("yes",""):
            self.plan(variable=variable)
        self.db.execute("INSERT INTO bank_batch(account,actor,source,state,added,skipped) VALUES(1,1,'test','active',2,0)")
        for item,table in ((1,"partial_payment"),(2,"paid")):
            self.db.execute("INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount) VALUES(1,?,'x','2099-03-01','-10')",(item,))
            self.db.execute(f"INSERT INTO {table} VALUES(?,'2099-03',?)",(item,item))
            with self.assertRaises(ValueError):
                self.plan("plan_duration",item=str(item),end_month="2099-02")
            self.plan("plan_duration",item=str(item),end_month="2099-04")
            self.assertEqual(len(schedule.payments(self.db,item,"2099-03")),1)
