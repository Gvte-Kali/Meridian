from datetime import datetime, timezone
from decimal import Decimal as D
import json
import re

from . import trade
from .resale import exit_prices


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def number(value, zero=False):
    value = value.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,10})?", value) or not zero and not D(value):
        raise ValueError("Nombre invalide ou nul.")
    return D(value)


def valid_isin(code):
    if not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", code):
        return False
    digits = "".join(str(int(c,36)) for c in code)
    return sum(sum(map(int,str(int(c)*(1+i%2)))) for i,c in enumerate(reversed(digits))) % 10 == 0


def events(db, owner, incoming=None):
    seen = {}
    mapped = {}
    for batch in db.execute("SELECT * FROM batch WHERE state='validé' OR id=?", (incoming,)):
        for event in json.loads(batch["events"]):
            book = batch["pea" if event["account_type"] == "PEA" else "other"]
            uid = event["transaction_id"]
            if seen.setdefault(uid, (book,event)) != (book,event):
                raise ValueError("UUID en conflit ou déjà associé à un autre portefeuille.")
            if batch["owner"] == owner:
                mapped[uid] = (book,event)
    return sorted(mapped.values(), key=lambda pair: pair[1]["datetime"])


def positions(db, owner):
    books = {b["id"]:b for b in db.execute("SELECT * FROM book WHERE owner=?", (owner,))}
    entries = events(db,owner)
    rows = {}
    for key, book in books.items():
        state = trade.reconstruct([event for dest,event in entries if dest == key])
        for pos in state["positions"]:
            code = pos["isin"]
            rows[key,code] = dict(pos,name=code,book=key,label=book["name"],manual=False)
        for h in db.execute("SELECT * FROM holding WHERE book=?", (key,)):
            if (key,h["isin"]) in rows:
                raise ValueError("Instantané et historique incompatibles sur cette ligne.")
            rows[key,h["isin"]] = dict(isin=h["isin"],quantity=D(h["units"]),cost=D(h["cost"]),
                name=h["name"],book=key,label=book["name"],manual=True,realized=None)
    quotes = {q["isin"]:q for q in db.execute("SELECT * FROM quote")}
    for row in rows.values():
        qty = row["quantity"]
        if row["cost"] is None:
            row["quantity"] = None
            continue
        if qty:
            row["average"] = row["cost"]/qty
            quote = quotes.get(row["isin"])
            if quote:
                value = D(quote["price"])*qty
                row.update(price=D(quote["price"]),at=quote["at"],value=value,gain=value-row["cost"])
    return rows


def simulate(row, form):
    held = row["quantity"]
    sold = number(form["sold"]) if form.get("sold") else held
    cost = row["cost"]
    if not held or not cost:
        raise ValueError("Historique insuffisant.")
    fee = number(form["fee"], True)
    rate = number(form["rate"], True)/100
    tick = number(form["tick"])
    basis = cost*sold/held
    def prices(goal):
        return exit_prices(cost=cost,held=held,sold=sold,fee=fee,rate=rate,tick=tick,goal=goal)
    goal = number(form["goal"], True)
    if form["unit"] == "%":
        goal *= basis/100
    result = prices(goal)
    targets = [(p,prices(basis*p/100).target) for p in (0,1,2,3,5,10,15,20,25,30,50,100)]
    gain = row["price"]*sold*(1-rate)-fee-basis if "price" in row else None
    return dict(result=result,targets=targets,gain=gain,sold=sold,recover=prices(cost-basis).target)
