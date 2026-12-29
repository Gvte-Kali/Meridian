import csv
import json
import os
import secrets
import sqlite3
import time
import threading
from collections import deque
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .admin import CASH_KINDS, account_name, connect, ensure_books, initialize
from .ledger import (
    events,
    hypothetical,
    manual_change,
    now,
    number,
    positions,
    projection,
    simulate,
    valid_isin,
)
from .sheets import synchronize
from . import imports
from . import reminders
from . import registry, users, persistence
from .dashboard import savings_summary, asset_summary, portfolio_summary
from .projection import project_plan
from .display import transaction_label

BASE = Path(__file__).parent
@asynccontextmanager
async def lifespan(app):
    registry.STOP.clear()
    thread = threading.Thread(target=registry.worker, daemon=True)
    thread.start()
    timer = threading.Thread(target=reminders.worker,args=(registry.STOP,),daemon=True)
    timer.start()
    try:
        yield
    finally:
        registry.STOP.set()
        registry.WAKE.set()
        thread.join(timeout=2)
        timer.join(timeout=2)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=initialize(),
    same_site="strict",
    max_age=3600,
    https_only=os.getenv("MERIDIAN_HTTPS") == "1",
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost", "[::1]"]
    + [h for h in os.getenv("MERIDIAN_HOST", "").split(",") if h],
)
failures = deque(maxlen=10)
app.mount("/static", StaticFiles(directory=BASE / "static"))
templates = Jinja2Templates(directory=BASE)
from hashlib import sha256
templates.env.globals["asset_version"] = sha256(
    (BASE / "static/style.css").read_bytes() + (BASE / "static/app.js").read_bytes()
).hexdigest()[:16]
pages = {
    "patrimoine": "Mon patrimoine",
    "simulateur": "Simulateur",
    "revente": "Ordres de revente",
    "activite": "Importations",
    "parametres": "Paramètres",
}


def money(value):
    return (
        f"{Decimal(str(value)):,.2f}".replace(",", " ").replace(".", ",") + " €"
        if value is not None
        else "—"
    )


templates.env.filters["eur"] = money

def plain_decimal(value):
    return format(Decimal(str(value)), "f").replace(".", ",")

templates.env.filters["plain_decimal"] = plain_decimal

def paris_time(value):
    if not value:
        return "—"
    from zoneinfo import ZoneInfo
    return datetime.fromisoformat(value).astimezone(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y à %H:%M")

templates.env.filters["paris_time"] = paris_time

def french_date(value):
    if not value:
        return "—"
    text = str(value)
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").strftime("%d/%m/%Y") + text[10:]
    except ValueError:
        return text

templates.env.filters["fr_date"] = french_date
templates.env.filters["transaction_label"] = transaction_label


@app.middleware("http")
async def protect(request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isascii() or not size.isdigit() or len(size)>10 or int(size) > 4 * 1024**2:
            return Response(status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/logos/{code}")
def logo(request: Request, code: str):
    if not valid_isin(code):
        raise HTTPException(404)
    with closing(connect()) as db:
        viewer = users.current(db, request.session)
        if not viewer or viewer["access_profile"] is not None:
            raise HTTPException(404)
        row = db.execute("SELECT image,media FROM instrument_logo WHERE isin=?", (code,)).fetchone()
        if not row:
            raise HTTPException(404)
        return Response(content=row["image"], media_type=row["media"])


@app.get("/api/v1/health")
def health():
    with closing(connect()) as db:
        db.execute("SELECT id FROM profile LIMIT 1")
    return {"ok": True}


def authenticate(db, session, form):
    if len(failures) == 10 and time.monotonic() - failures[0] < 60:
        raise ValueError("Trop de tentatives. Réessayez dans une minute.")
    failures.append(time.monotonic())
    username = account_name(form.get("username", ""))
    password = form.get("password", "")
    setup = db.execute("SELECT value FROM config WHERE key='setup'").fetchone()
    if setup:
        if not secrets.compare_digest(setup[0].encode(), form.get("code", "").strip().encode()):
            raise ValueError("Code initial incorrect.")
        users.create(db, username, password)
        db.execute("DELETE FROM config WHERE key='setup'")
    row = users.verify(db, username, password)
    if not row:
        raise ValueError("Connexion refusée.")
    if row["access_profile"] is not None and not db.execute(
        "SELECT 1 FROM profile WHERE id=? AND archived=0", (row["access_profile"],)
    ).fetchone():
        raise ValueError("Connexion refusée.")
    failures.clear()
    preferred = row["access_profile"] or persistence.get(db, row["id"], "profile", 1)
    if not db.execute("SELECT 1 FROM profile WHERE id=? AND archived=0", (preferred,)).fetchone():
        preferred = 1
    if persistence.get(db, row["id"], "display") is None:
        persistence.put(db, row["id"], "display", {
            "theme": "dark" if form.get("old_theme") == "dark" else "light",
            "clock": "device" if form.get("old_clock") == "device" else "paris",
        })
    session.clear()
    session.update(auth=True, uid=row["id"], revision=row["revision"], csrf=secrets.token_urlsafe(), profile=preferred)



def display_books(db, owner):
    """Use short broker labels in the UI only, keeping legacy duplicates identifiable."""
    books = db.execute("SELECT * FROM book WHERE owner=? ORDER BY CASE kind WHEN 'CTO' THEN 0 WHEN 'PEA' THEN 1 WHEN 'LIVRET_A' THEN 2 WHEN 'CURRENT' THEN 3 ELSE 4 END,id", (owner,)).fetchall()
    duplicates = {kind for kind in ("PEA", "CTO") if sum(b["kind"] == kind for b in books) > 1}
    result = []
    for row in books:
        kind = row["kind"]
        book = dict(row, duplicate=kind in duplicates)
        if kind in ("CTO", "PEA"):
            book["name"] = f"{kind} · {row['name']}" if book["duplicate"] else kind
        result.append(book)
    return result


def write(db, session, form, owner, context):
    action = form["action"]
    if action == "login":
        authenticate(db, session, form)
        return
    actor = users.current(db, session)
    if not actor:
        raise HTTPException(403)

    if actor["access_profile"] is not None:
        if actor["access_profile"] != owner or action not in ("logout", "theme_toggle"):
            raise HTTPException(403)

    if action=="finance_export":
        from . import finance_export
        context["finance_download"]=finance_export.export(db,owner,form)
        return

    if action in ("profile_export", "profile_archive_check"):
        from . import profile_archive
        if str(owner) != form.get("scope_profile"):
            raise ValueError("Profil modifié.")
        password = form.get("archive_password", "")
        if action == "profile_export":
            if password != form.get("archive_confirmation"):
                raise ValueError("Les phrases de sauvegarde diffèrent.")
            context["archive_download"] = profile_archive.export(db, owner, password)
        else:
            data = form["archive_file"].file.read(128 * 1024 * 1024 + 1)
            context["archive_report"] = profile_archive.inspect(data, password)
        return

    if action in ("whole","split"):
        from . import operations
        return operations.change(db,owner,form)

    if action=="fundamentals":
        from . import fundamentals
        return fundamentals.save(db,owner,form)

    if action=="composition":
        from . import composition
        return composition.save(db,owner,form)

    if action=="rebalance":
        from . import allocation
        context["rebalance"] = allocation.simulate(db,owner,form)
        return

    if action=="history_allowed":
        return registry.put(db,"history_allowed","1" if form.get("allow")=="yes" else "0")

    if action=="weight":
        from . import allocation
        return allocation.save(db,owner,form)

    if action in ("goal_create","goal_archive"):
        from . import goals
        return goals.save(db,owner,form)

    if action=="performance_mark":
        from . import performance
        return performance.save(db,owner,form)

    if action in ("instrument_fact","market_listing","watch"):
        from . import catalog
        return catalog.save(db,owner,form)

    if action=="wealth_mark":
        from . import wealth
        return wealth.record(db,owner,form)

    if action in ("reminder_rule","dismiss"):
        reminders.save(db,owner,actor["id"],form)
        return reminders.tick(db,datetime.now(UTC))

    if action in ("transfer_once","plan_new","plan_duration","plan_version","plan_pay","plan_confirm","plan_unpay","plan_delete","cycle_save"):
        from . import schedule
        return schedule.handle(db,owner,form)

    if action in ("expense_match","expense_unmatch"):
        from . import expense_matching
        return expense_matching.handle(db,owner,form)
    if action in ("expense_new","expense_edit","expense_delete"):
        from . import envelopes
        return envelopes.declare(db,owner,form)
    if action in ("envelope_new","envelope_edit"):
        from . import envelopes
        return envelopes.handle(db,owner,form)
    if action=="budget_limit":
        from . import budget
        return budget.save(db,owner,form)

    if action in ("merchant_toggle","merchant_delete","merchant_edit"):
        from . import merchant_rules
        return merchant_rules.handle(db,owner,form)
    if action in ("expense_category_save","expense_category_toggle"):
        from . import journal
        return journal.category_handle(db,owner,form)
    if action in ("entry_manual","entry_classify","entry_unlink","entry_bulk","entry_envelope"):
        from . import journal
        return journal.handle(db,owner,actor["id"],form)

    if action == "statement_preview":
        return imports.statement_preview(db, owner, actor["id"], form, context)
    if action in ("bank_preview","bank_confirm","bank_void"):
        from . import banking
        return banking.handle(db,owner,actor["id"],form,context)

    if action in ("account_mark", "account_archive", "account_tracking", "account_payment_default", "debt_repay"):
        from . import accounts
        if form.get("scope_profile") != str(owner):
            raise ValueError("Profil modifié. Rechargez la page.")
        return accounts.save(db, owner, form)

    if action in ("display", "theme_toggle", "mobile_hand"):
        prefs = persistence.get(db, actor["id"], "display", {})
        if action == "theme_toggle":
            prefs["theme"] = "light" if prefs.get("theme") == "dark" else "dark"
        elif action == "mobile_hand":
            prefs["left_handed"] = form.get("left_handed") == "yes"
        else:
            if form.get("clock") not in ("device", "paris"):
                raise ValueError("Affichage invalide.")
            prefs["clock"] = form["clock"]
        prefs.setdefault("theme", "light")
        prefs.setdefault("clock", "paris")
        persistence.put(db, actor["id"], "display", prefs)
        return
    if action == "logout":
        session.clear()
        return
    name = form.get("name", "").strip()
    if action in ("profile", "rename", "book", "holding") and not 1 <= len(name) <= 80:
        raise ValueError("Nom obligatoire, 80 caractères maximum.")
    if action in ("provider_config", "figi_config", "prices_config"):
        if action=="figi_config":
            registry.put(db,"reference_consent","1" if form.get("reference_consent")=="yes" else "0")
        keys = ("figi_key",) if action == "figi_config" else ("prices_key",) if action == "prices_config" else ("figi_key", "prices_key")
        for key in keys:
            value = form.get(key, "").strip()
            if value and (len(value) > 256 or not value.isascii() or any(c.isspace() for c in value)):
                raise ValueError("Clé API invalide.")
            if form.get("clear_" + key) == "yes":
                registry.put(db, key, "")
            elif value:
                registry.put(db, key, value)
        if action != "figi_config":
            enabled = form.get("prices_enabled") == "yes"
            if enabled and not registry.setting(db, "prices_key"):
                raise ValueError("Une clé Twelve Data est nécessaire pour les cours automatiques.")
            registry.put(db, "prices_enabled", "1" if enabled else "0")
            hour=form.get("prices_hour",registry.setting(db,"prices_hour","07:00"))
            if not registry.eod.valid_hour(hour):
                raise ValueError("Heure Twelve Data invalide.")
            registry.put(db,"prices_hour",hour)
    elif action == "eod_config":
        value = form.get("eod_key","").strip()
        if value and (len(value)>256 or not value.isascii() or any(c.isspace() for c in value)):
            raise ValueError("Clé EODHD invalide.")
        if form.get("clear_eod_key")=="yes":
            registry.put(db,"eod_key","")
        elif value:
            registry.put(db,"eod_key",value)
        enabled = form.get("eod_enabled")=="yes" and bool(registry.setting(db,"eod_key"))
        registry.put(db,"eod_enabled","1" if enabled else "0")
        hour=form.get("eod_hour",registry.setting(db,"eod_hour","07:00"))
        if not registry.eod.valid_hour(hour):
            raise ValueError("Heure EODHD invalide.")
        registry.put(db,"eod_hour",hour)
    elif action == "eod_sync":
        if registry.setting(db,"eod_enabled")!="1":
            raise ValueError("Activez EODHD.")
        registry.put(db,"eod_pending","yes")
    elif action == "logo_config":
        value = form.get("logo_key","").strip()
        if value and not registry.logodev.valid_key(value):
            raise ValueError("Utilisez la clé secrète Logo.dev sk_…")
        if form.get("clear_logo_key") == "yes":
            registry.put(db,"logo_key","")
        elif value:
            registry.put(db,"logo_key",value)
            db.execute("DELETE FROM logo_attempt")
            registry.put(db,"enrichment_pending","new")
            registry.put(db,"enrichment_status","Recherche des logos demandée…")
    elif action == "logo_sync":
        if registry.setting(db,"reference_consent")!="1":
            raise ValueError("Autorisez les recherches externes dans Sources de données.")
        db.execute("DELETE FROM logo_attempt")
        registry.put(db,"enrichment_pending","new")
        registry.put(db,"enrichment_status","Recherche des logos demandée…")
    elif action == "reference_sync":
        if registry.setting(db,"reference_consent")!="1":
            raise ValueError("Autorisez les recherches externes dans Paramètres, Sources de données.")
        registry.put(db, "reference_pending", "all" if form.get("refresh") == "yes" else "new")
        registry.put(db, "reference_status", "Synchronisation demandée…")
        registry.put(db,"enrichment_pending","all" if form.get("refresh")=="yes" else "new")
        registry.put(db,"enrichment_status","Enrichissement demandé…")
    elif action == "prices_sync":
        if registry.setting(db, "prices_enabled") != "1":
            raise ValueError("Activez d'abord le fournisseur de cours.")
        registry.put(db, "prices_pending", "yes")
    elif action == "listing":
        code = form.get("isin", "").strip().upper()
        symbol = form.get("symbol", "").strip().upper()
        mic = form.get("mic", "").strip().upper()
        if code not in registry.known_codes(db) or not __import__("re").fullmatch(r"[A-Z0-9. /_-]{1,24}", symbol) or not __import__("re").fullmatch(r"[A-Z0-9]{4}", mic):
            raise ValueError("ISIN, ticker ou code MIC invalide.")
        db.execute("INSERT OR REPLACE INTO quote_listing VALUES (?,?,?)", (code, symbol, mic))
    elif action == "reference_select":
        code = form.get("isin", "")
        row = db.execute("SELECT candidates FROM reference_cache WHERE isin=?", (code,)).fetchone()
        if not row:
            raise ValueError("Référentiel indisponible.")
        selected = next((c for c in json.loads(row[0]) if c["figi"] == form.get("figi")), None)
        if not selected:
            raise ValueError("Correspondance inconnue.")
        db.execute("INSERT INTO instrument(isin,name,ticker) VALUES (?,?,?) ON CONFLICT(isin) DO UPDATE SET name=excluded.name,ticker=excluded.ticker", (code, selected["name"], selected["ticker"]))
    elif action in ("account_rename", "user_manage"):
        if len(failures) == 10 and time.monotonic() - failures[0] < 60:
            raise ValueError("Trop de tentatives. Réessayez dans une minute.")
        failures.append(time.monotonic())
        if not users.verify(db, actor["username"], form.get("current_password", "")):
            raise ValueError("Mot de passe actuel incorrect.")
        failures.clear()
        if action == "account_rename":
            operation, target, value = "rename", actor["username"], form.get("username", "")
        else:
            operation, target = form.get("operation", ""), form.get("target", "")
            value = form.get("new_username", "") if operation == "rename" else form.get("new_password", "")
            if operation in ("add", "reader", "passwd") and value != form.get("confirm_password", ""):
                raise ValueError("Les mots de passe diffèrent.")
            if operation == "delete" and form.get("confirmation") != "SUPPRIMER":
                raise ValueError("Saisissez SUPPRIMER pour confirmer.")
        if operation=="reader":
            users.create(db,target,value,access_profile=form["reader_profile"])
        else:
            users.change(db, operation, target, value)
        if not users.current(db, session):
            session.clear()
    elif action=="sheets_stop":
        if str(owner)!=form["scope_profile"]:
            raise ValueError("Profil modifié.")
        from . import exports
        settings=exports.last(db,actor["id"],owner)
        settings["scheduled"]=False
        persistence.put(db,actor["id"],f"export:{owner}",settings)
    elif action == "sheets":
        from . import exports
        if str(owner)!=form.get("scope_profile"):
            raise ValueError("Profil modifié.")
        if form.get("consent") != "yes":
            raise ValueError("Confirmez le remplacement de l’onglet.")
        sheet = form["spreadsheet"].strip()
        pref = f"sheet:{owner}"
        if db.execute(
            "SELECT 1 FROM config WHERE key LIKE 'sheet:%' AND key<>? AND value=?",
            (pref, sheet),
        ).fetchone():
            raise ValueError("Classeur déjà associé à un autre profil.")
        exports.ensure_private(db,actor["id"],owner,sheet)
        tabs=form.getlist("tabs")
        if "Transactions" in tabs and form.get("bank_consent")!="yes":
            raise ValueError("Confirmez séparément l’export des opérations bancaires.")
        cells=exports.build(db,owner,tabs)
        try:
            synchronize(json.loads(form["key"].file.read(16384)), sheet, cells)
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            StopIteration,
        ):
            raise ValueError(
                "Échec Sheets. Vérifiez la clé, les droits, la taille et les onglets sélectionnés."
            ) from None
        persistence.put(db,actor["id"],f"export:{owner}",dict(sheet=sheet,tabs=tabs,
            scheduled=form.get("scheduled")=="yes",sent=now()))
        db.execute("INSERT OR REPLACE INTO config VALUES (?,?)", (pref, sheet))
        db.execute(
            "INSERT OR REPLACE INTO config VALUES (?,?)", (f"sync:{owner}", now())
        )
    elif action=="compare_scenarios":
        from .projection import compare_scenarios
        context["scenarios"] = compare_scenarios(form)
    elif action == "project":
        context["scenarios"] = projection(form)
    elif action == "project_plan":
        books = [b for b in display_books(db, owner) if b["kind"] != "CURRENT"]
        context["plan_result"]=project_plan(books,form)
        context["tab"]="projection"
    elif action == "profile":
        session["profile"] = db.execute(
            "INSERT INTO profile(name) VALUES (?)", (name,)
        ).lastrowid
        ensure_books(db, session["profile"])
    elif action == "switch":
        if not db.execute("SELECT 1 FROM profile WHERE id=? AND archived=0", (int(form["profile"]),)).fetchone():
            raise ValueError("Profil indisponible.")
        session["profile"] = int(form["profile"])
    elif action == "rename":
        db.execute("UPDATE profile SET name=? WHERE id=?", (name, owner))
    elif action == "archive":
        db.execute("UPDATE profile SET archived=1 WHERE id=? AND id<>1", (owner,))
        if owner != 1:
            db.execute("UPDATE login_user SET revision=? WHERE access_profile=?",
                       (secrets.token_urlsafe(32),owner))
        session["profile"] = 1
    elif action == "restore":
        db.execute("UPDATE profile SET archived=0 WHERE id=?", (int(form["profile"]),))
    elif action == "book":
        if form["kind"] in ("PEA", "CTO", "DEFAULT"):
            raise ValueError("Chaque profil possède déjà un CTO et un PEA.")
        if form["kind"] not in ("LIVRET_A", "CURRENT", "AV", "CRYPTO", "BOND", "Autre"):
            raise ValueError("Type inconnu.")
        db.execute(
            "INSERT INTO book(owner,name,kind) VALUES (?,?,?)",
            (owner, name, form["kind"]),
        )
    elif action == "instrument_add":
        registry.add_instrument(db, form.get("isin", ""), name, form.get("ticker", ""))
    elif action == "instrument":
        code = form["isin"].strip().upper()
        ticker = form.get("ticker", "").strip().upper()
        logo = form.get("logo", "").strip()
        if not valid_isin(code) or not any(p["isin"] == code for p in positions(db, owner).values()) or not 1 <= len(name) <= 80 or len(ticker) > 24:
            raise ValueError("Identité du titre invalide.")
        # Logo facultatif : image locale uniquement, pas de requête à un tiers.
        if logo and (not logo.startswith("/static/logos/") or "/" in logo[len("/static/logos/"):] or not logo.endswith((".png", ".webp", ".svg"))):
            raise ValueError("Logo local invalide.")
        db.execute("INSERT INTO instrument VALUES (?,?,?,?) ON CONFLICT(isin) DO UPDATE SET name=excluded.name,ticker=excluded.ticker,logo=excluded.logo", (code, name, ticker, logo))
    elif action == "preview":
        imports.preview(db, owner, actor["id"], form, context)
    elif action == "review_csv":
        imports.review(db, owner, actor["id"], form, context)
    elif action in ("edit_rule", "delete_rule"):
        imports.manage(db, owner, form)
    elif action in ("confirm", "undo"):
        if action == "confirm":
            imports.confirm(db, owner, actor["id"], form)
        previous_codes=set(registry.known_codes(db))
        before, after = (
            ("aperçu", "validé") if action == "confirm" else ("validé", "annulé")
        )
        if (
            db.execute(
                "UPDATE batch SET state=? WHERE id=? AND owner=? AND state=?",
                (after, int(form["id"]), owner, before),
            ).rowcount
            != 1
        ):
            raise ValueError("Lot indisponible.")
        if action == "confirm":
            registry.repair_cached_identities(db)
            if set(registry.known_codes(db))-previous_codes:
                registry.put(db,"reference_pending","new")
                registry.put(db,"enrichment_pending","new")
        positions(db, owner)
    elif action == "delete_import":
        if form.get("confirmation") != "SUPPRIMER":
            raise ValueError("Saisissez SUPPRIMER pour confirmer.")
        if db.execute("DELETE FROM batch WHERE id=? AND owner=?", (int(form["id"]), owner)).rowcount != 1:
            raise ValueError("Lot indisponible.")
        positions(db, owner)
    elif action == "reset_imports":
        if form.get("confirmation") != "SUPPRIMER":
            raise ValueError("Saisissez SUPPRIMER pour confirmer.")
        if str(owner) != form.get("scope_profile"):
            raise ValueError("Profil modifié.")
        try:
            persistence.before_reset()
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("Sauvegarde préalable impossible : aucune importation supprimée.") from exc
        scope = form.get("reset_scope", "broker")
        if scope not in ("broker", "bank", "all"):
            raise ValueError("Périmètre invalide.")
        if scope in ("bank", "all"):
            from . import banking
            batches = db.execute("""SELECT b.id FROM bank_batch b JOIN manual_account a
                ON a.id=b.account WHERE a.owner=? AND b.state='active' AND b.source<>'Manuel'""",
                (owner,)).fetchall()
            for batch in batches:
                banking.handle(db,owner,actor["id"],dict(action="bank_void",
                    scope_profile=str(owner),batch=batch[0],agree="yes"),context)
        if scope in ("broker", "all"):
            db.execute("DELETE FROM batch WHERE owner=?", (owner,))
            positions(db, owner)
    elif action == "logo_upload":
        code = form.get("isin", "")
        if code not in registry.known_codes(db):
            raise ValueError("Instrument inconnu.")
        image = form["logo_file"].file.read(512*1024+1)
        media = registry.logo_type(image)
        db.execute("INSERT OR IGNORE INTO instrument(isin,name) VALUES (?,?)", (code,code))
        db.execute("INSERT OR REPLACE INTO instrument_logo VALUES (?,?,?)", (code,image,media))
        db.execute("DELETE FROM logo_provenance WHERE isin=?", (code,))
        db.execute("DELETE FROM logo_association WHERE isin=?", (code,))
        db.execute("DELETE FROM logo_credit WHERE isin=?", (code,))
        db.execute("UPDATE instrument SET logo=? WHERE isin=?", ("/logos/"+code,code))
    elif action == "logo_remove":
        code = form.get("isin", "")
        if code not in registry.known_codes(db):
            raise ValueError("Instrument inconnu.")
        db.execute("DELETE FROM instrument_logo WHERE isin=?", (code,))
        db.execute("DELETE FROM logo_provenance WHERE isin=?", (code,))
        db.execute("DELETE FROM logo_association WHERE isin=?", (code,))
        db.execute("DELETE FROM logo_credit WHERE isin=?", (code,))
        db.execute("UPDATE instrument SET logo='' WHERE isin=?", (code,))
    elif action == "savings_assign":
        book=int(form["book"])
        uid=form["uid"]
        if not db.execute("SELECT 1 FROM book WHERE id=? AND owner=? AND kind='LIVRET_A'",(book,owner)).fetchone():
            raise ValueError("Livret A invalide.")
        if not any(e["transaction_id"]==uid and e["classification"]=="transfer" and e["account_type"]=="DEFAULT" for _,e in events(db,owner)):
            raise ValueError("Transfert non admissible.")
        if form.get("remove")=="yes":
            db.execute("DELETE FROM savings_transfer WHERE owner=? AND uid=?",(owner,uid))
        else:
            db.execute("INSERT OR REPLACE INTO savings_transfer VALUES (?,?,?)",(owner,uid,book))
    elif action == "cash_balance":
        book = int(form["book"])
        entry = db.execute("SELECT kind FROM book WHERE id=? AND owner=?", (book, owner)).fetchone()
        if not entry or entry["kind"] not in CASH_KINDS:
            raise ValueError("Compte de liquidités invalide.")
        amount = number(form["balance"], True)
        db.execute("INSERT OR REPLACE INTO cash_balance VALUES (?,?,?)", (book, str(amount), now()))
    elif action == "simulate_free":
        row = hypothetical(form)
        context.update(calculation=simulate(row, form), selected=row)
    elif action == "placed":
        db.execute(
            """UPDATE orders SET state='placé manuellement' WHERE id=? AND state='préparé'
                      AND book IN (SELECT id FROM book WHERE owner=?)""",
            (int(form["id"]), owner),
        )
    elif action == "cancel":
        db.execute(
            "UPDATE orders SET state='annulé' WHERE id=? AND book IN (SELECT id FROM book WHERE owner=?)",
            (int(form["id"]), owner),
        )
    else:
        book = int(form["book"])
        code = form["isin"].strip().upper()
        if (
            not valid_isin(code)
            or not db.execute(
                "SELECT 1 FROM book WHERE id=? AND owner=? AND kind NOT IN ('LIVRET_A','CURRENT')", (book, owner)
            ).fetchone()
        ):
            raise ValueError("ISIN ou portefeuille invalide.")
        rows = positions(db, owner)
        if action == "holding":
            if (book, code) in rows:
                raise ValueError("Position existante dans ce portefeuille.")
            from . import operations
            units = number(form["units"])
            average,note = operations.conversion(form,number(form["average"]))
            if form.get("whole")=="yes":
                operations.require_whole(units)
            holding = db.execute(
                "INSERT INTO holding(book,isin,name,units,cost,created) VALUES (?,?,?,?,?,?)",
                (
                    book,
                    code,
                    name,
                    str(units),
                    str(units * average),
                    now(),
                ),
            ).lastrowid
            operations.record(db,holding,None,note)
            if form.get("whole")=="yes":
                db.execute("INSERT INTO whole_security VALUES(?)",(holding,))
        elif (book, code) not in rows:
            raise ValueError("Position introuvable.")
        if action == "movement":
            from . import operations
            converted,note = operations.conversion(form,number(form["amount"]))
            qty, cost, units, amount, fees, realized, dividend = manual_change(
                rows[book, code], form, converted=converted
            )
            holding = db.execute(
                "UPDATE holding SET units=?, cost=? WHERE book=? AND isin=? RETURNING id",
                (str(qty), str(cost), book, code),
            ).fetchone()[0]
            movement = db.execute(
                """INSERT INTO movement(holding,side,units,amount,fees,realized,dividend,created)
                          VALUES (?,?,?,?,?,?,?,?)""",
                (
                    holding,
                    form["side"],
                    str(units),
                    str(amount),
                    str(fees),
                    str(realized),
                    str(dividend),
                    now(),
                ),
            ).lastrowid
            operations.record(db,holding,movement,note)
        if action == "previous_close":
            from datetime import date
            session_date = date.fromisoformat(form["close_session"])
            if session_date > datetime.now(UTC).date():
                raise ValueError("Date de clôture future.")
            db.execute("INSERT OR REPLACE INTO previous_close VALUES (?,?,?,?)",(code,str(number(form["close_price"])),session_date.isoformat(),"Manuel"))
        if action == "quote" and not form.get("price"):
            raise ValueError("Cours obligatoire.")
        if action in ("holding", "quote") and form.get("price"):
            db.execute(
                "INSERT OR REPLACE INTO quote VALUES (?,?,?)",
                (code, str(number(form["price"])), datetime.now(UTC).isoformat(timespec="microseconds")),
            )
        if action in ("simulate", "order"):
            row = rows[book, code]
            calculation = simulate(row, form)
            if action == "order":
                db.execute(
                    "INSERT INTO orders(book,isin,units,target,state,created) VALUES (?,?,?,?,'préparé',?)",
                    (
                        book,
                        code,
                        str(calculation["sold"]),
                        str(calculation["result"].target),
                        now(),
                    ),
                )
            else:
                context.update(calculation=calculation, selected=row)


@app.api_route("/", methods=["GET", "POST"])
@app.api_route("/{page}", methods=["GET", "POST"])
async def index(request: Request, page: str = "patrimoine"):
    if page not in pages:
        raise HTTPException(404)
    session = request.session
    csrf = session.setdefault("csrf", secrets.token_urlsafe())
    form = (
        await request.form(max_files=1, max_fields=160)
        if request.method == "POST"
        else {}
    )
    context = {"page": page, "pages": pages, "csrf": csrf, "form": form,
               "tab": request.query_params.get("tab", "dashboard" if page == "patrimoine" else "profiles" if page == "parametres" else "history"),
               "envelope": request.query_params.get("kind", "CTO"),
               "pick": request.query_params.get("pick", "")}
    context["simulation_mode"] = request.query_params.get("mode", "")
    context["selected_book"] = request.query_params.get("book", "")
    if page=="activite" and context["tab"]=="transactions" and request.method=="GET":
        return RedirectResponse("/patrimoine?tab=courant", 303)
    if page=="patrimoine" and context["tab"]=="analysis":
        return RedirectResponse("/patrimoine",303)
    if page=="patrimoine" and context["tab"]=="epargne":
        context["tab"]="dashboard"
    if context["envelope"] not in ("CTO", "PEA", "LIVRET_A", "OTHER"):
        context["envelope"] = "CTO"
    with closing(connect()) as db, localcontext() as precision:
        precision.prec = 70
        if session.get("auth") and not users.current(db, session):
            session.clear()
            csrf = session.setdefault("csrf", secrets.token_urlsafe())
            context["csrf"] = csrf
        owner = session.get("profile", 1)
        if request.method == "POST":
            if form.get("csrf") != csrf:
                raise HTTPException(403)
            try:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if not db.execute(
                        "SELECT 1 FROM profile WHERE id=? AND archived=0", (owner,)
                    ).fetchone():
                        raise ValueError("Profil archivé.")
                    write(db, session, form, owner, context)
                    action = form["action"]
                    if action in ("switch", "profile", "archive"):
                        persistence.put(db, session["uid"], "profile", session["profile"])
                    if action in ("simulate", "simulate_free", "project_plan"):
                        persistence.remember(db, session["uid"], owner, form)
                    if session.get("profile", owner) != owner:
                        session["csrf"] = secrets.token_urlsafe()
                if "finance_download" in context:
                    return Response(content=context["finance_download"],media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition":"attachment; filename=Meridian_Export_Finances.xlsx","Cache-Control":"no-store"})
                if "archive_download" in context:
                    return Response(content=context["archive_download"], media_type="application/octet-stream",
                        headers={"Content-Disposition": "attachment; filename=meridian-profile.meridian",
                                 "Cache-Control": "no-store"})
                if action in ("confirm","bank_confirm"):
                    try:
                        persistence.snapshot(db)
                    except (OSError, sqlite3.Error):
                        session["backup_warning"] = True
                if form.get("action") in ("reference_sync", "provider_config", "figi_config", "prices_config", "confirm", "holding", "prices_sync", "listing", "reset_imports", "logo_config", "logo_sync", "eod_config", "eod_sync"):
                    registry.WAKE.set()
                if page == "activite" and action == "bank_confirm":
                    return RedirectResponse("/activite", 303)
                if action == "confirm":
                    return RedirectResponse("/activite?report=" + str(imports.batch_id(form)), 303)
                if not any(
                    k in context for k in ("calculation", "preview", "scenarios", "plan_result", "import_issues","bank_preview","rebalance","archive_report")
                ):
                    if action=="login" and users.current(db,session)["access_profile"] is not None:
                        return RedirectResponse("/patrimoine",303)
                    return RedirectResponse("/" + page + ("?" + request.url.query if request.url.query else ""), 303)
            except (KeyError, UnicodeError, csv.Error, sqlite3.IntegrityError):
                context["error"] = "Données invalides ou doublon."
            except ValueError as exc:
                context["error"] = str(exc)
        context["csrf"] = session.setdefault("csrf", secrets.token_urlsafe())
        actor = users.current(db, session)
        if actor and actor["access_profile"] is not None:
            # Never render an administrator template or fall back to another profile.
            if page != "patrimoine" or actor["access_profile"] != owner:
                raise HTTPException(403)
            from .reader import summary
            data = summary(db,owner)
            if data is None:
                session.clear()
                return RedirectResponse("/",303)
            return templates.TemplateResponse(request,"reader.html",dict(
                data,csrf=context["csrf"],display=persistence.get(db,actor["id"],"display",{})))
        if not actor:
            context["setup"] = bool(
                db.execute("SELECT 1 FROM config WHERE key='setup'").fetchone()
            )
        else:
            if session.pop("backup_warning", False):
                context["error"] = "Import validé. Sauvegarde locale incomplète. Vérifiez le dossier backups/auto et l’espace disque."
            context["username"] = actor["username"]
            context["display"] = persistence.get(db, actor["id"], "display", {})
            if page == "parametres" and context["tab"] == "users":
                context["login_users"] = users.list_users(db)
            profiles = db.execute("SELECT * FROM profile").fetchall()
            active = next(
                (p for p in profiles if p["id"] == owner and not p["archived"]),
                profiles[0],
            )
            session["profile"] = owner = active["id"]
            if page=="patrimoine" and context["tab"]=="analysis":
                from . import performance
                context["returns"] = performance.view(db,owner)
                from . import budget
                context["analysis_budget"] = budget.view(db,owner,request.query_params.get("month",""))
            from . import envelopes, schedule, accounts
            expense_today = datetime.now(UTC).date()
            expense_period = schedule.cycle_month(expense_today,schedule.cycle_settings(db,owner))
            context["quick_expenses"] = envelopes.view(db,owner,expense_period)["rows"]
            context["expense_balances"] = {a["id"]: a for a in accounts.overview(db,owner)["rows"]}
            context["expense_today"] = expense_today.isoformat()
            context["export_cycle"] = expense_period
            context["transfer_accounts"] = db.execute("SELECT id,name,currency FROM manual_account WHERE owner=? AND archived=0 AND kind NOT IN ('Dette','Crédit','Dette personnelle','Créance personnelle') ORDER BY name",(owner,)).fetchall()
            favorite = accounts.payment_default(db,owner)
            context["expense_favorite"] = favorite[0] if favorite else None
            context["inbox"] = reminders.view(db,owner,actor["id"],datetime.now(UTC))
            if page=="patrimoine" and context["tab"]=="budget":
                from . import budget, schedule
                context["budget"] = budget.view(db,owner,request.query_params.get("month",""))
                view = request.query_params.get("view")
                context["budget_view"] = view if view in ("monthly", "deadlines", "journal", "expenses") else "actual"
                if context["budget_view"] == "actual":
                    today = datetime.now(UTC).date()
                    context["calendar"] = schedule.calendar_view(db,owner,schedule.cycle_month(today,schedule.cycle_settings(db,owner)),use_cycle=True)
                if view == "expenses":
                    from . import envelopes, accounts, journal
                    period = context["budget"]["month"]
                    context["envelopes"] = envelopes.view(db,owner,budget.period(period))

                    context["declared_expenses"] = envelopes.declarations(db,owner,budget.period(period))
                    context["manual"] = accounts.overview(db,owner)
                    context["expense_categories"] = journal.expense_categories(db,owner)
                if view in ("monthly", "deadlines"):
                    context["calendar"] = schedule.calendar_view(db,owner,context["budget"]["month"],use_cycle=True)
            if page == "patrimoine" and (context["tab"] == "courant" or context.get("budget_view") == "journal"):
                from . import accounts, banking, journal
                context["manual"] = accounts.overview(db, owner)
                if context["tab"] == "courant":
                    context["bank_history"] = banking.history(db,owner)
                else:
                    try:
                        context["journal"] = journal.page(db,owner,request.query_params.get("offset","0"),filters=dict(request.query_params))
                    except ValueError:
                        context["error"] = "Filtre de journal invalide."
                        context["journal"] = journal.page(db,owner,"0")
            if page == "simulateur":
                scope = (f"free:{owner}:{context['envelope']}" if context["simulation_mode"] == "free"
                         else f"sale:{owner}:{context['pick']}")
                context["saved_sim"] = persistence.get(db, actor["id"], scope, {})
            if page == "patrimoine" and context["tab"] == "projection" and not form:
                context["form"] = persistence.get(db, actor["id"], f"projection:{owner}", {})
            context["classes"] = imports.LABELS
            if page == "activite":
                from . import accounts, banking
                context["manual"] = accounts.overview(db,owner)
                context["bank_history"] = banking.history(db,owner)
                context["rules"] = imports.rules(db, owner)
                report_id = request.query_params.get("report")
                if report_id and request.method == "GET":
                    try:
                        if not report_id.isascii() or not report_id.isdigit() or len(report_id)>18:
                            raise ValueError("Numéro de lot invalide.")
                        record, parsed, data = imports.load(db, owner, int(report_id))
                        context["report_state"] = record["state"]
                        imports.show(context, record["id"], record["filename"], parsed, data)
                    except ValueError as exc:
                        context["error"] = str(exc)
            if page == "patrimoine" and context["tab"] == "courant":
                context["benefits"] = imports.benefits(db, owner)
            broker_entries = events(db,owner)
            rows = list(positions(db, owner, entries=broker_entries).values())
            if page=="patrimoine" and context["tab"]=="projection":
                from . import goals
                context["goals"] = goals.view(db,owner,rows,datetime.now(UTC).date())
            for position in rows:
                if position.get("at"):
                    age = datetime.now(UTC) - datetime.fromisoformat(position["at"])
                    position["stale"] = age.total_seconds() > (4*86400 if position.get("source","").startswith("EODHD") else 3600)
            if page=="patrimoine" and context["tab"]=="analysis":
                from . import allocation
                context["alloc"] = allocation.view(db,owner,rows)
                from . import composition
                context["overlap"] = composition.overlap(db,rows)
            opened = [p for p in rows if p["quantity"] != 0]
            total = (
                sum(p["value"] for p in opened)
                if opened and all("value" in p for p in opened)
                else None
            )
            cost = (
                sum(p["cost"] for p in opened)
                if opened and all(p["cost"] is not None for p in opened)
                else None
            )
            if total:
                context["distribution"] = [
                    (p["name"], p["value"], str(100 * p["value"] / total))
                    for p in opened
                ]
            if page == "patrimoine" and request.query_params.get("view") == "all":
                summaries = []
                for profile in profiles:
                    if profile["archived"]:
                        continue
                    holdings = [
                        r
                        for r in positions(db, profile["id"]).values()
                        if r["quantity"] != 0
                    ]
                    value = (
                        sum(r["value"] for r in holdings)
                        if all("value" in r for r in holdings)
                        else None
                    )
                    summaries.append((profile["name"], value))
                context["summaries"] = summaries
                context["combined"] = (
                    sum(v for _, v in summaries)
                    if all(v is not None for _, v in summaries)
                    else None
                )
            sync = dict(
                db.execute(
                    "SELECT key,value FROM config WHERE key IN (?,?)",
                    (f"sheet:{owner}", f"sync:{owner}"),
                )
            )
            books = display_books(db, owner)
            book_names = {b["id"]: b["name"] for b in books}
            for position in rows:
                position["label"] = book_names[position["book"]]
            context["duplicate_kinds"] = {b["kind"] for b in books if b["duplicate"]}
            balances = {r["book"]: r for r in db.execute("SELECT c.* FROM cash_balance c JOIN book b ON b.id=c.book WHERE b.owner=?", (owner,))}
            from decimal import Decimal
            assigned=dict(db.execute("SELECT uid,book FROM savings_transfer WHERE owner=?",(owner,)))
            hints=dict(db.execute("SELECT h.uid,h.hint FROM transfer_hint h JOIN batch b ON b.id=h.batch WHERE b.owner=? AND b.state='validé'",(owner,)))
            transfers=[dict(e, hint=hints.get(e["transaction_id"],""), assigned=assigned.get(e["transaction_id"])) for _,e in broker_entries if e["classification"]=="transfer" and e["account_type"]=="DEFAULT"]
            context["savings_candidates"]=transfers[::-1]
            groups = []
            for book in books:
                holdings = [p for p in rows if p["book"] == book["id"]]
                opened_book = [p for p in holdings if p["quantity"] != 0]
                value = sum((p["value"] for p in opened_book), Decimal(0)) if all("value" in p for p in opened_book) else None
                estimated=False
                balance = balances.get(book["id"])
                if value is None and opened_book and all(p.get("value",p.get("cost")) is not None for p in opened_book):
                    value=sum((p.get("value",p.get("cost")) for p in opened_book),Decimal(0))
                    estimated=True
                if book["kind"] in CASH_KINDS:
                    value = Decimal(balance["amount"]) if balance else None
                    if book["kind"]=="LIVRET_A" and not balance:
                        linked=[e for e in transfers if e["assigned"]==book["id"]]
                        if linked:
                            value=-sum((Decimal(e["amount"]) for e in linked),Decimal(0))
                            estimated=True
                groups.append(dict(book=book, rows=holdings, value=value, balance=balance, estimated=estimated, cash=book["kind"] in CASH_KINDS))
            savings_groups=[g for g in groups if g["book"]["kind"]!="CURRENT"]
            selected_group=next((g for g in savings_groups if str(g["book"]["id"])==context["selected_book"]),None)
            if selected_group is None and (request.query_params.get("tab")=="epargne" or request.query_params.get("kind")):
                selected_group=next((g for g in savings_groups if g["book"]["kind"]==context["envelope"] or (context["envelope"]=="OTHER" and g["book"]["kind"] not in ("CTO","PEA","LIVRET_A"))),None)
            if page=="patrimoine" and context["tab"]=="analysis":
                from . import wealth
                context["wealth"] = wealth.view(db,owner,rows,request.query_params.get("period","all"))
            if page=="patrimoine" and context["tab"]=="dashboard" and selected_group is None:
                from . import wealth
                from . import accounts, schedule
                context["wealth"] = wealth.view(db,owner,rows,request.query_params.get("period","all"))
                context["accounts_home"] = accounts.overview(db,owner)
                context["upcoming"] = schedule.calendar_view(db,owner,schedule.cycle_month(datetime.fromisoformat(context["accounts_home"]["today"]).date(),schedule.cycle_settings(db,owner)),use_cycle=True)
            for g in savings_groups:
                g["summary"]=portfolio_summary(g)
            if context["tab"]=="courant" and request.query_params.get("view")=="savings":
                from . import savings_history
                context["savings_history"] = savings_history.view(db,owner,request.query_params.get("history","all"))
            context.update(savings=savings_summary(savings_groups), assets=asset_summary([p for g in savings_groups for p in g["rows"]]), savings_groups=savings_groups, selected_group=selected_group, eod_status=registry.setting(db,"eod_status"))
            metadata = {r["isin"]: dict(r) for r in db.execute("SELECT * FROM instrument")}
            if context["tab"] in ("investments","registry"):
                from . import catalog
                context["catalog"] = catalog.view(db,owner)
                from . import fundamentals
                context.update(stock_fields=fundamentals.STOCK,etf_fields=fundamentals.ETF,policies=fundamentals.POLICIES)
                if page=="patrimoine" and context["tab"]=="investments":
                    from . import market
                    context["detail"] = market.detail(db,request.query_params.get("isin",""),request.query_params)
                    if context["detail"]:
                        from . import composition
                        context["fund"] = composition.latest(db,context["detail"]["instrument"]["isin"])
                        from . import fundamentals
                        context["detail"]["reports"] = fundamentals.history(db,context["detail"])
                        from . import exports,research
                        topic=request.query_params.get("topic","")
                        context.update(topics=research.TOPICS,topic=topic,analysis_prompt=research.prompt(
                            context["detail"],exports.last(db,actor["id"],owner),topic))
            if page=="parametres" and context["tab"]=="sheets":
                from . import exports
                context.update(export_settings=exports.last(db,actor["id"],owner),
                               export_tabs=exports.TABS,actor_id=actor["id"])
            if page == "parametres":
                from . import journal
                context["expense_categories"] = journal.expense_categories(db,owner)
                from . import merchant_rules, journal
                context["merchant_rules"] = merchant_rules.rules(db,owner)
                context["expense_categories"] = journal.expense_categories(db,owner)
                context["tracking_accounts"] = accounts.overview(db,owner)["rows"]
                context["provider"] = {k: registry.setting(db,k) for k in ("reference_status","prices_status","prices_enabled","enrichment_status")}
                context["api_health"]={name:registry.api_audit.overview(db,name) for name in ("OpenFIGI","Twelve Data","Logo.dev","EODHD")}
                context["eod_hour"]=registry.setting(db,"eod_hour","07:00")
                context["prices_hour"]=registry.setting(db,"prices_hour","07:00")
                context["eod_attempts"] = [dict(x) for x in db.execute("SELECT * FROM eod_attempt ORDER BY isin")]
                context["eod_counter"] = registry.setting(db,"eod_counter")
                context["eod_configured"] = bool(registry.setting(db,"eod_key"))
                context["eod_enabled"] = registry.setting(db,"eod_enabled")=="1"
                context["logo_configured"] = bool(registry.setting(db,"logo_key"))
                context["figi_configured"] = bool(registry.setting(db,"figi_key"))
                context["reference_consent"] = registry.setting(db,"reference_consent")=="1"
                context["history_allowed"] = registry.setting(db,"history_allowed")=="1"
                context["prices_configured"] = bool(registry.setting(db,"prices_key"))
                cached = {r["isin"]: json.loads(r["candidates"]) for r in db.execute("SELECT * FROM reference_cache")}
                listings = {r["isin"]: dict(r) for r in db.execute("SELECT * FROM quote_listing")}
                context["eur_refs"] = {r["isin"]:dict(r) for r in db.execute("SELECT * FROM eur_reference")}
                context["logo_sources"] = {r["isin"]:dict(r) for r in db.execute("SELECT * FROM logo_provenance")}
                context["logo_credits"] = {r["isin"]:dict(r) for r in db.execute("SELECT * FROM logo_credit")}
                context["logo_associations"] = dict(db.execute("SELECT isin,label FROM logo_association"))
                context["logo_attempts"] = dict(db.execute("SELECT isin,status FROM logo_attempt"))
                context["registry_cached"] = set(cached)
                context["registry_rows"] = [(code, cached.get(code, []), listings.get(code, {})) for code in registry.known_codes(db)]
            context.update(groups=groups, books=books, metadata=metadata,
                sheet=sync.get(f"sheet:{owner}", ""),
                last_sync=sync.get(f"sync:{owner}"),
                active=active,
                profiles=profiles,
                rows=rows,
                total=total,
                cost=cost,
                gain=total - cost if total is not None and cost is not None else None,
                orders=db.execute(
                    "SELECT orders.* FROM orders JOIN book ON orders.book=book.id WHERE owner=? ORDER BY orders.id DESC",
                    (owner,),
                ).fetchall(),
                batches=[dict(b, count=len(json.loads(b["events"]))) for b in db.execute(
                    "SELECT * FROM batch WHERE owner=? AND state!='aperçu' ORDER BY id DESC", (owner,)
                )] if page=="activite" else [],
                movements=db.execute(
                    """SELECT m.*,h.isin,h.book FROM movement m JOIN holding h ON h.id=m.holding
                                       JOIN book b ON b.id=h.book WHERE b.owner=? ORDER BY m.id DESC""",
                    (owner,),
                ).fetchall() if selected_group or context["tab"]=="courant" else [],
                entries=broker_entries[::-1],
                book_names=book_names,
            )
            if selected_group and not selected_group["cash"]:
                from .dashboard import position_history
                position_history(selected_group,context["movements"],context["entries"])
    return templates.TemplateResponse(request, "index.html", context)
