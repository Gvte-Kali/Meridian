"""Issuer-reported annual figures, with optional derived ratios."""
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
import json
import re

from .composition import validate_report

STOCK = {
    "sales": "Chiffre d’affaires",
    "earnings": "Résultat net",
    "operating": "Résultat opérationnel",
    "debt": "Dette financière brute",
    "cash": "Trésorerie",
    "eps": "Bénéfice dilué par action",
    "dividend": "Dividende annuel par action",
    "shares": "Nombre d’actions en circulation",
}
ETF = {"ter":"Frais annuels TER (%)", "aum":"Encours", "dividend":"Distribution annuelle par part"}
POLICIES = ("Non renseigné","Capitalisation","Distribution","Mixte")


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS issuer_record(
        id INTEGER PRIMARY KEY, isin TEXT NOT NULL REFERENCES instrument,
        asset TEXT NOT NULL, period_end TEXT NOT NULL, published TEXT NOT NULL,
        source TEXT NOT NULL, currency TEXT NOT NULL, payload TEXT NOT NULL,
        recorded TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute("""CREATE INDEX IF NOT EXISTS issuer_latest
        ON issuer_record(isin,asset,period_end DESC,published DESC,id DESC)""")


def save(db,owner,form):
    asset = form["asset"]
    if asset not in ("ETF","Action"):
        raise ValueError("Type de titre inconnu.")
    published,source = validate_report(db,owner,form,(asset,))
    currency = form["currency"].strip().upper()
    try:
        period = date.fromisoformat(form["period_end"]).isoformat()
    except ValueError:
        raise ValueError("Date de fin de période invalide.") from None
    if period>published or not re.fullmatch("[A-Z]{3}",currency):
        raise ValueError("Vérifiez la période, la date de publication et la devise.")
    data = {}
    for key,label in (STOCK if asset=="Action" else ETF).items():
        raw = form.get(key,"").strip().replace(",",".")
        if not raw:
            continue
        if not re.fullmatch(r"-?[0-9]{1,18}(?:\.[0-9]{1,10})?",raw):
            raise ValueError(f"{label} : nombre invalide.")
        number = D(raw)
        if ((number<0 and key not in ("earnings","eps","operating"))
                or (key=="ter" and number>100)
                or (key=="shares" and (number<=0 or number!=int(number)))):
            raise ValueError(f"{label} : valeur hors limites.")
        data[key] = str(number)
    if asset=="ETF" and form.get("policy") in POLICIES[1:]:
        data["policy"] = form["policy"]
    if not data:
        raise ValueError("Renseignez au moins une donnée publiée.")
    db.execute("""INSERT INTO issuer_record(isin,asset,period_end,published,source,currency,payload)
        VALUES(?,?,?,?,?,?,?)""",(form["isin"],asset,period,published,source,currency,json.dumps(data)))


def ratios(data,price=None):
    numbers = {k:D(v) for k,v in data.items() if k!="policy"}
    result = {}
    if numbers.get("sales"):
        for key,label in (("earnings","Marge nette (%)"),("operating","Marge opérationnelle (%)")):
            if key in numbers:
                result[label] = numbers[key]*100/numbers["sales"]
    if "debt" in numbers and "cash" in numbers:
        result["Dette nette"] = numbers["debt"]-numbers["cash"]
    if price and price>0:
        if numbers.get("eps",0)>0:
            result["PER historique"] = price/numbers["eps"]
        if "shares" in numbers:
            result["Capitalisation indicative (EUR)"] = price*numbers["shares"]
        if "dividend" in numbers:
            result["Rendement du dividende (%)"] = numbers["dividend"]*100/price
    return {k:str(v.quantize(D(".01"),rounding=ROUND_HALF_UP)) for k,v in result.items()}


def history(db,detail):
    facts = detail["facts"]
    if not facts or facts["asset"] not in ("Action","ETF"):
        return []
    entries = []
    quote = detail["rows"][-1] if detail["rows"] else None
    for row in db.execute("""SELECT * FROM issuer_record WHERE isin=? AND asset=?
        ORDER BY period_end DESC,published DESC,id DESC LIMIT 20""",
        (detail["instrument"]["isin"],facts["asset"])):
        data = json.loads(row["payload"])
        labels = STOCK if row["asset"]=="Action" else {**ETF,"policy":"Politique"}
        use_price = (not entries and quote and row["currency"]=="EUR"
                     and quote["basis"]=="Brut" and quote["session"]>=row["published"])
        price = D(quote["close"]) if use_price else None
        entries.append(dict(period=row["period_end"],published=row["published"],
                            source=row["source"],currency=row["currency"],
                            reported={labels[k]:v for k,v in data.items()},
                            computed=ratios(data,price),quote_day=quote["session"] if use_price else None))
    return entries
