"""Bank journal, independent from broker lots and manual balance snapshots."""

import json
import secrets
from . import bank_csv


def migrate(db):
    db.execute(
        """CREATE TABLE IF NOT EXISTS bank_batch(
        id INTEGER PRIMARY KEY, account INTEGER NOT NULL REFERENCES manual_account,
        actor INTEGER NOT NULL, source TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
        state TEXT NOT NULL CHECK(state IN ('preview','active','void')),
        token TEXT UNIQUE, payload TEXT, added INTEGER NOT NULL, skipped INTEGER NOT NULL)"""
    )
    db.execute("""CREATE TABLE IF NOT EXISTS bank_entry(
        id INTEGER PRIMARY KEY, batch INTEGER NOT NULL REFERENCES bank_batch,
        uid TEXT NOT NULL, fingerprint TEXT NOT NULL, booked TEXT NOT NULL,
        amount TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'À classer',
        UNIQUE(batch,uid))""")
    db.execute("CREATE INDEX IF NOT EXISTS bank_scope ON bank_batch(account,state)")


def handle(db, owner, actor, form, context):
    action = form["action"]
    if str(owner) != form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    if action == "bank_void":
        if db.execute(
            """SELECT 1 FROM paid p JOIN bank_entry e ON p.entry=e.id JOIN bank_batch b
            ON e.batch=b.id JOIN manual_account a ON b.account=a.id WHERE b.id=? AND a.owner=?""",
            (form["batch"], owner),
        ).fetchone():
            raise ValueError("Dissociez le paiement dans Budget avant annulation.")
        if db.execute(
            """SELECT 1 FROM bank_entry WHERE batch=? AND category LIKE 'Interne #%'
            AND batch IN (SELECT b.id FROM bank_batch b JOIN manual_account a ON b.account=a.id WHERE a.owner=?)""",
            (form["batch"], owner),
        ).fetchone():
            raise ValueError(
                "Dissociez les virements internes de ce lot avant annulation."
            )
        if (
            form.get("agree") != "yes"
            or not db.execute(
                """UPDATE bank_batch SET state='void'
            WHERE id=? AND state='active' AND account IN
            (SELECT id FROM manual_account WHERE owner=?)""",
                (form["batch"], owner),
            ).rowcount
        ):
            raise ValueError("Annulation non confirmée ou lot indisponible.")
        return
    account = db.execute(
        """SELECT * FROM manual_account WHERE owner=? AND id=?
        AND archived=0 AND kind NOT IN ('Dette','Crédit','Dette personnelle')""",
        (owner, form["account"]),
    ).fetchone()
    if not account:
        raise ValueError("Compte indisponible.")
    ident = account["id"]
    existing = dict(
        db.execute(
            """SELECT uid,fingerprint FROM bank_entry e JOIN bank_batch b
        ON e.batch=b.id WHERE b.account=? AND b.state='active'""",
            (ident,),
        )
    )
    if action == "bank_preview":
        upload = form.get("statement")
        if not hasattr(upload, "file"):
            raise ValueError("Sélectionnez un CSV.")
        source, rows = bank_csv.parse(
            upload.file.read(bank_csv.LIMIT + 1), account["currency"]
        )
        for row in rows:
            key = row["uid"]
            row["known"] = key in existing
            if row["known"] and existing[key] != row["fingerprint"]:
                raise ValueError("Identifiant en conflit avec le registre.")
        added = sum(not r["known"] for r in rows)
        token = secrets.token_urlsafe()
        db.execute(
            """DELETE FROM bank_batch WHERE state='preview' AND
            (created<=datetime('now','-30 minutes') OR (actor=? AND account=?))""",
            (actor, ident),
        )
        db.execute(
            """INSERT INTO bank_batch(account,actor,source,state,token,payload,added,skipped)
            VALUES(?,?,?,'preview',?,?,?,?)""",
            (ident, actor, source, token, json.dumps(rows), added, len(rows) - added),
        )
        context["bank_preview"] = dict(
            account=account,
            source=source,
            token=token,
            rows=rows,
            added=added,
            inferred=any(r["inferred"] for r in rows),
        )
        return
    batch = db.execute(
        """SELECT * FROM bank_batch WHERE token=? AND account=? AND actor=?
        AND state='preview' AND created>datetime('now','-30 minutes')""",
        (form["review"], ident, actor),
    ).fetchone()
    if not batch or not batch["added"]:
        raise ValueError("Aperçu expiré ou sans nouvelle opération.")
    for row in json.loads(batch["payload"]):
        expected = row["fingerprint"] if row["known"] else None
        if existing.get(row["uid"]) != expected:
            raise ValueError("Registre modifié. Recommencez l’aperçu.")
        if not row["known"]:
            db.execute(
                """INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount)
                VALUES(?,?,?,?,?)""",
                (
                    batch["id"],
                    row["uid"],
                    row["fingerprint"],
                    row["booked"],
                    row["amount"],
                ),
            )
    db.execute(
        "UPDATE bank_batch SET state='active',token=NULL,payload=NULL WHERE id=?",
        (batch["id"],),
    )


def history(db, owner):
    return db.execute(
        """SELECT b.id,b.created,b.state,b.source,b.added,b.skipped,a.name
        FROM bank_batch b JOIN manual_account a ON a.id=b.account
        WHERE a.owner=? AND b.state!='preview' ORDER BY b.id DESC""",
        (owner,),
    ).fetchall()
