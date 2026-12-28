import io
import sqlite3
import unittest
from types import SimpleNamespace
from portfolio import accounts, banking, bank_csv

HEADER = "Date;Montant;Devise;ID;Libellé\n"
A = "01/02/2025;-1,20;EUR;a;Privé\n"
B = "2025-01-30;1 024,03;EUR;b;=SUM(1)\n"


class Banking(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            "PRAGMA foreign_keys=ON; CREATE TABLE profile(id INTEGER PRIMARY KEY); INSERT INTO profile VALUES(1),(2);"
        )
        accounts.migrate(self.db)
        banking.migrate(self.db)
        from portfolio import schedule

        schedule.migrate(self.db)
        accounts.save(
            self.db,
            1,
            dict(
                name="Test",
                kind="Courant",
                currency="EUR",
                balance="1",
                share="100",
                valued="2024-01-01",
            ),
        )
        self.db.commit()

    def run_form(self, action, actor=1, owner=1, **kw):
        context = {}
        with self.db:
            banking.handle(
                self.db,
                owner,
                actor,
                dict(action=action, account="1", scope_profile=str(owner), **kw),
                context,
            )
        return context.get("bank_preview")

    def preview(self, text):
        return self.run_form(
            "bank_preview",
            statement=SimpleNamespace(file=io.BytesIO((HEADER + text).encode())),
        )

    def test_overlap_void_and_privacy(self):
        p = self.preview(A)
        self.assertNotIn(
            "Privé", self.db.execute("SELECT payload FROM bank_batch").fetchone()[0]
        )
        self.run_form("bank_confirm", review=p["token"])
        self.assertEqual(self.preview(A)["added"], 0)
        p = self.preview(A + B)
        self.assertEqual(p["added"], 1)
        self.run_form("bank_confirm", review=p["token"])
        self.run_form(
            "bank_void", batch=banking.history(self.db, 1)[0]["id"], agree="yes"
        )
        self.assertEqual(self.preview(A + B)["added"], 1)
        self.assertFalse(banking.history(self.db, 2))

    def test_conflict_replay_and_scope(self):
        p = self.preview(A)
        for args in [dict(actor=2), dict(owner=2)]:
            with self.assertRaises(ValueError):
                self.run_form("bank_confirm", review=p["token"], **args)
        self.run_form("bank_confirm", review=p["token"])
        with self.assertRaises(ValueError):
            self.run_form("bank_confirm", review=p["token"])
        with self.assertRaises(ValueError):
            self.preview(A.replace("1,20", "1,21"))

    def test_formats(self):
        for sep in (";", "\t"):
            rows = bank_csv.parse(
                (HEADER + A + B).replace(";", sep).encode("cp1252"), "EUR"
            )[1]
            self.assertEqual([r["amount"] for r in rows], ["1024.03", "-1.20"])
        raw = b'Date,Montant,Devise\n2025-01-01,"1,234.50",EUR\n'
        self.assertEqual(bank_csv.parse(raw, "EUR")[1][0]["amount"], "1234.50")

    def test_invalid(self):
        for text in (
            "",
            HEADER,
            HEADER + A + A,
            HEADER + A.replace("EUR", "USD"),
            HEADER + A.replace("1,20", "NaN"),
            HEADER + A.replace("01/02", "30/02"),
            HEADER + "x",
            "x" * (bank_csv.LIMIT + 1),
        ):
            with self.assertRaises(ValueError):
                bank_csv.parse(text.encode(), "EUR")

    def test_adapter_formats(self):
        rev = "Completed Date,Amount,Currency,Description,State,Fee\n2025-01-30 10:11:12,-2.50,EUR,Test,COMPLETED,0"
        cm = "Date;Débit;Crédit;Devise;Libellé\n01/02/2025;10,70;;EUR;Test\n02/02/2025;;15;EUR;Test"
        self.assertEqual(bank_csv.parse(rev.encode(), "EUR")[1][0]["amount"], "-2.50")
        self.assertEqual(
            [x["amount"] for x in bank_csv.parse(cm.encode(), "EUR")[1]],
            ["-10.70", "15.00"],
        )
        for text in [
            rev.replace("COMPLETED", "PENDING"),
            rev[:-1] + "1",
            cm.replace(";;", ";10;"),
        ]:
            with self.assertRaises(ValueError):
                bank_csv.parse(text.encode(), "EUR")
        from portfolio.trade import HEADERS

        with self.assertRaisesRegex(ValueError, "Historique"):
            bank_csv.parse(",".join(HEADERS).encode(), "EUR")

    def test_transfer(self):
        from portfolio import journal

        accounts.save(
            self.db,
            1,
            dict(
                name="Autre",
                kind="Courant",
                currency="EUR",
                balance="1",
                share="100",
                valued="2024-01-01",
            ),
        )
        for i, value in [("1", "-100"), ("2", "100")]:
            journal.handle(
                self.db,
                1,
                1,
                dict(
                    action="entry_manual",
                    account=i,
                    scope_profile="1",
                    booked="2025-01-01",
                    amount=value,
                ),
            )
        self.assertEqual(len(journal.page(self.db, 1, "0")["rows"][0]["choices"]), 1)
        self.assertFalse(journal.page(self.db, 2, "0")["rows"])
        self.db.commit()
        link = dict(
            action="entry_classify",
            scope_profile="1",
            entry="1",
            previous="À classer",
            category="Revenu",
            partner="2",
        )
        with self.assertRaises(ValueError):
            journal.handle(self.db, 2, 1, {**link, "scope_profile": "2"})
        with self.db:
            journal.handle(self.db, 1, 1, link)
        self.assertTrue(all(x["linked"] for x in journal.page(self.db, 1, "0")["rows"]))
        with self.assertRaises(ValueError):
            self.run_form("bank_void", batch="1", agree="yes")
        journal.handle(
            self.db, 1, 1, {**link, "action": "entry_unlink", "previous": "Interne #2"}
        )
        self.run_form("bank_void", batch="1", agree="yes")
        self.assertEqual(journal.entries(self.db, 1)[0]["category"], "À classer")

    def test_budget(self):
        from portfolio import budget, journal

        budget.migrate(self.db)
        for k, v in [
            ("Revenu", "100"),
            ("Dépense fixe", "-55.55"),
            ("Remboursement", "5"),
            ("Virement", "500"),
            ("Plan", "-30"),
            ("Revenu", "-1"),
        ]:
            journal.manual(
                self.db, 1, 1, dict(account="1", booked="2024-01-02", amount=v)
            )
            self.db.execute(
                "UPDATE bank_entry SET category=? WHERE id=last_insert_rowid()", (k,)
            )
        budget.save(
            self.db,
            1,
            dict(
                scope_profile="1",
                period="2024-01",
                currency="EUR",
                category="Dépense fixe",
                amount="60",
            ),
        )
        group = budget.view(self.db, 1, "2024-01")["groups"][0]
        self.assertEqual(group["before"]["month"], "2023-12")
        now = group["now"]
        self.assertEqual(str(now["capacity"]), "49.45")
        self.assertEqual(str(now["rate"]), "49.45")
        self.assertEqual(now["missing"], 1)
        self.assertEqual(str(now["lines"][0]["gap"]), "4.45")
        self.assertFalse(budget.view(self.db, 2, "2024-01")["groups"])

    def plan(self, variable="yes"):
        from portfolio import schedule

        schedule.handle(
            self.db,
            1,
            dict(
                action="plan_new",
                scope_profile="1",
                period="2024-01",
                starts="2024-01-01",
                account="1",
                kind="Dépense",
                name="Test",
                note="",
                category="",
                due="31",
                amount="100",
                enabled="yes",
                variable=variable,
            ),
        )

    def test_calendar(self):
        from portfolio import schedule, journal

        for day in (29, 30, 31):
            self.assertEqual(schedule.due("2024-02", day).day, 29)
            self.assertEqual(schedule.due("2025-02", day).day, 28)
        self.plan(variable="")  # Fixed debit paid at a different amount
        journal.manual(
            self.db, 1, 1, dict(account="1", booked="2024-02-25", amount="-92.50")
        )
        schedule.handle(
            self.db,
            1,
            dict(
                action="plan_pay",
                item="1",
                period="2024-02",
                scope_profile="1",
                entry="1",
            ),
        )
        self.db.commit()
        totals = schedule.calendar_view(self.db, 1, "2024-02")["totals"]["EUR"]
        self.assertEqual(totals["remaining"], 0)
        self.assertEqual(str(totals["variance"]), "-7.50")
        with self.assertRaises(ValueError):
            self.run_form("bank_void", batch="1", agree="yes")
        change = dict(
            action="plan_version",
            scope_profile="1",
            period="2099-01",
            item="1",
            due="15",
            amount="95",
            enabled="yes",
        )
        schedule.handle(self.db, 1, change)
        self.assertEqual(
            schedule.calendar_view(self.db, 1, "2098-12")["totals"]["EUR"]["out"], 100
        )
        self.assertEqual(
            schedule.calendar_view(self.db, 1, "2099-02")["totals"]["EUR"]["out"], 95
        )
        self.assertFalse(schedule.calendar_view(self.db, 2, "2099-02")["lines"])

    def test_reminders(self):
        from datetime import datetime
        from portfolio import reminders

        self.plan()
        self.db.executescript(
            """ALTER TABLE profile ADD COLUMN archived INTEGER DEFAULT 0;
            CREATE TABLE login_user(id INTEGER PRIMARY KEY,enabled INTEGER);
            INSERT INTO login_user VALUES(1,1),(2,1);"""
        )
        reminders.migrate(self.db)
        form = dict(
            action="reminder_rule",
            scope_profile="1",
            item="0",
            zone="Europe/Paris",
            enabled="yes",
            delays="0,1,1",
            clock="02:30",
        )
        reminders.save(self.db, 1, 1, form)

        def run(stamp):
            now = datetime.fromisoformat(stamp + "+00:00")
            reminders.tick(self.db, now)
            return reminders.view(self.db, 1, 1, now)["alerts"]

        self.assertFalse(run("2024-03-30T01:29"))
        self.assertEqual(run("2024-03-30T01:30")[0]["left"], 1)
        self.assertEqual(run("2024-03-31T01:00")[0]["left"], 0)
        run("2024-03-31T01:00")
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM reminder").fetchone()[0], 2
        )
        now = datetime.fromisoformat("2024-03-31T01:00+00:00")
        self.assertFalse(reminders.view(self.db, 1, 2, now)["alerts"])
        self.assertFalse(reminders.view(self.db, 2, 1, now)["alerts"])
        reminders.save(
            self.db,
            1,
            1,
            dict(
                action="dismiss",
                item="1",
                scope_profile="1",
                due="2024-03-31",
                delay="0",
            ),
        )
        self.assertFalse(run("2024-03-31T02:00"))
        reminders.save(self.db, 1, 1, {**form, "item": "1", "delays": "2"})
        self.assertEqual(run("2024-04-28T10:00")[0]["left"], 2)
        reminders.save(self.db, 1, 1, {**form, "item": "1", "enabled": "no"})
        self.assertFalse(run("2024-04-29T10:00"))
        with self.assertRaises(ValueError):
            reminders.save(self.db, 1, 1, {**form, "zone": "../etc"})
