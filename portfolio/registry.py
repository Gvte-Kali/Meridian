"""Local reference cache and conservative, opt-in quote retrieval."""
import json
import logging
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
from . import enrichment, logodev, eod, api_audit
from . import market

LOG = logging.getLogger('uvicorn.error')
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


def add_instrument(db, isin, name, ticker=""):
    """Register a user-provided ISIN, independent of any holding or paid API."""
    code = isin.strip().upper()
    label = " ".join(name.split())
    symbol = ticker.strip().upper()
    if not valid_isin(code):
        raise ValueError("ISIN invalide (contrôle de la clé inclus).")
    if not 1 <= len(label) <= 160 or any(ord(char) < 32 for char in label):
        raise ValueError("Nom de l’instrument obligatoire (160 caractères maximum).")
    if symbol and not re.fullmatch(r"[A-Z0-9. /_-]{1,24}", symbol):
        raise ValueError("Ticker invalide (24 caractères maximum).")
    if db.execute("SELECT 1 FROM instrument WHERE isin=?", (code,)).fetchone():
        raise ValueError("Cet ISIN est déjà présent dans le référentiel.")
    db.execute("INSERT INTO instrument(isin,name,ticker) VALUES (?,?,?)", (code, label, symbol))
    return code


def known_codes(db):
    codes = {r[0] for r in db.execute("SELECT isin FROM instrument")}
    codes.update(r[0] for r in db.execute("SELECT isin FROM holding"))
    for owner in db.execute("SELECT id FROM profile").fetchall():
        codes.update(e["isin"] for _, e in events(db, owner[0]) if e.get("isin"))
    return sorted(c for c in codes if valid_isin(c))


def request_json(url, payload=None, headers=None):
    headers = {"Accept": "application/json", **(headers or {})}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    provider,operation=api_audit.classify(url)
    started=time.monotonic()
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=15) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError("Réponse trop volumineuse.")
            result=json.loads(raw, parse_float=Decimal)
            rejected=(isinstance(result,dict) and (result.get("status")=="error" or "error" in result)) or (provider=="OpenFIGI" and isinstance(result,list) and any(isinstance(x,dict) and "error" in x for x in result))
            api_audit.finish(provider,operation,"error" if rejected else "ok","Réponse fournisseur refusée" if rejected else "HTTP "+str(response.status),started)
            return result
    except HTTPError as exc:
        api_audit.finish(provider,operation,"error",api_audit.error_detail(exc),started)
        # Never log a request URL, response body or API key.
        raise ValueError(f"Fournisseur HTTP {exc.code}. Réessayer ultérieurement.") from None
    except (URLError, TimeoutError, OSError) as exc:
        api_audit.finish(provider,operation,"error",api_audit.error_detail(exc),started)
        raise ValueError("Fournisseur inaccessible.") from None
    except Exception as exc:
        api_audit.finish(provider,operation,"error",api_audit.error_detail(exc),started)
        raise


def mapping(codes, key, currency=None):
    headers = {"X-OPENFIGI-APIKEY": key} if key else {}
    result = request_json("https://api.openfigi.com/v3/mapping",
                          [{"idType": "ID_ISIN", "idValue": c, **({"currency":currency} if currency else {})} for c in codes], headers)
    if not isinstance(result, list) or len(result) != len(codes):
        raise ValueError("Réponse OpenFIGI inattendue.")
    return result


def display_identity(candidates):
    """Display label from exact ISIN matches, never a confirmed price listing."""
    names = {c["name"].strip() for c in candidates if c["name"].strip()}
    if not names:
        return "", ""
    classes = {c.get("shareClassFIGI") for c in candidates if c.get("shareClassFIGI")}
    if len({n.casefold() for n in names}) != 1 and len(classes) != 1:
        return "", ""
    # Count distinct composite listings, not hundreds of venue aliases.
    from collections import Counter
    votes = Counter()
    for name, composite in {(c["name"].strip(), c.get("compositeFIGI") or c.get("figi") or "") for c in candidates if c["name"].strip()}:
        votes[name] += 1
    name = sorted(votes, key=lambda n: (-votes[n], n.casefold(), n))[0]
    tickers = {c["ticker"] for c in candidates if c["ticker"]}
    first = name.split()[0].upper()
    if len(tickers) == 1:
        ticker = next(iter(tickers))
    elif first in tickers:
        ticker = first
    else:
        ticker = ""
    return name, ticker


def logo_type(data):
    # Raster only; reject SVG/HTML and oversized uploads.
    if len(data) > 512*1024:
        raise ValueError("Logo : 512 Kio maximum.")
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 33:
        return "image/png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP" and len(data) >= 20:
        return "image/webp"
    raise ValueError("Logo : format PNG ou WebP requis.")


def broker_names(db):
    result = {}
    for row in db.execute("""SELECT i.isin,i.name FROM broker_identity i JOIN batch b ON b.id=i.batch
                             WHERE b.state='validé' ORDER BY b.id"""):
        result[row["isin"]] = row["name"]
    return result


def normalized_name(name):
    import unicodedata
    return set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode().lower()))


def apply_identity(db, code, candidates, broker=""):
    name, ticker = display_identity(candidates)
    if broker:
        tokens = normalized_name(broker)
        if tokens and candidates:
            scored = [(len(tokens & normalized_name(c["name"])) / max(1,len(tokens | normalized_name(c["name"]))),c) for c in candidates]
            best = max(s for s,_ in scored)
            if best >= .5:
                _, preferred = display_identity([c for s,c in scored if s == best])
                ticker = preferred or ticker
        name = broker
    if name:
        db.execute("INSERT OR IGNORE INTO instrument(isin,name,ticker) VALUES (?,?,?)", (code,name,ticker))
        db.execute("UPDATE instrument SET name=? WHERE isin=? AND name=isin", (name,code))
        if broker:
            # Replace only a previously generated OpenFIGI label, not an arbitrary manual name.
            labels = {c["name"] for c in candidates}
            current = db.execute("SELECT name FROM instrument WHERE isin=?",(code,)).fetchone()
            if current and current[0] in labels:
                db.execute("UPDATE instrument SET name=? WHERE isin=?",(broker,code))
        if ticker:
            db.execute("UPDATE instrument SET ticker=? WHERE isin=? AND ticker=''", (ticker,code))


def repair_cached_identities(db):
    names = broker_names(db)
    cached = {row["isin"]:json.loads(row["candidates"]) for row in db.execute("SELECT isin,candidates FROM reference_cache")}
    for code in set(names) | set(cached):
        apply_identity(db, code, cached.get(code, []), names.get(code,""))


def due_codes(db, force=False):
    codes = known_codes(db)
    cached = {r["isin"]: r for r in db.execute("SELECT * FROM reference_cache")}
    cutoff = datetime.now(UTC) - timedelta(days=30)
    pending = []
    for code in codes:
        row = cached.get(code)
        if force or not row:
            pending.append(code)
            continue
        try:
            if datetime.fromisoformat(row["updated"]) < cutoff:
                pending.append(code)
        except (ValueError, TypeError):
            pending.append(code)
    return pending


def sync_reference():
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        key = setting(db, "figi_key")
        force = setting(db, "reference_pending") == "all"
        repair_cached_identities(db)
        pending = due_codes(db, force)
        put(db, "reference_pending", "")
        put(db, "reference_last_attempt", stamp())
        put(db, "reference_status", f"Synchronisation : 0/{len(pending)}")
    if not pending:
        with closing(connect()) as db, db:
            put(db, "reference_status", "Référentiel à jour — identités locales recalculées ; aucune requête nécessaire.")
        LOG.info("OpenFIGI: cache à jour, aucune requête nécessaire")
        return
    LOG.info("OpenFIGI: synchronisation de %d instruments", len(pending))
    done = found = missing = failed = 0
    # Small batches limit response size, including instruments with many listings.
    for start in range(0, len(pending), 5):
        if STOP.is_set():
            return
        batch = pending[start:start + 5]
        response = mapping(batch, key)
        with closing(connect()) as db, db:
            for code, result in zip(batch, response):
                if not isinstance(result, dict) or "error" in result:
                    failed += 1
                    LOG.warning("OpenFIGI: résultat individuel invalide ou refusé")
                    continue
                rows = result.get("data")
                # v3 represents no match as a warning, not a fatal batch error.
                if rows is None and "warning" in result:
                    rows = []
                if not isinstance(rows, list):
                    failed += 1
                    continue
                candidates = []
                for item in rows:
                    if not isinstance(item, dict):
                        continue
                    candidate = {k: str(item.get(k) or "")[:200] for k in
                                 ("figi", "name", "ticker", "exchCode", "securityType", "marketSector", "compositeFIGI", "shareClassFIGI")}
                    if candidate["figi"] and candidate["name"]:
                        candidates.append(candidate)
                if rows and not candidates:
                    failed += 1
                    continue
                # Preserve the last successful cache if a refresh returns no match.
                if candidates or not db.execute("SELECT 1 FROM reference_cache WHERE isin=?", (code,)).fetchone():
                    db.execute("INSERT OR REPLACE INTO reference_cache VALUES (?,?,?)",
                               (code, json.dumps(candidates, ensure_ascii=False), stamp()))
                if candidates:
                    found += 1
                    apply_identity(db, code, candidates, broker_names(db).get(code,""))
                else:
                    missing += 1
                done += 1
            put(db, "reference_status", f"Synchronisation : {done+failed}/{len(pending)} — {found} identifiés, {missing} sans résultat, {failed} erreurs")
        if start + 5 < len(pending) and STOP.wait(3.1):
            return
    with closing(connect()) as db, db:
        put(db, "reference_status", f"Terminé : {found} identifiés, {missing} sans résultat, {failed} erreurs — {stamp()}")
    LOG.info("OpenFIGI: terminé, %d identifiés, %d sans résultat, %d erreurs",found,missing,failed)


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


def previous_close_value(data):
    """Previous session relative to provider quote date; not a fabricated session date."""
    try:
        value = Decimal(str(data["previous_close"]))
        session = datetime.fromisoformat(data["datetime"]).date().isoformat()
        if not value.is_finite() or value <= 0:
            return None
        return str(value),session
    except (KeyError,ValueError,TypeError,ArithmeticError):
        return None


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
            url = "https://api.twelvedata.com/quote?" + urlencode({"symbol": row["symbol"], "mic_code": row["mic"], "interval":"1day", "apikey": key})
            data = request_json(url)
            value, at = quote_value(data, row["symbol"], row["mic"])
            previous = previous_close_value(data)
            with closing(connect()) as db, db:
                current = db.execute("SELECT symbol,mic FROM quote_listing WHERE isin=?", (row["isin"],)).fetchone()
                if current and tuple(current) == (row["symbol"], row["mic"]):
                    db.execute("INSERT INTO quote VALUES (?,?,?) ON CONFLICT(isin) DO UPDATE SET price=excluded.price,at=excluded.at WHERE excluded.at>=quote.at",
                               (row["isin"], value, at))
                    db.execute("INSERT OR REPLACE INTO quote_source VALUES (?,?,?)", (row["isin"], at, "Twelve Data"))
                    if setting(db,"history_allowed")=="1" and isinstance(data.get("datetime"),str):
                        try:
                            market.record(db,row["isin"],"Twelve Data",row["symbol"],row["mic"],"Fournisseur",data["datetime"][:10],data,stamp())
                        except ValueError:
                            pass
                    if previous:
                        db.execute("INSERT INTO previous_close VALUES (?,?,?,?) ON CONFLICT(isin) DO UPDATE SET price=excluded.price,session=excluded.session,source=excluded.source WHERE excluded.session>=previous_close.session",(row["isin"],previous[0],previous[1],"Twelve Data"))
            success += 1
        except (ValueError, ArithmeticError, OverflowError):
            failed += 1
            # Stop on provider failure to avoid hammering an exhausted quota.
            break
        if STOP.wait(8.5):
            return
    with closing(connect()) as db, db:
        put(db, "prices_status", f"{success} cours reçus, {failed} échec(s) — {stamp()}. Derniers cours conservés.")


def enrich_local():
    with closing(connect()) as db, db:
        key = setting(db,"figi_key")
        logo_key = setting(db,"logo_key")
        force = setting(db,"enrichment_pending") == "all"
        put(db,"enrichment_pending","")
        cutoff = (datetime.now(UTC)-timedelta(days=30)).isoformat()
        attempts = {r[0] for r in db.execute("SELECT isin FROM enrichment_attempt WHERE updated>=?",(cutoff,))}
        logo_attempts = {r[0] for r in db.execute("SELECT isin FROM logo_attempt WHERE status!='Clé Logo.dev non configurée'")}
        known = known_codes(db)
        codes = [c for c in known if force or c not in attempts or (logo_key and c not in logo_attempts)]
        # A new resolver version must revisit previous negative results once.
        if setting(db,"enrichment_version") != "4":
            codes = known
            put(db,"enrichment_version","4")
        put(db,"enrichment_last_attempt",stamp())
        put(db,"enrichment_status",f"Résolution EUR : {len(codes)} instrument(s)")
    resolved_count = logo_count = error_count = 0
    for start in range(0,len(codes),5):
        if STOP.is_set():
            return
        batch = codes[start:start+5]
        with closing(connect()) as db:
            existing_refs = {row[0] for row in db.execute("SELECT isin FROM eur_reference")}
        missing_refs = [code for code in batch if code not in existing_refs or force]
        resolved, errors = enrichment.resolve_batch(missing_refs,key,request_json) if missing_refs else ({},[])
        resolved_count += len(set(resolved) | (set(batch) & existing_refs))
        error_count += len(errors)
        for error in errors:
            LOG.warning("Résolution EUR: %s", error)
        LOG.info("Résolution EUR: %d/%d références dans le lot",len(resolved),len(batch))
        for code in batch:
            if STOP.is_set():
                return
            with closing(connect()) as db, db:
                if code in resolved:
                    ticker,mic,name = resolved[code]
                    db.execute("INSERT OR REPLACE INTO eur_reference VALUES (?,?,?,?,?)",(code,ticker,mic,name,stamp()))
                    db.execute("INSERT OR IGNORE INTO instrument(isin,name,ticker) VALUES (?,?,?)",(code,name,ticker))
                    db.execute("UPDATE instrument SET ticker=? WHERE isin=? AND ticker=''",(ticker,code))
                    db.execute("UPDATE instrument SET name=? WHERE isin=? AND name=isin",(name,code))
                info = db.execute("SELECT name,logo FROM instrument WHERE isin=?",(code,)).fetchone()
                has_logo = bool(info and info["logo"]) or bool(db.execute("SELECT 1 FROM instrument_logo WHERE isin=?",(code,)).fetchone())
                name = info["name"] if info else ""
                cache = db.execute("SELECT candidates FROM reference_cache WHERE isin=?",(code,)).fetchone()
                candidates = json.loads(cache[0]) if cache else []
                fund = any("fund" in c.get("securityType","").lower() or "etp" in c.get("securityType","").lower() or "etf" in c.get("securityType","").lower() for c in candidates)
                fund = fund or any(e.get("isin")==code and e.get("asset_class")=="FUND" for owner in db.execute("SELECT id FROM profile").fetchall() for _,e in events(db,owner[0]))
            if not has_logo and code not in logo_attempts:
                logo_status = "Aucun logo autorisé trouvé"
                try:
                    if fund:
                        # Generic, local icon; never consume logo credits for funds.
                        with closing(connect()) as db, db:
                            db.execute("INSERT OR IGNORE INTO instrument(isin,name) VALUES (?,?)",(code,code))
                            db.execute("UPDATE instrument SET logo=? WHERE isin=? AND logo=''",("/static/logos/etf.svg",code))
                        logo_status = "Icône ETF générique"
                        logo = None
                    elif logo_key:
                        with closing(connect()) as db, db:
                            month = datetime.now(UTC).strftime("%Y-%m")
                            counter = setting(db,"logo_counter","")
                            used = int(counter.split(":")[1]) if counter.startswith(month+":") else 0
                            if used >= 80:
                                raise ValueError("Logo.dev : budget mensuel local atteint (80 requêtes).")
                            put(db,"logo_counter",f"{month}:{used+1}")
                        logo = logodev.fetch_logo(code,logo_key,request_json)
                    else:
                        logo_status = "Clé Logo.dev non configurée"
                        logo = None
                    if logo:
                        raw,media,license,source,association,author,license_url = logo
                        with closing(connect()) as db, db:
                            current = db.execute("SELECT logo FROM instrument WHERE isin=?",(code,)).fetchone()
                            if not (current and current[0]) and not db.execute("SELECT 1 FROM instrument_logo WHERE isin=?",(code,)).fetchone():
                                db.execute("INSERT OR IGNORE INTO instrument(isin,name) VALUES (?,?)",(code,code))
                                db.execute("INSERT INTO instrument_logo VALUES (?,?,?)",(code,raw,media))
                                db.execute("INSERT OR REPLACE INTO logo_provenance VALUES (?,?,?)",(code,license,source))
                                db.execute("UPDATE instrument SET logo=? WHERE isin=?",("/logos/"+code,code))
                                db.execute("INSERT OR REPLACE INTO logo_association VALUES (?,?)",(code,association))
                                db.execute("INSERT OR REPLACE INTO logo_credit VALUES (?,?,?)",(code,author,license_url))
                                logo_status = "Logo enregistré"
                                logo_count += 1
                                LOG.info("Logo.dev: logo enregistré pour %s",code)
                except Exception as exc:
                    logo_status = str(exc) if isinstance(exc,ValueError) and str(exc).startswith("Logo.dev") else "Erreur temporaire : "+type(exc).__name__
                    LOG.warning("Logo %s: %s",code,logo_status)
                LOG.info("Logo %s: %s",code,logo_status)
                with closing(connect()) as db, db:
                    db.execute("INSERT OR REPLACE INTO logo_attempt VALUES (?,?,?)",(code,stamp(),logo_status))
                if STOP.wait(3.1):
                    return
            elif has_logo and code not in logo_attempts:
                with closing(connect()) as db, db:
                    db.execute("INSERT OR REPLACE INTO logo_attempt VALUES (?,?,?)",(code,stamp(),"Logo conservé"))
            with closing(connect()) as db, db:
                # Do not mark a failed unresolved reference as fresh for 30 days.
                if code in resolved or not errors:
                    db.execute("INSERT OR REPLACE INTO enrichment_attempt VALUES (?,?)",(code,stamp()))
                put(db,"enrichment_status",f"Résolution EUR : {start+batch.index(code)+1}/{len(codes)}")
    with closing(connect()) as db, db:
        put(db,"enrichment_status",f"Terminé : {resolved_count}/{len(codes)} références EUR, {logo_count} nouveaux logos, {error_count} erreurs de résolution. Voir les journaux.")
    LOG.info("Enrichissement terminé: %d/%d références EUR, %d logos, %d erreurs",resolved_count,len(codes),logo_count,error_count)


def sync_daily():
    from .ledger import positions
    from urllib.parse import quote
    with closing(connect()) as db, db:
        key = setting(db,"eod_key")
        if not key or setting(db,"eod_enabled")!="1":
            return
        today = datetime.now(UTC).astimezone(eod.PARIS).date()
        put(db,"eod_day",today.isoformat())
        put(db,"eod_pending","")
        codes = sorted({p["isin"] for owner in db.execute("SELECT id FROM profile WHERE archived=0").fetchall()
                        for p in positions(db,owner[0]).values() if p["quantity"] is not None and p["quantity"]>0})
        put(db,"eod_status",f"Clôtures : 0/{len(codes)}")
    def request(path,**args):
        with closing(connect()) as db, db:
            day = datetime.now(UTC).date().isoformat()
            counter = setting(db,"eod_counter","")
            used = int(counter.split(":")[1]) if counter.startswith(day+":") else 0
            if used>=20:
                raise ValueError("Budget EODHD quotidien atteint (20).")
            put(db,"eod_counter",f"{day}:{used+1}")
        return request_json(eod.url(path,key,**args))
    ok = failed = 0
    # Refresh verified listings before spending quota on discovery.
    with closing(connect()) as db:
        existing = {row[0] for row in db.execute("SELECT isin FROM eod_listing")}
        fresh = {row[0] for row in db.execute("SELECT isin FROM daily_close WHERE substr(fetched,1,10)=?",(datetime.now(UTC).date().isoformat(),))}
    codes.sort(key=lambda code:(code in fresh,code not in existing,code))
    skipped = 0
    for code in codes:
        if STOP.is_set():
            return
        if code in fresh:
            skipped += 1
            continue
        try:
            with closing(connect()) as db:
                listing = db.execute("SELECT * FROM eod_listing WHERE isin=?",(code,)).fetchone()
                ref = db.execute("SELECT mic FROM eur_reference WHERE isin=?",(code,)).fetchone()
            if not listing:
                data = request("search/"+quote(code,safe=""))
                selected = eod.select_listing(data,code,ref[0] if ref else "")
                if not selected:
                    raise ValueError("Aucune cotation EODHD EUR vérifiée.")
                with closing(connect()) as db, db:
                    db.execute("INSERT OR REPLACE INTO eod_listing VALUES (?,?,?,?)",(code,*selected))
                symbol,exchange,mic = selected
                if STOP.wait(3.2):
                    return
            else:
                symbol,exchange,mic = listing["symbol"],listing["exchange"],listing["mic"]
            data = request("eod/"+quote(symbol+"."+exchange,safe=""),period="d",from_=str(today-timedelta(days=14)),to=str(today-timedelta(days=1)))
            price,session = eod.closing_price(data,today)
            fetched = stamp()
            with closing(connect()) as db, db:
                if setting(db,"history_allowed")=="1":
                    market.eod_bars(db,code,symbol+"."+exchange,mic,data,fetched,today)
                db.execute("INSERT INTO daily_close VALUES (?,?,?,?,?,?) ON CONFLICT(isin) DO UPDATE SET price=excluded.price,session=excluded.session,fetched=excluded.fetched,symbol=excluded.symbol,mic=excluded.mic WHERE excluded.session>=daily_close.session",(code,price,session,fetched,symbol+"."+exchange,mic))
                db.execute("INSERT OR REPLACE INTO eod_attempt VALUES (?,?,?)",(code,fetched,"Clôture reçue"))
            ok+=1
        except (ValueError,ArithmeticError,TypeError) as exc:
            failed+=1
            detail=str(exc)
            safe = detail if detail.startswith(("Fournisseur HTTP","Budget EODHD","Aucune","Clôtures","Historique","Recherche")) else "Réponse invalide"
            LOG.warning("EODHD %s: %s",code,safe)
            with closing(connect()) as db, db:
                db.execute("INSERT OR REPLACE INTO eod_attempt VALUES (?,?,?)",(code,stamp(),safe))
            if detail.startswith(("Budget EODHD","Fournisseur HTTP 429","Fournisseur HTTP 401","Fournisseur inaccessible")):
                break
        if STOP.wait(3.2):
            return
    with closing(connect()) as db, db:
        put(db,"eod_status",f"{ok} nouvelles clôtures, {skipped} déjà actualisées, {failed} échec(s), {len(codes)-ok-skipped-failed} non traitées — {stamp()}. Dernières valeurs conservées.")
    LOG.info("EODHD: %d/%d clôtures, %d échecs",ok,len(codes),failed)


def worker():
    try:
        with closing(connect()) as db, db:
            repair_cached_identities(db)
    except Exception as exc:
        LOG.warning("OpenFIGI: réparation du cache (%s)", type(exc).__name__)
    while not STOP.is_set():
        try:
            with closing(connect()) as db:
                reference = setting(db, "reference_pending")
                consent = setting(db,"reference_consent")=="1"
                ref_last = setting(db, "reference_last_attempt")
                due = consent and bool(due_codes(db))
                retry_ready = not ref_last or datetime.fromisoformat(ref_last) <= datetime.now(UTC) - timedelta(minutes=15)
                enrichment_pending = setting(db,"enrichment_pending")
                enrichment_last = setting(db,"enrichment_last_attempt")
                enrichment_due = not enrichment_last or datetime.fromisoformat(enrichment_last) <= datetime.now(UTC)-timedelta(minutes=30)
                daily = setting(db,"eod_enabled")=="1" and bool(setting(db,"eod_key"))
                daily_due = daily and (setting(db,"eod_pending")=="yes" or eod.due(datetime.now(UTC),setting(db,"eod_day"),setting(db,"eod_hour","07:00")))
                prices = setting(db, "prices_pending")
                last = setting(db, "prices_last_attempt")
                enabled = setting(db, "prices_enabled") == "1"
                prices_due = eod.due(datetime.now(UTC),datetime.fromisoformat(last).astimezone(eod.PARIS).date().isoformat() if last else "",setting(db,"prices_hour","07:00"))
            if consent and (reference or (due and retry_ready)):
                try:
                    sync_reference()
                except Exception as exc:
                    message = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(("Fournisseur HTTP ", "Fournisseur inaccessible", "Réponse OpenFIGI")) else type(exc).__name__
                    LOG.warning("OpenFIGI: synchronisation interrompue (%s)", message)
                    with closing(connect()) as db, db:
                        put(db, "reference_status", "Synchronisation interrompue : " + message)
                        put(db, "reference_last_attempt", stamp())
            if consent and (enrichment_pending or enrichment_due):
                try:
                    enrich_local()
                except Exception as exc:
                    LOG.warning("Résolution EUR: %s",type(exc).__name__)
                    with closing(connect()) as db, db:
                        put(db,"enrichment_status","Résolution interrompue ; réessai ultérieur.")
            if daily_due:
                try:
                    sync_daily()
                except Exception as exc:
                    LOG.warning("EODHD: %s",type(exc).__name__)
                    with closing(connect()) as db, db:
                        put(db,"eod_status","Actualisation interrompue ; dernières clôtures conservées.")
            if not daily and (prices or (enabled and prices_due)):
                try:
                    sync_quotes()
                except Exception:
                    with closing(connect()) as db, db:
                        put(db, "prices_status", "Actualisation interrompue ; derniers cours conservés.")
        except Exception as exc:
            LOG.warning("Collecteur Meridian: %s", type(exc).__name__)
        WAKE.wait(30)
        WAKE.clear()
