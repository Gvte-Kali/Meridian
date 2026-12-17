"""Local reference cache and conservative, opt-in quote retrieval."""
import json
import re
import threading
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .admin import connect
from .ledger import events, valid_isin

LOCK = threading.Lock()
WAKE = threading.Event()
STOP = threading.Event()


def stamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def setting(db, key, default=""):
    row = db.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO config VALUES (?,?)", (key, value))


def known_codes(db):
    codes = {r[0] for r in db.execute("SELECT isin FROM holding")}
    for owner in db.execute("SELECT id FROM profile").fetchall():
        codes.update(e["isin"] for _, e in events(db, owner[0]) if e.get("isin"))
    return sorted(c for c in codes if valid_isin(c))


def request_json(url, payload=None, headers=None):
    headers = {"Accept": "application/json", **(headers or {})}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=15) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("Réponse trop volumineuse.")
            return json.loads(raw, parse_float=Decimal)
    except HTTPError as exc:
        # Never log a request URL, response body or API key.
        raise ValueError(f"Fournisseur HTTP {exc.code}. Réessayer ultérieurement.") from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("Fournisseur inaccessible.") from None


def mapping(codes, key):
    headers = {"X-OPENFIGI-APIKEY": key} if key else {}
    result = request_json("https://api.openfigi.com/v3/mapping",
                          [{"idType": "ID_ISIN", "idValue": c} for c in codes], headers)
    if not isinstance(result, list) or len(result) != len(codes):
        raise ValueError("Réponse OpenFIGI inattendue.")
    return result


def sync_reference():
    with closing(connect()) as db:
        key = setting(db, "figi_key")
        codes = known_codes(db)
        cached = {r[0] for r in db.execute("SELECT isin FROM reference_cache")}
        force = setting(db, "reference_pending") == "all"
        pending = [c for c in codes if force or c not in cached]
        with db:
            put(db, "reference_pending", "")
            put(db, "reference_status", f"Synchronisation : {len(pending)} instrument(s)")
    size = 10 if not key else 50
    for start in range(0, len(pending), size):
        if STOP.is_set():
            return
        batch = pending[start:start + size]
        response = mapping(batch, key)
        with closing(connect()) as db, db:
            for code, result in zip(batch, response):
                if not isinstance(result, dict):
                    raise ValueError("Résultat OpenFIGI invalide.")
                if "error" in result:
                    raise ValueError("OpenFIGI a refusé un instrument.")
                rows = result.get("data") or []
                if not isinstance(rows, list):
                    raise ValueError("Correspondances OpenFIGI invalides.")
                candidates = []
                for item in rows:
                    if not isinstance(item, dict):
                        continue
                    candidate = {k: str(item.get(k) or "")[:200] for k in
                                 ("figi", "name", "ticker", "exchCode", "securityType", "marketSector", "compositeFIGI", "shareClassFIGI")}
                    if candidate["figi"] and candidate["name"]:
                        candidates.append(candidate)
                # Retain all returned listings, never guess the trading venue.
                db.execute("INSERT OR REPLACE INTO reference_cache VALUES (?,?,?)",
                           (code, json.dumps(candidates, ensure_ascii=False), stamp()))
                if candidates:
                    names = {c["name"] for c in candidates}
                    tickers = {c["ticker"] for c in candidates if c["ticker"]}
                    if len(names) == 1:
                        db.execute("INSERT OR IGNORE INTO instrument(isin,name,ticker) VALUES (?,?,?)",
                                   (code, next(iter(names)), next(iter(tickers)) if len(tickers) == 1 else ""))
                        db.execute("UPDATE instrument SET name=? WHERE isin=? AND name=isin", (next(iter(names)), code))
                    if len(tickers) == 1:
                        db.execute("UPDATE instrument SET ticker=? WHERE isin=? AND ticker=''", (next(iter(tickers)), code))
        # At most 20 requests/minute even without a key.
        if STOP.wait(3.1):
            return
    with closing(connect()) as db, db:
        put(db, "reference_status", f"Terminé : {len(pending)} instrument(s) interrogé(s) — {stamp()}")


def quote_value(data, symbol, mic):
    if not isinstance(data, dict) or data.get("status") == "error":
        raise ValueError("Cours non disponible dans cette offre.")
    if data.get("symbol") != symbol or data.get("mic_code") != mic or data.get("currency") != "EUR":
        raise ValueError("Cotation ou devise non concordante.")
    price = Decimal(str(data.get("close", "")))
    if not price.is_finite() or price <= 0:
        raise ValueError("Cours invalide.")
    timestamp = data.get("timestamp")
    if not isinstance(timestamp, int):
        raise ValueError("Horodatage fournisseur absent.")
    at = datetime.fromtimestamp(timestamp, UTC)
    if at > datetime.now(UTC) + timedelta(minutes=5):
        raise ValueError("Horodatage fournisseur futur.")
    return str(price), at.isoformat(timespec="seconds")


def sync_quotes():
    with closing(connect()) as db:
        key = setting(db, "prices_key")
        enabled = setting(db, "prices_enabled") == "1"
        if not key or not enabled:
            with db:
                put(db, "prices_pending", "")
            return
        rows = db.execute("SELECT isin,symbol,mic FROM quote_listing ORDER BY isin").fetchall()
        with db:
            put(db, "prices_pending", "")
            put(db, "prices_last_attempt", stamp())
    success = 0
    failed = 0
    for row in rows:
        if STOP.is_set():
            break
        with closing(connect()) as db, db:
            day = datetime.now(UTC).date().isoformat()
            counter = setting(db, "prices_counter", "")
            used = int(counter.split(":")[1]) if counter.startswith(day + ":") else 0
            if used >= 700:
                put(db, "prices_status", "Budget quotidien local atteint (700).")
                return
            put(db, "prices_counter", f"{day}:{used+1}")
        try:
            # One request per symbol, capped below Basic's 8 credits/minute.
            url = "https://api.twelvedata.com/quote?" + urlencode({"symbol": row["symbol"], "mic_code": row["mic"], "apikey": key})
            value, at = quote_value(request_json(url), row["symbol"], row["mic"])
            with closing(connect()) as db, db:
                current = db.execute("SELECT symbol,mic FROM quote_listing WHERE isin=?", (row["isin"],)).fetchone()
                if current and tuple(current) == (row["symbol"], row["mic"]):
                    db.execute("INSERT INTO quote VALUES (?,?,?) ON CONFLICT(isin) DO UPDATE SET price=excluded.price,at=excluded.at WHERE excluded.at>=quote.at",
                               (row["isin"], value, at))
                    db.execute("INSERT OR REPLACE INTO quote_source VALUES (?,?,?)", (row["isin"], at, "Twelve Data"))
            success += 1
        except (ValueError, ArithmeticError, OverflowError):
            failed += 1
            # Stop on provider failure to avoid hammering an exhausted quota.
            break
        if STOP.wait(8.5):
            return
    with closing(connect()) as db, db:
        put(db, "prices_status", f"{success} cours reçus, {failed} échec(s) — {stamp()}. Derniers cours conservés.")


def worker():
    while not STOP.is_set():
        try:
            with closing(connect()) as db:
                reference = setting(db, "reference_pending")
                prices = setting(db, "prices_pending")
                last = setting(db, "prices_last_attempt")
                enabled = setting(db, "prices_enabled") == "1"
            if reference:
                try:
                    sync_reference()
                except Exception:
                    with closing(connect()) as db, db:
                        put(db, "reference_status", "Synchronisation interrompue ; vérifier la clé, la connexion ou les quotas.")
            if prices or (enabled and (not last or datetime.fromisoformat(last) <= datetime.now(UTC) - timedelta(hours=1))):
                try:
                    sync_quotes()
                except Exception:
                    with closing(connect()) as db, db:
                        put(db, "prices_status", "Actualisation interrompue ; derniers cours conservés.")
        except Exception:
            pass
        WAKE.wait(30)
        WAKE.clear()
