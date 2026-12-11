"""Transactional staging, overlap detection and reversible import provenance."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import re
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from . import profiles, trade_republic as tr

SOURCE = "trade_republic"


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9 _-]{1,48}", value) or not value.strip():
        raise ValueError("Utilisez un alias de compte de 1 à 48 caractères sans donnée bancaire.")
    return value.strip()


def lock(conn, account):
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s), 706831026)", (account,))


def existing(conn, account, events):
    keys = [event["transaction_id"] for event in events]
    return {str(uid): payload for uid, payload in conn.execute("""
        SELECT transaction_id,payload FROM meridian.tr_event
        WHERE source='trade_republic' AND account_label=%s AND transaction_id=ANY(%s::uuid[])
    """, (account,keys))}


def account_scope(conn, scope, account):
    row = conn.execute("""
        SELECT pea_portfolio_id,default_portfolio_id,virtual
        FROM meridian.tr_account_scope WHERE account_label=%s AND profile_id=%s
    """, (account,scope)).fetchone()
    if row:
        return row
    if conn.execute("SELECT 1 FROM meridian.tr_account_scope WHERE account_label=%s", (account,)).fetchone():
        raise ValueError("This broker account alias belongs to another profile.")
    return None


def destination(conn, scope, field, fallback, expected, virtual):
    if not field and not fallback:
        return None
    key = profiles.portfolio_id(conn,scope,field or fallback)
    kind = conn.execute("SELECT kind FROM meridian.portfolio WHERE id=%s", (key,)).fetchone()[0]
    if kind not in (("DEMO",) if virtual else expected):
        raise ValueError("The destination portfolio does not match the account type.")
    return key


def duplicate_elsewhere(conn, account, events):
    row = conn.execute("""
        SELECT 1 FROM meridian.tr_event event
        JOIN meridian.tr_account_scope scope USING (account_label)
        WHERE event.transaction_id=ANY(%s::uuid[]) AND event.account_label<>%s AND NOT scope.virtual LIMIT 1
    """, ([event["transaction_id"] for event in events],account)).fetchone()
    return row is not None


def preview(conn, scope, data, validate_isin):
    account = label(data.get("account", ""))
    raw = data.get("csv")
    if not isinstance(raw, str):
        raise ValueError("Fichier CSV requis.")
    events, issues = tr.parse(raw, validate_isin)
    conn.execute("SELECT pg_advisory_xact_lock(706831028)")
    previous = account_scope(conn,scope,account)
    using_virtual = data.get("virtual") == "yes" or bool(previous and previous[2])
    if previous and previous[2] != using_virtual:
        raise ValueError("Use a separate alias for a virtual import.")
    pea = destination(conn,scope,data.get("pea_portfolio"),previous and previous[0],("PEA",),using_virtual)
    default = destination(conn,scope,data.get("default_portfolio"),previous and previous[1],("CTO","OTHER"),using_virtual)
    if previous and ((previous[0] and previous[0] != pea) or (previous[1] and previous[1] != default)):
        raise ValueError("Use the existing portfolio mapping for this broker account.")
    types = {event["account_type"] for event in events}
    if ("PEA" in types and not pea) or ("DEFAULT" in types and not default):
        raise ValueError("Choose a destination for each account type present in the file.")
    if not using_virtual and duplicate_elsewhere(conn,account,events):
        raise ValueError("These transactions already exist under another real broker account alias.")
    known = existing(conn, account, events)
    conflicts = sum(1 for event in events if event["transaction_id"] in known
                    and event != known[event["transaction_id"]])
    duplicated = sum(1 for event in events if known.get(event["transaction_id"]) == event)
    counts = {}
    for item in events:
        key = item["account_type"] + " · " + item["type"]
        counts[key] = counts.get(key, 0) + 1
    dates = [event["date"] for event in events]
    result = {
        "account": account, "rows": len(events), "known": duplicated, "conflicts": conflicts,
        "issues": issues[:100], "issue_count": len(issues), "counts": counts,
        "from": min(dates) if dates else None, "to": max(dates) if dates else None,
    }
    if events and not issues and not conflicts:
        conn.execute("""
            INSERT INTO meridian.tr_account_scope VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT (account_label) DO UPDATE SET
                pea_portfolio_id=excluded.pea_portfolio_id,
                default_portfolio_id=excluded.default_portfolio_id
        """, (account,scope,pea,default,using_virtual))
        key = uuid4()
        conn.execute("""
            DELETE FROM meridian.tr_batch
            WHERE status='preview' AND created_at < now() - interval '24 hours'
        """)
        conn.execute("""
            INSERT INTO meridian.tr_batch (id,account_label,status,staged) VALUES (%s,%s,'preview',%s)
        """, (key,account,Jsonb(events)))
        result["id"] = str(key)
    return result


def batch_id(value):
    try:
        return UUID(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Référence d’import invalide.") from exc


def commit(conn, scope, value):
    key = batch_id(value)
    row = conn.execute("""
        SELECT account_label,status,staged,created_at FROM meridian.tr_batch WHERE id=%s FOR UPDATE
    """, (key,)).fetchone()
    if not row:
        raise ValueError("Aperçu introuvable.")
    account, status, events, created = row
    if status == "committed":
        if not account_scope(conn,scope,account):
            raise ValueError("Aperçu introuvable.")
        return {"id": str(key)}
    if status != "preview" or created < datetime.now(timezone.utc) - timedelta(hours=24):
        raise ValueError("L’aperçu a expiré ou l’import a été annulé.")
    conn.execute("SELECT pg_advisory_xact_lock(706831028)")
    mapping = account_scope(conn,scope,account)
    if not mapping:
        raise ValueError("Aperçu introuvable.")
    if not mapping[2] and duplicate_elsewhere(conn,account,events):
        raise ValueError("These transactions already exist under another real broker account alias.")
    lock(conn, account)
    known = existing(conn, account, events)
    if any(event["transaction_id"] in known and event != known[event["transaction_id"]] for event in events):
        raise ValueError("Un UUID est désormais en conflit. Aucun événement n’a été ajouté.")
    with conn.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO meridian.tr_event (source,account_label,transaction_id,timestamp_key,payload)
            VALUES ('trade_republic',%s,%s,%s,%s)
            ON CONFLICT (source,account_label,transaction_id) DO NOTHING
        """, [(account,UUID(item["transaction_id"]),item["datetime"],Jsonb(item)) for item in events])
        cursor.executemany("""
            INSERT INTO meridian.tr_batch_row VALUES (%s,'trade_republic',%s,%s)
        """, [(key,account,UUID(item["transaction_id"])) for item in events])
    conn.execute("""
        UPDATE meridian.tr_batch SET status='committed', staged=NULL, committed_at=now() WHERE id=%s
    """, (key,))
    return {"id": str(key)}


def revert(conn, scope, value):
    key = batch_id(value)
    row = conn.execute("SELECT account_label,status FROM meridian.tr_batch WHERE id=%s FOR UPDATE", (key,)).fetchone()
    if not row or row[1] not in ("committed","reverted"):
        raise ValueError("Import validé introuvable.")
    if not account_scope(conn,scope,row[0]):
        raise ValueError("Import validé introuvable.")
    lock(conn, row[0])
    conn.execute("""
        UPDATE meridian.tr_batch SET status='reverted',reverted_at=now()
        WHERE id=%s AND status='committed'
    """, (key,))


def active_events(conn, account):
    return [payload for payload, in conn.execute("""
        SELECT event.payload FROM meridian.tr_event event
        WHERE event.source='trade_republic' AND event.account_label=%s AND EXISTS (
            SELECT 1 FROM meridian.tr_batch_row link JOIN meridian.tr_batch batch ON batch.id=link.batch_id
            WHERE (link.source,link.account_label,link.transaction_id)=
                (event.source,event.account_label,event.transaction_id) AND batch.status='committed'
        ) ORDER BY event.timestamp_key,event.transaction_id
    """, (account,))]


def summary(conn, scope, account=None):
    records = conn.execute("""
        SELECT b.id,b.account_label,b.status,b.created_at,count(r.transaction_id)
        FROM meridian.tr_batch b LEFT JOIN meridian.tr_batch_row r ON r.batch_id=b.id
        JOIN meridian.tr_account_scope scope ON scope.account_label=b.account_label
        WHERE b.status IN ('committed','reverted') AND scope.profile_id=%s
        GROUP BY b.id ORDER BY b.created_at DESC LIMIT 100
    """, (scope,)).fetchall()
    accounts = [key for key, in conn.execute("""
        SELECT DISTINCT b.account_label FROM meridian.tr_batch b
        JOIN meridian.tr_account_scope scope ON scope.account_label=b.account_label
        WHERE b.status='committed' AND scope.profile_id=%s ORDER BY b.account_label
    """, (scope,))]
    selected = label(account) if account else (accounts[0] if accounts else None)
    if selected and selected not in accounts:
        selected = accounts[0] if accounts else None
    result = {
        "account": selected, "accounts": accounts, "history": [
            {"id": str(key),"account": name,"status": status,"date": created.isoformat(),"rows": count}
            for key,name,status,created,count in records
        ],
    }
    if not selected:
        return result
    result["mapping"] = account_scope(conn,scope,selected)
    events = active_events(conn, selected)
    state = tr.reconstruct(events)
    listings = conn.execute("""
        SELECT i.id,i.isin,i.ticker,i.venue,i.currency,i.active,p.close,p.day
        FROM meridian.instrument i
        LEFT JOIN LATERAL (
            SELECT close,day FROM meridian.daily_price p
            WHERE (p.source,p.ticker,p.venue,p.currency)=(i.source,i.ticker,i.venue,i.currency)
            ORDER BY day DESC LIMIT 1
        ) p ON true
        WHERE i.isin IS NOT NULL AND i.isin=ANY(%s)
    """, (list({position["isin"] for position in state["positions"]}),)).fetchall()
    for position in state["positions"]:
        matches = [row for row in listings if (row[1],row[4]) == (position["isin"],position["currency"])]
        listings_by_identity = {(row[2],row[3],row[4]) for row in matches}
        if len(listings_by_identity) == 1 and len(matches) == 1:
            key, _, ticker, venue, currency, active, close, day = matches[0]
            position["listing_id"] = key
            position["ticker"] = ticker
            position["venue"] = venue
            position["price_date"] = day.isoformat() if day else None
            if close is not None and not position["incomplete"] and position["quantity"] > 0:
                position["value"] = str(close * position["quantity"])
                position["currency"] = currency
    return {**result, **state, "event_count": len(events)}


def reporting(conn):
    count, first, last = conn.execute("""
        SELECT count(*),min(e.payload->>'date'),max(e.payload->>'date')
        FROM meridian.tr_event e JOIN meridian.tr_account_scope scope USING (account_label)
        WHERE NOT scope.virtual AND EXISTS (
            SELECT 1 FROM meridian.tr_batch_row link JOIN meridian.tr_batch batch ON batch.id=link.batch_id
            WHERE (link.source,link.account_label,link.transaction_id)=
              (e.source,e.account_label,e.transaction_id) AND batch.status='committed'
        )
    """).fetchone()
    return {"active_events": count, "from": first, "to": last}


def json_decimal(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: json_decimal(item) for key,item in value.items()}
    if isinstance(value, list):
        return [json_decimal(item) for item in value]
    return value
