"""Run inside the Engine container with a migrated database. All writes roll back."""
from datetime import date
import json
from uuid import uuid4

import psycopg

from engine import intelligence, workspace

marker = uuid4().hex[:12]
with psycopg.connect() as conn:
    instrument, = conn.execute("""
        INSERT INTO meridian.instrument (source,ticker,venue,currency,name,country,sector,asset_type)
        VALUES ('test',%s,'XPAR','EUR','Synthetic fixture','','','action') RETURNING id
    """, (marker,)).fetchone()
    second_profile, = conn.execute("INSERT INTO meridian.profile(name) VALUES (%s) RETURNING id", (marker,)).fetchone()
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
    conn.rollback()
print("PostgreSQL intelligence smoke passed (all fixture writes rolled back)")
