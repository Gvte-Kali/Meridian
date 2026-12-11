"""Ledger uses EUR cost basis and explicitly sourced rates for foreign positions."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import re


def amount(value, *, zero=False):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,12}(?:\.\d{1,8})?", value):
        raise ValueError("Montant invalide. Utilisez un point et au plus 8 décimales.")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Montant invalide.") from exc
    if not zero and not result:
        raise ValueError("Le montant doit être strictement positif.")
    return result


def ledger(operations):
    positions = defaultdict(lambda: {"quantity": Decimal(0), "cost": Decimal(0), "local_cost": Decimal(0),
                                     "realized": Decimal(0), "dividends": Decimal(0)})
    for instrument, kind, quantity, price, fee, fx in operations:
        position = positions[instrument]
        if kind in ("opening", "buy"):
            position["quantity"] += quantity
            position["local_cost"] += quantity * price + fee
            position["cost"] += (quantity * price + fee) * fx
        elif kind == "sell":
            if quantity > position["quantity"]:
                raise ValueError("La vente dépasserait les quantités détenues à cette date.")
            fraction = quantity / position["quantity"]
            removed_cost = position["cost"] * fraction
            position["local_cost"] -= position["local_cost"] * fraction
            position["quantity"] -= quantity
            position["cost"] -= removed_cost
            position["realized"] += (quantity * price - fee) * fx - removed_cost
        else:
            position["dividends"] += (price - fee) * fx
    return positions


def entries(conn, portfolio):
    return conn.execute("""
        SELECT instrument_id, kind, quantity, price, fee, fx
        FROM meridian.operation WHERE portfolio_id=%s ORDER BY day, id
    """, (portfolio,)).fetchall()


def add_operation(conn, data, *, validate_ledger=True):
    portfolio, instrument = int(data["portfolio"]), int(data["instrument"])
    kind = data.get("kind")
    if kind not in ("opening", "buy", "sell", "dividend"):
        raise ValueError("Type d'opération inconnu.")
    day = date.fromisoformat(data["day"])
    if day > date.today():
        raise ValueError("La date de l'opération est dans le futur.")
    if not conn.execute("SELECT 1 FROM meridian.portfolio WHERE id=%s", (portfolio,)).fetchone():
        raise ValueError("Portefeuille introuvable.")
    instrument_row = conn.execute("SELECT currency FROM meridian.instrument WHERE id=%s", (instrument,)).fetchone()
    if not instrument_row:
        raise ValueError("Instrument introuvable.")
    fx = Decimal(1) if instrument_row[0] == "EUR" else amount(data.get("fx", ""))
    quantity = Decimal(0) if kind == "dividend" else amount(data.get("quantity", ""))
    price = amount(data.get("price", ""))
    fee = amount(data.get("fee") or "0", zero=True)
    conn.execute("SELECT pg_advisory_xact_lock(%s, %s)", (11211, portfolio))
    if kind == "opening":
        if conn.execute("""
            SELECT 1 FROM meridian.operation
            WHERE portfolio_id=%s AND instrument_id=%s LIMIT 1
        """, (portfolio, instrument)).fetchone():
            raise ValueError("Cette cotation a déjà des opérations dans ce portefeuille.")
    elif conn.execute("""
        SELECT 1 FROM meridian.operation
        WHERE portfolio_id=%s AND instrument_id=%s AND kind='opening' AND day > %s
    """, (portfolio, instrument, day)).fetchone():
        raise ValueError("L’opération est antérieure à la position initiale.")

    conn.execute("""
        INSERT INTO meridian.operation (portfolio_id, instrument_id, day, kind, quantity, price, fee, fx)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
    """, (portfolio, instrument, day, kind, quantity, price, fee, fx))
    if validate_ledger:
        ledger(entries(conn, portfolio))
