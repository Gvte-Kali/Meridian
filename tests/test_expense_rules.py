import sqlite3
from datetime import date
from portfolio import accounts, banking, schedule, merchant_rules, bank_csv

def test_label_dedup_stable():
    raw=b"date;montant;devise;libell\xc3\xa9\n2026-12-28;-12.50;EUR;LIDL\n"
    _, rows=bank_csv.parse(raw,"EUR")
    assert rows[0]["label"]=="LIDL"
    assert rows[0]["uid"]==bank_csv.parse(raw,"EUR")[1][0]["uid"]

def test_cycle_end_month():
    settings={"mode":"end","day":28,"versions":[]}
    assert schedule.cycle_bounds("2027-01",settings)==(date(2026,12,28),date(2027,1,28))

def test_rule_normalization():
    assert merchant_rules.normalize("  LIDL  France ")=="lidl france"

def test_migrations_repeatable():
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    db.execute("CREATE TABLE profile(id INTEGER PRIMARY KEY)")
    for _ in range(2):
        accounts.migrate(db)
        banking.migrate(db)
        schedule.migrate(db)
    assert db.execute("SELECT name FROM sqlite_master WHERE name='declared_expense'").fetchone()
    assert db.execute("SELECT name FROM sqlite_master WHERE name='merchant_rule'").fetchone()
