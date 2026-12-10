"""Single-owner provisioning and opaque, server-stored sessions."""
import hashlib
import hmac
import os
import re
import secrets


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024**2).hex()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def configured(conn):
    return conn.execute("SELECT EXISTS (SELECT FROM meridian.web_admin)").fetchone()[0]


def create_owner(conn, data):
    if configured(conn):
        raise ValueError("Le compte administrateur existe déjà.")
    code = data.get("code", "")
    expected = os.environ.get("WEB_SETUP_CODE", "")
    if not expected or not isinstance(code, str) or not hmac.compare_digest(code.encode(), expected.encode()):
        raise PermissionError
    name = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{3,48}", name):
        raise ValueError("Identifiant de 3 à 48 caractères alphanumériques, points, tirets ou underscores.")
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise ValueError("Le mot de passe doit comporter entre 12 et 128 caractères.")
    salt = secrets.token_bytes(16)
    conn.execute(
        "INSERT INTO meridian.web_admin (username, password_hash) VALUES (%s, %s)",
        (name, f"{salt.hex()}:{password_hash(password, salt)}"),
    )


def authenticate(conn, data):
    name, password = data.get("username"), data.get("password")
    if not isinstance(name, str) or not isinstance(password, str) or len(password) > 128:
        return None
    record = conn.execute("SELECT username, password_hash FROM meridian.web_admin").fetchone()
    if not record:
        return None
    salt, expected = record[1].split(":")
    matches = hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), expected)
    if matches and name == record[0]:
        token = secrets.token_urlsafe(32)
        conn.execute("DELETE FROM meridian.web_session WHERE expires_at <= now()")
        conn.execute("INSERT INTO meridian.web_session VALUES (%s, now() + interval '12 hours')", (digest(token),))
        return token
    return None


def session_valid(conn, token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token or ""):
        return False
    return conn.execute(
        "SELECT EXISTS (SELECT FROM meridian.web_session WHERE digest=%s AND expires_at > now())",
        (digest(token),),
    ).fetchone()[0]
