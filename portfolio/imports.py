"""Transactional CSV review. Store normalized data only, never raw bank statements."""
import csv
import hashlib
import json
import secrets
from collections import Counter
from decimal import Decimal

from . import trade
from .ledger import events, now, valid_isin

LABELS = {
    "funding": "Dépôt ou retrait", "transfer": "Virement", "spending": "Dépense ou frais",
    "reward": "Prime", "income": "Dividende ou intérêts", "tax": "Fiscalité",
    "other": "Autre mouvement de liquidités", "security": "Titres", "pending": "À classer",
}


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS import_rule(
        owner INTEGER NOT NULL REFERENCES profile(id), kind TEXT NOT NULL,
        classification TEXT NOT NULL, PRIMARY KEY(owner,kind))""")
    db.execute("""CREATE TABLE IF NOT EXISTS import_report(
        batch INTEGER PRIMARY KEY REFERENCES batch(id) ON DELETE CASCADE,
        token TEXT NOT NULL, actor INTEGER NOT NULL, data TEXT NOT NULL)""")
    db.execute("CREATE INDEX IF NOT EXISTS batch_profile_state ON batch(owner,state)")


def rules(db, owner):
    return dict(db.execute("SELECT kind,classification FROM import_rule WHERE owner=? ORDER BY kind", (owner,)))


def manage(db, owner, form):
    kind = form["kind"]
    old = form["old"]
    if form["action"] == "delete_rule":
        cursor = db.execute("DELETE FROM import_rule WHERE owner=? AND kind=? AND classification=?",
                            (owner, kind, old))
    else:
        if kind in trade.TYPES or form["category"] not in trade.CASH_CLASSES:
            raise ValueError("Catégorie non autorisée.")
        cursor = db.execute("UPDATE import_rule SET classification=? WHERE owner=? AND kind=? AND classification=?",
                            (form["category"], owner, kind, old))
    if cursor.rowcount != 1:
        raise ValueError("La règle a changé. Rechargez la page.")


def statement_preview(db, owner, actor, form, context):
    """The browser only hints at possible destinations. Validate again locally."""
    from . import banking

    if form.get("scope_profile") != str(owner):
        raise ValueError("Profil modifié. Rechargez la page.")
    upload = form.get("file")
    if not hasattr(upload, "file"):
        raise ValueError("Sélectionnez un relevé CSV ou XLSX.")
    head = upload.file.readline(4096)
    upload.file.seek(0)
    if not head.startswith(b"PK") and b"\x00" in head:
        raise ValueError("Ce format binaire n’est pas encore pris en charge.")
    if all(key in head for key in (b"datetime", b"account_type", b"asset_class", b"transaction_id")):
        return preview(db, owner, actor, form, context)
    if not form.get("account"):
        raise ValueError("Choisissez le compte bancaire de destination.")
    data = dict(form, action="bank_preview", statement=upload)
    banking.handle(db, owner, actor, data, context)
    context["bank_preview"]["filename"] = (upload.filename or "").replace(chr(92), "/").split("/")[-1][:255]


def preview(db, owner, actor, form, context):
    file = form["file"]
    if not hasattr(file, "file"):
        raise ValueError("Choisissez un fichier CSV.")
    # Bound upload memory before decoding or constructing the CSV preview.
    raw = file.file.read(12 * 1024 * 1024 + 1)
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("Fichier CSV trop volumineux (12 Mio maximum).")
    audit = []
    current = rules(db, owner)
    if any(v not in trade.CASH_CLASSES and k not in trade.TYPES for k,v in current.items()):
        raise ValueError("Corrigez la règle de catégorisation invalide avant l’import.")
    try:
        source = raw.decode("utf-8-sig")
        parsed, issues = trade.parse(source, valid_isin, current, review=audit)
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("Lecture impossible. Vérifiez le format CSV et l’encodage UTF-8.") from exc
    read_count = len(audit) + len(issues)
    if not parsed and not issues:
        raise ValueError("Le fichier ne contient aucune opération.")
    current_account = form.get("account")
    if not current_account or not db.execute("SELECT 1 FROM manual_account WHERE id=? AND owner=? AND archived=0 AND kind IN ('Courant','Joint') AND currency='EUR'", (current_account,owner)).fetchone():
        raise ValueError("Choisissez le compte courant Trade Republic en euros.")
    labels = {}
    for item in csv.DictReader(__import__("io").StringIO(source.lstrip("\ufeff"))):
        labels[item["transaction_id"].lower()] = (item.get("description") or item.get("counterparty_name") or item["type"])[:250]
    mapping = {}
    for account in {e["account_type"] for e in parsed}:
        if not form.get(account):
            raise ValueError(f"Choisissez une destination pour {account}.")
        book = int(form[account])
        if not db.execute("SELECT 1 FROM book WHERE id=? AND owner=? AND kind=?",
                          (book, owner, "CTO" if account == "DEFAULT" else account)).fetchone():
            raise ValueError("Destination incompatible avec le profil.")
        mapping[account] = book

    history = {event["transaction_id"]: (book, event) for book, event in events(db, owner)}
    lines = {r["uid"]: r["line"] for r in reversed(audit)}
    known = []
    previous_marks = benefits(db, owner) if history else {}
    new_marks = {r["uid"]: r["benefit"] for r in audit if r["benefit"]}
    for i, event in enumerate(parsed):
        uid = event["transaction_id"]
        if uid not in history:
            continue
        book, old = history[uid]
        # Classification is derived. A rule change must never rewrite a posted operation.
        if (book != mapping[event["account_type"]]
                or dict(event, classification=old["classification"]) != old
                or (uid in previous_marks and uid in new_marks and previous_marks[uid] != new_marks[uid])):
            issues.append(dict(line=lines[uid], reason="Conflit avec une opération déjà validée : " + uid))
        else:
            parsed[i] = old
            known.append(uid)
    if issues:
        context.update(import_issues=sorted(issues, key=lambda x:x["line"]), read_count=read_count)
        return
    for line in audit:
        if not line["benefit"] and line["uid"] in previous_marks:
            line.update(benefit=previous_marks[line["uid"]], inherited=True)
    filename = str(file.filename or "").replace(chr(92), "/").rsplit("/", 1)[-1][:255]
    key = db.execute("""INSERT INTO batch(owner,created,state,events,pea,other,filename)
                        VALUES (?,?,'aperçu',?,?,?,?)""",
                     (owner, now(), json.dumps(parsed), mapping.get("PEA"), mapping.get("DEFAULT"), filename)).lastrowid
    db.execute("DELETE FROM batch WHERE state='aperçu' AND owner=? AND id<>?", (owner,key))
    for uid, hint in trade.transfer_hints(source).items():
        db.execute("INSERT INTO transfer_hint VALUES (?,?,?)", (key,uid,hint))
    for code, label in trade.instrument_names(source, valid_isin).items():
        db.execute("INSERT INTO broker_identity VALUES (?,?,?)", (key,code,label))
    data = dict(lines=audit, known=known, current_account=int(current_account), current_labels=labels, sha256=hashlib.sha256(raw).hexdigest(),
                applied={e["type"]:current[e["type"]] for e in parsed if e["type"] in current
                         and e["type"] not in trade.TYPES and e["transaction_id"] not in history})
    token = secrets.token_urlsafe(24)
    db.execute("INSERT INTO import_report VALUES (?,?,?,?)", (key,token,actor,json.dumps(data)))
    show(context, key, filename, parsed, data, token)


def load(db, owner, key, actor=None, token=None):
    row = db.execute("""SELECT b.*,r.data,r.token,r.actor FROM batch b
        LEFT JOIN import_report r ON r.batch=b.id WHERE b.id=? AND b.owner=?""", (key,owner)).fetchone()
    if not row:
        raise ValueError("Lot indisponible.")
    if actor is not None:
        if row["state"] != "aperçu" or actor != row["actor"] or not token or token != row["token"]:
            raise ValueError("Aperçu expiré. Sélectionnez à nouveau votre fichier.")
    elif row["state"] == "aperçu":
        raise ValueError("Aperçu non validé.")
    return row, json.loads(row["events"]), json.loads(row["data"]) if row["data"] else {}


def pending(parsed):
    return sorted({e["type"] for e in parsed if e["classification"] == "pending"})


def batch_id(form):
    value = str(form["id"])
    if not value.isascii() or not value.isdigit() or len(value) > 18:
        raise ValueError("Numéro de lot invalide.")
    return int(value)


def review(db, owner, actor, form, context):
    key = batch_id(form)
    row, parsed, data = load(db, owner, key, actor, form["review_token"])
    kinds = pending(parsed)
    if not kinds:
        raise ValueError("Aucune opération à classer.")
    proposed = data.setdefault("proposed", {})
    choices = data.setdefault("choices", {})
    for i, kind in enumerate(kinds[:50]):
        category = form.get(f"class_{i}")
        if category not in trade.CASH_CLASSES:
            raise ValueError("Choisissez une catégorie pour chaque type.")
        choices[kind] = category
        if form.get(f"remember_{i}") == "yes":
            proposed[kind] = category
    for event in parsed:
        if event["classification"] == "pending" and event["type"] in choices:
            event["classification"] = choices[event["type"]]
    token = secrets.token_urlsafe(24)
    db.execute("UPDATE batch SET events=? WHERE id=?", (json.dumps(parsed), key))
    db.execute("UPDATE import_report SET data=?, token=? WHERE batch=?", (json.dumps(data),token,key))
    show(context, key, row["filename"], parsed, data, token)


def confirm(db, owner, actor, form):
    key = batch_id(form)
    row, parsed, data = load(db, owner, key, actor, form.get("review_token"))
    if pending(parsed):
        raise ValueError("Toutes les opérations doivent être classées.")
    current = rules(db, owner)
    if any(current.get(k) != v for k,v in data["applied"].items()) or any(
            k in current for k in data.get("choices", {})):
        raise ValueError("Les règles ont changé. Recommencez l’aperçu.")
    existing = {e["transaction_id"] for _,e in events(db, owner)}
    if set(data["known"]) != {e["transaction_id"] for e in parsed} & existing:
        raise ValueError("L’historique a changé. Recommencez l’aperçu.")
    events(db, owner, key)
    import_current(db, owner, actor, parsed, data)
    for kind, category in data.get("proposed", {}).items():
        if kind in trade.TYPES or category not in trade.CASH_CLASSES:
            raise ValueError("Règle invalide.")
        db.execute("INSERT INTO import_rule(owner,kind,classification) VALUES(?,?,?)", (owner,kind,category))


def show(context, key, filename, parsed, data, token=None):
    index = {e["transaction_id"]:e for e in parsed}
    known = set(data.get("known", []))
    lines = data.get("lines") or [dict(uid=uid, line=None, duplicate=False) for uid in index]
    groups = {k:[] for k in pending(parsed)[:50]}
    for e in parsed:
        if e["classification"] == "pending" and e["type"] in groups:
            groups[e["type"]].append(e)
    totals = {}
    for e in parsed:
        pair = (e["account_type"],e["classification"])
        count, amount = totals.get(pair, (0,Decimal(0)))
        totals[pair] = count+1, amount+Decimal(e["amount"])
    report = dict(filename=filename, data=data, index=index, lines=lines, known=known,
                  repeats=len(lines)-len(parsed), groups=groups, totals=totals,
                  markers=Counter(r["benefit"] for r in lines if not r["duplicate"] and r.get("benefit")),
                  accounting=None if groups else trade.reconstruct(parsed))
    context.update(report=report, batch=key, preview=parsed, review_token=token, added=len(parsed)-len(known))


def benefits(db, owner):
    labels = {}
    for row in db.execute("""SELECT r.data FROM import_report r JOIN batch b ON b.id=r.batch
                             WHERE b.owner=? AND b.state='validé' ORDER BY b.id""", (owner,)):
        for line in json.loads(row[0])["lines"]:
            if line["benefit"]:
                labels[line["uid"]] = line["benefit"]
    return labels

# DEFAULT also contains securities. Only explicitly identified current-account
# cash operations are mirrored into the bank journal; keep broker history intact.
CURRENT_TYPES = {
    "CARD_TRANSACTION": "Dépense variable",
    "CARD_TRANSACTION_INTERNATIONAL": "Dépense variable",
    "CARD_ORDERING_FEE": "Frais",
    "CUSTOMER_INPAYMENT": "Virement",
    "CUSTOMER_INBOUND": "Virement",
    "TRANSFER_IN": "Virement",
    "TRANSFER_OUT": "Virement",
    "TRANSFER_INSTANT_INBOUND": "Virement",
    "TRANSFER_INSTANT_OUTBOUND": "Virement",
    "TRANSFER_DIRECT_DEBIT_INBOUND": "Prélèvement",
    "INTEREST_PAYMENT": "Intérêts",
}


def import_current(db, owner, actor, parsed, data):
    from . import expense_matching, merchant_rules
    account = data.get("current_account")
    if not account or not db.execute("SELECT 1 FROM manual_account WHERE id=? AND owner=? AND archived=0 AND kind IN ('Courant','Joint') AND currency='EUR'", (account,owner)).fetchone():
        raise ValueError("Compte courant indisponible. Recommencez l’aperçu.")
    rows = []
    for e in parsed:
        if e["account_type"] != "DEFAULT" or e["type"] not in CURRENT_TYPES:
            continue
        uid = "tr:" + e["transaction_id"]
        old = db.execute("""SELECT a.id,e.booked,e.amount FROM bank_entry e
            JOIN bank_batch b ON b.id=e.batch JOIN manual_account a ON a.id=b.account
            WHERE a.owner=? AND b.state='active' AND e.uid=?""",(owner,uid)).fetchone()
        if old:
            if old[0]!=account or old[1]!=e["date"] or Decimal(old[2])!=Decimal(e["amount"]):
                raise ValueError("Opération Trade Republic déjà associée à un autre compte ou montant.")
            continue
        rows.append((uid,uid,e["date"],e["amount"],CURRENT_TYPES[e["type"]],
                     data.get("current_labels",{}).get(e["transaction_id"],e["type"])))
    if not rows:
        return
    batch = db.execute("""INSERT INTO bank_batch(account,actor,source,state,added,skipped)
        VALUES (?,?,'Trade Republic','active',?,0)""",(account,actor,len(rows))).lastrowid
    db.executemany("INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount,category,label) VALUES (?,?,?,?,?,?,?)",
                   [(batch,*row) for row in rows])
