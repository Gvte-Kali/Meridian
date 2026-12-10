"""Apply ordered migrations using the database owner, outside the API."""
import os
from pathlib import Path

import psycopg
from psycopg import sql


def main():
    directory = Path(__file__).resolve().parents[1] / "db" / "migrations"
    with psycopg.connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(706831022)")
        conn.execute("""
            DO $$ BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'meridian_engine') THEN
                    CREATE ROLE meridian_engine LOGIN;
                END IF;
            END $$;
            CREATE SCHEMA IF NOT EXISTS meridian;
            REVOKE ALL ON SCHEMA meridian FROM PUBLIC;
            CREATE TABLE IF NOT EXISTS meridian.schema_migrations (
                name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now()
            );
            GRANT USAGE ON SCHEMA meridian TO meridian_engine;
        """)
        conn.execute(sql.SQL("ALTER ROLE meridian_engine PASSWORD {}").format(
            sql.Literal(os.environ["ENGINE_DB_PASSWORD"])
        ))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO meridian_engine").format(
            sql.Identifier(os.environ["PGDATABASE"])
        ))
        applied = {row[0] for row in conn.execute("SELECT name FROM meridian.schema_migrations")}
        for path in sorted(directory.glob("*.sql")):
            if path.name not in applied:
                conn.execute(path.read_text())
                conn.execute("INSERT INTO meridian.schema_migrations(name) VALUES (%s)", (path.name,))


if __name__ == "__main__":
    main()
