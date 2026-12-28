"""Synthetic formats and migration safety."""
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED
from types import SimpleNamespace
from portfolio import accounts, admin, bank_csv, banking


class Formats(unittest.TestCase):
    def workbook(self, second=False, broken=False):
        from openpyxl import Workbook
        wb = Workbook()
        wb.active.sheet_state = "hidden"
        for sheet in [wb.active, wb.create_sheet("Compte")]:
            sheet.append(["Date","Débit","Crédit","Dev","Libellé"])
            sheet.append(["10/02/2025",12.5,None,"EUR","Test"])
            if broken:
                sheet.append([None, 50, None, "EUR", "Sans date"])
        if second:
            wb.active.sheet_state="visible"
        data = io.BytesIO()
        wb.save(data)
        return data.getvalue()

    def test_sheets(self):
        source, rows = bank_csv.parse(self.workbook(),"EUR")
        self.assertEqual((source,len(rows),rows[0]["amount"]),("Crédit Mutuel XLSX",1,"-12.50"))
        with self.assertRaises(ValueError):
            bank_csv.parse(self.workbook(second=True),"EUR")

    def test_missing_date(self):
        with self.assertRaises(ValueError):
            bank_csv.parse(self.workbook(broken=True),"EUR")

    def test_archives(self):
        for entry in ("xl/workbook.xml","[Content_Types].xml"):
            data=io.BytesIO()
            with ZipFile(data,"w",compression=ZIP_DEFLATED) as z:
                z.writestr(entry,"<broken>")
            with self.assertRaises(ValueError):
                bank_csv.parse(data.getvalue(),"EUR")
        data=io.BytesIO()
        with ZipFile(data,"w",compression=ZIP_DEFLATED) as z:
            for n in range(1001):
                z.writestr(str(n),"")
        with self.assertRaisesRegex(ValueError,"volumineux"):
            bank_csv.parse(data.getvalue(),"EUR")

    def test_revolut(self):
        raw = ("Date de fin;Montant;Devise;Description;État;Frais;Solde\n"
               "03/02/2025 11:00:00;-5,50;EUR;Test;TERMINÉ;0;90,50\n"
               ";-5;EUR;En cours;EN ATTENTE;0;\n;-3;EUR;Test;ANNULÉ;0;")
        for codec in ("cp1252","utf-8-sig"):
            for sep in (b";",b"\t"):
                _, rows = bank_csv.parse(raw.encode(codec).replace(b";",sep),"EUR")
                self.assertEqual([(r["amount"],r["statement_balance"]) for r in rows],[("-5.50","90,50")])


class Migration(unittest.TestCase):
    def test_pre_m1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.multiple(admin,ROOT=root,DB=root/"portfolio.sqlite"):
                admin.initialize()
                with closing(admin.connect()) as db,db:
                    owner=db.execute("SELECT id FROM profile LIMIT 1").fetchone()[0]
                    accounts.save(db,owner,dict(name="Compte",bank="",kind="Joint",currency="EUR",balance="100",valued="2024-01-01",share="50"))
                    for table in ("bank_balance_mark","partial_payment","recurrence_override","budget_cycle"):
                        db.execute("DROP TABLE "+table)
                admin.initialize()
                admin.initialize()
                self.assertEqual(len(list(root.glob("before-v4-*.sqlite"))),1)
                with closing(admin.connect()) as db,db:
                    self.assertEqual(accounts.overview(db,owner)["rows"][0]["amount"],50)
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                    self.assertEqual(db.execute("SELECT count(*) FROM manual_mark").fetchone()[0],1)

    def test_end_of_day(self):
        with closing(sqlite3.connect(":memory:")) as db,db:
            db.row_factory=sqlite3.Row
            db.executescript("PRAGMA foreign_keys=ON;CREATE TABLE profile(id INTEGER PRIMARY KEY);INSERT INTO profile VALUES(1);")
            accounts.migrate(db)
            banking.migrate(db)
            from portfolio import schedule
            schedule.migrate(db)
            def mark(day,balance):
                accounts.save(db,1,dict(account="1" if day!="01" else "",name="A",kind="Joint",currency="EUR",
                    balance=balance,valued="2024-02-"+day,share="50"))
            def balance():
                return accounts.overview(db,1)["rows"][0]["balance"]
            def submit(action,**kw):
                ctx={}
                banking.handle(db,1,1,dict(action=action,account="1",scope_profile="1",**kw),ctx)
                return ctx.get("bank_preview")
            def upload(raw,amount="",day=""):
                data=("date,montant,devise,id\n"+raw).encode()
                p=submit("bank_preview",statement=SimpleNamespace(file=io.BytesIO(data)))
                submit("bank_confirm",review=p["token"],statement_balance=amount,balance_date=day)
            mark("01","100")
            lines="2024-01-30,10,EUR,a\n2024-02-01,10,EUR,b\n2024-02-02,-120,EUR,c"
            upload(lines)
            self.assertEqual(balance(),-20)
            upload(lines,"70","2024-02-02")
            self.assertEqual(balance(),70)
            upload("2024-01-21,55,EUR,x","155","2024-01-21")
            self.assertEqual(balance(),70)
            submit("bank_void",batch="2",agree="yes")
            self.assertEqual(balance(),-20)
            mark("03","200")
            submit("bank_void",batch="1",agree="yes")
            self.assertEqual(balance(),200)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
