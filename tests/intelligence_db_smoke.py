"""Run inside the Engine container with a migrated database. All writes roll back."""
import csv
from datetime import date
from io import StringIO
import json
from uuid import uuid4

import psycopg

from engine import intelligence, profiles, trade_republic, tr_repository, workspace

marker = uuid4().hex[:12]
with psycopg.connect() as conn:
    instrument, = conn.execute("""
        INSERT INTO meridian.instrument (source,ticker,venue,currency,name,country,sector,asset_type)
        VALUES ('test',%s,'XPAR','EUR','Synthetic fixture','','','action') RETURNING id
    """, (marker,)).fetchone()
    second_profile, = conn.execute("INSERT INTO meridian.profile(name) VALUES (%s) RETURNING id", (marker,)).fetchone()
    workspace.mutate(conn, "intel-fee", {"profile": str(second_profile), "fee": "1.25"})
    profiles.update_profile(conn, "update", {"id": second_profile, "name": marker + "-updated"})
    fee = conn.execute("SELECT settings->>'intel_exit_fee' FROM meridian.profile WHERE id=%s", (second_profile,)).fetchone()[0]
    assert fee == "1.25"
    datum = {"kind": "news", "observed_on": date.today().isoformat(), "source": "Synthetic",
             "url": "https://example.test/one",
             "payload": json.dumps({"title": "Synthetic observation", "event_key": marker,
                                    "verification": "verified", "severity": "critical"})}
    assert intelligence.add(conn, instrument, datum)
    assert not intelligence.add(conn, instrument, datum | {"url": "https://example.test/syndicated"})
    detail = workspace.intelligence_detail(conn, instrument, second_profile)
    decision = detail["intel"]["decision"]
    assert decision["signal"] == "insufficient"
    assert decision["vigilance"] == "critical"
    assert decision["risks"][0]["observation_id"]
    assert intelligence.checkpoint(conn, instrument, second_profile, decision)
    assert not intelligence.checkpoint(conn, instrument, second_profile, decision)
    assert len(intelligence.timeline(conn, instrument, second_profile)) == 1
    assert not intelligence.timeline(conn, instrument, 1)
    assert intelligence.checkpoint(conn, instrument, second_profile, decision | {"price": 100})
    assert not intelligence.checkpoint(conn, instrument, second_profile, decision | {"price": 103})
    assert intelligence.checkpoint(conn, instrument, second_profile, decision | {"price": 106})
    assert intelligence.timeline(conn, instrument, second_profile)[0]["decision"]["changes"] == ["price"]

    research = workspace.view(conn, "research", {"id": [str(instrument)], "profile": [str(second_profile)]})
    assert "Synthetic observation" not in json.dumps(research)
    assert "critical" not in json.dumps(research)
    prefix = "FR" + uuid4().hex[:9].upper()
    isin = next(prefix + str(n) for n in range(10) if workspace.isin_valid(prefix + str(n)))
    conn.execute("UPDATE meridian.instrument SET isin=%s WHERE id=%s", (isin, instrument))
    exported = StringIO()
    writer = csv.DictWriter(exported, trade_republic.HEADERS)
    writer.writeheader()
    today = date.today().isoformat()
    writer.writerow({"datetime": today + "T09:00:00Z", "date": today, "account_type": "PEA",
                     "category": "TRADING", "type": "BUY", "asset_class": "STOCK", "name": "Synthetic",
                     "symbol": isin, "shares": "2.5", "price": "10", "amount": "-26", "fee": "-1",
                     "currency": "EUR", "transaction_id": str(uuid4())})
    pea = profiles.create_portfolio(conn,second_profile,{"name":"Synthetic PEA","kind":"PEA"})
    preview = tr_repository.preview(conn,second_profile,{"account":marker,"csv":exported.getvalue(),
                                                          "pea_portfolio": str(pea)},workspace.isin_valid)
    tr_repository.commit(conn,second_profile,preview["id"])
    held = workspace.intelligence_detail(conn,instrument,second_profile)["intel"]["decision"]["position"]
    assert held["held"] and held["units"] == "2.5"
    assert held["break_even"] == 10.9
    assert not workspace.intelligence_detail(conn,instrument,1)["intel"]["decision"]["position"]["held"]

    conn.rollback()
print("PostgreSQL intelligence smoke passed (all fixture writes rolled back)")
