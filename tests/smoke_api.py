"""Run through Compose in an isolated Engine with the synthetic CSV mounted."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg

BASE = "http://127.0.0.1:8765"


def request(path, method="GET", auth=True):
    headers = {"Authorization": f"Bearer {os.environ['ENGINE_API_TOKEN']}"} if auth else {}
    try:
        with urlopen(Request(BASE + path, method=method, headers=headers), timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, json.load(exc)


assert request("/healthz", auth=False) == (200, {"status": "ok"})
assert request("/readyz", auth=False)[0] == 401
assert request("/v1/import", method="POST", auth=False)[0] == 401
assert request("/readyz") == (200, {"status": "ready"})
status, imported = request("/v1/import", method="POST")
assert status == 200 and imported["rows"] == 3 and imported["changed"] in (0, 3)
assert request("/v1/import", method="POST") == (200, {"rows": 3, "changed": 0})
status, analysis = request("/v1/analysis?source=fixture&ticker=DEMO&venue=XNAS&currency=USD")
assert status == 200 and analysis["observations"] == 3 and analysis["rsi14"] is None
assert abs(analysis["price_returns"]["max"] - (100 / 102 - 1)) < 1e-12
status, report = request("/v1/report?edition=closing")
assert status == 200 and report["edition"] == "closing" and report["listing_count"] >= 0
with psycopg.connect() as conn:
    select, insert, update, delete, create, n8n = conn.execute("""
        SELECT has_table_privilege('meridian.daily_price', 'SELECT'),
               has_table_privilege('meridian.daily_price', 'INSERT'),
               has_table_privilege('meridian.daily_price', 'UPDATE'),
               has_table_privilege('meridian.daily_price', 'DELETE'),
               has_schema_privilege('meridian', 'CREATE'),
               has_database_privilege('meridian_n8n', 'CONNECT')
    """).fetchone()
    assert select and insert and update and not delete and not create and not n8n
print("API, import idempotent, analyse, rapport et droits SQL vérifiés.")
