"""Daily unadjusted closing prices, with strict ISIN and EUR mapping."""
from datetime import datetime, timedelta, date
from decimal import Decimal
from urllib.parse import urlencode, quote
from zoneinfo import ZoneInfo
import re

PARIS = ZoneInfo("Europe/Paris")
EXCHANGES = {"XETRA":"XETR","PA":"XPAR","AS":"XAMS","BR":"XBRU","MI":"XMIL","MC":"XMAD","F":"XFRA","STU":"XSTU","MU":"XMUN","DU":"XDUS","HM":"XHAM"}
PRIORITY = tuple(EXCHANGES)


def select_listing(data, isin, preferred=""):
    if not isinstance(data,list):
        raise ValueError("Recherche EODHD invalide.")
    matches = set()
    for row in data:
        if not isinstance(row,dict) or row.get("ISIN") != isin or row.get("Currency") != "EUR":
            continue
        exchange, symbol = row.get("Exchange"),row.get("Code")
        if exchange in EXCHANGES and isinstance(symbol,str) and re.fullmatch(r"[A-Za-z0-9._-]{1,40}",symbol):
            matches.add((symbol,exchange))
    for exchange in sorted(PRIORITY,key=lambda x:(EXCHANGES[x]!=preferred, PRIORITY.index(x))):
        symbols = sorted(s for s,e in matches if e==exchange)
        if len(symbols)==1:
            return symbols[0],exchange,EXCHANGES[exchange]
    return None


def closing_price(data, today):
    if not isinstance(data,list):
        raise ValueError("Historique EODHD invalide.")
    result = []
    for row in data:
        if not isinstance(row,dict):
            continue
        try:
            session = date.fromisoformat(row["date"])
            price = Decimal(str(row["close"]))
            if today-timedelta(days=14)<=session<today and price.is_finite() and price>0:
                result.append((session,price))
        except (KeyError,ValueError,TypeError,ArithmeticError):
            continue
    if not result:
        raise ValueError("Aucune clôture récente disponible.")
    session = max(s for s,_ in result)
    prices = {p for s,p in result if s==session}
    if len(prices)!=1:
        raise ValueError("Clôtures contradictoires.")
    return str(prices.pop()),session.isoformat()


def url(path,key,**args):
    return "https://eodhd.com/api/"+path+"?"+urlencode({"api_token":key,"fmt":"json",**{("from" if k=="from_" else k):v for k,v in args.items()}})


def valid_hour(value):
    return bool(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",value))


def due(now,last,hour="07:00"):
    local = now.astimezone(PARIS)
    hour=hour if valid_hour(hour) else "07:00"
    return local.strftime("%H:%M")>=hour and last!=local.date().isoformat()
