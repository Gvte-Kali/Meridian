"""Internal API reachable on the Compose network."""
import hmac
import csv
from io import StringIO
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

import psycopg

from .analytics import analyze, compare
from . import scheduler, workspace
from .provider import IDENTITY, import_prices

IMPORT_FILE = Path("/imports/prices.csv")
MAX_BYTES = 16 * 1024 * 1024
LISTING_KEYS = ("source", "ticker", "venue", "currency")


def prices(conn, identity):
    return conn.execute("""
        SELECT day, high, low, close FROM meridian.daily_price
        WHERE (source, ticker, venue, currency) = (%s, %s, %s, %s)
        ORDER BY day
    """, identity).fetchall()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        body = json.dumps(value, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self, expected=None):
        token = self.headers.get("Authorization", "").encode()
        if hmac.compare_digest(token, expected.encode() if expected else self.server.authorization):
            return True
        self.reply(401, {"error": "authorization_required"})
        return False

    def json_body(self):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BYTES + 1024**2:
            raise ValueError("Taille de la requête invalide.")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("Objet JSON attendu.")
        return data

    def do_GET(self):
        target = urlsplit(self.path)
        if target.path.startswith("/v1/web/"):
            workspace.dispatch(self, target, "GET")
            return
        if target.path == "/healthz":
            self.reply(200, {"status": "ok"})
            return
        if not self.authorized():
            return
        try:
            with psycopg.connect() as conn:
                if target.path == "/readyz":
                    conn.execute("SELECT 1 FROM meridian.daily_price LIMIT 1")
                    self.reply(200, {"status": "ready"})
                elif target.path == "/v1/trade-republic-summary":
                    self.reply(200, workspace.tr_repository.reporting(conn))
                elif target.path == "/v1/profile-report":
                    query = parse_qs(target.query, max_num_fields=2)
                    if len(query.get("profile",[])) != 1 or len(query.get("edition",[])) != 1:
                        raise ValueError("Specify a profile and report edition.")
                    scope = workspace.profiles.selected(conn, query["profile"][0])
                    self.reply(200, workspace.profile_report(conn,scope,query["edition"][0]))
                elif target.path == "/v1/listings":
                    listings = conn.execute("""
                        SELECT source, ticker, venue, currency, max(day), count(*)
                        FROM meridian.daily_price GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4
                    """)
                    fields = ("source", "ticker", "venue", "currency", "as_of", "observations")
                    self.reply(200, {"listings": [
                        dict(zip(fields, (*row[:4], row[4].isoformat(), row[5])))
                        for row in listings
                    ]})
                elif target.path == "/v1/analysis":
                    query = parse_qs(target.query, max_num_fields=8, keep_blank_values=True)
                    benchmark_keys = tuple("benchmark_" + key for key in LISTING_KEYS)
                    with_benchmark = bool(query.keys() & set(benchmark_keys))
                    keys = LISTING_KEYS + benchmark_keys if with_benchmark else LISTING_KEYS
                    if set(query) != set(keys) or any(
                        len(query[key]) != 1 or not IDENTITY.fullmatch(query[key][0])
                        for key in keys
                    ):
                        raise ValueError("Identité de cotation invalide")
                    identity = tuple(query[key][0] for key in LISTING_KEYS)
                    rows = prices(conn, identity)
                    result = analyze(rows)
                    if result is None:
                        self.reply(404, {"error": "no_prices"})
                    else:
                        if with_benchmark:
                            reference = tuple(query[key][0] for key in benchmark_keys)
                            if reference[-1] != identity[-1]:
                                raise ValueError("Le benchmark doit utiliser la même devise")
                            result["benchmark"] = {
                                "listing": dict(zip(LISTING_KEYS, reference)),
                                **compare(rows, prices(conn, reference)),
                            }
                        self.reply(200, {"listing": dict(zip(LISTING_KEYS, identity)), **result})
                elif target.path == "/v1/report":
                    query = parse_qs(target.query, max_num_fields=1)
                    edition = query.get("edition", [])
                    if edition not in (["morning"], ["midday"], ["closing"]):
                        raise ValueError("Édition inconnue")
                    payload = workspace.report(conn, edition[0])
                    conn.commit()
                    self.reply(200, payload)
                else:
                    self.reply(404, {"error": "unknown_route"})
        except ValueError as exc:
            self.reply(400, {"error": str(exc)})
        except psycopg.Error:
            logging.error("Database query failed")
            self.reply(503, {"error": "database_unavailable"})

    def do_POST(self):
        target = urlsplit(self.path)
        if target.path.startswith("/v1/web/"):
            workspace.dispatch(self, target, "POST")
            return
        if not self.authorized():
            return
        if self.path == "/v1/intelligence/scan":
            try:
                with psycopg.connect() as conn:
                    result = workspace.intelligence_scan(conn)
                self.reply(200,result)
            except (ValueError,psycopg.Error):
                self.reply(503,{"error":"intelligence_unavailable"})
            return
        if self.path != "/v1/import":
            self.reply(404, {"error": "unknown_route"})
            return
        try:
            with IMPORT_FILE.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("CSV trop volumineux")

            with psycopg.connect() as conn:
                result = import_prices(conn, StringIO(raw.decode("utf-8-sig"), newline=""))
            self.reply(200, result)
        except FileNotFoundError:
            self.reply(404, {"error": "missing_prices_csv"})
        except (ValueError, csv.Error) as exc:
            self.reply(422, {"error": str(exc)})
        except (OSError, psycopg.Error) as exc:
            logging.error("Import failed (%s)", type(exc).__name__)
            self.reply(503, {"error": "import_failed"})

    def log_message(self, fmt, *args):
        logging.info("%s %s", self.command, urlsplit(self.path).path)


def main():
    token = os.environ["ENGINE_API_TOKEN"]
    if len(token) < 32 or not token.isascii():
        raise SystemExit("ENGINE_API_TOKEN must contain at least 32 ASCII characters")
    logging.basicConfig(level=logging.INFO)
    stop = Event()
    Thread(target=scheduler.run, args=(stop,), daemon=True).start()
    with ThreadingHTTPServer(("0.0.0.0", 8765), Handler) as server:
        server.authorization = f"Bearer {token}".encode()
        try:
            server.serve_forever()
        finally:
            stop.set()


if __name__ == "__main__":
    main()
