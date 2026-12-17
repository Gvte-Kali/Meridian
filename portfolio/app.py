from contextlib import closing
import csv
from decimal import localcontext
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import time

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .admin import initialize, connect
from .ledger import events, now, number, positions, simulate, valid_isin
from .trade import parse

BASE = Path(__file__).parent
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
import os
app.add_middleware(SessionMiddleware,secret_key=initialize(),same_site="strict",max_age=3600,
                   https_only=os.getenv("MERIDIAN_HTTPS")=="1")
app.mount("/static",StaticFiles(directory=BASE/"static"))
templates = Jinja2Templates(directory=BASE)
pages = {"patrimoine":"Patrimoine","revente":"Revente","activite":"Activité","parametres":"Paramètres"}


def money(value):
    return f"{value:,.2f}".replace(","," ").replace(".",",")+" €" if value is not None else "—"


templates.env.filters["eur"] = money


@app.middleware("http")
async def protect(request, call_next):
    if request.method=="POST":
        size = request.headers.get("content-length","")
        if not size.isdigit() or int(size)>4*1024**2:
            return Response(status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["Content-Security-Policy"]="default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    response.headers["X-Content-Type-Options"]="nosniff"
    return response


@app.get("/api/v1/health")
def health():
    with closing(connect()) as db:
        db.execute("SELECT id FROM profile LIMIT 1")
    return {"ok":True}


def authenticate(db, session, form):
    config = dict(db.execute("SELECT key,value FROM config"))
    password = form["password"]
    if not 12 <= len(password) <= 128:
        raise ValueError("Utilisez entre 12 et 128 caractères.")
    if "setup" in config:
        if not secrets.compare_digest(config["setup"].encode(),form.get("code","").strip().encode()):
            raise ValueError("Code initial incorrect.")
        db.execute("DELETE FROM config WHERE key='setup'")
        config["salt"]=secrets.token_hex(16)
        db.execute("INSERT INTO config VALUES ('salt',?)",(config["salt"],))
    digest = hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(config["salt"]),600000).hex()
    if "password" not in config:
        db.execute("INSERT INTO config VALUES ('password',?)",(digest,))
    elif not secrets.compare_digest(config["password"],digest):
        raise ValueError("Connexion refusée.")
    session.clear()
    session.update(auth=True,csrf=secrets.token_urlsafe(),profile=1)


def write(db, session, form, owner, context):
    action = form["action"]
    if action=="login":
        authenticate(db,session,form)
        return
    if not session.get("auth"):
        raise HTTPException(403)
    if action=="logout":
        session.clear()
        return
    name = form.get("name","").strip()
    if action in ("profile","rename","book","holding") and not 1<=len(name)<=80:
        raise ValueError("Nom obligatoire, 80 caractères maximum.")
    if action=="profile":
        session["profile"]=db.execute("INSERT INTO profile(name) VALUES (?)",(name,)).lastrowid
    elif action=="switch":
        session["profile"]=int(form["profile"])
    elif action=="rename":
        db.execute("UPDATE profile SET name=? WHERE id=?",(name,owner))
    elif action=="archive":
        db.execute("UPDATE profile SET archived=1 WHERE id=? AND id<>1",(owner,))
        session["profile"]=1
    elif action=="restore":
        db.execute("UPDATE profile SET archived=0 WHERE id=?",(int(form["profile"]),))
    elif action=="book":
        if form["kind"] not in ("PEA","DEFAULT","CTO","AV","Autre"):
            raise ValueError("Type inconnu.")
        db.execute("INSERT INTO book(owner,name,kind) VALUES (?,?,?)",(owner,name,form["kind"]))
    elif action=="preview":
        data = form["file"].file.read().decode("utf-8-sig")
        parsed, issues = parse(data,valid_isin)
        if issues or not parsed or any(e["currency"]!="EUR" for e in parsed):
            raise ValueError("CSV refusé. Vérifiez le format et la devise EUR. "+str(issues[:3]))
        mapping = {}
        for kind in {e["account_type"] for e in parsed}:
            book = int(form[kind])
            if not db.execute("SELECT 1 FROM book WHERE id=? AND owner=? AND kind=?",(book,owner,kind)).fetchone():
                raise ValueError("Vérifiez les destinations.")
            mapping[kind]=book
        db.execute("DELETE FROM batch WHERE state='aperçu' AND owner=?",(owner,))
        key = db.execute("INSERT INTO batch(owner,created,state,events,pea,other) VALUES (?,?,'aperçu',?,?,?)",
                         (owner,now(),json.dumps(parsed),mapping.get("PEA"),mapping.get("DEFAULT"))).lastrowid
        context.update(preview=parsed,batch=key,added=len(events(db,owner,key))-len(events(db,owner)))
    elif action in ("confirm","undo"):
        before,after = ("aperçu","validé") if action=="confirm" else ("validé","annulé")
        if db.execute("UPDATE batch SET state=? WHERE id=? AND owner=? AND state=?",
                      (after,int(form["id"]),owner,before)).rowcount!=1:
            raise ValueError("Lot indisponible.")
        positions(db,owner)
    elif action=="cancel":
        db.execute("UPDATE orders SET state='annulé' WHERE id=? AND book IN (SELECT id FROM book WHERE owner=?)",
                   (int(form["id"]),owner))
    else:
        book = int(form["book"])
        code = form["isin"].strip().upper()
        if not valid_isin(code) or not db.execute("SELECT 1 FROM book WHERE id=? AND owner=?",(book,owner)).fetchone():
            raise ValueError("ISIN ou portefeuille invalide.")
        rows = positions(db,owner)
        if action=="holding":
            if (book,code) in rows:
                raise ValueError("Position existante dans ce portefeuille.")
            units = number(form["units"])
            db.execute("INSERT INTO holding(book,isin,name,units,cost,created) VALUES (?,?,?,?,?,?)",
                       (book,code,name,str(units),str(units*number(form["average"])),now()))
        elif (book,code) not in rows:
            raise ValueError("Position introuvable.")
        if action in ("holding","quote") and form.get("price"):
            db.execute("INSERT OR REPLACE INTO quote VALUES (?,?,?)",(code,str(number(form["price"])),now()))
        if action in ("simulate","order"):
            row = rows[book,code]
            calculation = simulate(row,form)
            if action=="order":
                db.execute("INSERT INTO orders(book,isin,units,target,state,created) VALUES (?,?,?,?,'préparé',?)",
                           (book,code,str(calculation["sold"]),str(calculation["result"].target),now()))
            else:
                context.update(calculation=calculation,selected=row)


@app.api_route("/",methods=["GET","POST"])
@app.api_route("/{page}",methods=["GET","POST"])
async def index(request:Request,page:str="patrimoine"):
    if page not in pages:
        raise HTTPException(404)
    session=request.session
    csrf=session.setdefault("csrf",secrets.token_urlsafe())
    form=await request.form(max_files=1,max_fields=24) if request.method=="POST" else {}
    context=dict(page=page,pages=pages,csrf=csrf,form=form)
    with closing(connect()) as db, localcontext() as precision:
        precision.prec=70
        owner=session.get("profile",1)
        if request.method=="POST":
            if form.get("csrf")!=csrf:
                raise HTTPException(403)
            try:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if not db.execute("SELECT 1 FROM profile WHERE id=? AND archived=0",(owner,)).fetchone():
                        raise ValueError("Profil archivé.")
                    write(db,session,form,owner,context)
                if not ("calculation" in context or "preview" in context):
                    return RedirectResponse("/"+page,303)
            except (KeyError,UnicodeError,csv.Error,sqlite3.IntegrityError):
                context["error"]="Données invalides ou doublon."
            except ValueError as exc:
                context["error"]=str(exc)
        if not session.get("auth"):
            context["setup"]=bool(db.execute("SELECT 1 FROM config WHERE key='setup'").fetchone())
        else:
            profiles=db.execute("SELECT * FROM profile").fetchall()
            active=next((p for p in profiles if p["id"]==owner and not p["archived"]),profiles[0])
            session["profile"]=owner=active["id"]
            rows=list(positions(db,owner).values())
            opened=[p for p in rows if p["quantity"]!=0]
            total=sum(p["value"] for p in opened) if opened and all("value" in p for p in opened) else None
            cost=sum(p["cost"] for p in opened) if opened and all(p["cost"] is not None for p in opened) else None
            context.update(active=active,profiles=profiles,rows=rows,total=total,cost=cost,
                gain=total-cost if total is not None and cost is not None else None,
                books=db.execute("SELECT * FROM book WHERE owner=?",(owner,)).fetchall(),
                orders=db.execute("SELECT orders.* FROM orders JOIN book ON orders.book=book.id WHERE owner=? ORDER BY orders.id DESC",(owner,)).fetchall(),
                batches=db.execute("SELECT * FROM batch WHERE owner=? AND state!='aperçu' ORDER BY id DESC",(owner,)).fetchall(),
                entries=events(db,owner)[::-1])
    return templates.TemplateResponse(request,"index.html",context)
