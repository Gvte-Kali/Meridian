"""Non-additive goal views of current balances; no assumed investment return."""

from decimal import Decimal as D, ROUND_CEILING
from datetime import date
from . import accounts, ledger, schedule
from .bank_csv import money


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS wealth_goal(
        id INTEGER PRIMARY KEY,owner INTEGER NOT NULL REFERENCES profile,name TEXT NOT NULL,
        target TEXT NOT NULL,currency TEXT NOT NULL,deadline TEXT,monthly TEXT NOT NULL,
        archived INTEGER NOT NULL DEFAULT 0)""")
    db.execute("""CREATE TABLE IF NOT EXISTS goal_source(
        goal INTEGER NOT NULL REFERENCES wealth_goal, account INTEGER REFERENCES manual_account,
        book INTEGER REFERENCES book, CHECK((account IS NULL)!=(book IS NULL)),
        UNIQUE(goal,account), UNIQUE(goal,book))""")


def sources(db, owner, rows):
    data = {}
    for a in accounts.overview(db, owner)["rows"]:
        if not a["archived"] and a["kind"] not in ("Dette", "Crédit", "Dette personnelle"):
            data["a" + str(a["id"])] = (a["name"], a["currency"], a["amount"])
    for book in db.execute(
        """SELECT b.id,b.name,b.kind,c.amount FROM book b LEFT JOIN cash_balance c
        ON b.id=c.book WHERE owner=? AND kind IN ('PEA','CTO','CURRENT','LIVRET_A')""",
        (owner,),
    ):
        if book["kind"] in ("PEA", "CTO"):
            values = [
                p.get("value") if p.get("currency", "EUR") == "EUR" else None
                for p in rows
                if p["book"] == book["id"] and p["quantity"] != 0
            ]
            value = sum(values, D(0)) if None not in values else None
        else:
            value = D(book["amount"]) if book["amount"] is not None else None
        data["b" + str(book["id"])] = (book["name"], "EUR", value)
    return data


def save(db, owner, form):
    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    if form["action"] == "goal_archive":
        db.execute(
            "UPDATE wealth_goal SET archived=1 WHERE id=? AND owner=?",
            (form["goal"], owner),
        )
        return
    selected = set(form.getlist("source"))
    data = sources(db, owner, ledger.positions(db, owner).values())
    if (
        not selected
        or not selected <= data.keys()
        or len({data[k][1] for k in selected}) != 1
    ):
        raise ValueError("Choisissez au moins un compte, dans une seule devise.")
    target, monthly = money(form["target"]), money(form["monthly"])
    name = form["name"].strip()
    if not 1 <= len(name) <= 100 or target <= 0 or monthly < 0:
        raise ValueError("Vérifiez le nom et les montants.")
    deadline = (
        date.fromisoformat(form["deadline"]).isoformat()
        if form.get("deadline")
        else None
    )
    goal = db.execute(
        """INSERT INTO wealth_goal(owner,name,target,currency,deadline,monthly)
        VALUES(?,?,?,?,?,?)""",
        (
            owner,
            name,
            str(target),
            data[next(iter(selected))][1],
            deadline,
            str(monthly),
        ),
    ).lastrowid
    for key in selected:
        db.execute(
            "INSERT INTO goal_source VALUES(?,?,?)",
            (
                goal,
                key[1:] if key[0] == "a" else None,
                key[1:] if key[0] == "b" else None,
            ),
        )


def view(db, owner, rows, today):
    data = sources(db, owner, rows)
    goals = []
    for g in db.execute(
        "SELECT * FROM wealth_goal WHERE owner=? AND archived=0", (owner,)
    ):
        keys = [
            "a" + str(a) if a else "b" + str(b)
            for a, b in db.execute(
                "SELECT account,book FROM goal_source WHERE goal=?", (g["id"],)
            )
        ]
        selected = [data.get(k, ("Compte indisponible", None, None)) for k in keys]
        current = progress = estimate = None
        if selected and all(v is not None for _, _, v in selected):
            current = sum(v for _, _, v in selected)
            target, monthly = D(g["target"]), D(g["monthly"])
            progress = (100 * current / target).quantize(D(".01"))
            if current >= target:
                estimate = "Atteint"
            elif monthly:
                n = int(
                    ((target - current) / monthly).to_integral_value(
                        rounding=ROUND_CEILING
                    )
                )
                y, m = divmod(today.year * 12 + today.month - 1 + n, 12)
                if y <= 9999:
                    estimate = schedule.due(f"{y:04d}-{m+1:02d}", today.day).isoformat()
        goals.append(
            dict(
                g,
                current=current,
                progress=progress,
                estimate=estimate,
                labels=[s[0] for s in selected],
            )
        )
    return dict(sources=data, items_list=goals)
