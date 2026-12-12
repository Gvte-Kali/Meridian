"""Financial workspace endpoints used by Meridian Web."""
import base64
import csv
from datetime import date, datetime
from decimal import Decimal
from io import StringIO
import json
import os
from pathlib import Path
import re
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet, InvalidToken
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import alpha_vantage, archive, intel_sources, intelligence, n8n, portfolio, profile_transfer, profiles, simulations, tr_repository, web_auth
from .analytics import analyze
from .provider import IDENTITY, import_prices
from .scoring import score
from .valuation import valuation

FIELD_NAMES = ("source", "ticker", "venue", "currency")
SCORING_PATH = Path(__file__).resolve().parents[1] / "config" / "scoring.v1.json"


def text(data, key, size=120, required=True):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > size or any(ord(char) < 32 for char in value):
        raise ValueError(f"Champ invalide : {key}.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"Renseignez le champ {key}.")
    return value


def isin_valid(isin):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    digits = "".join(str(int(char, 36)) for char in isin)
    total = sum(sum(map(int, str(int(digit) * (1 + index % 2)))) for index, digit in enumerate(reversed(digits)))
    return total % 10 == 0


def record(conn, kind, status, detail):
    conn.execute("INSERT INTO meridian.activity (kind,status,detail) VALUES (%s,%s,%s)", (kind, status, detail))


def setting(conn, key, default=None):
    row = conn.execute("SELECT value FROM meridian.settings WHERE key=%s", (key,)).fetchone()
    return row[0] if row else default


def set_setting(conn, key, value):
    conn.execute("""
        INSERT INTO meridian.settings (key, value) VALUES (%s,%s)
        ON CONFLICT (key) DO UPDATE SET value=excluded.value
    """, (key, Jsonb(value)))


def vault():
    return Fernet(os.environ["MERIDIAN_MASTER_KEY"])


def instruments(conn, instrument=None):
    with conn.cursor(row_factory=dict_row) as cursor:
        return cursor.execute("""
            SELECT i.*, p.close::float AS last_close, p.day::text AS as_of
            FROM meridian.instrument i
            LEFT JOIN LATERAL (
                SELECT day,close FROM meridian.daily_price p
                WHERE (p.source,p.ticker,p.venue,p.currency)=(i.source,i.ticker,i.venue,i.currency)
                ORDER BY day DESC LIMIT 1
            ) p ON true
            WHERE (%s::bigint IS NULL OR i.id=%s)
            ORDER BY i.ticker, i.venue
        """, (instrument, instrument)).fetchall()


def add_instrument(conn, data):
    source, ticker, venue, currency = (text(data, key, 40) for key in FIELD_NAMES)
    if not IDENTITY.fullmatch(source) or not IDENTITY.fullmatch(ticker) or source == "fixture":
        raise ValueError("Source ou ticker invalide. La source fixture est réservée.")
    if not re.fullmatch(r"[A-Z0-9]{4}", venue) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Confirmez un MIC sur 4 caractères et une devise ISO sur 3 lettres.")
    isin = text(data, "isin", 12, False)
    country = text(data, "country", 2, False)
    if isin and not isin_valid(isin):
        raise ValueError("L’ISIN est invalide.")
    if country and not re.fullmatch(r"[A-Z]{2}", country):
        raise ValueError("Utilisez un code pays ISO sur deux lettres.")
    if data.get("confirmed") != "yes":
        raise ValueError("Confirmez avoir vérifié l’identité, la place et la devise.")
    asset = text(data, "asset_type", 16)
    if asset not in ("action", "etf", "obligation", "autre"):
        raise ValueError("Type d’actif inconnu.")
    symbol = text(data, "provider_symbol", 40, False)
    if symbol and not IDENTITY.fullmatch(symbol):
        raise ValueError("Symbole fournisseur invalide.")
    return conn.execute("""
        INSERT INTO meridian.instrument (source,ticker,venue,currency,name,isin,country,sector,asset_type,provider_symbol)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
    """, (source,ticker,venue,currency,text(data,"name"),isin or None,country,
          text(data,"sector",60,False),asset,symbol or None)).fetchone()[0]


def add_opening_position(conn, data):
    isin = text(data, "isin", 12).upper()
    if not isin_valid(isin):
        raise ValueError("L’ISIN est invalide.")
    selected = data.get("instrument")
    if selected:
        instrument = int(selected)
        listing = conn.execute("SELECT isin FROM meridian.instrument WHERE id=%s", (instrument,)).fetchone()
        if listing is None or listing[0] != isin:
            raise ValueError("L’ISIN ne correspond pas à la cotation sélectionnée.")
    else:
        instrument = add_instrument(conn, {**data, "isin": isin, "source": "manual"})
    operation = {**data, "kind": "opening", "instrument": instrument, "fee": "0"}
    for field in ("quantity", "price", "fx"):
        if isinstance(operation.get(field), str):
            operation[field] = operation[field].strip().replace(",", ".")
    portfolio.add_operation(conn, operation)



def detail(conn, instrument, include_history=True):
    found = instruments(conn, instrument)
    if not found:
        raise ValueError("Instrument introuvable.")
    item = found[0]
    rows = conn.execute("""
        SELECT day,high,low,close,retrieved_at FROM meridian.daily_price
        WHERE (source,ticker,venue,currency)=(%s,%s,%s,%s) ORDER BY day
    """, tuple(item[k] for k in FIELD_NAMES)).fetchall()
    item["analysis"] = analyze([row[:4] for row in rows])
    item["retrieved_at"] = rows[-1][4].isoformat() if rows else None
    if include_history:
        item["history"] = [[r[0].isoformat(), float(r[3])] for r in rows[-1000:]]
    item["models"] = {
        kind: {"as_of": day.isoformat(), "source": source, "result": result}
        for kind, day, source, result in conn.execute("""
            SELECT DISTINCT ON (kind) kind, as_of, source, result FROM meridian.model_snapshot
            WHERE instrument_id=%s AND as_of<=current_date ORDER BY kind, as_of DESC
        """, (instrument,))
    }
    return item


def portfolios(conn, scope):
    catalog = {row["id"]: row for row in instruments(conn)}
    result = []
    inherited = conn.execute("SELECT settings FROM meridian.profile WHERE id=%s", (scope,)).fetchone()[0]
    for key, name, kind, settings in conn.execute("""
        SELECT id,name,kind,settings FROM meridian.portfolio WHERE profile_id=%s ORDER BY id
    """, (scope,)):
        positions = []
        for instrument, values in portfolio.ledger(portfolio.entries(conn, key)).items():
            item = catalog[instrument]
            units, cost = float(values["quantity"]), float(values["cost"])
            current = None
            if not units:
                current = 0.0
            elif item["currency"] == "EUR" and item["last_close"] is not None:
                current = units * item["last_close"]
            positions.append({
                **item, "units": format(values["quantity"].normalize(), "f"),
                "average_cost": float(values["local_cost"] / values["quantity"]) if units else None,
                "cost": cost, "cost_decimal": str(values["cost"]), "market_value": current,
                "gain": current - cost if current is not None else None,
                "realized": float(values["realized"]), "dividends": float(values["dividends"]),
            })
        operations = [
            [day.isoformat(), *(catalog[instrument][field] for field in FIELD_NAMES),
             side, str(qty), str(price), str(fee), str(fx)]
            for day, instrument, side, qty, price, fee, fx in conn.execute("""
                SELECT day,instrument_id,kind,quantity,price,fee,fx
                FROM meridian.operation WHERE portfolio_id=%s ORDER BY day,id
            """, (key,))
        ]
        current_complete = all(item["market_value"] is not None for item in positions)
        exposure = {}
        if current_complete:
            for field in ("sector", "country", "currency"):
                grouped = {}
                for item in positions:
                    if item["units"]:
                        label = item[field] or "Non renseigné"
                        grouped[label] = grouped.get(label, 0) + item["market_value"]
                exposure[field] = grouped
        result.append({
            "id": key, "name": name, "kind": kind, "positions": positions, "operations": operations,
            "settings": {**inherited, **settings}, "overrides": settings, "currency": settings.get("currency") or inherited.get("currency") or "EUR",
            "holdings_count": sum(item["units"] != "0" for item in positions),
            "value": sum(item["market_value"] for item in positions) if current_complete else None,
            "unrealized": sum(item["gain"] for item in positions) if current_complete else None,
            "realized": sum(item["realized"] for item in positions),
            "dividends": sum(item["dividends"] for item in positions),
            "exposure": exposure,
        })
    return {"portfolios": result, "instruments": list(catalog.values())}


def consolidated(conn, scope_ids, portfolio_ids=()):
    rows = []
    for scope in dict.fromkeys(scope_ids):
        scope = profiles.selected(conn,scope)
        rows.extend({"profile_id":scope, **item} for item in portfolios(conn,scope)["portfolios"]
                    if item["kind"] != "DEMO" and (not portfolio_ids or item["id"] in portfolio_ids))
    values = {"invested":sum(position["cost"] for row in rows for position in row["positions"]),
              "value":sum(row["value"] for row in rows) if all(row["value"] is not None for row in rows) else None,
              "realized":sum(row["realized"] for row in rows)}
    return {"rows":rows,"totals":values if rows else {}}


def profile_report(conn, scope, edition=None):
    record = next(p for p in profiles.available(conn) if p["id"] == scope)
    mode = record["settings"].get("report_export")
    if edition is not None and (edition not in ("morning","midday","closing") or mode not in ("totals","holdings")):
        raise ValueError("This profile is not enabled for automatic report export.")
    position_data = [
        {"id":p["id"],"name":p["name"],"type":p["kind"],"cost":sum(i["cost"] for i in p["positions"]),
         "value":p["value"],"holdings_count":p["holdings_count"],"positions":[
            {key:item[key] for key in ("isin","ticker","venue","currency","as_of","units","cost","market_value","gain")}
            for item in p["positions"] if item["units"] != "0"
        ] if edition is None or mode == "holdings" else []}
        for p in portfolios(conn,scope)["portfolios"] if p["kind"] != "DEMO"
    ]
    return {"profile_id":scope,"profile_name":record["name"],"portfolios":position_data,
            "edition":edition,"generated_at":datetime.now(ZoneInfo("Europe/Paris")).isoformat()}


def calculator_context(conn, scope, query):
    data = {"fee_versions":simulations.versions(conn,"fees"), "tax_versions":simulations.versions(conn,"tax"),
            "saved":simulations.saved(conn,scope), "inputs":{}}
    if query.get("instrument"):
        instrument = detail(conn,profiles.identifier(query["instrument"][0]),False)
        spot = instrument["last_close"]
        data["inputs"] = {"currency":instrument["currency"],"isin":instrument["isin"],
                          "buy_price":spot,"sell_price":spot}
        estimated = instrument["models"].get("valuation",{}).get("result",{}).get("method",{})
        if "dcf" in estimated:
            data["inputs"]["sell_price"] = estimated["dcf"]["fair_value_per_share"]
            data["fair_value"] = estimated["dcf"]["fair_value_per_share"]
        if query.get("portfolio"):
            key = profiles.portfolio_id(conn,scope,query["portfolio"][0])
            book = next(p for p in portfolios(conn,scope)["portfolios"] if p["id"] == key)
            position = next((p for p in book["positions"] if p["id"] == instrument["id"] and p["units"] != "0"),None)
            if position:
                entry = portfolio.ledger(portfolio.entries(conn,key))[instrument["id"]]
                data["historical_fees"] = float(sum(
                    row[4] * row[5] for row in portfolio.entries(conn,key) if row[0] == instrument["id"]
                ))
                data["inputs"].update({
                    "quantity":position["units"], "buy_price": format(position["average_cost"],".12f"),
                    "existing_basis":format(entry["cost"],".12f"), "account":book["kind"].lower() if book["kind"] in ("PEA","CTO") else "none",
                    "portfolio":book["id"],
                })
    if query.get("broker") and query.get("bucket") and query.get("isin"):
        alias, bucket, isin = (query[key][0] for key in ("broker","bucket","isin"))
        state = tr_repository.summary(conn,scope,alias)
        if state.get("account") != alias:
            raise ValueError("The financial profile is unavailable.")
        matched = next((p for p in state.get("positions",[]) if p["isin"]==isin and p["account_type"]==bucket
                        and p["currency"]=="EUR" and p["quantity"] > 0 and p["cost"] is not None and p["cost"] > 0),None)
        if not matched:
            raise ValueError("This broker holding has insufficient EUR cost history.")
        average = matched["cost"] / matched["quantity"]
        data["inputs"] = {"isin":isin,"currency":"EUR","quantity":format(matched["quantity"],"f"),
                          "buy_price":format(average,".12f"),"existing_basis":format(matched["cost"],".12f"),
                          "account":"pea" if bucket=="PEA" else "none"}
        if matched.get("value"):
            data["inputs"]["sell_price"] = format(Decimal(matched["value"]) / matched["quantity"],".12f")
        data["historical_fees"] = float(abs(matched["fees"]))
    if query.get("simulation"):
        key = profiles.identifier(query["simulation"][0])
        entry = conn.execute("""
            SELECT assumptions,results FROM meridian.profitability_simulation WHERE id=%s AND profile_id=%s
        """, (key,scope)).fetchone()
        if not entry:
            raise ValueError("This simulation was not found in the selected profile.")
        data.update(inputs=entry[0], outcome=entry[1])
    return data


def import_operations(conn, account, payload):
    columns = ["date", *FIELD_NAMES, "operation", "quantite", "prix", "frais", "eur_par_devise"]
    if not isinstance(payload, str):
        raise ValueError("Choisissez un CSV d’opérations.")
    reader = csv.reader(StringIO(payload, newline=""), strict=True)
    if next(reader, None) != columns:
        raise ValueError("Entête invalide. Utilisez le format de l’export portefeuille.")
    catalog = {tuple(item[field] for field in FIELD_NAMES): item["id"] for item in instruments(conn)}
    operations = []
    for line, entry in enumerate(reader, 2):
        if line > 1001 or len(entry) != len(columns):
            raise ValueError("CSV limité à 1 000 opérations et au format de l’export.")
        day, source, ticker, venue, currency, side, qty, price, fee, fx = entry
        instrument = catalog.get((source, ticker, venue, currency))
        if instrument is None and ticker.startswith("'"):
            instrument = catalog.get((source, ticker[1:], venue, currency))
        if instrument is None:
            raise ValueError(f"Cotation absente de la watchlist, ligne {line}.")
        operations.append({"portfolio": account, "instrument": instrument, "day": day,
                           "kind": side, "quantity": qty, "price": price, "fee": fee, "fx": fx})
    if not operations:
        raise ValueError("Le fichier ne contient aucune opération.")
    for operation in sorted(operations, key=lambda operation: (operation["day"], operation["kind"] != "opening")):
        portfolio.add_operation(conn, operation, validate_ledger=False)
    portfolio.ledger(portfolio.entries(conn, account))
    return {"rows": len(operations)}


def activity(conn, kinds=("import", "provider"), limit=25):
    return [
        {"kind": kind, "status": status, "detail": detail, "at": at.isoformat()}
        for kind, status, detail, at in conn.execute("""
            SELECT kind,status,detail,created_at FROM meridian.activity
            WHERE kind=ANY(%s) ORDER BY id DESC LIMIT %s
        """, (list(kinds), limit))
    ]


def provider_settings(conn):
    return {
        "configured": setting(conn, "alpha_key") is not None,
        "enabled": setting(conn, "alpha_enabled", False),
        "quota": setting(conn, "alpha_quota", 25),
        "interval": setting(conn, "alpha_interval", 1440),
        "history": activity(conn, ("provider",)),
        "used": provider_usage(conn),
    }


def provider_usage(conn):
    return conn.execute("""
        SELECT count(*) FROM meridian.activity WHERE kind='provider' AND status='attempt'
        AND created_at >= date_trunc('day',now(),'UTC')
    """).fetchone()[0]


def collect(conn, instrument):
    found = instruments(conn, instrument)
    if not found or found[0]["source"] != "alpha_vantage" or not found[0]["provider_symbol"]:
        raise ValueError("Choisissez une cotation Alpha Vantage avec son symbole fournisseur vérifié.")
    item = found[0]
    conn.execute("SELECT pg_advisory_xact_lock(706831024)")
    ciphertext = setting(conn, "alpha_key")
    if not ciphertext or not setting(conn, "alpha_enabled", False):
        raise ValueError("Alpha Vantage doit être activé et sa clé configurée.")
    if provider_usage(conn) >= setting(conn, "alpha_quota", 25):
        raise ValueError("Quota quotidien local atteint.")
    record(conn, "provider", "attempt", str(item["id"]))
    conn.commit()
    try:
        key = vault().decrypt(ciphertext.encode()).decode()
        csv_text = alpha_vantage.fetch(key, item["provider_symbol"], item["ticker"], item["venue"], item["currency"])
        result = import_prices(conn, StringIO(csv_text))
    except Exception as exc:
        conn.rollback()
        record(conn, "provider", "error", f"{item['ticker']} · requête ou import refusé")
        conn.commit()
        raise ValueError("La collecte a échoué. Vérifiez la clé, la cotation et le quota fournisseur.") from exc
    record(conn, "provider", "ok", f"{item['ticker']} · {result['changed']} lignes modifiées")
    return result


def report(conn, edition):
    if edition not in ("morning", "midday", "closing"):
        raise ValueError("Édition inconnue.")
    now = datetime.now(ZoneInfo("Europe/Paris"))
    latest, count = conn.execute("""
        SELECT max(day), count(DISTINCT (source,ticker,venue,currency))
        FROM meridian.daily_price WHERE source <> 'fixture'
    """).fetchone()
    payload = {
        "edition": edition, "generated_at": now.isoformat(),
        "latest_price_day": latest.isoformat() if latest else None, "listing_count": count,
        "trade_republic": tr_repository.reporting(conn),
        "intelligence_changes": [
            {"instrument_id":key,"ticker":ticker,"recorded_at":at}
            for key,ticker,at in conn.execute("""
                SELECT i.id,i.ticker,s.recorded_at::text
                FROM meridian.instrument i JOIN LATERAL (
                    SELECT payload,recorded_at FROM meridian.intel_checkpoint c
                    WHERE c.instrument_id=i.id ORDER BY id DESC LIMIT 1
                ) s ON true WHERE s.recorded_at>now()-interval '24 hours' ORDER BY s.recorded_at DESC LIMIT 20
            """)
        ],
        "intelligence_calendar": [
            {"instrument_id":key,"title":title,"event_on":event_on,"source":source}
            for key,title,event_on,source in conn.execute("""
                SELECT instrument_id,payload->>'title',event_on::text,source
                FROM meridian.intel_observation WHERE kind='event' AND event_on>=current_date AND payload->>'shareable'='true'
                ORDER BY event_on,id LIMIT 20
            """)
        ],
    }
    conn.execute("""
        INSERT INTO meridian.report_archive VALUES (%s,%s,%s)
        ON CONFLICT (edition,day) DO UPDATE SET payload=excluded.payload
    """, (edition, now.date(), Jsonb(payload)))
    return payload


def intelligence_context(conn, scope):
    books = portfolios(conn,scope)["portfolios"]
    manually_held = {position["id"] for book in books if book["kind"]!="DEMO"
                     for position in book["positions"] if position["units"]!="0"}
    aliases = conn.execute("""
        SELECT s.account_label FROM meridian.tr_account_scope s WHERE s.profile_id=%s AND NOT s.virtual
        AND EXISTS (SELECT FROM meridian.tr_batch b WHERE b.account_label=s.account_label AND b.status='committed')
    """,(scope,)).fetchall()
    for alias, in aliases:
        imported = tr_repository.summary(conn,scope,alias).get("positions",[])
        eligible = [row for row in imported if row["quantity"]>0]
        positions = [
            {"id":row["listing_id"],"units":format(row["quantity"],"f"),
             "cost_decimal":str(row["cost"]) if row["cost"] is not None and not row["incomplete"] else None,
             "market_value":float(row["value"]) if row.get("value") is not None and row["currency"]=="EUR" else None}
            for row in eligible if row.get("listing_id")
        ]
        # Manual entries can mirror imported holdings. An ambiguous position must not produce
        # a doubled value, concentration or average entry price.
        for position in positions:
            if position["id"] in manually_held:
                position["cost_decimal"] = position["market_value"] = None
        complete = len(eligible)==len(positions) and all(pos["market_value"] is not None for pos in positions)
        books.append({"kind":"TRADE_REPUBLIC","positions":positions,
                      "value":sum(pos["market_value"] for pos in positions) if complete else None})
    settings = conn.execute("SELECT settings FROM meridian.profile WHERE id=%s",(scope,)).fetchone()[0]
    return books, settings


def intelligence_detail(conn, key, scope, *, private=True):
    item = detail(conn,key)
    books, settings = intelligence_context(conn,scope) if private else ([],{})
    info = intelligence.evaluate(conn,item,scope,books,settings)
    info["timeline"] = intelligence.timeline(conn,key,scope) if private else []
    return {**item,"intel":info}


def intelligence_scan(conn):
    if not conn.execute("SELECT pg_try_advisory_xact_lock(706831032)").fetchone()[0]:
        return {"busy":True}
    updated = checked = 0
    active = [p["id"] for p in profiles.available(conn) if not p["archived"]]
    if not active:
        return {"checked":0,"updated":0}
    offset = setting(conn,"intel_scan_cursor",0)
    # A rotating window bounds work and prevents starvation. Within each profile held listings come first.
    scope = active[offset % len(active)]
    books, settings = intelligence_context(conn,scope)
    held = {p["id"] for book in books if book["kind"]!="DEMO" for p in book["positions"] if p["units"]!="0"}
    candidates = sorted({row["id"] for row in instruments(conn) if row["active"]} | held,
                        key=lambda key:(key not in held,key))
    size = 8
    if candidates:
        cycle = offset // len(active)
        start = (cycle*size) % len(candidates)
        for key in (candidates+candidates)[start:start+min(size,len(candidates))]:
            item = detail(conn,key)
            result = intelligence.evaluate(conn,item,scope,books,settings)["decision"]
            updated += intelligence.checkpoint(conn,key,scope,result)
            checked += 1
    set_setting(conn,"intel_scan_cursor",offset+1)
    record(conn,"intelligence","ok",f"{checked} checked, {updated} updated")
    return {"checked":checked,"updated":updated}


def intelligence_index(conn, scope, query):
    books,settings = intelligence_context(conn,scope)
    watched = {row[0] for row in conn.execute(
        "SELECT instrument_id FROM meridian.profile_watchlist WHERE profile_id=%s",(scope,))}
    held = {p["id"] for book in books if book["kind"]!="DEMO" for p in book["positions"] if p["units"]!="0"}
    candidates = [i for i in instruments(conn) if i["active"] or i["id"] in held]
    sector = query.get("sector",[""])[0]
    if sector:
        candidates = [i for i in candidates if i["sector"]==sector]
    if query.get("subset") == ["held"]:
        candidates = [i for i in candidates if i["id"] in held]
    if query.get("subset") == ["watchlist"]:
        candidates = [i for i in candidates if i["id"] in watched]
    current_page = int(query.get("p",["1"])[0])
    if not 1<=current_page<=10000:
        raise ValueError("Invalid intelligence page.")
    options = dict((key,query.get(key,[""])[0]) for key in ("sector","subset","signal","sort","mode"))
    start = (current_page-1)*25
    signal = options["signal"]
    rows = []
    # Apply ordinary filters before running analyses. Ranking and signal filtering are limited
    # to the current page; they do not imply an installation-wide rank.
    for i in candidates[start:start+25]:
        item = detail(conn,i["id"])
        info = intelligence.evaluate(conn,item,scope,books,settings)["decision"]
        if signal and (info["vigilance"] not in ("high","critical") if signal=="vigilance" else info["personal"]!=signal):
            continue
        rows.append({**i,"decision":info})
    key = options["sort"]
    if key in ("opportunity","quality","change"):
        rows.sort(key=lambda i:(i["decision"][key] is not None,i["decision"][key] or 0),reverse=True)
    if key=="vigilance":
        rows.sort(key=lambda i:intelligence.SEVERITY[i["decision"]["vigilance"]],reverse=True)
    return {"items":rows,"options":options,"page":current_page,"has_next":len(candidates)>start+25}


def intelligence_feed(conn, query):
    kind = query.get("kind",["news"])[0]
    if kind not in intelligence.CATEGORIES:
        raise ValueError("Invalid intelligence observation.")
    selected = query.get("instrument",[""])[0]
    key = profiles.identifier(selected) if selected else None
    with conn.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute("""
            SELECT o.id,o.kind,o.instrument_id,i.ticker,o.observed_on::text,o.event_on::text,
                   o.available_at::text,o.source,o.url,o.payload
            FROM meridian.intel_observation o LEFT JOIN meridian.instrument i ON i.id=o.instrument_id
            WHERE o.kind=%s AND (%s::bigint IS NULL OR instrument_id=%s) ORDER BY observed_on DESC,o.id DESC LIMIT 100
        """,(kind,key,key)).fetchall()
    return {"items":rows,"kind":kind,"instruments":instruments(conn),"selected":selected}


def view(conn, path, query):
    if path == "status":
        return {"configured": web_auth.configured(conn), "language": setting(conn, "web_language")}
    if path == "session":
        return {"valid": True}
    if path in ("profiles","portfolios","trade-republic","profitability","personal-watchlist","profile-report"):
        scope = profiles.selected(conn,query.get("profile",[None])[0],fallback=True)
        if path == "profiles":
            records = profiles.available(conn)
            picked = query.get("include", [])
            portfolio_ids = [profiles.identifier(i) for i in query.get("include_portfolio", [])]
            return {"profiles":records,"selected":scope,"picked":picked,
                    "available_portfolios":[{"id":key,"name":name,"profile_id":owner,"kind":kind} for key,name,owner,kind in conn.execute(
                        "SELECT id,name,profile_id,kind FROM meridian.portfolio ORDER BY name,id") ],
                    "consolidation":consolidated(conn,picked,portfolio_ids) if picked else {}}
        if path == "profile-report":
            return profile_report(conn,scope)
        if path == "portfolios":
            data = portfolios(conn,scope)
            if query.get("portfolio"):
                chosen = profiles.portfolio_id(conn,scope,query["portfolio"][0])
                data["selected_portfolio"] = chosen
            return data
        if path == "profitability":
            return calculator_context(conn,scope,query)
        if path == "personal-watchlist":
            watched = {i for i, in conn.execute("SELECT instrument_id FROM meridian.profile_watchlist WHERE profile_id=%s",(scope,))}
            return {"instruments":[item for item in instruments(conn) if item["id"] in watched]}
        result = tr_repository.summary(conn,scope,query.get("account",[None])[0])
        result["destinations"] = [
            {"id":key,"name":name,"kind":kind} for key,name,kind in conn.execute(
                "SELECT id,name,kind FROM meridian.portfolio WHERE profile_id=%s ORDER BY id",(scope,))
        ]
        return tr_repository.json_decimal(result)
    if path == "watchlist":
        return {"instruments": instruments(conn)}
    if path in ("instrument","research","stock-intelligence","intelligence-feed","intelligence-alerts"):
        scope = profiles.selected(conn,query.get("profile",[None])[0],fallback=True)
        if path in ("instrument","research"):
            key = profiles.identifier(query["id"][0])
            private = query.get("private")==["yes"]
            if path=="instrument":
                return intelligence_detail(conn,key,scope)
            item = detail(conn,key)
            rows = [r for r in intelligence.evidence(conn,key,date.today()) if r["payload"].get("shareable")]
            books,settings = intelligence_context(conn,scope) if private else ([],{})
            info = intelligence.evaluate(conn,item,scope,books,settings,rows=rows)
            document = {"listing":item,"intel":info,"includes_position":private}
            if query.get("format")==["md"]:
                return {"markdown":intelligence.research_markdown(document,query.get("lang",["en"])[0])}
            return document
        if path == "stock-intelligence":
            return intelligence_index(conn,scope,query)
        if path == "intelligence-feed":
            return intelligence_feed(conn,query)
        seen = setting(conn,f"intel_seen:{scope}","1970-01-01T00:00:00+00:00")
        return {"fee":conn.execute("SELECT settings->>'intel_exit_fee' FROM meridian.profile WHERE id=%s",(scope,)).fetchone()[0],
                "items":[{"id":key,"ticker":ticker,"at":at,"decision":result,"unread":unread}
                         for key,ticker,at,result,unread in conn.execute("""
            SELECT i.id,i.ticker,c.recorded_at::text,c.payload,c.recorded_at>%s::timestamptz
            FROM meridian.intel_checkpoint c JOIN meridian.instrument i ON i.id=c.instrument_id
            WHERE c.profile_id=%s ORDER BY c.id DESC LIMIT 80
        """,(seen,scope))]}
    if path == "dashboard":
        tracked = instruments(conn)
        scores = conn.execute("""
            SELECT DISTINCT ON (i.id) i.id, m.result->>'score'
            FROM meridian.instrument i JOIN meridian.model_snapshot m ON m.instrument_id=i.id
            WHERE i.active AND m.kind='score' ORDER BY i.id, m.as_of DESC
        """).fetchall()
        ratings = {key: value for key, value in scores if value is not None}
        scope = profiles.selected(conn,query.get("profile",[None])[0],fallback=True)
        intelligence_items = [
            {"id":key,"ticker":ticker,"at":at,"decision":decision}
            for key,ticker,at,decision in conn.execute("""
                SELECT i.id,i.ticker,c.recorded_at::text,c.payload
                FROM meridian.instrument i JOIN LATERAL (
                    SELECT recorded_at,payload FROM meridian.intel_checkpoint
                    WHERE profile_id=%s AND instrument_id=i.id ORDER BY id DESC LIMIT 1
                ) c ON true WHERE i.active OR c.payload->'position'->>'held'='true'
                ORDER BY c.recorded_at DESC LIMIT 50
            """,(scope,))
        ]
        return {"instruments": tracked, "scores": ratings, "activity": activity(conn),
                "profile_summary":consolidated(conn,[scope]), "intelligence_items":intelligence_items}
    if path == "providers":
        return {**provider_settings(conn), "targets": [
            item for item in instruments(conn)
            if item["source"] == "alpha_vantage" and item["provider_symbol"]
        ]}
    if path == "automation":
        ciphertext = setting(conn, "n8n_key")
        result = {"configured": bool(ciphertext), "workflows": []}
        if ciphertext:
            try:
                key = vault().decrypt(ciphertext.encode()).decode()
                result["workflows"] = n8n.registered(key)
                if query.get("workflow"):
                    selected = query["workflow"][0]
                    if any(item["id"] == selected for item in result["workflows"]):
                        result["executions"] = n8n.last_runs(key, selected)
            except ValueError as exc:
                result["error"] = str(exc)
        return result
    if path == "reports":
        return {"reports": [r[0] for r in conn.execute(
            "SELECT payload FROM meridian.report_archive ORDER BY day DESC, payload->>'generated_at' DESC LIMIT 60"
        )]}
    if path == "compare":
        ids = query.get("id", [])
        if len(ids) > 5:
            raise ValueError("Comparez au plus cinq instruments.")
        return {"instruments": [detail(conn, int(i), False) for i in dict.fromkeys(ids)]}
    raise LookupError


def archive_export(data):
    password = data.get("password")
    if password != data.get("confirmation"):
        raise ValueError("Les mots de passe d’archive diffèrent.")
    group = data.get("group")
    if not isinstance(group,str):
        raise ValueError("Type d’export inconnu.")
    with psycopg.connect() as conn:
        document = archive.gather(conn, group, setting, vault())
    encrypted = archive.encode(document,password)
    return 200, {"archive": base64.b64encode(encrypted).decode()}


def bootstrap_restore(conn, path, data):
    if web_auth.configured(conn) or not archive.bootstrap_code(data.get("code")):
        return 403, {"error":"Accès à la restauration d’amorçage refusé."}
    document, fingerprint = archive.decode_input(data)
    if path == "restore-preview":
        return 200, {
            "metadata":document["metadata"],
            "counts":{table:len(rows) for table,rows in document["tables"].items()},
            "digest":fingerprint,
        }
    if data.get("confirmed") != "yes" or data.get("digest") != fingerprint:
        raise ValueError("Validez d’abord l’aperçu de ce fichier.")
    archive.restore(conn,document,set_setting,vault())
    return 200, {}


def mutate(conn, path, data):
    if path in ("restore-preview","restore-apply"):
        return bootstrap_restore(conn,path,data)
    if path == "archive-export":
        return archive_export(data)
    if path in ("setup", "login"):
        conn.execute("SELECT pg_advisory_xact_lock(706831023)")
        conn.execute("DELETE FROM meridian.login_attempt WHERE attempted_at < now() - interval '15 minutes'")
        if conn.execute("SELECT count(*) FROM meridian.login_attempt").fetchone()[0] >= 5:
            return 429, {"error": "Trop de tentatives. Réessayez dans 15 minutes."}
        conn.execute("INSERT INTO meridian.login_attempt DEFAULT VALUES")
        try:
            if path == "setup":
                web_auth.create_owner(conn, data)
                language = data.get("language")
                if setting(conn, "web_language") is None:
                    set_setting(conn, "web_language", language if language in ("en", "fr") else "en")
                return 200, {}
            token = web_auth.authenticate(conn, data)
        except PermissionError:
            token = None
        if not token:
            return 401, {"error": "Identifiant, mot de passe ou code incorrect."}
        conn.execute("DELETE FROM meridian.login_attempt")
        language = data.get("language")
        if language in ("en", "fr"):
            # Preserve a preference from older Web releases without overriding settings.
            conn.execute("""
                INSERT INTO meridian.settings (key, value) VALUES ('web_language', %s)
                ON CONFLICT (key) DO NOTHING
            """, (Jsonb(language),))
        return 200, {"token": token}
    if path == "logout":
        conn.execute("DELETE FROM meridian.web_session WHERE digest=%s", (web_auth.digest(data["token"]),))
    elif path == "language":
        language = data.get("language")
        if language not in ("en", "fr"):
            raise ValueError("Langue non prise en charge.")
        set_setting(conn, "web_language", language)
    elif path == "tr-preview":
        return 200, tr_repository.preview(conn, profiles.selected(conn,data.get("profile")), data, isin_valid)
    elif path == "tr-commit":
        return 200, tr_repository.commit(conn, profiles.selected(conn,data.get("profile")), data.get("id"))
    elif path == "tr-revert":
        tr_repository.revert(conn, profiles.selected(conn,data.get("profile")), data.get("id"))
    elif path == "instruments":
        add_instrument(conn, data)
    elif path in ("toggle", "remove"):
        key = int(data["id"])
        if path == "toggle":
            conn.execute("UPDATE meridian.instrument SET active = NOT active WHERE id=%s", (key,))
        else:
            conn.execute("DELETE FROM meridian.instrument WHERE id=%s", (key,))
    elif path == "import":
        csv_text = data.get("csv")
        if not isinstance(csv_text, str):
            raise ValueError("Fichier CSV requis.")
        result = import_prices(conn, StringIO(csv_text, newline=""))
        record(conn, "import", "ok", f"{result['changed']} lignes modifiées sur {result['rows']}")
        return 200, result
    elif path == "intel-macro":
        return 200,intel_sources.collect_ecb(conn)
    elif path == "intel-observation":
        key = profiles.identifier(data["id"]) if data.get("id") else None
        intelligence.add(conn,key,data)
    elif path == "intel-refresh":
        scope = profiles.selected(conn,data.get("profile"))
        key = profiles.identifier(data["id"])
        result = intelligence_detail(conn,key,scope)["intel"]["decision"]
        intelligence.checkpoint(conn,key,scope,result)
    elif path == "intel-seen":
        scope = profiles.selected(conn,data.get("profile"))
        set_setting(conn,f"intel_seen:{scope}",datetime.now(ZoneInfo("UTC")).isoformat())
    elif path == "intel-fee":
        scope = profiles.selected(conn,data.get("profile"))
        value = data.get("fee","")
        fee = simulations.calc.number({"fee":value},"fee") if value != "" else None
        conn.execute("""UPDATE meridian.profile SET settings=settings || %s WHERE id=%s""",
                     (Jsonb({"intel_exit_fee":str(fee) if fee is not None else None}),scope))
    elif path == "profile-archive":
        if data.get("password") != data.get("confirmation"):
            raise ValueError("Les mots de passe d’archive diffèrent.")
        with psycopg.connect() as snapshot:
            snapshot.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            scope = profiles.selected(snapshot,data.get("profile"))
            document = profile_transfer.export_subset(snapshot,scope,data.get("group"),data.get("portfolio"))
        return 200, {"archive":base64.b64encode(archive.encode(document,data.get("password"))).decode()}
    elif path in ("profile-preview","profile-import"):
        scope = profiles.selected(conn,data.get("profile"))
        document, digest = archive.decode_input(data)
        if document["metadata"]["group"] not in profile_transfer.GROUPS:
            raise ValueError("Use a profile or portfolio transfer archive.")
        if path == "profile-preview":
            return 200, {"group":document["metadata"]["group"],"digest":digest,
                         "counts":{key:len(rows) for key,rows in document["tables"].items()}}
        if digest != data.get("digest") or data.get("confirmed") != "yes":
            raise ValueError("Validez d’abord l’aperçu de ce fichier.")
        return 200, profile_transfer.import_subset(conn,scope,document,profiles.clean(data.get("name",""),80),set_setting)
    elif path == "profile":
        profiles.update_profile(conn,data.get("intent"),data)
    elif path == "portfolio":
        profiles.create_portfolio(conn, profiles.selected(conn,data.get("profile")), data)
    elif path in ("operation","opening-position","portfolio-import","portfolio-settings"):
        scope = profiles.selected(conn,data.get("profile"))
        account = profiles.portfolio_id(conn,scope,data["portfolio"])
        if path == "operation":
            if data.get("kind") == "opening":
                raise ValueError("Utilisez le formulaire de position initiale.")
            portfolio.add_operation(conn,data)
        elif path == "opening-position":
            add_opening_position(conn,data)
        elif path == "portfolio-settings":
            conn.execute("UPDATE meridian.portfolio SET settings=%s WHERE id=%s",
                         (Jsonb(profiles.settings_from(data,profiles.PORTFOLIO_FIELDS)),account))
        else:
            return 200, import_operations(conn,account,data.get("csv"))
    elif path == "profitability":
        return 200, simulations.simulate(conn,profiles.selected(conn,data.get("profile")),data)
    elif path == "pricing-version":
        simulations.save_version(conn,data.get("kind"),data)
    elif path == "watch-personal":
        scope = profiles.selected(conn,data.get("profile"))
        instrument = profiles.identifier(data.get("id"))
        if data.get("intent") == "remove":
            conn.execute("DELETE FROM meridian.profile_watchlist WHERE profile_id=%s AND instrument_id=%s",(scope,instrument))
        else:
            conn.execute("INSERT INTO meridian.profile_watchlist VALUES (%s,%s) ON CONFLICT DO NOTHING",(scope,instrument))
    elif path == "providers":
        config_key = text(data, "key", 128, False)
        if config_key and not re.fullmatch(r"[A-Za-z0-9_-]+", config_key):
            raise ValueError("Format de clé non reconnu.")
        quota, interval = int(data["quota"]), int(data["interval"])
        if not 1 <= quota <= 25 or not 60 <= interval <= 10080:
            raise ValueError("Quota entre 1 et 25 par jour, collecte toutes les 60 à 10080 minutes.")
        if data.get("remove") == "yes":
            conn.execute("DELETE FROM meridian.settings WHERE key='alpha_key'")
        elif config_key:
            set_setting(conn, "alpha_key", vault().encrypt(config_key.encode()).decode())
        set_setting(conn, "alpha_quota", quota)
        set_setting(conn, "alpha_interval", interval)
        set_setting(conn, "alpha_enabled", data.get("enabled") == "yes" and setting(conn, "alpha_key") is not None)
    elif path == "collect":
        return 200, collect(conn, int(data["id"]))
    elif path == "n8n":
        if data.get("remove") == "yes":
            conn.execute("DELETE FROM meridian.settings WHERE key='n8n_key'")
        else:
            api_key = text(data, "key", 8192)
            n8n.registered(api_key)
            set_setting(conn, "n8n_key", vault().encrypt(api_key.encode()).decode())
    elif path == "workflow":
        ciphertext = setting(conn, "n8n_key")
        if not ciphertext:
            raise ValueError("Configurez d’abord l’API n8n.")
        key = vault().decrypt(ciphertext.encode()).decode()
        n8n.activate(key, text(data,"id",64), data.get("enabled") == "yes")
    elif path == "report":
        return 200, report(conn, data.get("edition"))
    elif path == "model":
        instrument = int(data["id"])
        day = date.fromisoformat(data["day"])
        if day > date.today():
            raise ValueError("Date d’analyse future.")
        kind = data.get("kind")
        raw = data.get("inputs", "")
        if not isinstance(raw, str) or len(raw) > 30000:
            raise ValueError("Le document JSON est limité à 30 000 caractères.")
        inputs = json.loads(raw)
        if not isinstance(inputs, dict) or kind not in ("valuation", "score"):
            raise ValueError("Analyse ou document JSON invalide.")
        if kind == "valuation":
            result = valuation(inputs)
        else:
            if inputs.get("as_of") != day.isoformat():
                raise ValueError("La date as_of doit correspondre à la date d’analyse.")
            result = score(inputs, json.loads(SCORING_PATH.read_text()))
        conn.execute("""
            INSERT INTO meridian.model_snapshot VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (instrument_id,as_of,kind) DO UPDATE SET
            source=excluded.source,inputs=excluded.inputs,result=excluded.result
        """, (instrument,day,kind,text(data,"source"),Jsonb(inputs),Jsonb(result)))
    else:
        raise LookupError
    return 200, {}


def dispatch(handler, target, method):
    path = target.path.removeprefix("/v1/web/")
    web_token = os.environ.get("WEB_ENGINE_TOKEN", "")
    if not web_token or not handler.authorized("Bearer " + web_token):
        if not web_token:
            handler.reply(503, {"error": "Accès Web interne non configuré."})
        return
    try:
        data = handler.json_body() if method == "POST" else {}
        if method == "POST" and path in ("setup", "login", "restore-preview", "restore-apply"):
            public = True
        else:
            public = method == "GET" and path == "status"
        with psycopg.connect() as conn:
            token = handler.headers.get("X-Meridian-Session", "")
            if not public and not web_auth.session_valid(conn, token):
                handler.reply(401, {"error": "Session expirée."})
                return
            if method == "GET":
                status, result = 200, view(conn, path, parse_qs(target.query, max_num_fields=None if path == "profiles" else 10))
            else:
                status, result = mutate(conn, path, {**data, "token": token})
        handler.reply(status, result)
    except LookupError:
        handler.reply(404, {"error": "Action ou paramètre absent."})
    except InvalidToken:
        handler.reply(503, {"error": "Les clés enregistrées ne peuvent pas être déchiffrées."})
    except (ValueError, csv.Error, TypeError) as exc:
        handler.reply(422, {"error": str(exc) if isinstance(exc, ValueError) else "Données invalides."})
    except (psycopg.errors.UniqueViolation, psycopg.errors.ForeignKeyViolation):
        handler.reply(409, {"error": "Donnée déjà présente ou utilisée par un portefeuille ou une analyse."})
    except psycopg.Error:
        handler.reply(503, {"error": "PostgreSQL indisponible."})
