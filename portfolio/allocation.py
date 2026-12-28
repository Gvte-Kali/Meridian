"""Look at securities only. Country is domicile, not fund look-through."""

from decimal import Decimal as D
from .bank_csv import money


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS target_weight(
        owner INTEGER NOT NULL REFERENCES profile, isin TEXT NOT NULL,
        weight TEXT NOT NULL, PRIMARY KEY(owner,isin))""")


def save(db, owner, form):
    from . import ledger

    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    weight = money(form["weight"])
    code = form["isin"]
    if not 0 <= weight <= 100 or code not in {
        p["isin"] for p in ledger.positions(db, owner).values()
    }:
        raise ValueError("Titre ou poids cible invalide.")
    db.execute(
        """INSERT INTO target_weight VALUES(?,?,?)
                ON CONFLICT(owner,isin) DO UPDATE SET weight=excluded.weight""",
        (owner, code, str(weight)),
    )


def percentage(value, total):
    return (100 * value / total).quantize(D(".01")) if total else None


def view(db, owner, rows):
    facts = {r["isin"]: dict(r) for r in db.execute("SELECT * FROM instrument_fact")}
    targets = {
        r[0]: D(r[1])
        for r in db.execute(
            "SELECT isin,weight FROM target_weight WHERE owner=?", (owner,)
        )
    }
    dims = {
        label: {}
        for label in (
            "Instrument",
            "Enveloppe",
            "Type",
            "Pays",
            "Secteur",
            "Devise de valorisation",
        )
    }
    missing, held = [], {}
    for r in rows:
        if r["quantity"] == 0:
            continue
        code = r["isin"]
        if r.get("value") is None or r.get("currency", "EUR") != "EUR":
            missing.append(code)
            continue
        data = facts.get(code, {})
        values = (
            code,
            r["kind"],
            data.get("asset"),
            data.get("country"),
            data.get("sector"),
            "EUR",
        )
        for group, key in zip(dims.values(), values):
            key = key or "Non renseigné"
            group[key] = group.get(key, D(0)) + r["value"]
        held[code] = r
    total = sum(dims["Instrument"].values(), D(0))
    breakdown = {}
    for label, group in dims.items():
        breakdown[label] = dict(
            coverage=percentage(total - group.get("Non renseigné", 0), total),
            lines=[
                (k, v, percentage(v, total))
                for k, v in sorted(group.items(), key=lambda x: -x[1])
            ],
        )
    assets = []
    for code, value in sorted(dims["Instrument"].items()):
        target = targets.get(code, D(0))
        assets.append(
            dict(
                isin=code,
                name=held[code]["name"],
                price=held[code]["price"],
                value=value,
                weight=percentage(value, total),
                target=target,
                gap=target - percentage(value, total) if total else None,
            )
        )
    return dict(
        total=total,
        breakdown=breakdown,
        assets=assets,
        missing=missing,
        assigned=sum((a["target"] for a in assets), D(0)),
    )


def rebalance(data, budget, fee, fractional):
    from decimal import ROUND_DOWN, ROUND_UP

    if budget <= 0 or fee < 0:
        raise ValueError("Apport positif et frais non négatifs requis.")
    if data["missing"] or data["assigned"] != 100 or not data["total"]:
        raise ValueError(
            "Renseignez tous les cours et répartissez exactement 100 % des cibles."
        )
    assets = data["assets"]
    if any(a["price"] <= 0 for a in assets):
        raise ValueError("Cours non positif.")
    deficits = [
        max(D(0), a["target"] * (data["total"] + budget) / 100 - a["value"])
        for a in assets
    ]
    needed = sum(deficits)
    purchases = []
    left = budget
    fees = D(0)
    for a, deficit in zip(assets, deficits):
        cap = min(
            left, (budget * deficit / needed).quantize(D(".01"), rounding=ROUND_DOWN)
        )
        step = D("0.0000000001") if a["isin"] in fractional else D(1)
        qty = (max(D(0), cap - fee) / a["price"]).quantize(step, rounding=ROUND_DOWN)
        cost = (qty * a["price"]).quantize(D(".01"), rounding=ROUND_UP)
        charge = fee if qty else D(0)
        left -= cost + charge
        fees += charge
        purchases.append(dict(a, qty=qty, cost=cost, charge=charge))
    invested = data["total"] + sum(x["qty"] * x["price"] for x in purchases)
    for item in purchases:
        item["after"] = percentage(
            item["value"] + item["qty"] * item["price"], invested
        )
        item["remaining_gap"] = item["target"] - item["after"]
    return dict(lines=purchases, left=left, fees=fees, budget=budget)


def simulate(db, owner, form):
    from .ledger import positions

    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    data = view(db, owner, positions(db, owner).values())
    return rebalance(
        data,
        money(form["contribution"]),
        money(form["fee"]),
        set(form.getlist("fraction")),
    )
