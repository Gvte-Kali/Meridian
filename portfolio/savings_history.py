"""Observed savings balances and portfolio NAV; never interpolate missing values."""
from datetime import date
from decimal import Decimal
from .wealth import chart_start
from . import performance


def view(db, owner, period="all"):
    if period not in ("1", "3", "6", "12", "all"):
        period = "all"
    today = date.today()
    start = chart_start(today, int(period)) if period != "all" else date.min
    start = start.isoformat()
    result = []
    def add(name, currency, rows, attribution=None):
        rows = [(day, Decimal(value)) for day,value in rows if start <= day <= today.isoformat()]
        if not rows:
            return
        low, high = min(v for _,v in rows), max(v for _,v in rows)
        span = high-low or Decimal(1)
        first,last = date.fromisoformat(rows[0][0]),date.fromisoformat(rows[-1][0])
        days = max(1,(last-first).days)
        points = [dict(day=d,value=v,x=20+560*(date.fromisoformat(d)-first).days/days,
                       y=145-float((v-low)/span)*120) for d,v in rows]
        result.append(dict(name=name,currency=currency,points=points,low=low,high=high,
                           change=rows[-1][1]-rows[0][1],attribution=attribution))
    for a in db.execute("""SELECT id,name,currency FROM manual_account WHERE owner=?
        AND archived=0 AND kind NOT IN ('Courant','Joint','Dette','Crédit','Dette personnelle')""",(owner,)):
        rows=db.execute("""SELECT valued,balance FROM manual_mark WHERE id IN
            (SELECT max(id) FROM manual_mark WHERE account=? GROUP BY valued) ORDER BY valued""",(a["id"],))
        add(a["name"],a["currency"],rows)
    for group in performance.series(db,owner):
        rows=[r for r in group["rows"] if start<=r["day"]<=today.isoformat()]
        add(group["book"]["name"],"EUR",[(r["day"],r["nav"]) for r in rows],performance.attribution(rows))
    return dict(period=period,series=result)
