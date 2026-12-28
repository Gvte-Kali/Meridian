"""Observed portfolio NAV and external end-of-period flows only."""

from datetime import date
from decimal import Decimal as D, localcontext, ROUND_HALF_UP
from .bank_csv import money


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS performance_mark(
        id INTEGER PRIMARY KEY, book INTEGER NOT NULL REFERENCES book,
        day TEXT NOT NULL, nav TEXT NOT NULL, flow TEXT NOT NULL,
        fees TEXT, dividends TEXT, benchmark TEXT, cpi TEXT,
        recorded TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(
        "CREATE INDEX IF NOT EXISTS mark_book_day ON performance_mark(book,day,id)"
    )


def save(db, owner, form):
    if (
        str(owner) != form["scope_profile"]
        or not db.execute(
            "SELECT 1 FROM book WHERE owner=? AND id=? AND kind IN ('PEA','CTO')",
            (owner, form["book"]),
        ).fetchone()
    ):
        raise ValueError("Portefeuille indisponible.")
    try:
        when = date.fromisoformat(form["day"])
    except ValueError:
        raise ValueError("Date invalide.") from None
    nav, flow = money(form["nav"]), money(form["flow"])
    if when > date.today() or nav < 0 or nav - flow < 0:
        raise ValueError("Date future ou valorisation incohérente.")
    data = []
    for key in ("fees", "dividends", "benchmark", "cpi"):
        value = money(form[key]) if form.get(key) else None
        if value is not None and (
            value < 0 or (key in ("benchmark", "cpi") and not value)
        ):
            raise ValueError(
                "Frais et dividendes positifs ou nuls, indices strictement positifs."
            )
        data.append(str(value) if value is not None else None)
    db.execute(
        """INSERT INTO performance_mark(book,day,nav,flow,fees,dividends,benchmark,cpi)
        VALUES(?,?,?,?,?,?,?,?)""",
        (form["book"], when.isoformat(), str(nav), str(flow), *data),
    )


def xirr(flows):
    """Only conventional series. No root extrapolation beyond the search interval."""
    points = [(d, v) for d, v in flows if v]
    if len(points) < 2 or points[0][1] >= 0 or points[-1][1] <= 0:
        return None
    if sum((a[1] > 0) != (b[1] > 0) for a, b in zip(points, points[1:])) != 1:
        return None
    start = points[0][0]
    terms = [((d - start).days, v) for d, v in points]

    def npv(base):
        daily = base ** (D(1) / 365)
        return sum(v / daily**days for days, v in terms)

    lo, hi = D("0.000001"), D("1001")
    if npv(lo) < 0 or npv(hi) > 0:
        return None
    for _ in range(72):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2 - 1


def pct(rate):
    if rate is None:
        return None
    result = (rate * 100).quantize(D(".01"), rounding=ROUND_HALF_UP)
    return result if result else D("0.00")


def metrics(rows):
    if len(rows) < 2 or D(rows[0]["nav"]) <= 0:
        return None
    with localcontext() as ctx:
        ctx.prec = 42
        first, last = rows[0], rows[-1]
        opening = D(first["nav"])
        capital = opening
        cash = [(date.fromisoformat(first["day"]), -opening)]
        net = gross = peak = D(1)
        drawdown = D(0)
        returns, intervals = [], set()
        for previous, r in zip(rows, rows[1:]):
            before, after, flow = D(previous["nav"]), D(r["nav"]), D(r["flow"])
            if before <= 0 or after < flow:
                return None
            capital += flow
            day = date.fromisoformat(r["day"])
            intervals.add((day - date.fromisoformat(previous["day"])).days)
            cash.append((day, -flow))
            factor = (after - flow) / before
            returns.append(factor - 1)
            net *= factor
            if gross is not None:
                gross = (
                    None
                    if r["fees"] is None
                    else gross * (after - flow + D(r["fees"])) / before
                )
            peak = max(peak, net)
            drawdown = min(drawdown, net / peak - 1)
        cash[-1] = (cash[-1][0], cash[-1][1] + D(last["nav"]))

        def total(key):
            if all(r[key] is not None for r in rows[1:]):
                return sum(D(r[key]) for r in rows[1:])

        def ratio(key):
            if first[key] and last[key]:
                return D(last[key]) / D(first[key])

        inflation, benchmark = ratio("cpi"), ratio("benchmark")
        volatility = None
        if len(returns) >= 2 and len(intervals) == 1:
            mean = sum(returns) / len(returns)
            volatility = (
                sum((x - mean) ** 2 for x in returns) / (len(returns) - 1)
            ).sqrt()
        return dict(
            capital=capital,
            profit=D(last["nav"]) - capital,
            fees=total("fees"),
            dividends=total("dividends"),
            twr=pct(net - 1),
            gross=pct(gross - 1 if gross is not None else None),
            xirr=pct(xirr(cash)),
            drawdown=pct(drawdown),
            volatility=pct(volatility),
            benchmark=pct(benchmark - 1 if benchmark else None),
            real=pct(net / inflation - 1 if inflation else None),
        )


def series(db, owner):
    result = []
    for b in db.execute(
        "SELECT id,name FROM book WHERE owner=? AND kind IN ('PEA','CTO')", (owner,)
    ):
        rows = db.execute(
            """SELECT * FROM performance_mark WHERE id IN
            (SELECT max(id) FROM performance_mark WHERE book=? GROUP BY day) ORDER BY day""",
            (b["id"],),
        ).fetchall()
        result.append(dict(book=b, rows=rows))
    return result


def view(db, owner):
    return [dict(g,metrics=metrics(g["rows"])) for g in series(db,owner)]


def attribution(rows):
    """Report flows within a book, not contributions to the entire household."""
    if len(rows)<2:
        return None
    flows = [D(row["flow"]) for row in rows[1:]]
    inflow = sum((x for x in flows if x>0), D(0))
    outflow = -sum((x for x in flows if x<0), D(0))
    delta = D(rows[-1]["nav"])-D(rows[0]["nav"])
    return dict(start=rows[0]["day"],end=rows[-1]["day"],inflow=inflow,
                outflow=outflow,change=delta,profit=delta-inflow+outflow)
