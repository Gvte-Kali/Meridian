"""Bank journal, independent from broker lots and manual balance snapshots."""

import json
import secrets
from datetime import date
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
    db.execute("""CREATE TABLE IF NOT EXISTS bank_balance_mark(batch INTEGER PRIMARY KEY REFERENCES bank_batch, mark INTEGER NOT NULL REFERENCES manual_mark)""")
    db.execute("""CREATE TABLE IF NOT EXISTS expense_category(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile(id),
        name TEXT NOT NULL COLLATE NOCASE, archived INTEGER NOT NULL DEFAULT 0,
        UNIQUE(owner,name))""")
    if "expense_category" not in {r[1] for r in db.execute("PRAGMA table_info(bank_entry)")}:
        db.execute("ALTER TABLE bank_entry ADD COLUMN expense_category INTEGER REFERENCES expense_category(id)")
    if "label" not in {r[1] for r in db.execute("PRAGMA table_info(bank_entry)")}:
        db.execute("ALTER TABLE bank_entry ADD COLUMN label TEXT NOT NULL DEFAULT ''")
    from . import merchant_rules
    merchant_rules.migrate(db)
    db.execute("CREATE INDEX IF NOT EXISTS bank_match ON bank_entry(amount,booked,batch)")
    db.execute("CREATE INDEX IF NOT EXISTS bank_scope ON bank_batch(account,state)")


def handle(db, owner, actor, form, context):
    action = form["action"]
    if str(owner) != form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    if action == "bank_void":
        if db.execute("""SELECT 1 FROM partial_payment p JOIN bank_entry e ON p.entry=e.id JOIN bank_batch b ON e.batch=b.id JOIN manual_account a ON b.account=a.id WHERE b.id=? AND a.owner=?""",(form["batch"],owner)).fetchone():
            raise ValueError("Dissociez les paiements partiels avant annulation.")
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
        db.execute("UPDATE declared_expense SET entry=NULL WHERE entry IN (SELECT id FROM bank_entry WHERE batch=?)",(form["batch"],))
        mark = db.execute("SELECT mark FROM bank_balance_mark WHERE batch=?", (form["batch"],)).fetchone()
        if mark:
            db.execute("DELETE FROM bank_balance_mark WHERE batch=?", (form["batch"],))
            db.execute("DELETE FROM manual_mark WHERE id=?", (mark[0],))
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
        last = max(r["booked"] for r in rows)
        candidates = [r for r in rows if r["booked"] == last]
        suggested = candidates[0]["statement_balance"] if len(candidates)==1 else ""
        context["bank_preview"] = dict(
            balance_date=last, suggested_balance=suggested,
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
    if not batch:
        raise ValueError("Aperçu expiré ou sans nouvelle opération.")
    rows = json.loads(batch["payload"])
    balance = form.get("statement_balance","").strip()
    if not batch["added"] and not balance and not any(r.get("label") for r in rows):
        raise ValueError("Aucune nouvelle opération ni solde renseigné.")
    if balance:
        valued = date.fromisoformat(form["balance_date"])
        if valued.isoformat() < max(r["booked"] for r in rows) or valued > date.today():
            raise ValueError("Date de solde antérieure au relevé ou future.")
        amount = bank_csv.money(balance)
        latest = db.execute("SELECT share,rate FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",(ident,)).fetchone()
        mark = db.execute("INSERT INTO manual_mark(account,valued,balance,share,rate) VALUES(?,?,?,?,?)",(ident,valued.isoformat(),str(amount),latest["share"],latest["rate"])).lastrowid
        db.execute("INSERT INTO bank_balance_mark VALUES(?,?)",(batch["id"],mark))
    for row in rows:
        expected = row["fingerprint"] if row["known"] else None
        if existing.get(row["uid"]) != expected:
            raise ValueError("Registre modifié. Recommencez l’aperçu.")
        if row["known"]:
            db.execute("""UPDATE bank_entry SET label=? WHERE uid=? AND fingerprint=? AND label='' AND batch IN (SELECT id FROM bank_batch WHERE account=? AND state='active')""",(row.get("label",""),row["uid"],row["fingerprint"],ident))
        else:
            db.execute(
                """INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount,label)
                VALUES(?,?,?,?,?,?)""",
                (
                    batch["id"],
                    row["uid"],
                    row["fingerprint"],
                    row["booked"],
                    row["amount"],
                    row.get("label",""),
                ),
            )
    db.execute(
        "UPDATE bank_batch SET state='active',token=NULL,payload=NULL WHERE id=?",
        (batch["id"],),
    )
    from . import expense_matching
    expense_matching.auto(db,owner,batch["id"])
    from . import merchant_rules
    merchant_rules.apply(db,owner,batch["id"])


def history(db, owner):
    return db.execute(
        """SELECT b.id,b.created,b.state,b.source,b.added,b.skipped,a.name
        FROM bank_batch b JOIN manual_account a ON a.id=b.account
        WHERE a.owner=? AND b.state!='preview' ORDER BY b.id DESC""",
        (owner,),
    ).fetchall()
