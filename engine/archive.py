"""Bounded portable Meridian data archive, using authenticated encryption."""
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg import sql

MAGIC = b"MERIDIAN\x01"
VERSION = "0.2.0"
SCHEMA = 8
MAX_BYTES = 8 * 1024**2
TABLES = (
    "web_admin", "instrument", "daily_price", "profile", "portfolio", "operation", "model_snapshot",
    "report_archive", "activity", "tr_account_scope", "tr_batch", "tr_event", "tr_batch_row",
    "broker_fee_schedule", "tax_rule_version", "profitability_simulation", "profile_watchlist",
    "intel_observation", "intel_checkpoint",
)
GROUPS = {
    "meridian": TABLES,
    "market": ("instrument", "daily_price", "model_snapshot", "report_archive"),
    "portfolios": ("instrument", "profile", "portfolio", "operation", "tr_account_scope", "tr_batch", "tr_event", "tr_batch_row"),
    "watchlist": ("instrument",),
    "profile": ("profile","instrument","portfolio","operation","profile_watchlist","profitability_simulation"),
    "portfolio": ("instrument","portfolio","operation"),
}
INTRODUCED = {"profile","tr_account_scope","broker_fee_schedule","tax_rule_version","profitability_simulation","profile_watchlist"}
INTEL_TABLES = {"intel_observation", "intel_checkpoint"}
IDENTITIES = INTEL_TABLES | {"instrument", "portfolio", "operation", "activity", "profile",
              "broker_fee_schedule", "tax_rule_version", "profitability_simulation"}


def derive(password, salt):
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise ValueError("Le mot de passe d’archive doit comporter 12 à 128 caractères.")
    return hashlib.scrypt(password.encode(), salt=salt, n=2**16, r=8, p=1, dklen=32, maxmem=128 * 1024**2)


def encode(document, password):
    payload = json.dumps(document, allow_nan=False, separators=(",", ":"), ensure_ascii=False).encode()
    if len(payload) > MAX_BYTES - 64:
        raise ValueError("L’export Web dépasse 8 Mio. Utilisez les dumps PostgreSQL de maintenance.")
    salt, nonce = os.urandom(16), os.urandom(12)
    header = MAGIC + salt + nonce
    return header + AESGCM(derive(password, salt)).encrypt(nonce, payload, header)


def decode(blob, password):
    offset = len(MAGIC)
    if not offset + 44 < len(blob) <= MAX_BYTES or not blob.startswith(MAGIC):
        raise ValueError("Format d’archive Meridian non reconnu.")
    header = blob[:offset + 28]
    try:
        box = AESGCM(derive(password, blob[offset:offset + 16]))
        payload = box.decrypt(header[-12:], blob[len(header):], header)
        document = json.loads(payload)
    except (InvalidTag, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Mot de passe incorrect ou archive modifiée.") from exc
    if not isinstance(document, dict) or set(document) != {"metadata","tables","settings"}:
        raise ValueError("Manifeste invalide.")
    manifest, tables, settings = (document[key] for key in ("metadata","tables","settings"))
    if not isinstance(manifest, dict) or manifest.get("schema") not in (4, 5, 7, SCHEMA) or manifest.get("version") != VERSION:
        raise ValueError("Version de l’archive incompatible.")
    group = manifest.get("group")
    if not isinstance(group, str) or group not in GROUPS or not isinstance(tables, dict) :
        raise ValueError("Composants de l’archive incohérents.")
    expected = set(GROUPS[group])
    if manifest["schema"] < SCHEMA:
        expected -= INTEL_TABLES
    if manifest["schema"] < 7:
        expected -= INTRODUCED
    if set(tables) != expected or (group in ("profile","portfolio") and manifest["schema"] < 7):
        raise ValueError("Composants de l’archive incohérents.")
    try:
        valid_tables = all(isinstance(rows,list) and all(
            isinstance(row,str) and isinstance(json.loads(row),dict) for row in rows
        ) for rows in tables.values())
    except (ValueError, RecursionError):
        valid_tables = False
    if not valid_tables:
        raise ValueError("Table logique invalide.")
    known = {"alpha_key","n8n_key","alpha_interval","alpha_quota","alpha_enabled","web_language"}
    if not isinstance(settings,dict) or (settings and group != "meridian") or any(
        key not in known and (not ((re.fullmatch(r"profile_transfer:[a-f0-9]{64}",key) and value is True)
                              or (re.fullmatch(r"intel_seen:[0-9]+",key) and isinstance(value,str))))
        for key,value in settings.items()
    ):
        raise ValueError("Configuration d’archive invalide.")
    if "web_language" in settings and settings["web_language"] not in ("en", "fr"):
        raise ValueError("Configuration d’archive invalide.")
    if group == "meridian" and len(tables["web_admin"]) != 1:
        raise ValueError("L’archive doit contenir exactement un compte administrateur.")
    return document


def gather(conn, group, read_setting, vault):
    if group not in GROUPS or group in ("profile","portfolio"):
        raise ValueError("Type d’export inconnu.")
    conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    tables = {}
    total = 0
    for table in GROUPS[group]:
        suffix = {
            "daily_price": sql.SQL(" WHERE source <> 'fixture'"),
            "tr_batch": sql.SQL(" WHERE status <> 'preview'"),
        }.get(table, sql.SQL(""))
        query = sql.SQL("SELECT to_jsonb(record)::text FROM meridian.{} record").format(sql.Identifier(table)) + suffix
        tables[table] = []
        with conn.cursor(name="archive_export") as cursor:
            cursor.execute(query)
            for record, in cursor:
                total += len(record.encode())
                if total > MAX_BYTES - 64:
                    raise ValueError("L’export Web dépasse 8 Mio. Utilisez les dumps PostgreSQL de maintenance.")
                # Keep PostgreSQL numerics lossless, including prices and fee amounts.
                tables[table].append(record)
    settings = {}
    if group == "meridian":
        for key in ("alpha_key","n8n_key","alpha_interval","alpha_quota","alpha_enabled","web_language"):
            setting = read_setting(conn, key)
            if setting is not None:
                settings[key] = (vault.decrypt(setting.encode()).decode() if key.endswith("_key") else setting)
        settings.update(dict(conn.execute("""
            SELECT key,value FROM meridian.settings
            WHERE key ~ '^profile_transfer:[a-f0-9]{64}$' AND value='true'::jsonb
        """).fetchall()))
        settings.update(dict(conn.execute("""
            SELECT key,value FROM meridian.settings
            WHERE key ~ '^intel_seen:[0-9]+$' AND jsonb_typeof(value)='string'
        """).fetchall()))
    # Preserve the PostgreSQL JSON record text verbatim for exact numeric round-trips.
    return {
        "metadata": {"version": VERSION, "schema": SCHEMA, "group": group,
                     "created_at": datetime.now(timezone.utc).isoformat()},
        "tables": tables,
        "settings": settings,
    }


def restore(conn, document, write_setting, vault):
    if document["metadata"]["group"] != "meridian":
        raise ValueError("Cette archive partielle est réservée à l’export.")
    conn.execute("SELECT pg_advisory_xact_lock(706831023)")
    seed_conditions = {
        "profile": sql.SQL(" WHERE id<>1 OR name<>'Meridian' OR settings<>'{}'::jsonb OR archived"),
        "tax_rule_version": sql.SQL(" WHERE id<>1 OR name<>'France · 2026'"),
    }
    for table in TABLES:
        condition = seed_conditions.get(table,sql.SQL(""))
        check = sql.SQL("SELECT EXISTS (SELECT FROM meridian.{}{})").format(sql.Identifier(table),condition)
        if conn.execute(check).fetchone()[0]:
            raise ValueError("La restauration Web est réservée à une installation vierge.")
    tables = document["tables"]
    if document["metadata"]["schema"] >= 7:
        conn.execute("DELETE FROM meridian.profile")
        conn.execute("DELETE FROM meridian.tax_rule_version")
    else:
        def old_portfolio(row):
            return json.dumps({**json.loads(row),"profile_id":1,"settings":{}})
        aliases = {json.loads(row)["account_label"] for row in tables["tr_batch"]}
        tables = {**tables, "portfolio":[old_portfolio(row) for row in tables["portfolio"]],
                  "tr_account_scope":[json.dumps({"account_label":alias,"profile_id":1,"virtual":False})
                                      for alias in aliases]}
    for table in TABLES:
        rows = tables.get(table,[])
        if not rows:
            continue
        name = sql.Identifier("meridian",table)
        query = sql.SQL("""
            INSERT INTO {} OVERRIDING SYSTEM VALUE SELECT * FROM jsonb_populate_recordset(NULL::{}, %s::jsonb)
        """).format(name,name)
        conn.execute(query, ("[" + ",".join(rows) + "]",))
        if table in IDENTITIES:
            conn.execute(sql.SQL("SELECT setval(%s::regclass, greatest(1,max(id))) FROM {}").format(name),
                         (f"meridian.{table}_id_seq",))
    for key, setting in document["settings"].items():
        if key == "alpha_enabled":
            continue
        if key.endswith("_key"):
            if not isinstance(setting, str) or len(setting) > 8192:
                raise ValueError("Identifiant externe mal formé.")
            setting = vault.encrypt(setting.encode()).decode()
        write_setting(conn,key,setting)
    write_setting(conn,"alpha_enabled",False)


def decode_input(data):
    archive = data.get("archive","")
    if not isinstance(archive,str) or len(archive) > (MAX_BYTES * 4 // 3) + 8:
        raise ValueError("Archive trop volumineuse.")
    try:
        blob = base64.b64decode(archive, validate=True)
    except ValueError as exc:
        raise ValueError("Archive invalide.") from exc
    fingerprint = hashlib.sha256(blob).hexdigest()
    document = decode(blob, data.get("password"))
    return document, fingerprint


def bootstrap_code(value):
    expected = os.environ.get("WEB_SETUP_CODE","")
    return isinstance(value,str) and bool(expected) and hmac.compare_digest(value.encode(),expected.encode())
