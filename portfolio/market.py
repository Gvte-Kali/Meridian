"""One local series per provider, listing and price basis."""

from datetime import date
from decimal import Decimal as D, InvalidOperation


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS market_bar(
        isin TEXT NOT NULL, provider TEXT NOT NULL, symbol TEXT NOT NULL,
        mic TEXT NOT NULL, basis TEXT NOT NULL, session TEXT NOT NULL,
        close TEXT NOT NULL, high TEXT, low TEXT, volume TEXT, fetched TEXT NOT NULL,
        PRIMARY KEY(isin,provider,symbol,mic,basis,session))""")


def price(value, zero=False):
    if value in ("", None):
        return None
    try:
        x = D(str(value))
        if (
            not x.is_finite()
            or x < 0
            or (not x and not zero)
            or x.adjusted() > 20
            or x.adjusted() < -16
        ):
            raise ValueError
        return x
    except (InvalidOperation, ValueError):
        raise ValueError("Nombre de marché invalide.") from None


def record(db, isin, provider, symbol, mic, basis, session, bar, fetched):
    day = date.fromisoformat(session)
    if day > date.today() or basis not in ("Brut", "Ajusté", "Fournisseur"):
        raise ValueError("Séance invalide.")
    close = price(bar.get("close"))
    high, low = price(bar.get("high")), price(bar.get("low"))
    volume = price(bar.get("volume"), True)
    if (
        close is None
        or (high is not None and high < close)
        or (low is not None and low > close)
    ):
        raise ValueError("Cours incohérents.")
    db.execute(
        """INSERT INTO market_bar VALUES(?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(isin,provider,symbol,mic,basis,session) DO UPDATE SET
        close=excluded.close,high=excluded.high,low=excluded.low,volume=excluded.volume,
        fetched=excluded.fetched WHERE excluded.fetched>=market_bar.fetched""",
        (
            isin,
            provider,
            symbol,
            mic,
            basis,
            day.isoformat(),
            *(str(v) if v is not None else None for v in (close, high, low, volume)),
            fetched,
        ),
    )


def eod_bars(db, code, symbol, mic, data, fetched, today):
    seen = {}
    for bar in data:
        if not isinstance(bar, dict):
            continue
        try:
            day = date.fromisoformat(bar["date"])
            if not 1 <= (today - day).days <= 14:
                continue
            if day in seen and seen[day] != bar:
                seen[day] = None
            else:
                seen[day] = bar
        except (ValueError, TypeError, KeyError):
            continue
    for day, bar in seen.items():
        if not bar:
            continue
        try:
            record(
                db, code, "EODHD", symbol, mic, "Brut", day.isoformat(), bar, fetched
            )
            if bar.get("adjusted_close") is not None:
                record(
                    db,
                    code,
                    "EODHD",
                    symbol,
                    mic,
                    "Ajusté",
                    day.isoformat(),
                    dict(close=bar["adjusted_close"]),
                    fetched,
                )
        except ValueError:
            continue


def detail(db, code, params):
    from .indicators import indicators

    instrument = db.execute("SELECT * FROM instrument WHERE isin=?", (code,)).fetchone()
    if not instrument:
        return None
    facts = db.execute("SELECT * FROM instrument_fact WHERE isin=?", (code,)).fetchone()
    series = db.execute(
        """SELECT DISTINCT provider,symbol,mic,basis FROM market_bar
        WHERE isin=? ORDER BY provider,symbol,mic,basis""",
        (code,),
    ).fetchall()
    periods = {
        "-1 month": "1 mois",
        "-1 year": "1 an",
        "-5 years": "5 ans",
        "-10 years": "10 ans",
        "all": "Maximum",
    }
    period = params.get("period", "all")
    if period not in periods:
        period = "all"
    choice = params.get("series", "0")
    index = (
        int(choice) if choice.isascii() and choice.isdigit() and len(choice) < 5 else 0
    )
    if index >= len(series):
        index = 0
    rows = []
    if series:
        rows = db.execute(
            """SELECT * FROM market_bar WHERE isin=? AND provider=? AND symbol=?
            AND mic=? AND basis=? AND (?='all' OR session>=date('now',?)) ORDER BY session""",
            (code, *series[index], period, period),
        ).fetchall()
    points = []
    if len(rows) > 1:
        prices = [D(r["close"]) for r in rows]
        low, high = min(prices), max(prices)
        days = [date.fromisoformat(r["session"]) for r in rows]
        for d, x in zip(days, prices):
            left = 10 + D(780) * (d - days[0]).days / (days[-1] - days[0]).days
            top = 100 if low == high else 190 - 180 * (x - low) / (high - low)
            points.append(f"{left:.2f},{top:.2f}")
    return dict(
        instrument=instrument,
        facts=facts,
        series=series,
        index=index,
        period=period,
        periods=periods,
        rows=rows,
        points=" ".join(points),
        metrics=indicators(rows),
    )
