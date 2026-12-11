"""Run in the Engine against two isolated databases on the same test server."""
import os
from uuid import uuid4

from cryptography.fernet import Fernet
import psycopg

from engine import archive
from engine.workspace import set_setting

destination = os.environ.get("MERIDIAN_ARCHIVE_TEST_DB", "meridian_archive_check")

fixture_secret = "fake-portable-credential"
source_key = Fernet(Fernet.generate_key())
destination_key = Fernet(Fernet.generate_key())
password = "fake-archive-password-2026"


def source_settings(conn, key):
    return source_key.encrypt(fixture_secret.encode()).decode() if key == "alpha_key" else None


with psycopg.connect() as conn:
    source = archive.gather(conn, "meridian", source_settings, source_key)
assert len(source["tables"]["web_admin"]) == 1
assert len(source["tables"]["instrument"]) > 0
encrypted = archive.encode(source, password)
assert fixture_secret.encode() not in encrypted
with psycopg.connect(dbname=destination) as conn:
    archive.restore(conn, archive.decode(encrypted, password), set_setting, destination_key)
with psycopg.connect(dbname=destination) as conn:
    for name in archive.TABLES:
        # Fixed test-only allowlist from the production archive contract.
        count = conn.execute(f"SELECT count(*) FROM meridian.{name}").fetchone()[0]
        assert count == len(source["tables"][name]), name
    ciphertext, = conn.execute(
        "SELECT value FROM meridian.settings WHERE key='alpha_key'"
    ).fetchone()
    assert destination_key.decrypt(ciphertext.encode()).decode() == fixture_secret
    assert conn.execute("SELECT value FROM meridian.settings WHERE key='alpha_enabled'").fetchone()[0] is False
    instrument, = conn.execute("""
        INSERT INTO meridian.instrument (source,ticker,venue,currency,name,country,sector,asset_type)
        VALUES ('test',%s,'XPAR','EUR','Fixture','','','action') RETURNING id
    """, (str(uuid4()),)).fetchone()
    assert instrument
try:
    with psycopg.connect(dbname=destination) as conn:
        archive.restore(conn, source, set_setting, destination_key)
except ValueError as exc:
    assert "vierge" in str(exc)
else:
    raise AssertionError("Existing installation must not be overwritten")
print("Archive Meridian : restauration logique vers une base vierge, identifiants, séquences et refus d’écrasement.")
