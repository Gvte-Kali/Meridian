"""Actual cash flows and explicit monthly spending limits by currency."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from . import journal
from .bank_csv import money

SPENDING = ("Dépense fixe", "Dépense variable", "Prélèvement", "Frais")
INCOME = ("Revenu", "Dividende", "Intérêts", "Saveback")


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS budget_limit(
        owner INTEGER NOT NULL REFERENCES profile, period TEXT NOT NULL,
        currency TEXT NOT NULL, category TEXT NOT NULL, amount TEXT NOT NULL,
        PRIMARY KEY(owner,period,currency,category))""")
    db.execute("CREATE INDEX IF NOT EXISTS entry_pair ON bank_entry(amount,booked)")


def period(value):
    try:
        return date.fromisoformat(value + "-01").isoformat()[:7]
    except ValueError:
        raise ValueError("Mois invalide.") from None


def currencies(db, owner):
    return [
        r[0]
        for r in db.execute(
            """SELECT DISTINCT currency FROM manual_account
        WHERE owner=? AND kind NOT IN ('Dette','Crédit','Dette personnelle') ORDER BY currency""",
            (owner,),
        )
    ]


def save(db, owner, form):
    amount = money(form["amount"])
    if (
        str(owner) != form["scope_profile"]
        or form["category"] not in SPENDING
        or form["currency"] not in currencies(db, owner)
        or amount < 0
    ):
        raise ValueError("Plafond ou profil invalide.")
    db.execute(
        """INSERT INTO budget_limit VALUES(?,?,?,?,?)
        ON CONFLICT(owner,period,currency,category) DO UPDATE SET amount=excluded.amount""",
        (
            owner,
            period(form["period"]),
            form["currency"],
            form["category"],
            str(amount),
        ),
    )


def summary(db, owner, month, currency, settings=None):
    from .schedule import cycle_bounds
    start,end = cycle_bounds(month, settings or dict(mode="civil",day=1))
    rows = journal.entries(
        db,
        owner,
        " AND e.booked >= ? AND e.booked < ? AND a.currency=?",
        (start.isoformat(), end.isoformat(), currency), tracked=True,
    )
    # Explicit matches take precedence over a later generic category.
    # Unlinking restores the original classification without rewriting the journal.
    matched = dict(db.execute(
        """SELECT p.entry,r.kind FROM paid p JOIN recurring r ON r.id=p.item
           JOIN bank_entry e ON e.id=p.entry JOIN bank_batch b ON b.id=e.batch
           WHERE r.owner=? AND r.account=b.account AND b.state='active'
             AND e.booked>=? AND e.booked<?""",
        (owner,start.isoformat(),end.isoformat())))
    limits = {
        r[0]: Decimal(r[1])
        for r in db.execute(
            """SELECT category,amount FROM budget_limit
        WHERE owner=? AND period=? AND currency=?""",
            (owner, month, currency),
        )
    }
    spent = dict.fromkeys(SPENDING, Decimal(0))
    revenue = refunds = contributions = Decimal(0)
    missing = transfers = excluded = 0
    for row in rows:
        kind, amount = row["category"], Decimal(row["amount"])
        purpose = matched.get(row["id"])
        if purpose=="Virement interne" or kind.startswith("Interne #") or kind == "Virement":
            transfers += 1
        elif purpose in ("Plan d’épargne","Épargne"):
            excluded += 1
        elif purpose=="Salaire" and amount > 0:
            revenue += amount
        elif kind in SPENDING and amount < 0:
            spent[kind] -= amount
        elif (purpose=="Contribution" or kind == "Contribution") and amount > 0:
            contributions += amount
        elif kind in INCOME and amount > 0:
            revenue += amount
        elif kind == "Remboursement" and amount > 0:
            refunds += amount
        elif kind in ("Plan", "Achat de titres", "Vente de titres", "Round-up"):
            excluded += 1
        else:
            missing += 1
    expenses = sum(spent.values()) - refunds
    capacity = revenue + contributions - expenses
    rate = (
        (capacity * 100 / revenue).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        if revenue
        else None
    )
    lines = [
        dict(
            kind=k,
            actual=v,
            limit=limits.get(k),
            gap=limits[k] - v if k in limits else None,
        )
        for k, v in spent.items()
    ]
    return dict(
        month=month,
        start=start.isoformat(), end=date.fromordinal(end.toordinal()-1).isoformat(),
        lines=lines,
        revenue=revenue,
        contributions=contributions,
        refunds=refunds,
        expenses=expenses,
        capacity=capacity,
        rate=rate,
        missing=missing,
        transfers=transfers,
        excluded=excluded,
        count=len(rows),
    )


def view(db, owner, requested):
    from .schedule import cycle_settings, cycle_month
    settings = cycle_settings(db,owner)
    try:
        current = period(requested)
        if current < "0002-01" or current > "9998-12":
            raise ValueError
    except ValueError:
        current = cycle_month(date.today(),settings)
    previous = date.fromordinal(
        date.fromisoformat(current + "-01").toordinal() - 1
    ).isoformat()[:7]
    return dict(
        month=current,
        kinds=SPENDING,
        groups=[
            dict(
                currency=c,
                now=summary(db, owner, current, c, settings),
                before=summary(db, owner, previous, c, settings),
            )
            for c in currencies(db, owner)
        ],
    )
