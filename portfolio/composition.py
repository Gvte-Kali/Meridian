"""Reported ETF constituents. Never scale partial holdings to 100%."""
import csv
from datetime import date
from decimal import Decimal as D
from itertools import combinations
import re

from .ledger import valid_isin


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS fund_report(
        id INTEGER PRIMARY KEY, isin TEXT NOT NULL REFERENCES instrument,
        asof TEXT NOT NULL, source TEXT NOT NULL, recorded TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("CREATE INDEX IF NOT EXISTS fund_recent ON fund_report(isin,asof DESC,id DESC)")
    db.execute("""CREATE TABLE IF NOT EXISTS constituent(
        report INTEGER NOT NULL REFERENCES fund_report, isin TEXT NOT NULL,
        weight TEXT NOT NULL, country TEXT, sector TEXT, currency TEXT,
        PRIMARY KEY(report,isin))""")


def validate_report(db, owner, form, allowed):
    if str(owner)!=form["scope_profile"]:
        raise ValueError("Profil modifié.")
    record = db.execute("SELECT asset FROM instrument_fact WHERE isin=?", (form["isin"],)).fetchone()
    if not record or record[0] not in allowed:
        raise ValueError("Type de titre incompatible.")
    source = form["source"].strip()
    try:
        asof = date.fromisoformat(form["asof"])
    except ValueError:
        raise ValueError("Date invalide.") from None
    if asof > date.today() or not 1<=len(source)<=300 or not source.isprintable():
        raise ValueError("Source et date non future requises.")
    return asof.isoformat(), source


def save(db,owner,form):
    asof,source = validate_report(db,owner,form,("ETF",))
    text = form["components"]
    if len(text)>800000:
        raise ValueError("Composition trop volumineuse.")
    rows = {}
    total = D(0)
    for i,parts in enumerate(csv.reader(text.splitlines(),delimiter=";",strict=True),1):
        if not parts:
            continue
        if len(parts) not in (2,5) or i>10000:
            raise ValueError(f"Ligne {i} : 2 ou 5 colonnes, 10 000 lignes maximum.")
        code,weight,country,sector,currency = [s.strip() for s in parts+[""]*(5-len(parts))]
        code, currency = code.upper(),currency.upper()
        if not valid_isin(code) or code==form["isin"] or code in rows:
            raise ValueError(f"Ligne {i} : ISIN invalide, identique au fonds ou dupliqué.")
        if not re.fullmatch(r"[0-9]{1,3}([.,][0-9]{1,8})?",weight):
            raise ValueError(f"Ligne {i} : pourcentage invalide.")
        number = D(weight.replace(",","."))
        total += number
        if not number or total>100:
            raise ValueError(f"Ligne {i} : poids nul ou total supérieur à 100 %.")
        if (currency and not re.fullmatch("[A-Z]{3}",currency)) or max(len(country),len(sector))>80:
            raise ValueError(f"Ligne {i} : devise ou libellé invalide.")
        rows[code] = (str(number),country,sector,currency)
    if not rows:
        raise ValueError("Composition vide.")
    report = db.execute("INSERT INTO fund_report(isin,asof,source) VALUES(?,?,?)",
                        (form["isin"],asof,source)).lastrowid
    db.executemany("INSERT INTO constituent VALUES(?,?,?,?,?,?)",
                   ((report,code,*values) for code,values in rows.items()))


def latest(db,code):
    report = db.execute("""SELECT * FROM fund_report WHERE isin=?
        ORDER BY asof DESC,id DESC LIMIT 1""",(code,)).fetchone()
    if not report:
        return None
    weights = {}
    groups = {"Pays":{},"Secteur":{},"Devise des composants":{}}
    for r in db.execute("SELECT * FROM constituent WHERE report=?",(report["id"],)):
        w = D(r["weight"])
        weights[r["isin"]] = w
        for group,key in zip(groups.values(),("country","sector","currency")):
            label = r[key] or "Non renseigné"
            group[label] = group.get(label,D(0))+w
    return dict(report,coverage=sum(weights.values(),D(0)),weights=weights,groups=groups)


def overlap(db,rows):
    held = {r["isin"] for r in rows if r["quantity"] is not None and r["quantity"]>0}
    funds = [r[0] for r in db.execute("SELECT isin FROM instrument_fact WHERE asset='ETF' ORDER BY isin")
             if r[0] in held]
    reports = {code:latest(db,code) for code in funds}
    pairs = []
    for a,b in combinations((r for r in reports.values() if r),2):
        x,y = a["weights"],b["weights"]
        shared = x.keys() & y.keys()
        pairs.append(dict(first=a["isin"],second=b["isin"],count=len(shared),
                          complete=a["coverage"]==b["coverage"]==100,
                          same_day=a["asof"]==b["asof"],
                          weight=sum((min(x[k],y[k]) for k in shared),D(0))))
    return dict(funds=reports,pairs=pairs)
