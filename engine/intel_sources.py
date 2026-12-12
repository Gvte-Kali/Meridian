"""Provider adapters. Only fixed, documented allow-listed endpoints are fetched."""
import csv
from datetime import date
import gzip
import json
from io import BytesIO, StringIO
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import intelligence

ECB = "https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV?lastNObservations=1&format=csvdata"
MAX_RESPONSE = 65536


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def normalize_finnhub(row):
    """Normalize an authorized recommendation-trends row without a network call."""
    return {"observed_on":date.fromisoformat(row["period"]).isoformat(),"payload":intelligence.validate(
        "consensus",{"votes":{name:row[key] for name,key in (
            ("strong_buy","strongBuy"),("buy","buy"),("hold","hold"),("sell","sell"),("strong_sell","strongSell")
        )}})}


def normalize_ecb(raw):
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
            raw = stream.read(MAX_RESPONSE+1)
    if len(raw)>MAX_RESPONSE:
        raise ValueError("Invalid ECB response.")
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig")),strict=True)
    records = list(reader)
    if len(records)!=1:
        raise ValueError("Invalid ECB response.")
    record = records[0]
    day = date.fromisoformat(record["TIME_PERIOD"])
    payload = intelligence.validate("macro",{
        "title":"ECB deposit facility rate","unit":"%","value":float(record["OBS_VALUE"]),"verification":"verified",
    })
    return day,payload


def collect_ecb(conn):
    # The advisory lock plus the committed attempt limits all concurrent callers to one
    # upstream request per UTC day. Failures wait until the next UTC day.
    conn.execute("SELECT pg_advisory_xact_lock(706831033)")
    if conn.execute("""
        SELECT 1 FROM meridian.activity
        WHERE kind='intel_ecb' AND status='attempt' AND created_at>=date_trunc('day',now(),'UTC')
        LIMIT 1
    """).fetchone():
        return {"cached":True}
    conn.execute("INSERT INTO meridian.activity (kind,status,detail) VALUES ('intel_ecb','attempt','ECB')")
    conn.commit()
    try:
        request = Request(ECB,headers={"Accept":"text/csv","Accept-Encoding":"gzip","User-Agent":"Meridian/0.2"})
        with build_opener(NoRedirect()).open(request,timeout=10) as response:
            raw = response.read(MAX_RESPONSE+1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Invalid ECB response.")
        day,payload = normalize_ecb(raw)
        if day > date.today():
            raise ValueError("Invalid ECB observation period.")
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as exc:
        conn.execute("INSERT INTO meridian.activity (kind,status,detail) VALUES ('intel_ecb','error','ECB')")
        conn.commit()
        raise ValueError("The ECB source is temporarily unavailable.") from exc
    added = intelligence.add(conn,None,{"kind":"macro","source":"ECB Data Portal","url":ECB,
                                        "observed_on":day.isoformat(),"event_on":day.isoformat(),
                                        "payload":json.dumps(payload)})
    conn.execute("INSERT INTO meridian.activity (kind,status,detail) VALUES ('intel_ecb','ok','ECB')")
    return {"added":added,"period":day.isoformat()}
