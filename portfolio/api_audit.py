"""Bounded local API diagnostics. Never persist URLs, headers, bodies or secrets."""
from contextlib import closing
from datetime import datetime, UTC
from time import monotonic
from urllib.parse import urlsplit
from urllib.error import HTTPError
import logging
from .admin import connect

HOSTS={"api.openfigi.com":"OpenFIGI","api.twelvedata.com":"Twelve Data","eodhd.com":"EODHD","api.logo.dev":"Logo.dev","img.logo.dev":"Logo.dev"}

def classify(url):
    p=urlsplit(url)
    provider=HOSTS.get(p.hostname)
    path=p.path
    operation=("Identification" if provider=="OpenFIGI" else "Cours" if provider=="Twelve Data" else
               "Recherche instrument" if provider=="EODHD" and path.startswith("/api/search/") else
               "Clôture" if provider=="EODHD" else "Téléchargement image" if p.hostname=="img.logo.dev" else "Recherche logo")
    return provider,operation

def record(db,provider,operation,status,detail,elapsed):
    db.execute("INSERT INTO api_log(provider,at,operation,status,detail,ms) VALUES (?,?,?,?,?,?)",
               (provider,datetime.now(UTC).isoformat(timespec="seconds"),operation,status,detail,elapsed))
    db.execute("DELETE FROM api_log WHERE provider=? AND id NOT IN (SELECT id FROM api_log WHERE provider=? ORDER BY id DESC LIMIT 10)",(provider,provider))

def finish(provider,operation,status,detail,started):
    if not provider:
        return
    try:
        with closing(connect()) as db,db:
            record(db,provider,operation,status,detail,round((monotonic()-started)*1000))
    except Exception:
        logging.getLogger("uvicorn.error").warning("Journal API local indisponible")

def error_detail(exc):
    if isinstance(exc,HTTPError):
        return "HTTP "+str(exc.code)
    return type(exc).__name__

def open_logged(client,request,timeout):
    """Log the complete read of each Logo.dev HTTP response, including failures."""
    from contextlib import contextmanager
    @contextmanager
    def run():
        provider,operation=classify(request.full_url)
        started=monotonic()
        try:
            with client.open(request,timeout=timeout) as response:
                yield response
        except Exception as exc:
            finish(provider,operation,"error",error_detail(exc),started)
            raise
        else:
            finish(provider,operation,"ok","HTTP "+str(response.status),started)
    return run()

def overview(db,provider):
    rows=[dict(x) for x in db.execute("SELECT * FROM api_log WHERE provider=? ORDER BY id DESC",(provider,))]
    return dict(rows=rows,errors=sum(x["status"]=="error" for x in rows))
