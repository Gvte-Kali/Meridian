"""Small, explicit data projection for a single-profile reader."""
from datetime import date

from . import budget, ledger, wealth


def summary(db, owner):
    profile = db.execute(
        "SELECT name FROM profile WHERE id=? AND archived=0", (owner,)
    ).fetchone()
    if not profile:
        return None
    positions = list(ledger.positions(db, owner).values())
    totals = wealth.totals(db, owner, positions)
    month = date.today().isoformat()[:7]
    balances = []
    for currency, group in totals.items():
        current = budget.summary(db, owner, month, currency)
        balances.append(dict(
            currency=currency,
            net=group["net"] if group["observed"] else None,
            gross=group["gross"] if group["observed"] else None,
            debt=group["debt"] if group["observed"] else None,
            missing=len(group["missing"]),
            capacity=current["capacity"] if current["count"] else None,
            partial=current["missing"],
        ))
    holdings = [
        {key: p.get(key) for key in ("kind","isin","name","quantity","cost","value","gain")}
        for p in positions if p["quantity"] != 0
    ]
    return dict(name=profile["name"],month=month,balances=balances,holdings=holdings)
