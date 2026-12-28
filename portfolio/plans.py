"""Savings intentions and explicit links to broker fills. No execution."""

from datetime import date, timedelta
import calendar
from decimal import Decimal
from . import ledger, imports, schedule, terms
from .bank_csv import money

FREQUENCIES = ("Hebdomadaire", "Deux fois par mois", "Mensuel", "Trimestriel")
KINDS = ("Programmé", "Saveback", "Round-up")


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS saving_plan(
        id INTEGER PRIMARY KEY, book INTEGER NOT NULL REFERENCES book,
        isin TEXT NOT NULL REFERENCES instrument, kind TEXT NOT NULL,
        starts TEXT NOT NULL, ends TEXT, frequency TEXT NOT NULL)""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS plan_change(
        id INTEGER PRIMARY KEY, plan INTEGER NOT NULL REFERENCES saving_plan,
        recorded TEXT DEFAULT CURRENT_TIMESTAMP, amount TEXT NOT NULL, enabled INTEGER NOT NULL)"""
    )
    db.execute("CREATE INDEX IF NOT EXISTS changes_by_plan ON plan_change(plan,id)")
    db.execute("""CREATE TABLE IF NOT EXISTS plan_fill(
        plan INTEGER NOT NULL REFERENCES saving_plan, due TEXT NOT NULL,
        uid TEXT NOT NULL, PRIMARY KEY(plan,due), UNIQUE(plan,uid))""")

    def additional(row, old, end):
        return list(dates(dict(row,ends=end.isoformat()),old+timedelta(days=1),end))
    terms.migrate(db,"saving_plan",additional)


def dates(plan, first, last):
    start = date.fromisoformat(plan["starts"])
    first = max(first, start)
    if plan["ends"]:
        last = min(last, date.fromisoformat(plan["ends"]))
    for i in range((last - first).days + 1):
        d = first + timedelta(days=i)
        months = (d.year - start.year) * 12 + d.month - start.month
        freq = plan["frequency"]
        if freq == "Hebdomadaire":
            match = (d - start).days % 7 == 0
        elif freq == "Deux fois par mois":
            match = d.day in (1, 15)
        else:
            match = (freq == "Mensuel" or months % 3 == 0) and d == schedule.due(
                d.isoformat()[:7], start.day
            )
        if match:
            yield d.isoformat()


def portfolio(db, owner):
    return db.execute(
        """SELECT p.*,b.name FROM saving_plan p JOIN book b ON b.id=p.book
        WHERE b.owner=? ORDER BY p.id DESC""",
        (owner,),
    ).fetchall()


def purchases(db, owner):
    benefits = imports.benefits(db, owner)
    return {
        e["transaction_id"]: dict(
            e, book=book, kind=benefits.get(e["transaction_id"], "Programmé")
        )
        for book, e in ledger.events(db, owner)
        if e["type"] == "BUY"
    }


def eligible(plan, e, when):
    return (
        plan["book"] == e["book"]
        and plan["isin"] == e["isin"]
        and plan["kind"] == e["kind"]
        and e["currency"] == "EUR"
        and abs((date.fromisoformat(e["date"]) - when).days) <= 3
    )


def save(db, owner, form):
    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    action = form["action"]
    if action == "saving_create":
        start = date.fromisoformat(form["starts"])
        end = terms.parse(form)
        if (
            form["frequency"] not in FREQUENCIES
            or form["kind"] not in KINDS
            or (end and end < start)
            or not db.execute(
                """SELECT 1 FROM book
                WHERE owner=? AND id=? AND kind IN ('PEA','CTO')""",
                (owner, form["book"]),
            ).fetchone()
            or not db.execute(
                "SELECT 1 FROM instrument WHERE isin=?", (form["isin"],)
            ).fetchone()
        ):
            raise ValueError(
                "Vérifiez le titre, le portefeuille, la fréquence et les dates."
            )
        ident = db.execute(
            """INSERT INTO saving_plan(book,isin,kind,starts,ends,frequency)
            VALUES(?,?,?,?,?,?)""",
            (
                form["book"],
                form["isin"],
                form["kind"],
                start.isoformat(),
                end.isoformat() if end else None,
                form["frequency"],
            ),
        ).lastrowid
    else:
        plan = next(
            (p for p in portfolio(db, owner) if str(p["id"]) == form["plan"]), None
        )
        if not plan:
            raise ValueError("Plan inconnu.")
        ident = plan["id"]
        if action == "saving_duration":
            end = terms.parse(form)
            terms.validate(plan,end,form)
            if end and db.execute("SELECT 1 FROM plan_fill WHERE plan=? AND due>?",
                                  (ident,end.isoformat())).fetchone():
                raise ValueError("Un achat ultérieur est déjà rapproché.")
            db.execute("UPDATE saving_plan SET ends=? WHERE id=?",(end.isoformat() if end else None,ident))
            return
        if action == "saving_unlink":
            db.execute(
                "DELETE FROM plan_fill WHERE plan=? AND due=?", (ident, form["due"])
            )
            return
        if action == "saving_link":
            when = date.fromisoformat(form["due"])
            e = purchases(db, owner).get(form["uid"])
            if (
                not e
                or not eligible(plan, e, when)
                or not list(dates(plan, when, when))
                or db.execute(
                    """SELECT 1 FROM plan_fill f JOIN saving_plan p ON f.plan=p.id
                        JOIN book b ON b.id=p.book WHERE b.owner=? AND f.uid=?""",
                    (owner, form["uid"]),
                ).fetchone()
            ):
                raise ValueError("Achat absent, incompatible ou déjà rapproché.")
            db.execute(
                "INSERT INTO plan_fill VALUES(?,?,?)",
                (ident, when.isoformat(), form["uid"]),
            )
            return
    amount = money(form["amount"])
    if amount <= 0:
        raise ValueError("Montant positif requis.")
    db.execute(
        "INSERT INTO plan_change(plan,amount,enabled) VALUES(?,?,?)",
        (ident, str(amount), int(form.get("enabled") == "yes")),
    )


def view(db, owner, today):
    plans = []
    orders = purchases(db, owner)
    following = today.replace(
        year=today.year + 1,
        day=min(today.day, calendar.monthrange(today.year + 1, today.month)[1]),
    )
    last = following - timedelta(days=1)
    first = today.replace(day=1)
    used = {
        r[0]
        for r in db.execute(
            """SELECT f.uid FROM plan_fill f JOIN saving_plan p
        ON p.id=f.plan JOIN book b ON b.id=p.book WHERE b.owner=?""",
            (owner,),
        )
    }
    for p in portfolio(db, owner):
        history = db.execute(
            "SELECT * FROM plan_change WHERE plan=? ORDER BY id DESC", (p["id"],)
        ).fetchall()
        current = history[0]
        amount = Decimal(current["amount"])
        upcoming = [d for d in dates(p, today, last) if current["enabled"]]
        links = dict(
            db.execute("SELECT due,uid FROM plan_fill WHERE plan=?", (p["id"],))
        )
        options = []
        for uid, e in orders.items():
            if uid in used or e["isin"] != p["isin"] or e["book"] != p["book"]:
                continue
            actual = date.fromisoformat(e["date"])
            for d in dates(
                p,
                date.fromordinal(max(1, actual.toordinal() - 3)),
                date.fromordinal(min(date.max.toordinal(), actual.toordinal() + 3)),
            ):
                if d not in links and eligible(p, e, date.fromisoformat(d)):
                    options.append(dict(due=d, uid=uid, order=e))
        future = [d for d in upcoming if d not in links or links[d] not in orders]
        next_due = next(iter(future), None)
        if current["enabled"] and not next_due and p["starts"] > last.isoformat():
            start = date.fromisoformat(p["starts"])
            next_due = next(
                dates(
                    p,
                    start,
                    date.fromordinal(min(date.max.toordinal(), start.toordinal() + 31)),
                ),
                None,
            )
        plans.append(
            dict(
                p,
                migration=db.execute("SELECT * FROM saving_plan_end_migration WHERE item=?",(p["id"],)).fetchone(),
                history=history,
                current=current,
                next_due=next_due,
                month=amount * sum(d[:7] == first.isoformat()[:7] for d in future),
                year=amount * len(future),
                options=options,
                fills=[(d, orders.get(uid)) for d, uid in sorted(links.items())],
            )
        )
    return dict(
        plans=plans,
        kinds=KINDS,
        frequencies=FREQUENCIES,
        today=today.isoformat(),
        until=last,
    )
