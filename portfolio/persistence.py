"""Per-user preferences and two local SQLite snapshots."""
import json
import os
import re
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

from .admin import ROOT

_lock = threading.Lock()
BACKUPS = Path(os.environ.get("MERIDIAN_BACKUPS", ROOT / "backups"))


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS user_setting(
        uid INTEGER NOT NULL REFERENCES login_user(id) ON DELETE CASCADE,
        scope TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(uid,scope))""")
    # Keep historical accounts and their ledger IDs intact, even on old databases.
    duplicates = db.execute("""SELECT 1 FROM book WHERE kind IN ('PEA','CTO')
        GROUP BY owner,kind HAVING count(*)>1 LIMIT 1""").fetchone()
    if not duplicates:
        db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_broker_book
            ON book(owner,kind) WHERE kind IN ('PEA','CTO')""")
    else:
        for operation, exclude in (("INSERT", ""), ("UPDATE OF owner,kind", "AND id<>OLD.id")):
            name = operation.split()[0].lower()
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS limit_book_{name}
                BEFORE {operation} ON book WHEN NEW.kind IN ('CTO','PEA')
                AND EXISTS(SELECT 1 FROM book WHERE owner=NEW.owner AND kind=NEW.kind {exclude})
                BEGIN SELECT RAISE(ABORT,'Compte déjà présent'); END""")


def get(db, uid, scope, default=None):
    row = db.execute("SELECT payload FROM user_setting WHERE uid=? AND scope=?", (uid, scope)).fetchone()
    return json.loads(row[0]) if row else default


def put(db, uid, scope, value):
    db.execute("""INSERT INTO user_setting VALUES(?,?,?) ON CONFLICT(uid,scope)
        DO UPDATE SET payload=excluded.payload""", (uid, scope, json.dumps(value)))


def remember(db, uid, owner, form):
    action = form["action"]
    if action == "project_plan":
        scope = f"projection:{owner}"
        fields = {k for k in form if re.fullmatch(r"years|inflation|capital_goal|(?:initial|monthly|rate)_\d+", k)}
    else:
        fields = set("sold sold_unit goal unit goal_tax tick margin".split())
        if action == "simulate_free":
            scope = f"free:{owner}:{form['envelope']}"
            fields.update(("hyp_units","hyp_price","hyp_fee","hyp_quote"))
        else:
            scope = f"sale:{owner}:{int(form['book'])}-{form['isin']}"
    put(db, uid, scope, {k:form[k] for k in fields if k in form and isinstance(form[k], str)})


def snapshot(db):
    """Call only after commit. Never replace a good copy with an incomplete file."""
    if db.in_transaction:
        raise RuntimeError("Import non validé")
    with _lock:
        BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
        copies = sorted(p for p in BACKUPS.glob("import-*.sqlite")
                        if re.fullmatch(r"import-\d{20}\.sqlite", p.name))
        stamp = max(time.time_ns(), int(copies[-1].stem[7:])+1 if copies else 0)
        final = BACKUPS / f"import-{stamp:020d}.sqlite"
        with tempfile.TemporaryDirectory(dir=BACKUPS) as folder:
            temp = Path(folder) / "snapshot"
            temp.touch(mode=0o600)
            with closing(sqlite3.connect(temp)) as target:
                db.backup(target)
                if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("Copie invalide")
            temp.replace(final)
        for old in copies[:-1]:
            old.unlink()


def before_reset():
    """Create a separate durable backup before any destructive transaction."""
    from .admin import connect
    with _lock:
        BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=BACKUPS) as folder:
            temp = Path(folder) / "snapshot"
            temp.touch(mode=0o600)
            with closing(connect()) as source, closing(sqlite3.connect(temp)) as target:
                source.backup(target)
                if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("Sauvegarde invalide")
            final = BACKUPS / f"before-reset-{time.time_ns()}.sqlite"
            temp.replace(final)
            return final
