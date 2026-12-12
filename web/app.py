"""Render Meridian from the container-side Engine API."""
import base64
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import csv
import hmac
from io import StringIO
import json
import os
from pathlib import Path
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import ProxyHandler, Request as APIRequest, build_opener

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from jinja2 import pass_context
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .i18n import DEFAULT_LANGUAGE, LABELS, LANGUAGES, browser_error, translate

ROOT = Path(__file__).parent
PAGES = {
    "dashboard": "Tableau de bord", "watchlist": "Watchlist", "portfolios": "Portefeuilles",
    "trade-republic": "Trade Republic", "compare": "Comparateur", "providers": "Fournisseurs", "automation": "Automatisation",
    "reports": "Rapports", "system": "Système", "backup": "Sauvegarde",
    "profitability": "Calculateur de rentabilité", "profiles": "Profils financiers",
    "stock-intelligence":"Veille instruments","intelligence-feed":"Sources et événements","intelligence-alerts":"Alertes",
}
FILES_LIMIT = 4 * 1024**2
ARCHIVE_LIMIT = 8 * 1024**2
FORM_LIMIT = ARCHIVE_LIMIT + 64 * 1024
ACTIONS = {
    "instruments": "watchlist", "toggle": "watchlist", "remove": "watchlist",
    "import": "watchlist", "portfolio": "portfolios", "operation": "portfolios", "opening-position": "portfolios", "portfolio-import": "portfolios",
    "providers": "providers", "collect": "providers", "logout": "login",
    "tr-preview": "trade-republic", "tr-commit": "trade-republic", "tr-revert": "trade-republic",
    "profile": "profiles", "profile-archive": "profiles", "profile-preview": "profiles",
    "profile-import": "profiles", "portfolio-settings": "portfolios", "profitability": "profitability",
    "pricing-version": "profitability", "watch-personal": "watchlist",
    "intel-observation":"instrument","intel-refresh":"instrument","intel-fee":"intelligence-alerts",
    "intel-seen":"intelligence-alerts","intel-macro":"intelligence-feed",
    "model": "instrument", "report": "reports", "n8n": "automation", "workflow": "automation",
}
TITLES = {**PAGES, "instrument": "Fiche instrument", "setup": "Premier démarrage",
          "login": "Connexion", "demo": "Démonstration", "restore": "Restaurer Meridian"}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")
secure = os.environ.get("WEB_SECURE_COOKIE", "false") == "true"
session_cookie = "__Host-meridian_session" if secure else "meridian_session"
csrf_cookie = "__Host-meridian_csrf" if secure else "meridian_csrf"

profile_cookie = "__Host-meridian_profile" if secure else "meridian_profile"
language_cookie = "__Host-meridian_language" if secure else "meridian_language"


def language_for(request):
    stored = getattr(request.state, "site_status", {}).get("language")
    if stored in LANGUAGES:
        return stored
    value = request.cookies.get(language_cookie)
    return value if value in LANGUAGES else DEFAULT_LANGUAGE


def localized_error(request, message, status):
    return PlainTextResponse(browser_error(language_for(request), message), status)


@pass_context
def percentage(context, value):
    if not isinstance(value, (int, float)):
        return "—"
    result = f"{100 * value:+.2f}"
    return result.replace(".", ",") + " %" if context["language"] == "fr" else result + "%"


@pass_context
def formatted_number(context, value):
    if not isinstance(value, (int, float)):
        return "—"
    result = f"{value:,.2f}"
    return result.replace(",", " ").replace(".", ",") if context["language"] == "fr" else result


@pass_context
def decimal_text(context, value, places=2):
    if value is None:
        return "—"
    try:
        with localcontext() as ctx:
            ctx.prec = 70
            number = Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
            display = f"{number:,.{places}f}"
    except InvalidOperation:
        return "—"
    return display.replace(",", " ").replace(".", ",") if context["language"] == "fr" else display


templates.env.filters.update(pct=percentage, num=formatted_number, decimal_text=decimal_text)


class EngineError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def engine(path, token="", data=None):
    base = os.environ.get("ENGINE_URL", "http://engine:8765")
    headers = {
        "Authorization": "Bearer " + os.environ.get("WEB_ENGINE_TOKEN", ""),
        "X-Meridian-Session": token,
        "Content-Type": "application/json",
    }
    request = APIRequest(base + "/v1/web/" + path, headers=headers,
                         data=json.dumps(data).encode() if data is not None else None)
    try:
        # Fixed, operator-configured internal URL. The client never supplies it.
        with build_opener(ProxyHandler({})).open(request, timeout=25) as response:
            return json.load(response)
    except HTTPError as exc:
        try:
            error = json.load(exc).get("error") or "Requête refusée."
        except (ValueError, AttributeError):
            error = "Le moteur a refusé la requête."
        raise EngineError(exc.code, error) from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise EngineError(503, "Meridian Engine est momentanément indisponible.") from exc


@app.middleware("http")
async def protections(request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 8 or int(size) > FORM_LIMIT:
            return localized_error(request, "Taille de formulaire refusée.", 413)
    if request.url.path != "/healthz" and not request.url.path.startswith("/static/"):
        try:
            request.state.site_status = await run_in_threadpool(engine, "status")
        except EngineError as exc:
            request.state.site_status_error = exc
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    if "Content-Language" not in response.headers:
        response.headers["Content-Language"] = language_for(request)
    if secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def profile_for(request):
    value = request.cookies.get(profile_cookie, "")
    return value if len(value) <= 18 and value.isascii() and value.isdecimal() and not value.startswith("0") else ""


def with_scope(request, path):
    scope = profile_for(request)
    return path + ("&" if "?" in path else "?") + urlencode({"profile":scope}) if scope else path


def browser_context(request, page, data=None, message=None, status=200):
    csrf = request.cookies.get(csrf_cookie)
    if not csrf or len(csrf) != 43:
        csrf = secrets.token_urlsafe(32)
    language = language_for(request)

    def t(message):
        return translate(language, message)

    profile_context = {}
    if page in PAGES or page in ("instrument","demo"):
        token = request.cookies.get(session_cookie)
        if token:
            try:
                profile_context = engine(with_scope(request,"profiles"),token)
            except EngineError:
                pass
    response = templates.TemplateResponse(request, "layout.html", {
        "page": page, "title": t(TITLES[page]),
        "nav": {route: t(label) for route, label in PAGES.items()}, "csrf": csrf,
        "language": language, "languages": LANGUAGES, "t": t,
        "show_setup_language": getattr(request.state, "site_status", {}).get("configured") is False,
        "localized_label": lambda value: t(LABELS.get(value, value)),
        "error_text": lambda value: browser_error(language, value),
        "data": data or {}, "profile_context": profile_context,
        "message": (browser_error(language, message) if status >= 400 else t(message)) if message else None,
        "today": date.today().isoformat(),
        "n8n_url": os.environ.get("WEB_N8N_URL", "http://localhost:5678"),
    }, status_code=status)
    response.set_cookie(csrf_cookie, csrf, secure=secure, httponly=True, samesite="strict", max_age=43200)
    return response


def site_status(request):
    error = getattr(request.state, "site_status_error", None)
    if error is not None:
        raise error
    return request.state.site_status


def login_or_setup(request):
    return "login" if site_status(request)["configured"] else "setup"


def current_session(request):
    token = request.cookies.get(session_cookie, "")
    if not token:
        return None
    try:
        engine("session", token)
        return token
    except EngineError as exc:
        if exc.status == 401:
            return None
        raise


def redirect(page):
    return RedirectResponse("/" + page, status_code=303)


@app.get("/restore")
def restore_view(request: Request):
    try:
        if login_or_setup(request) != "setup":
            return redirect("login")
        return browser_context(request,"restore")
    except EngineError as exc:
        return browser_context(request,"restore",message=str(exc),status=exc.status)


@app.post("/restore")
async def restore_submit(request: Request):
    try:
        data = await form_data(request)
        action = "restore-apply" if data.get("intent") == "apply" else "restore-preview"
        result = await run_in_threadpool(engine,action,"",data)
        if action == "restore-apply":
            return redirect("login")
        return browser_context(request,"restore",data=result)
    except EngineError as exc:
        return browser_context(request,"restore",message=str(exc),status=exc.status)


@app.post("/backup")
async def backup_export(request: Request):
    try:
        token = await run_in_threadpool(current_session,request)
        if not token:
            return redirect("login")
        data = await form_data(request)
        result = await run_in_threadpool(engine,"archive-export",token,data)
        return Response(base64.b64decode(result["archive"]), media_type="application/octet-stream", headers={
            "Content-Disposition": f'attachment; filename="meridian-{date.today()}.meridian"',
        })
    except EngineError as exc:
        return browser_context(request,"backup",message=str(exc),status=exc.status)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return redirect("dashboard")


@app.get("/setup")
@app.get("/login")
def login_view(request: Request):
    try:
        if current_session(request):
            return redirect("dashboard")
        page = login_or_setup(request)
    except EngineError as exc:
        return browser_context(request, "login", message=str(exc), status=exc.status)
    return browser_context(request, page)


async def form_data(request):
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc.casefold() != request.headers.get("host", "").casefold():
        raise EngineError(403, "Origine de formulaire refusée.")
    form = await request.form(max_files=1, max_fields=70, max_part_size=65536)
    csrf = form.get("csrf", "")
    expected = request.cookies.get(csrf_cookie, "")
    if not isinstance(csrf, str) or not expected or not hmac.compare_digest(csrf.encode(), expected.encode()):
        await form.close()
        raise EngineError(403, "Formulaire expiré. Rechargez la page.")
    values = {key: value for key, value in form.items() if isinstance(value, str) and key != "csrf"}
    try:
        if request.url.path in ("/restore","/action/profile-preview","/action/profile-import"):
            upload = form.get("file")
            if upload is None or isinstance(upload,str):
                raise EngineError(422,"Sélectionnez une archive Meridian.")
            raw = await upload.read(ARCHIVE_LIMIT+1)
            if len(raw) > ARCHIVE_LIMIT:
                raise EngineError(413,"Archive limitée à 8 Mio.")
            values["archive"] = base64.b64encode(raw).decode()
        if request.url.path in ("/action/import", "/action/portfolio-import", "/action/tr-preview"):
            upload = form.get("file")
            if upload is None or isinstance(upload, str):
                raise EngineError(422, "Sélectionnez un fichier CSV.")
            raw = await upload.read(FILES_LIMIT + 1)
            if len(raw) > FILES_LIMIT:
                raise EngineError(413, "Le fichier est limité à 4 Mio.")
            try:
                values["csv"] = raw.decode("utf-8-sig")
            except UnicodeError as exc:
                raise EngineError(422, "Le fichier CSV doit être encodé en UTF-8.") from exc
        return values
    finally:
        await form.close()


@app.exception_handler(HTTPException)
async def http_problem(request, exc):
    messages = {404: "Page inconnue.", 405: "Action inconnue.", 400: "Formulaire invalide."}
    return localized_error(request, messages.get(exc.status_code, "Requête refusée."), exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return localized_error(request, "Données invalides.", 422)


@app.post("/profile-selection")
async def choose_profile(request: Request):
    try:
        form = await form_data(request)
        token = await run_in_threadpool(current_session,request)
        if not token:
            return redirect("login")
        catalog = await run_in_threadpool(engine,"profiles",token)
        profile = form.get("profile")
        if profile not in {str(item["id"]) for item in catalog["profiles"] if not item["archived"]}:
            return localized_error(request,"The financial profile is unavailable.",422)
        destination = form.get("return_to")
        response = redirect(destination if destination in PAGES else "portfolios")
        response.set_cookie(profile_cookie,profile,secure=secure,httponly=True,samesite="strict",max_age=365*86400)
        return response
    except EngineError as exc:
        return localized_error(request,exc,exc.status)


@app.post("/language")
async def select_language(request: Request):
    try:
        form = await form_data(request)
    except EngineError as exc:
        return localized_error(request, exc, exc.status)
    language = form.get("language")
    if language not in LANGUAGES:
        return localized_error(request, "Langue non prise en charge.", 422)
    destination = form.get("return_to")
    if destination not in {"system", "login", "setup", "restore"}:
        destination = "system"
    try:
        if site_status(request)["configured"]:
            token = await run_in_threadpool(current_session, request)
            if not token:
                return redirect("login")
            await run_in_threadpool(engine, "language", token, {"language": language})
            response = redirect("system?saved=1")
            response.delete_cookie(language_cookie, secure=secure, httponly=True, samesite="strict")
        else:
            response = redirect(destination)
            response.set_cookie(language_cookie, language, secure=secure, httponly=True,
                                samesite="strict", max_age=365 * 86400)
    except EngineError as exc:
        return localized_error(request, exc, exc.status)
    response.headers["Content-Language"] = language
    return response


@app.post("/setup")
@app.post("/login")
async def login_submit(request: Request):
    page = request.url.path[1:]
    try:
        data = await form_data(request)
        if page == "setup":
            data["language"] = language_for(request)
        elif request.cookies.get(language_cookie) in LANGUAGES:
            data["language"] = request.cookies.get(language_cookie)
        result = await run_in_threadpool(engine, page, "", data)
    except EngineError as exc:
        return browser_context(request, page, message=str(exc), status=exc.status)
    response = redirect("dashboard" if page == "login" else "login")
    if page == "login":
        response.set_cookie(session_cookie, result["token"], secure=secure, httponly=True,
                            samesite="strict", max_age=43200)
        response.delete_cookie(csrf_cookie, secure=secure, httponly=True, samesite="strict")
    return response


def n8n_online():
    url = os.environ.get("N8N_INTERNAL_URL", "http://meridian-n8n:5678") + "/healthz/readiness"
    try:
        with build_opener(ProxyHandler({})).open(url, timeout=2) as response:
            return response.status == 200
    except (URLError, TimeoutError):
        return False


def page_data(request, page, token):
    if page == "watchlist":
        path = with_scope(request,"personal-watchlist") if request.query_params.get("personal") == "1" else "watchlist"
        response = engine(path, token)
        response["personal"] = path.startswith("personal-watchlist")
        isin = request.query_params.get("isin", "")
        if len(isin) == 12 and isin.isascii() and isin.isalnum():
            response["prefill_isin"] = isin
        return response
    if page == "trade-republic":
        account = request.query_params.get("account", "")
        return engine(with_scope(request,"trade-republic?" + urlencode({"account": account})), token)
    if page in ("profiles","portfolios","profitability"):
        keys = {"profiles":("include","include_portfolio"), "portfolios":("portfolio",),
                "profitability":("portfolio","instrument","simulation","broker","bucket","isin")}[page]
        params = [(key,value) for key in keys for value in request.query_params.getlist(key)]
        path = page + ("?" + urlencode(params) if params else "")
        return engine(with_scope(request,path),token)
    if page == "instrument":
        return engine(with_scope(request,"instrument?" + urlencode({"id":request.query_params.get("id","")})),token)
    if page in ("stock-intelligence","intelligence-feed","intelligence-alerts"):
        fields = {"stock-intelligence":("sector","subset","signal","mode","sort","p"),
                  "intelligence-feed":("kind","instrument"),"intelligence-alerts":()}[page]
        params = [(key,request.query_params[key]) for key in fields if key in request.query_params]
        return engine(with_scope(request,page+("?" + urlencode(params) if params else "")),token)
    if page == "compare":
        selected = request.query_params.getlist("id")
        catalog = engine("watchlist", token)
        compared = engine("compare?" + urlencode([("id", key) for key in selected]), token) if selected else {}
        return {"catalog": catalog["instruments"], "compared": compared.get("instruments", []), "selected": selected}
    if page == "automation":
        workflow = request.query_params.get("workflow")
        query = "?" + urlencode({"workflow": workflow}) if workflow else ""
        result = engine("automation" + query, token)
        return {"online": n8n_online(), **result}
    if page == "system":
        return {"version": "0.2.0", "engine": True, "online": n8n_online()}
    if page == "demo":
        return json.loads((ROOT / "demo.json").read_text())
    if page == "backup":
        return {}
    if page in PAGES:
        result = engine(with_scope(request,page) if page == "dashboard" else page, token)
        if page == "dashboard":
            latest = max((i for i in result["instruments"] if i["active"] and i["as_of"]),
                         key=lambda i: i["as_of"], default=None)
            if latest:
                result["featured"] = engine(with_scope(request,f"instrument?id={latest['id']}"), token)
        return result
    raise EngineError(404, "Page inconnue.")


@app.get("/export/portfolio")
def export_portfolio(request: Request, id: int):
    try:
        token = current_session(request)
        if not token:
            return redirect("login")
        portfolio = next((p for p in engine(with_scope(request,"portfolios"), token)["portfolios"] if p["id"] == id), None)
        if not portfolio:
            raise EngineError(404, "Portefeuille introuvable.")
        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["date", "source", "ticker", "venue", "currency", "operation", "quantite", "prix", "frais", "eur_par_devise"])
        for day, source, ticker, venue, currency, side, quantity, price, fee, fx in portfolio["operations"]:
            # Prevent spreadsheet formula interpretation.
            ticker = "'" + ticker if ticker.startswith(("=", "+", "-", "@")) else ticker
            writer.writerow([day, source, ticker, venue, currency, side, quantity, price, fee, fx])
        return Response(buffer.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="meridian-portefeuille-{id}.csv"'
        })
    except EngineError as exc:
        return localized_error(request, exc, exc.status)


@app.get("/export/research")
def export_research(request: Request, id: int, format: str = "json", private: str = ""):
    try:
        token = current_session(request)
        if not token:
            return redirect("login")
        if format not in ("json","md"):
            return localized_error(request,"Données invalides.",422)
        query = urlencode({"id":id,"format":format,"private":private,"lang":language_for(request)})
        data = engine(with_scope(request,"research?"+query),token)
        headers = {"Content-Disposition":f'attachment; filename="meridian-research-{id}.{format}"'}
        if format=="md":
            return Response(data["markdown"],media_type="text/markdown",headers=headers)
        return JSONResponse(data,headers=headers)
    except EngineError as exc:
        return localized_error(request,exc,exc.status)


@app.get("/export/profile")
def export_profile(request: Request):
    try:
        token = current_session(request)
        if not token:
            return redirect("login")
        report = engine(with_scope(request,"profile-report"),token)
        csv_data = StringIO()
        writer = csv.writer(csv_data)
        columns = ("isin","ticker","venue","currency","as_of","units","cost","market_value","gain")
        writer.writerow(("profile_id","portfolio_id",*columns))
        for book in report["portfolios"]:
            for item in book["positions"]:
                values = [item[key] for key in columns]
                # Identifiers that are legal in provider symbols can also be interpreted as formulas.
                values[1] = "'" + values[1] if values[1].startswith(("=", "+", "-", "@")) else values[1]
                writer.writerow((report["profile_id"],book["id"],*values))
        return Response(csv_data.getvalue(),media_type="text/csv",headers={
            "Content-Disposition": f'attachment; filename="meridian-profile-{report["profile_id"]}.csv"'
        })
    except EngineError as exc:
        return localized_error(request,exc,exc.status)


@app.get("/export/reports")
def export_reports(request: Request):
    try:
        token = current_session(request)
        if not token:
            return redirect("login")
        return JSONResponse(engine("reports", token), headers={
            "Content-Disposition": 'attachment; filename="meridian-rapports.json"'
        })
    except EngineError as exc:
        return localized_error(request, exc, exc.status)


@app.get("/{page}")
def render_page(request: Request, page: str):
    if page not in {*PAGES, "instrument", "demo"}:
        return localized_error(request, "Page inconnue.", 404)
    try:
        token = current_session(request)
        if not token:
            return redirect("login")
        return browser_context(request, page, page_data(request, page, token),
                               "Enregistrement effectué." if request.query_params.get("saved") == "1" else None)
    except EngineError as exc:
        if exc.status == 401:
            return redirect("login")
        return browser_context(request, page, message=str(exc), status=exc.status)


@app.post("/action/{action}")
async def process_action(request: Request, action: str):
    if action not in ACTIONS:
        return localized_error(request, "Action inconnue.", 404)
    page = ACTIONS[action]
    if action == "intel-observation" and request.query_params.get("global")=="yes":
        page = "intelligence-feed"
    try:
        token = await run_in_threadpool(current_session, request)
    except EngineError as exc:
        return browser_context(request, page, message=str(exc), status=exc.status)
    if not token:
        return redirect("login")
    data = {}
    try:
        data = await form_data(request)
        if profile_for(request):
            data["profile"] = profile_for(request)
        else:
            data.pop("profile",None)
        result = await run_in_threadpool(engine, action, token, data)
        if action == "profile-archive":
            return Response(base64.b64decode(result["archive"]),media_type="application/octet-stream",headers={
                "Content-Disposition": f'attachment; filename="meridian-{data["group"]}-{date.today()}.meridian"'
            })
        if action == "profile-preview":
            page_state = await run_in_threadpool(page_data,request,page,token)
            return browser_context(request,page,{**page_state,"transfer_preview":result})
        if action == "profitability":
            page_state = await run_in_threadpool(page_data, request, page, token)
            return browser_context(request,page,{**page_state,"inputs":data,"outcome":result},
                                   "Enregistrement effectué." if data.get("save") == "yes" else None)
        if action == "tr-preview":
            page_state = await run_in_threadpool(page_data, request, page, token)
            return browser_context(request, page, {**page_state, "preview": result})
    except EngineError as exc:
        if exc.status == 401:
            return redirect("login")
        context = {}
        if page == "instrument" and data.get("id", "").isdigit():
            context = await run_in_threadpool(engine, with_scope(request,"instrument?id=" + data["id"]), token)
        elif page != "login" and page != "instrument":
            try:
                context = await run_in_threadpool(page_data, request, page, token)
            except EngineError:
                pass
        if action == "profitability":
            context["inputs"] = data
        return browser_context(request, page, context, str(exc), exc.status)
    if action == "logout":
        response = redirect("login")
        response.delete_cookie(session_cookie, secure=secure, httponly=True, samesite="strict")
        return response
    if action == "profile" and data.get("intent") in ("archive","delete") and data.get("id") == profile_for(request):
        response = redirect("profiles?saved=1")
        response.delete_cookie(profile_cookie,secure=secure,httponly=True,samesite="strict")
        return response
    if page == "instrument":
        return redirect("instrument?" + urlencode({"id":data["id"],"saved":1,"tab":"deep" if action in ("intel-observation","model") else "express"}))
    return redirect(page + "?saved=1")
