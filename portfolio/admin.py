"""Private SQLite store and offline recovery commands."""

import getpass
import os
import re
import secrets
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(os.getenv("MERIDIAN_DATA", Path(__file__).parent / "instance"))
DB = ROOT / "portfolio.sqlite"
SCHEMA = """
CREATE TABLE config(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE profile(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL, archived INTEGER DEFAULT 0);
CREATE TABLE book(id INTEGER PRIMARY KEY,owner INTEGER REFERENCES profile,name TEXT,kind TEXT,UNIQUE(owner,name));
CREATE TABLE holding(id INTEGER PRIMARY KEY,book INTEGER REFERENCES book,isin TEXT,name TEXT,units TEXT,cost TEXT,created TEXT,UNIQUE(book,isin));
CREATE TABLE quote(isin TEXT PRIMARY KEY,price TEXT,at TEXT);
CREATE TABLE batch(id INTEGER PRIMARY KEY,owner INTEGER REFERENCES profile,created TEXT,state TEXT,events TEXT,pea INTEGER,other INTEGER);
CREATE TABLE orders(id INTEGER PRIMARY KEY,book INTEGER REFERENCES book,isin TEXT,units TEXT,target TEXT,state TEXT,created TEXT);
INSERT INTO profile(name) VALUES ('Personnel');
INSERT INTO book(owner,name,kind) VALUES (1,'Mon PEA','PEA'),(1,'Compte principal','DEFAULT');
PRAGMA user_version=1;
"""


def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


REQUIRED_BOOKS = (("Mon PEA", "PEA"), ("Mon CTO", "CTO"), ("Livret A", "LIVRET_A"))
CASH_KINDS = ("LIVRET_A", "CURRENT")


def ensure_books(db, owner):
    # Legacy DEFAULT contains the brokerage account's imported transactions.
    # Preserve IDs and import links when migrating it to CTO.
    db.execute("UPDATE book SET kind='CTO' WHERE owner=? AND kind='DEFAULT'", (owner,))
    for name, kind in REQUIRED_BOOKS:
        if not db.execute("SELECT 1 FROM book WHERE owner=? AND kind=?", (owner, kind)).fetchone():
            candidate, suffix = name, 2
            while db.execute("SELECT 1 FROM book WHERE owner=? AND name=?", (owner, candidate)).fetchone():
                candidate = f"{name} ({suffix})"
                suffix += 1
            db.execute("INSERT INTO book(owner,name,kind) VALUES (?,?,?)", (owner, candidate, kind))


def account_name(value):
    value = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,39}", value):
        raise ValueError("Identifiant : 3 à 40 caractères, lettres ASCII, chiffres, point, tiret ou underscore.")
    return value.lower()


def before_migration(version):
    """Caller holds a reserved write lock. SQLite backup includes committed WAL data."""
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        snapshot = Path(folder) / "snapshot"
        snapshot.touch(mode=0o600)
        with closing(connect()) as source, closing(sqlite3.connect(snapshot)) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Copie avant migration invalide")
        snapshot.replace(ROOT / f"before-v{version}-{secrets.token_hex(8)}.sqlite")


def initialize():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if DB.is_symlink():
        raise RuntimeError("Lien symbolique interdit pour la base.")
    if DB.exists():
        if os.name == "posix":
            DB.chmod(0o600)
    else:
        DB.touch(mode=0o600,exist_ok=True)
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1, 2, 3, 4):
            raise RuntimeError("Schéma SQLite incompatible")
        if version in (1, 2, 3):
            before_migration(4)
        elif version == 4 and (db.execute("""SELECT count(*) FROM sqlite_master WHERE type='table'
                AND name IN ('share_split','bank_balance_mark','partial_payment',
                             'recurrence_override','budget_cycle','recurring_end_migration','saving_plan_end_migration')""").fetchone()[0] != 7 or
                "after_mark" not in {r[1] for r in db.execute("PRAGMA table_info(declared_expense)")}):
            before_migration(4)
        if version == 0:
            for statement in SCHEMA.split(";"):
                if statement.strip():
                    db.execute(statement)
            for key in ("setup", "signing"):
                db.execute(
                    "INSERT INTO config VALUES (?,?)", (key, secrets.token_urlsafe(32))
                )
        if db.execute("PRAGMA user_version").fetchone()[0] == 1:
            db.execute("""CREATE TABLE movement(id INTEGER PRIMARY KEY, holding INTEGER REFERENCES holding,
                       side TEXT, units TEXT, amount TEXT, fees TEXT, realized TEXT, dividend TEXT, created TEXT)""")
            db.execute("PRAGMA user_version=2")
        if db.execute("PRAGMA user_version").fetchone()[0] not in (2,3,4):
            raise RuntimeError("Schéma SQLite incompatible")
        if "filename" not in {r["name"] for r in db.execute("PRAGMA table_info(batch)")}:
            db.execute("ALTER TABLE batch ADD COLUMN filename TEXT NOT NULL DEFAULT ''")
        db.execute("""CREATE TABLE IF NOT EXISTS cash_balance(
            book INTEGER PRIMARY KEY REFERENCES book(id), amount TEXT NOT NULL, updated TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS instrument(isin TEXT PRIMARY KEY, name TEXT NOT NULL, ticker TEXT NOT NULL DEFAULT '', logo TEXT NOT NULL DEFAULT '')""")
        db.execute("CREATE TABLE IF NOT EXISTS reference_cache(isin TEXT PRIMARY KEY, candidates TEXT NOT NULL, updated TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS quote_listing(isin TEXT PRIMARY KEY, symbol TEXT NOT NULL, mic TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS quote_source(isin TEXT PRIMARY KEY, at TEXT NOT NULL, provider TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS broker_identity(batch INTEGER REFERENCES batch(id) ON DELETE CASCADE, isin TEXT, name TEXT NOT NULL, PRIMARY KEY(batch,isin))")
        db.execute("CREATE TABLE IF NOT EXISTS instrument_logo(isin TEXT PRIMARY KEY, image BLOB NOT NULL, media TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS eur_reference(isin TEXT PRIMARY KEY, ticker TEXT NOT NULL, mic TEXT NOT NULL, name TEXT NOT NULL, updated TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS logo_provenance(isin TEXT PRIMARY KEY, license TEXT NOT NULL, source TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS enrichment_attempt(isin TEXT PRIMARY KEY, updated TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS logo_association(isin TEXT PRIMARY KEY, label TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS logo_attempt(isin TEXT PRIMARY KEY, updated TEXT NOT NULL, status TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS logo_credit(isin TEXT PRIMARY KEY, author TEXT NOT NULL, license_url TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS previous_close(isin TEXT PRIMARY KEY, price TEXT NOT NULL, session TEXT NOT NULL, source TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS eod_listing(isin TEXT PRIMARY KEY, symbol TEXT NOT NULL, exchange TEXT NOT NULL, mic TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS daily_close(isin TEXT PRIMARY KEY, price TEXT NOT NULL, session TEXT NOT NULL, fetched TEXT NOT NULL, symbol TEXT NOT NULL, mic TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS eod_attempt(isin TEXT PRIMARY KEY, updated TEXT NOT NULL, status TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS transfer_hint(batch INTEGER REFERENCES batch(id) ON DELETE CASCADE, uid TEXT NOT NULL, hint TEXT NOT NULL, PRIMARY KEY(batch,uid))")
        db.execute("CREATE TABLE IF NOT EXISTS savings_transfer(owner INTEGER NOT NULL, uid TEXT NOT NULL, book INTEGER REFERENCES book(id) ON DELETE CASCADE, PRIMARY KEY(owner,uid))")
        db.execute("CREATE TABLE IF NOT EXISTS api_log(id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, at TEXT NOT NULL, operation TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL, ms INTEGER NOT NULL)")
        for profile in db.execute("SELECT id FROM profile").fetchall():
            ensure_books(db, profile["id"])
        # Migrate the existing administrator without changing the password or profiles.
        from .users import migrate
        migrate(db)
        from . import persistence
        persistence.migrate(db)
        from . import imports
        imports.migrate(db)
        from . import accounts
        accounts.migrate(db)
        from . import banking
        banking.migrate(db)
        from . import budget
        budget.migrate(db)
        from . import schedule
        schedule.migrate(db)
        from . import reminders
        reminders.migrate(db)
        from . import wealth
        wealth.migrate(db)
        from . import catalog
        catalog.migrate(db)
        from . import plans
        plans.migrate(db)
        from . import performance
        performance.migrate(db)
        from . import goals
        goals.migrate(db)
        from . import allocation
        allocation.migrate(db)
        from . import market
        market.migrate(db)
        from . import composition
        composition.migrate(db)
        from . import fundamentals
        fundamentals.migrate(db)
        from . import operations
        operations.migrate(db)
        db.execute("PRAGMA user_version=4")
        return db.execute("SELECT value FROM config WHERE key='signing'").fetchone()[0]


def archive(mode):
    from hashlib import scrypt

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    path = ROOT / "transfer.bin"
    password = getpass.getpass("Phrase de sauvegarde (16 caractères minimum) : ")
    if len(password) < 16:
        sys.exit("Phrase trop courte")
    data = path.read_bytes() if mode == "restore" else b""
    header = data[:32] if data else b"MER1" + secrets.token_bytes(28)
    if header[:4] != b"MER1":
        sys.exit("Archive inconnue")
    key = scrypt(
        password.encode(),
        salt=header[4:20],
        n=32768,
        r=8,
        p=1,
        dklen=32,
        maxmem=67108864,
    )
    cipher = AESGCM(key)
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        tmp = Path(folder) / "snapshot"
        if mode == "backup":
            if not DB.exists() or password != getpass.getpass("Confirmez : "):
                sys.exit("Base absente ou confirmation invalide")
            with closing(connect()) as db, closing(sqlite3.connect(tmp)) as copy:
                db.backup(copy)
            blob = Path(folder) / "encrypted"
            blob.touch(mode=0o600)
            blob.write_bytes(
                header + cipher.encrypt(header[20:], tmp.read_bytes(), header)
            )
            blob.replace(path)
        else:
            tmp.touch(mode=0o600)
            tmp.write_bytes(cipher.decrypt(header[20:], data[32:], header))
            with closing(sqlite3.connect(tmp)) as db, db:
                if db.execute("PRAGMA integrity_check").fetchone()[
                    0
                ] != "ok" or db.execute("PRAGMA user_version").fetchone()[0] not in (
                    1,
                    2,
                    3,
                    4,
                ):
                    sys.exit("Base incompatible")
                db.execute(
                    "UPDATE config SET value=? WHERE key='signing'",
                    (secrets.token_urlsafe(32),),
                )
            os.link(tmp, DB)  # Atomic, refuses any existing destination.


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "setup":
        with closing(connect()) as db:
            row = db.execute("SELECT value FROM config WHERE key='setup'").fetchone()
            print(
                "Code initial confidentiel : " + row[0]
                if row
                else "Compte déjà configuré."
            )
    elif mode == "api-keys":
        if not sys.stdout.isatty():
            sys.exit("Terminal interactif obligatoire.")
        with closing(connect()) as db:
            for label, key in (("OpenFIGI", "figi_key"), ("Twelve Data", "prices_key"),
                               ("EODHD", "eod_key"), ("Logo.dev", "logo_key")):
                row = db.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
                value = row[0] if row else ""
                print(f"{label}: {value if value and value.isprintable() else 'Non configurée'}")
    elif mode == "accounts":
        with closing(connect()) as db:
            from .users import list_users
            for row in list_users(db):
                print(("Administrateur : " if row["access_profile"] is None else f"Lecture profil {row['access_profile']} : ") + row["username"] + (" (actif)" if row["enabled"] else " (désactivé)"))
            print("Profils patrimoniaux (distincts des comptes de connexion) :")
            for profile in db.execute("SELECT id,name,archived FROM profile ORDER BY id"):
                print(f"  {profile['id']} — {profile['name']!r}" + (" (archivé)" if profile["archived"] else ""))
    elif mode in ("backup", "restore"):
        archive(mode)
