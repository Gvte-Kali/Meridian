"""Periodic collection with PostgreSQL coordination across engine processes."""
import logging
from threading import Event

import psycopg

from .workspace import collect, setting


def tick():
    with psycopg.connect() as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(706831025)").fetchone()[0]:
            return
        if not setting(conn, "alpha_enabled", False):
            return
        candidate = conn.execute("""
            SELECT i.id
            FROM meridian.instrument i
            LEFT JOIN LATERAL (
                SELECT max(created_at) AS latest FROM meridian.activity
                WHERE kind='provider' AND status='attempt' AND detail=i.id::text
            ) attempts ON true
            WHERE i.source='alpha_vantage' AND i.active AND i.provider_symbol IS NOT NULL
              AND (attempts.latest IS NULL OR attempts.latest < now() - make_interval(mins => %s))
            ORDER BY attempts.latest NULLS FIRST, i.id LIMIT 1
        """, (setting(conn, "alpha_interval", 1440),)).fetchone()
        if candidate:
            collect(conn, candidate[0])


def run(stop: Event):
    while not stop.wait(60):
        try:
            tick()
        except ValueError:
            logging.info("Collecte périodique refusée ou limitée.")
        except psycopg.Error:
            logging.warning("Collecte périodique momentanément indisponible.")
