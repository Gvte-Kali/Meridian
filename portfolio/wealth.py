"""Profile-level observed balances. Never project missing quotes from cost."""

from datetime import date
from decimal import Decimal
from . import accounts, admin, budget, ledger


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


def view(db, owner, rows):
    groups = totals(db, owner, rows)
    month = date.today().isoformat()[:7]
    for code, g in groups.items():
        g["budget"] = budget.summary(db, owner, month, code)
    history = db.execute(
        """SELECT * FROM wealth_mark WHERE owner=? ORDER BY id DESC LIMIT 50""",
        (owner,),
    ).fetchall()
    return dict(
        groups=groups,
        history=history,
        available=any(g["observed"] for g in groups.values()),
    )
