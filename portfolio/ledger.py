import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal as D

from . import trade
from .resale import ExitPrices, exit_prices


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def number(value, zero=False):
    value = value.strip().replace(",", ".")
    if (
        not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,10})?", value)
        or not zero
        and not D(value)
    ):
        raise ValueError("Nombre invalide ou nul.")
    return D(value)


def valid_isin(code):
    if not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", code):
        return False
    digits = "".join(str(int(c, 36)) for c in code)
    return (
        sum(
            sum(map(int, str(int(c) * (1 + i % 2))))
            for i, c in enumerate(reversed(digits))
        )
        % 10
        == 0
    )


def events(db, owner, incoming=None):
    mapped = {}
    for batch in db.execute(
        "SELECT * FROM batch WHERE owner=? AND (state='validé' OR id=?) ORDER BY id",
        (owner, incoming),
    ):
        for event in json.loads(batch["events"]):
            book = batch["pea" if event["account_type"] == "PEA" else "other"]
            uid = event["transaction_id"]
            if mapped.setdefault(uid, (book, event)) != (book, event):
                raise ValueError("UUID en conflit ou déjà associé à un autre portefeuille.")
    return sorted(mapped.values(), key=lambda pair: pair[1]["datetime"])


def positions(db, owner, *, entries=None):
    books = {
        b["id"]: b for b in db.execute("SELECT * FROM book WHERE owner=?", (owner,))
    }
    if entries is None:
        entries = events(db, owner)
    whole = {r[0] for r in db.execute("SELECT holding FROM whole_security")}
    rows = {}
    totals = defaultdict(lambda: [D(0), D(0), D(0)])
    for movement in db.execute(
        """SELECT m.* FROM movement m JOIN holding h ON m.holding=h.id
                                  JOIN book b ON b.id=h.book WHERE b.owner=?""",
        (owner,),
    ):
        for i, field in enumerate(("fees", "realized", "dividend")):
            totals[movement["holding"]][i] += D(movement[field])
    for key, book in books.items():
        state = trade.reconstruct([event for dest, event in entries if dest == key])
        for pos in state["positions"]:
            code = pos["isin"]
            rows[key, code] = dict(
                pos, name=code, book=key, label=book["name"], manual=False
            )
        for h in db.execute("SELECT * FROM holding WHERE book=?", (key,)):
            if (key, h["isin"]) in rows:
                raise ValueError(
                    "Instantané et historique incompatibles sur cette ligne."
                )
            rows[key, h["isin"]] = {
                "isin": h["isin"],
                "quantity": D(h["units"]),
                "cost": D(h["cost"]),
                "name": h["name"],
                "book": key,
                "label": book["name"],
                "manual": True,
                "whole": h["id"] in whole,
                "fees": totals[h["id"]][0],
                "realized": totals[h["id"]][1],
                "dividend": totals[h["id"]][2],
            }
    metadata = {r["isin"]: r for r in db.execute("SELECT * FROM instrument")}
    quotes = {q["isin"]: q for q in db.execute("SELECT * FROM quote")}
    sources = {q["isin"]: q for q in db.execute("SELECT * FROM quote_source")}
    closes = {r["isin"]:r for r in db.execute("SELECT * FROM previous_close")}
    daily = {r["isin"]:r for r in db.execute("SELECT * FROM daily_close")}
    daily_enabled = db.execute("SELECT 1 FROM config WHERE key='eod_enabled' AND value='1'").fetchone() is not None
    from . import operations
    operations.annotate(db,owner,rows)
    for row in rows.values():
        if row.get("buy_units"):
            row["acquisition_average"] = row["buy_notional"] / row["buy_units"]
        if row["isin"] in closes and operations.valid_after_split(row,closes[row["isin"]]):
            close = closes[row["isin"]]
            row.update(previous_close=D(close["price"]), close_session=close["session"], close_source=close["source"])
        row["kind"] = books[row["book"]]["kind"]
        info = metadata.get(row["isin"])
        if info:
            row["name"] = info["name"]
            row["ticker"] = info["ticker"]
            row["logo"] = info["logo"]
        has_daily = row["isin"] in daily and operations.valid_after_split(row,daily[row["isin"]])
        if has_daily:
            close = daily[row["isin"]]
            row.update(previous_close=D(close["price"]),close_session=close["session"],close_source="EODHD",close_fetched=close["fetched"],close_mic=close["mic"])
        qty = row["quantity"]
        if row["cost"] is None:
            row["quantity"] = None
            continue
        if qty:
            row["average"] = row["cost"] / qty
            quote = quotes.get(row["isin"])
            if daily_enabled and has_daily:
                close = daily[row["isin"]]
                value = D(close["price"])*qty
                row.update(price=D(close["price"]),at=close["fetched"],source="EODHD · clôture",value=value,gain=value-row["cost"])
            elif row.get("close_source")=="Manuel":
                value=row["previous_close"]*qty
                row.update(price=row["previous_close"],source="Clôture manuelle",value=value,gain=value-row["cost"])
            elif quote and operations.valid_after_split(row,quote):
                value = D(quote["price"]) * qty
                row.update(
                    price=D(quote["price"]),
                    at=quote["at"],
                    source=sources[row["isin"]]["provider"] if row["isin"] in sources and sources[row["isin"]]["at"] == quote["at"] else "Manuel",
                    value=value,
                    gain=value - row["cost"],
                )
            elif row.get("splits"):
                row["needs_quote"] = True
    return rows


def hypothetical(form):
    units = number(form["hyp_units"])
    price = number(form["hyp_price"])
    fee = number(form["hyp_fee"], True)
    row = {"name": "Simulation libre", "quantity": units, "cost": units * price + fee}
    if form.get("hyp_quote"):
        row["price"] = number(form["hyp_quote"])
    return row


def sale_quantity(held, value, unit="titles"):
    """Percentages refer to units held, not value or profit."""
    if held is None or held <= 0:
        raise ValueError("Quantité détenue indisponible.")
    if unit not in ("titles", "percent"):
        raise ValueError("Unité de quantité invalide.")
    if not value:
        return held
    amount = number(value)
    if unit == "percent":
        if amount > 100:
            raise ValueError("Pourcentage de titres : maximum 100 %.")
        from decimal import ROUND_DOWN
        # Keep at most ten fractional digits, never oversell.
        sold = held if amount == 100 else (held * amount / 100).quantize(D("0.0000000001"), rounding=ROUND_DOWN)
    else:
        sold = amount
    if not 0 < sold <= held:
        raise ValueError("Quantité à vendre nulle ou supérieure à la position.")
    return sold


def simulate(row, form):
    held = row["quantity"]
    cost = row["cost"]
    if not held or not cost:
        raise ValueError("Historique insuffisant.")
    sold = sale_quantity(held, form.get("sold"), form.get("sold_unit","titles"))
    fee = number(form["fee"], True)
    rate = number(form["rate"], True) / 100
    envelope = row.get("kind", form.get("envelope"))
    if envelope in ("CTO", "PEA"):
        fee, rate = D(1), D(0)
    tick = number(form["tick"])
    basis = cost * sold / held

    def prices(goal):
        fixed = exit_prices(cost=cost, held=held, sold=sold, fee=fee, rate=rate, tick=tick, goal=goal)
        if envelope != "PEA":
            return fixed
        capped = exit_prices(cost=cost, held=held, sold=sold, fee=D(0), rate=D(".005"), tick=tick, goal=goal)
        return ExitPrices(*(min(getattr(fixed, k), getattr(capped, k)) for k in ("break_even", "profitable", "target")))

    if form["unit"] not in ("€","%"):
        raise ValueError("Unité de bénéfice invalide.")
    goal = number(form["goal"], True)
    if form["unit"] == "%":
        goal *= basis / 100
    margin = number(form.get("margin","0"), True)
    tax_rate = D(".314") if envelope == "CTO" else D(0)
    goal_tax = form.get("goal_tax","before")
    if goal_tax not in ("before","after"):
        raise ValueError("Objectif fiscal invalide.")
    gross_goal = goal/(1-tax_rate) if goal_tax=="after" else goal
    result = prices(gross_goal+margin)
    gross = row["price"] * sold if "price" in row else None
    sale_fee = (min(fee, gross * D(".005")) if envelope == "PEA" else fee + gross * rate) if gross is not None else None
    gain = gross - sale_fee - basis if gross is not None else None
    target_gross = result.target * sold
    target_fee = min(fee, target_gross * D(".005")) if envelope == "PEA" else fee + target_gross * rate
    gross_profit = target_gross - target_fee - basis
    tax_rate = D(".314") if envelope == "CTO" else D(0)
    tax = max(D(0),gross_profit) * tax_rate
    return {
        "basis":basis, "goal":goal, "goal_tax":goal_tax, "gross_goal":gross_goal, "margin":margin, "liquidities":target_gross-target_fee, "target_gross":target_gross, "gross_profit":gross_profit,
        "tax":tax, "tax_rate":tax_rate*100, "net_profit":gross_profit-tax, "envelope":envelope,
        "net_return":(gross_profit-tax)/basis*100 if basis else None,
        "result": result,
        "gain": gain,
        "sale_fee": sale_fee,
        "target_fee": min(fee, result.target * sold * D(".005")) if envelope == "PEA" else fee + result.target * sold * rate,
        "sold": sold, "held":held, "sold_pct":sold/held*100, "remaining":held-sold,
        "recover": prices(cost - basis).target,
    }


def manual_change(row, form, *, converted=None):
    if not row["manual"]:
        raise ValueError("Cette ligne est gérée par import.")
    side = form["side"]
    amount = converted if converted is not None else number(form["amount"])
    fees = number(form["fees"], True)
    quantity, cost = row["quantity"], row["cost"]
    units = D(0) if side == "dividende" else number(form["quantity"])
    if row.get("whole"):
        from .operations import require_whole
        require_whole(units)
    realized = dividend = D(0)
    if side == "achat":
        quantity += units
        cost += units * amount + fees
    elif side == "vente" and units <= quantity:
        removed = cost if units == quantity else cost * units / quantity
        realized = units * amount - fees - removed
        cost -= removed
        quantity -= units
    elif side == "dividende":
        dividend = amount - fees
    else:
        raise ValueError("Opération ou quantité invalide.")
    return quantity, cost, units, amount, fees, realized, dividend


def projection(form):
    initial = number(form["initial"], True)
    monthly = number(form["monthly"], True)
    years = int(form["years"])
    inflation = number(form["inflation"], True) / 100
    annual = number(form["annual"], True) / 100
    target = number(form["capital_goal"], True)
    if not 1 <= years <= 60 or max(inflation, annual) > 1:
        raise ValueError("Durée de 1 à 60 ans et taux de 0 à 100 %.")
    scenarios = []
    for rate in sorted({D(0), annual, annual + D(".02")}):
        factor = (1 + rate) ** (D(1) / 12)
        balance = initial
        reached = 0 if initial >= target else None
        for month in range(1, years * 12 + 1):
            balance = balance * factor + monthly
            if reached is None and balance >= target:
                reached = month
        scenarios.append(
            {
                "rate": rate * 100,
                "balance": balance,
                "real": balance / (1 + inflation) ** years,
                "invested": initial + monthly * 12 * years,
                "reached": reached,
            }
        )
    return scenarios
