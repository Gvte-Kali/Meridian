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
