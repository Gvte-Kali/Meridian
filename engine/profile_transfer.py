"""Portable subset of a profile, with transactional identifier remapping."""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import hmac
import os
import json

from psycopg import sql
from psycopg.types.json import Jsonb

from . import archive, portfolio, profiles

COMMON = ("instrument", "portfolio", "operation")
GROUPS = {"profile": ("profile", *COMMON, "profile_watchlist", "profitability_simulation"),
          "portfolio": COMMON}
INSTRUMENT_FIELDS = ("source","ticker","venue","currency","name","isin","country","sector","asset_type","provider_symbol","active")


def installation_tag():
    return hmac.digest(os.environ["MERIDIAN_MASTER_KEY"].encode(), b"meridian-profile-transfer-v1", "sha256").hex()


def export_subset(conn, scope, group, book=None):
    if group not in GROUPS:
        raise ValueError("Invalid transfer scope.")
    book = profiles.portfolio_id(conn,scope,book) if group == "portfolio" else None
    book_ids = [key for key, in conn.execute(
        "SELECT id FROM meridian.portfolio WHERE profile_id=%s AND (%s::bigint IS NULL OR id=%s) ORDER BY id",
        (scope,book,book))]
    instrument_ids = {key for key, in conn.execute(
        "SELECT DISTINCT instrument_id FROM meridian.operation WHERE portfolio_id=ANY(%s)",(book_ids,))}
    if group == "profile":
        instrument_ids.update(key for key, in conn.execute(
            "SELECT instrument_id FROM meridian.profile_watchlist WHERE profile_id=%s",(scope,)))
    conditions = {
        "profile": ("id=%s ORDER BY id",(scope,)),
        "portfolio": ("id=ANY(%s) ORDER BY id",(book_ids,)),
        "operation": ("portfolio_id=ANY(%s) ORDER BY day,id",(book_ids,)),
        "instrument": ("id=ANY(%s) ORDER BY id",(list(instrument_ids),)),
        "profile_watchlist": ("profile_id=%s ORDER BY instrument_id",(scope,)),
        "profitability_simulation": ("profile_id=%s ORDER BY id",(scope,)),
    }
    tables = {}
    total = 0
    for table in GROUPS[group]:
        selection, arguments = conditions[table]
        query = sql.SQL("SELECT to_jsonb(record)::text FROM meridian.{} record WHERE {}").format(
            sql.Identifier(table),sql.SQL(selection))
        tables[table] = []
        with conn.cursor(name="profile_export") as cursor:
            cursor.execute(query,arguments)
            for record, in cursor:
                total += len(record.encode())
                if total > archive.MAX_BYTES - 64:
                    raise ValueError("L’export Web dépasse 8 Mio. Utilisez les dumps PostgreSQL de maintenance.")
                tables[table].append(record)
    return {"metadata":{"version":archive.VERSION,"schema":archive.SCHEMA,"group":group,
                        "created_at":datetime.now(timezone.utc).isoformat(),"origin":installation_tag()},
            "tables":tables,"settings":{}}


def transfer_instrument(conn, source):
    identity = tuple(source[key] for key in ("source","ticker","venue","currency"))
    parameters = tuple(source[key] for key in INSTRUMENT_FIELDS)
    if not all(isinstance(value,str) and value for value in identity):
        raise ValueError("Invalid instrument in profile archive.")
    result = conn.execute(sql.SQL("""
        INSERT INTO meridian.instrument ({}) VALUES ({})
        ON CONFLICT (source,ticker,venue,currency) DO NOTHING RETURNING id
    """).format(sql.SQL(",").join(map(sql.Identifier,INSTRUMENT_FIELDS)),
                sql.SQL(",").join(sql.Placeholder() for _ in INSTRUMENT_FIELDS)),parameters).fetchone()
    if result:
        return result[0]
    existing, isin = conn.execute("""
        SELECT id,isin FROM meridian.instrument WHERE (source,ticker,venue,currency) = (%s,%s,%s,%s)
    """,identity).fetchone()
    if source["isin"] and source["isin"] != isin:
        raise ValueError("An existing listing has a different ISIN.")
    return existing


def unique_map(rows, mapper):
    mapped = {}
    for raw in rows:
        record = json.loads(raw,parse_float=Decimal)
        key = profiles.identifier(record["id"])
        if key in mapped:
            raise ValueError("Duplicate record in profile archive.")
        mapped[key] = mapper(record)
    return mapped


def import_subset(conn, scope, document, name, set_setting):
    group = document["metadata"]["group"]
    if group not in GROUPS:
        raise ValueError("Use a profile or portfolio transfer archive.")
    if document["metadata"].get("origin") == installation_tag():
        raise ValueError("Use another installation for this transfer.")
    tables = document["tables"]
    if len(tables["portfolio"]) != 1 and group == "portfolio":
        raise ValueError("A portfolio archive must contain one portfolio.")
    if not name:
        raise ValueError("Enter a new destination name.")
    # The digest covers the transferred records, independent of salt, date and password.
    digest = hashlib.sha256(json.dumps(tables,sort_keys=True).encode()).hexdigest()
    conn.execute("SELECT pg_advisory_xact_lock(706831029)")
    seen = conn.execute("SELECT 1 FROM meridian.settings WHERE key=%s",
                        ("profile_transfer:" + digest,)).fetchone()
    if seen:
        raise ValueError("This transfer archive has already been imported.")
    if group == "profile":
        if len(tables["profile"]) != 1:
            raise ValueError("A profile archive must contain one profile.")
        original = json.loads(tables["profile"][0])
        scope, = conn.execute("INSERT INTO meridian.profile (name,settings) VALUES (%s,%s) RETURNING id",
                              (name,Jsonb(original["settings"]))).fetchone()
    else:
        original = None
    ids = unique_map(tables["instrument"],lambda source:transfer_instrument(conn,source))

    def insert_book(record):
        if original and record["profile_id"] != original["id"]:
            raise ValueError("Invalid profile archive references.")
        return conn.execute(
            "INSERT INTO meridian.portfolio (profile_id,name,kind,settings) VALUES (%s,%s,%s,%s) RETURNING id",
            (scope,name if group == "portfolio" else record["name"],record["kind"],Jsonb(record["settings"])),
        ).fetchone()[0]

    books = unique_map(tables["portfolio"],insert_book)
    new_operations = set()
    for raw in tables["operation"]:
        row = json.loads(raw,parse_float=Decimal)
        if row["id"] in new_operations:
            raise ValueError("Duplicate record in profile archive.")
        new_operations.add(row["id"])
        conn.execute("""
            INSERT INTO meridian.operation (portfolio_id,instrument_id,day,kind,quantity,price,fee,fx)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, (books[row["portfolio_id"]],ids[row["instrument_id"]],row["day"],row["kind"],
              row["quantity"],row["price"],row["fee"],row["fx"]))
    for key in books.values():
        portfolio.ledger(portfolio.entries(conn,key))
    for raw in tables.get("profile_watchlist",[]):
        row = json.loads(raw)
        if not original or row["profile_id"] != original["id"]:
            raise ValueError("Invalid profile archive references.")
        conn.execute("INSERT INTO meridian.profile_watchlist VALUES (%s,%s)",(scope,ids[row["instrument_id"]]))
    for raw in tables.get("profitability_simulation",[]):
        row = json.loads(raw)
        if not original or row["profile_id"] != original["id"]:
            raise ValueError("Invalid profile archive references.")
        linked = row["assumptions"].get("portfolio")
        if linked:
            row["assumptions"]["portfolio"] = books[profiles.identifier(linked)]
        # Historical values and version names are portable; destination version IDs are not.
        row["assumptions"].pop("fees_version",None)
        row["assumptions"].pop("tax_version",None)
        conn.execute("""
            INSERT INTO meridian.profitability_simulation (profile_id,name,assumptions,results,created_at)
            VALUES (%s,%s,%s,%s,%s)
        """, (scope,row["name"],Jsonb(row["assumptions"]),Jsonb(row["results"]),row["created_at"]))
    set_setting(conn,"profile_transfer:" + digest,True)
    return {"profile_id":scope,"portfolios":len(books)}
