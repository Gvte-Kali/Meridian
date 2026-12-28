"""Non-empty M1–M9 tables, restored into a separate temporary database."""
from contextlib import closing
from datetime import datetime, UTC
from io import BytesIO
from pathlib import Path
import secrets
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from portfolio import accounts, admin, banking, reminders, schedule


def snapshot():
    tables = ("manual_account", "manual_mark", "bank_entry", "bank_batch", "bank_balance_mark",
              "recurring", "recurrence_version", "recurrence_override", "budget_cycle",
              "paid", "partial_payment", "reminder", "reminder_rule")
    with closing(admin.connect()) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        data = {t: db.execute("SELECT * FROM "+t+" ORDER BY rowid").fetchall() for t in tables}
        assert all(data.values())
        return data


def seed(db):
    db.execute("""INSERT INTO login_user(username,salt,password,revision,created)
                  VALUES('synthetic','test','test','1',CURRENT_TIMESTAMP)""")
    accounts.save(db,1,dict(name="A",kind="Courant",currency="EUR",balance="500",
                            valued="2024-01-01",share="100"))
    statement = BytesIO(b"Date,Montant,Devise\n2024-02-02,-100,EUR\n2024-02-05,-80,EUR")
    context = {}
    scope = dict(scope_profile="1",account="1")
    banking.handle(db,1,1,dict(scope,action="bank_preview",statement=SimpleNamespace(file=statement)),context)
    banking.handle(db,1,1,dict(scope,action="bank_confirm",review=context["bank_preview"]["token"],
                               statement_balance="320",balance_date="2024-02-05"),{})
    schedule.handle(db,1,dict(scope,action="cycle_save",period="2024-02",mode="start",cycle_day="2"))
    for item, amount in (("1","100"),("2","200")):
        fields = dict(scope,item=item,kind="Dépense",name="Test "+item,starts="2024-01-01",
                      category="",note="",enabled="yes",amount=amount,due="20",
                      variable="yes" if item=="2" else "",period="2024-02")
        schedule.handle(db,1,dict(fields,action="plan_new"))
        schedule.handle(db,1,dict(fields,action="plan_pay",entry=item))
        schedule.handle(db,1,dict(fields,action="plan_version",period="2099-01",edit_scope="once"))
    reminders.save(db,1,1,dict(scope,item="0",action="reminder_rule",delays="0",
                               zone="Europe/Paris",clock="09:00",enabled="yes"))
    reminders.tick(db,datetime(2024,2,20,12,tzinfo=UTC))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.multiple(
        admin,ROOT=Path(tmp),DB=Path(tmp)/"source.sqlite"
    ), patch("getpass.getpass",return_value=secrets.token_urlsafe(24)):
        admin.initialize()
        with closing(admin.connect()) as db,db:
            seed(db)
        before=snapshot()
        admin.archive("backup")
        admin.DB=Path(tmp)/"restored.sqlite"
        admin.archive("restore")
        admin.initialize()
        assert snapshot()==before
        print("M10 encrypted restore OK",len(before))
