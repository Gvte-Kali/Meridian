"""Shared administrator accounts, independent of financial profiles."""
import hashlib
import secrets
from datetime import UTC, datetime

from .admin import account_name


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()


def password_fields(password):
    if not 12 <= len(password) <= 128:
        raise ValueError("Mot de passe : 12 à 128 caractères.")
    salt = secrets.token_hex(16)
    return salt, digest(password, salt)


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS login_user(
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL, password TEXT NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
        revision TEXT NOT NULL, created TEXT NOT NULL)""")
    if "access_profile" not in {r[1] for r in db.execute("PRAGMA table_info(login_user)")}:
        db.execute("ALTER TABLE login_user ADD COLUMN access_profile INTEGER REFERENCES profile(id)")
    legacy = dict(db.execute("SELECT key,value FROM config WHERE key IN ('username','salt','password')"))
    if "password" in legacy:
        if db.execute("SELECT 1 FROM login_user LIMIT 1").fetchone():
            raise RuntimeError("Migration des comptes ambiguë.")
        db.execute("INSERT INTO login_user(username,salt,password,revision,created) VALUES (?,?,?,?,?)",
                   (account_name(legacy.get("username","admin")), legacy["salt"], legacy["password"],
                    secrets.token_urlsafe(32), datetime.now(UTC).isoformat()))
        db.execute("DELETE FROM config WHERE key IN ('username','salt','password')")


def list_users(db):
    return db.execute("SELECT id,username,enabled,created,access_profile FROM login_user ORDER BY username").fetchall()


def create(db, username, password, *, access_profile=None):
    if access_profile is not None and not db.execute(
        "SELECT id FROM profile WHERE id=? AND archived=0", (access_profile,)
    ).fetchone():
        raise ValueError("Profil de lecture indisponible.")
    username = account_name(username)
    salt, hashed = password_fields(password)
    return db.execute("INSERT INTO login_user(username,salt,password,revision,created,access_profile) VALUES (?,?,?,?,?,?)",
                      (username,salt,hashed,secrets.token_urlsafe(32),datetime.now(UTC).isoformat(),access_profile)).lastrowid


def verify(db, username, password):
    if not 12 <= len(password) <= 128:
        return None
    row = db.execute("SELECT * FROM login_user WHERE username=?", (account_name(username),)).fetchone()
    calculated = digest(password, row["salt"] if row else "00"*16)
    if row and row["enabled"] and secrets.compare_digest(row["password"], calculated):
        return row
    return None


def current(db, session):
    if not session.get("auth") or not isinstance(session.get("uid"), int):
        return None
    row = db.execute("SELECT * FROM login_user WHERE id=? AND enabled=1", (session["uid"],)).fetchone()
    if row and secrets.compare_digest(row["revision"], str(session.get("revision",""))):
        return row
    return None


def change(db, operation, username, value=""):
    """Caller must hold a BEGIN IMMEDIATE transaction."""
    if db.execute("SELECT 1 FROM config WHERE key='setup'").fetchone():
        raise ValueError("Initialisez d’abord le premier compte via meridian code.")
    if operation == "add":
        return create(db, username, value)
    row = db.execute("SELECT * FROM login_user WHERE username=?", (account_name(username),)).fetchone()
    if not row:
        raise ValueError("Utilisateur inconnu.")
    if operation in ("disable","delete") and row["enabled"] and row["access_profile"] is None:
        if db.execute("SELECT count(*) FROM login_user WHERE enabled=1 AND access_profile IS NULL").fetchone()[0] <= 1:
            raise ValueError("Impossible de désactiver ou supprimer le dernier administrateur actif.")
    revision = secrets.token_urlsafe(32)
    if operation == "passwd":
        salt, hashed = password_fields(value)
        db.execute("UPDATE login_user SET salt=?,password=?,revision=? WHERE id=?", (salt,hashed,revision,row["id"]))
    elif operation == "rename":
        db.execute("UPDATE login_user SET username=?,revision=? WHERE id=?", (account_name(value),revision,row["id"]))
    elif operation in ("disable","enable"):
        db.execute("UPDATE login_user SET enabled=?,revision=? WHERE id=?", (int(operation=="enable"),revision,row["id"]))
    elif operation == "delete":
        db.execute("DELETE FROM login_user WHERE id=?", (row["id"],))
    else:
        raise ValueError("Action utilisateur inconnue.")


def main():
    import argparse
    import getpass
    import sqlite3
    from contextlib import closing
    from .admin import connect, initialize, DB

    parser = argparse.ArgumentParser(description="Gestion des administrateurs Meridian")
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("list")
    for operation in ("add","passwd","rename","disable","enable","delete"):
        cmd = sub.add_parser(operation)
        cmd.add_argument("username")
        if operation == "rename":
            cmd.add_argument("new_username")
    args = parser.parse_args()
    if not DB.exists():
        parser.exit(1, "Base Meridian absente.\n")
    initialize()
    try:
        if args.operation == "list":
            with closing(connect()) as db:
                for row in list_users(db):
                    print(row["username"], "— administrateur" if row["access_profile"] is None else f"— lecture profil {row['access_profile']}", "actif" if row["enabled"] else "désactivé")
            return
        value = getattr(args, "new_username", "")
        if args.operation in ("add","passwd"):
            import sys
            if not sys.stdin.isatty():
                raise ValueError("Terminal interactif requis pour le mot de passe.")
            value = getpass.getpass("Nouveau mot de passe : ")
            if value != getpass.getpass("Confirmez : "):
                raise ValueError("Les mots de passe diffèrent.")
        if args.operation == "delete" and input("Saisissez SUPPRIMER pour confirmer : ") != "SUPPRIMER":
            raise ValueError("Suppression annulée.")
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            change(db,args.operation,args.username,value)
        print("Opération effectuée.")
    except (ValueError, sqlite3.IntegrityError, EOFError) as exc:
        parser.exit(1, (str(exc) if isinstance(exc, ValueError) else "Données invalides ou identifiant déjà utilisé.")+"\n")


if __name__ == "__main__":
    main()
