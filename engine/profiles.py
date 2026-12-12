"""Financial profile scope. All profiles remain visible to the installation admin."""
from decimal import Decimal
import re

from psycopg.types.json import Jsonb

PORTFOLIO_KINDS = ("PEA", "CTO", "AV", "DEMO", "OTHER")
PROFILE_FIELDS = (
    "description","color","currency","tax_country","horizon","objectives","risk",
    "sector_targets","country_targets","monthly_budget","benchmark","report_preferences","tax_notes","report_export",
)
PORTFOLIO_FIELDS = ("currency", "benchmark", "tax_notes", "initial_capital")


def clean(value, size=240):
    if not isinstance(value, str) or len(value) > size or any(ord(char) < 32 for char in value):
        raise ValueError("Invalid profile field.")
    return value.strip()


def identifier(value):
    if type(value) not in (str,int) or not re.fullmatch(r"[1-9][0-9]{0,17}", str(value)):
        raise ValueError("Invalid profile or portfolio identifier.")
    return int(value)


def available(conn):
    records = conn.execute("SELECT id,name,settings,archived FROM meridian.profile ORDER BY archived,id")
    return [{"id": key,"name": name,"settings": settings,"archived": archived}
            for key,name,settings,archived in records]


def selected(conn, value=None, *, fallback=False):
    if value not in (None, ""):
        key = identifier(value)
        if conn.execute("SELECT 1 FROM meridian.profile WHERE id=%s AND NOT archived", (key,)).fetchone():
            return key
        if not fallback:
            raise ValueError("The financial profile is unavailable.")
    row = conn.execute("SELECT id FROM meridian.profile WHERE NOT archived ORDER BY id LIMIT 1").fetchone()
    if row:
        return row[0]
    raise ValueError("The financial profile is unavailable.")


def portfolio_id(conn, scope, value):
    key = identifier(value)
    row = conn.execute("SELECT 1 FROM meridian.portfolio WHERE id=%s AND profile_id=%s", (key,scope)).fetchone()
    if not row:
        raise ValueError("The portfolio is outside the selected profile.")
    return key


def settings_from(data, keys):
    result = {}
    for key in keys:
        value = clean(data.get(key, ""))
        if not value:
            continue
        if key in ("currency","tax_country"):
            value = value.upper()
            pattern = r"[A-Z]{3}" if key == "currency" else r"[A-Z]{2}"
            if not re.fullmatch(pattern, value):
                raise ValueError("Use a valid currency or country code.")
        if key == "report_export" and value not in ("totals","holdings"):
            raise ValueError("Invalid report export preference.")
        if key in ("monthly_budget","initial_capital"):
            if not re.fullmatch(r"\d{1,12}(?:[.,]\d{1,2})?", value):
                raise ValueError("Invalid profile budget.")
            value = str(Decimal(value.replace(",", ".")))
        result[key] = value
    return result


def update_profile(conn, action, data):
    if action in ("create","update","copy"):
        name = clean(data.get("name", ""), 80)
        if not name:
            raise ValueError("Enter a profile name.")
    if action == "create":
        conn.execute("INSERT INTO meridian.profile (name,settings) VALUES (%s,%s)",
                     (name,Jsonb(settings_from(data, PROFILE_FIELDS))))
        return
    key = identifier(data.get("id"))
    record = conn.execute("SELECT settings,archived FROM meridian.profile WHERE id=%s FOR UPDATE", (key,)).fetchone()
    if not record:
        raise ValueError("The financial profile is unavailable.")
    if action == "update":
        preserved = {field:value for field,value in record[0].items() if field not in PROFILE_FIELDS}
        settings = preserved | settings_from(data, PROFILE_FIELDS)
        conn.execute("UPDATE meridian.profile SET name=%s,settings=%s WHERE id=%s",
                     (name,Jsonb(settings),key))
    elif action == "copy":
        conn.execute("INSERT INTO meridian.profile (name,settings) VALUES (%s,%s)", (name,Jsonb(record[0])))
    elif action in ("archive","delete","unarchive"):
        # Serialize checks that must preserve at least one active profile.
        conn.execute("SELECT pg_advisory_xact_lock(706831027)")
        active = conn.execute("SELECT count(*) FROM meridian.profile WHERE NOT archived").fetchone()[0]
        if action != "unarchive" and not record[1] and active <= 1:
            raise ValueError("Keep at least one active profile.")
        if action == "delete":
            if data.get("confirmed") != "yes":
                raise ValueError("Confirm profile deletion.")
            conn.execute("DELETE FROM meridian.profile WHERE id=%s", (key,))
        else:
            conn.execute("UPDATE meridian.profile SET archived=%s WHERE id=%s", (action == "archive",key))
    else:
        raise ValueError("Unknown profile action.")


def create_portfolio(conn, scope, data):
    kind = clean(data.get("kind", ""), 10)
    name = clean(data.get("name", ""), 80)
    if kind not in PORTFOLIO_KINDS or not name:
        raise ValueError("Enter a portfolio name and type.")
    settings = settings_from(data, PORTFOLIO_FIELDS)
    copy = data.get("copy_portfolio")
    if copy and kind != "DEMO":
        raise ValueError("Portfolio copies must be virtual.")
    if copy:
        copy = portfolio_id(conn,scope,copy)
    destination = conn.execute(
        "INSERT INTO meridian.portfolio (profile_id,name,kind,settings) VALUES (%s,%s,%s,%s) RETURNING id",
        (scope,name,kind,Jsonb(settings)),
    ).fetchone()[0]
    if copy:
        conn.execute("""
            INSERT INTO meridian.operation (portfolio_id,instrument_id,day,kind,quantity,price,fee,fx)
            SELECT %s,instrument_id,day,kind,quantity,price,fee,fx FROM meridian.operation
            WHERE portfolio_id=%s ORDER BY day,id
        """, (destination,copy))
    return destination
