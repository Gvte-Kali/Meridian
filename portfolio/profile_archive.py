"""Versioned, encrypted profile data export. No credentials or global settings."""
import json
from .archive_crypto import encrypt, decrypt

# Explicit ownership predicates; never export a table without a scope.
TABLES = {
    "profile": "id=?",
    "book": "owner=?",
    "holding": "book IN (SELECT id FROM book WHERE owner=?)",
    "movement": "holding IN (SELECT h.id FROM holding h JOIN book b ON b.id=h.book WHERE b.owner=?)",
    "orders": "book IN (SELECT id FROM book WHERE owner=?)",
    "cash_balance": "book IN (SELECT id FROM book WHERE owner=?)",
    "batch": "owner=?",
    "broker_identity": "batch IN (SELECT id FROM batch WHERE owner=?)",
    "transfer_hint": "batch IN (SELECT id FROM batch WHERE owner=?)",
    "savings_transfer": "owner=?",
    "manual_account": "owner=?",
    "manual_mark": "account IN (SELECT id FROM manual_account WHERE owner=?)",
    "bank_batch": "account IN (SELECT id FROM manual_account WHERE owner=?)",
    "bank_entry": "batch IN (SELECT b.id FROM bank_batch b JOIN manual_account a ON a.id=b.account WHERE a.owner=?)",
    "bank_balance_mark": "batch IN (SELECT b.id FROM bank_batch b JOIN manual_account a ON a.id=b.account WHERE a.owner=?)",
    "expense_category": "owner=?",
    "expense_envelope": "owner=?",
    "envelope_version": "envelope IN (SELECT id FROM expense_envelope WHERE owner=?)",
    "envelope_override": "envelope IN (SELECT id FROM expense_envelope WHERE owner=?)",
    "declared_expense": "account IN (SELECT id FROM manual_account WHERE owner=?)",
    "bank_envelope_assignment": "entry IN (SELECT e.id FROM bank_entry e JOIN bank_batch b ON b.id=e.batch JOIN manual_account a ON a.id=b.account WHERE a.owner=?)",
    "recurring": "owner=?",
    "recurrence_version": "item IN (SELECT id FROM recurring WHERE owner=?)",
    "recurrence_override": "item IN (SELECT id FROM recurring WHERE owner=?)",
    "paid": "item IN (SELECT id FROM recurring WHERE owner=?)",
    "partial_payment": "item IN (SELECT id FROM recurring WHERE owner=?)",
    "confirmed_occurrence": "item IN (SELECT id FROM recurring WHERE owner=?)",
    "budget_cycle": "owner=?",
    "budget_cycle_version": "owner=?",
    "wealth_mark": "owner=?",
}


def export(db, owner, password):
    tables = {}
    for table, where in TABLES.items():
        rows = db.execute(f"SELECT * FROM {table} WHERE {where}", (owner,)).fetchall()
        tables[table] = [dict(row) for row in rows]
    if len(tables["profile"]) != 1:
        raise ValueError("Profil indisponible.")
    # Preview tokens and raw preview payloads are not portable.
    for row in tables["bank_batch"]:
        row.pop("token", None)
        row.pop("payload", None)
    payload = json.dumps(dict(format="meridian-profile", version=1,
                              tables=tables), ensure_ascii=False).encode("utf-8")
    return encrypt(payload, password, b"MER2")


def inspect(data, password):
    try:
        archive = json.loads(decrypt(data, password, b"MER2"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Contenu de sauvegarde invalide.") from exc
    if not isinstance(archive, dict) or archive.get("format") != "meridian-profile" or archive.get("version") != 1:
        raise ValueError("Version de sauvegarde incompatible.")
    tables = archive.get("tables")
    if not isinstance(tables, dict) or set(tables) not in (set(TABLES), set(TABLES)-{"bank_envelope_assignment"}):
        raise ValueError("Tables de sauvegarde incompatibles.")
    if any(not isinstance(rows,list) or any(not isinstance(row,dict) for row in rows)
           for rows in tables.values()) or len(tables["profile"]) != 1:
        raise ValueError("Structure de sauvegarde invalide.")
    return {table: len(rows) for table,rows in tables.items()}
