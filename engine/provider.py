"""Normalize explicitly sourced daily CSV exports before writing anything."""
import csv
import re
from datetime import date
from decimal import Decimal, InvalidOperation

HEADER = ["source", "ticker", "venue", "currency", "day", "open", "high", "low", "close", "volume"]
IDENTITY = re.compile(r"[A-Za-z0-9._^=-]{1,40}")
MAX_ROWS = 50_000


def rows(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("En-tête CSV invalide")
    seen = set()
    for line, row in enumerate(reader, 2):
        try:
            if line > MAX_ROWS + 1 or len(row) != len(HEADER):
                raise ValueError
            source, ticker, venue, currency, session, opening, high, low, close, volume = row
            if not all(IDENTITY.fullmatch(v) for v in (source, ticker, venue)):
                raise ValueError
            if not re.fullmatch(r"[A-Z]{3}", currency):
                raise ValueError
            day = date.fromisoformat(session)
            if day.isoformat() != session or day.year < 1800:
                raise ValueError
            prices = tuple(Decimal(v) for v in (opening, high, low, close))
            if any(not p.is_finite() or not Decimal("0.000000000001") <= p <= 10**12 for p in prices):
                raise ValueError
            opening, high, low, close = prices
            quantity = int(volume) if volume else None
            if not low <= min(opening, close) <= max(opening, close) <= high:
                raise ValueError
            if quantity is not None and not 0 <= quantity < 2**63:
                raise ValueError
            key = (source, ticker, venue, currency, day)
            if key in seen:
                raise ValueError
            seen.add(key)
            yield (*key, opening, high, low, close, quantity)
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"Ligne CSV invalide ou dupliquée ({line})") from exc


def import_prices(conn, stream):
    batch = list(rows(stream))
    if not batch:
        raise ValueError("CSV vide")
    # Consistent lock order for overlapping concurrent imports.
    batch.sort(key=lambda row: row[:5])
    with conn.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO meridian.daily_price AS current
                (source, ticker, venue, currency, day, open, high, low, close, volume)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source, ticker, venue, currency, day) DO UPDATE SET
                open = excluded.open, high = excluded.high, low = excluded.low,
                close = excluded.close, volume = excluded.volume, retrieved_at = now()
            WHERE (current.open, current.high, current.low, current.close, current.volume)
                IS DISTINCT FROM
                (excluded.open, excluded.high, excluded.low, excluded.close, excluded.volume)
        """, batch)
        return {"rows": len(batch), "changed": cursor.rowcount}
