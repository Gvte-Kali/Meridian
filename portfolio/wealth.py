"""Profile-level observed balances. Never project missing quotes from cost."""

from datetime import date
from decimal import Decimal
from . import accounts, admin, budget, ledger, performance


def migrate(db):
    db.execute(
        """CREATE TABLE IF NOT EXISTS wealth_mark(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile,
        recorded TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, currency TEXT NOT NULL,
        gross TEXT NOT NULL, debt TEXT NOT NULL, net TEXT NOT NULL, missing INTEGER NOT NULL)"""
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS wealth_history ON wealth_mark(owner,id DESC)"
    )


def totals(db, owner, positions):
    groups = {}

    def add(code, kind, value, label):
        g = groups.setdefault(
            code,
            dict(
                gross=Decimal(0),
                debt=Decimal(0),
                net=Decimal(0),
                breakdown={},
                missing=[],
                observed=0,
            ),
        )
        if value is None:
            g["missing"].append(label)
            return
        g["observed"] += 1
        g["gross"] += max(0, value)
        g["debt"] -= min(0, value)
        g["net"] += value
        parts = g["breakdown"]
        parts[kind] = parts.get(kind, Decimal(0)) + value

    for a in accounts.overview(db, owner)["rows"]:
        if not a["archived"]:
            add(a["currency"], a["kind"], a["amount"], a["name"])
    for row in db.execute(
        """SELECT b.name,b.kind,c.amount FROM book b
            LEFT JOIN cash_balance c ON b.id=c.book WHERE b.owner=?""",
        (owner,),
    ):
        if row["kind"] in admin.CASH_KINDS:
            value = Decimal(row["amount"]) if row["amount"] is not None else None
            add(
                "EUR",
                "Livret A" if row["kind"] == "LIVRET_A" else "Courant",
                value,
                row["name"],
            )
    for p in positions:
        if p["quantity"] != 0:
            currency = p.get("currency", "EUR")
            add(
                currency,
                "Titres · " + p["kind"],
                p.get("value") if currency == "EUR" else None,
                p["isin"],
            )
    return groups


def record(db, owner, form):
    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    data = totals(db, owner, ledger.positions(db, owner).values())
    for currency, g in data.items():
        if g["observed"]:
            db.execute(
                """INSERT INTO wealth_mark(owner,currency,gross,debt,net,missing)
                VALUES(?,?,?,?,?,?)""",
                (
                    owner,
                    currency,
                    str(g["gross"]),
                    str(g["debt"]),
                    str(g["net"]),
                    len(g["missing"]),
                ),
            )


def chart_start(today, months):
    from calendar import monthrange
    year, month = divmod(today.year * 12 + today.month - 1 - months, 12)
    return date(year, month + 1, min(today.day, monthrange(year, month + 1)[1]))


def view(db, owner, rows, period="all"):
    groups = totals(db, owner, rows)
    from .schedule import cycle_month, cycle_settings
    settings = cycle_settings(db,owner)
    month = cycle_month(date.today(),settings)
    for code, g in groups.items():
        g["budget"] = budget.summary(db, owner, month, code, settings)
    history = db.execute(
        """SELECT * FROM wealth_mark WHERE owner=? ORDER BY id DESC LIMIT 50""",
        (owner,),
    ).fetchall()
    if period not in ("1", "3", "12", "all"):
        period = "all"
    start = chart_start(date.today(), int(period)).isoformat() if period != "all" else ""
    visible = db.execute(
        """SELECT currency,net,missing,recorded FROM wealth_mark
           WHERE owner=? AND recorded>=? ORDER BY id DESC""", (owner, start)
    ).fetchall()
    return dict(
        period=period,
        groups=groups,
        history=history,
        evolution=evolution(visible),
        flows=[dict(name=g["book"]["name"], attribution=performance.attribution(g["rows"]))
               for g in performance.series(db,owner) if g["rows"]],
        available=any(g["observed"] for g in groups.values()),
    )


def evolution(history):
    """Use actual recorded snapshots in order. Never connect missing values."""
    lines = {}
    for mark in reversed(history):
        lines.setdefault(mark["currency"],[]).append(mark)
    result = []
    for currency,marks in lines.items():
        values = [Decimal(r["net"]) for r in marks]
        if len(values)<2:
            continue
        low,high = min(values),max(values)
        points = []
        for i,(r,value) in enumerate(zip(marks,values)):
            x = 12+Decimal(776)*i/(len(values)-1)
            y = 90 if high==low else 165-150*(value-low)/(high-low)
            points.append(dict(x=f"{x:.2f}",y=f"{y:.2f}",day=r["recorded"],
                               net=value,partial=r["missing"]>0))
        result.append(dict(currency=currency,points=points,low=low,high=high,
                           change=values[-1]-values[0],
                           partial=any(p["partial"] for p in points)))
    return result
