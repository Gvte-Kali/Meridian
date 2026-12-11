"""Transactional integration checks executed inside Meridian Engine."""
from decimal import Decimal
from pathlib import Path
import re
from uuid import uuid4

import psycopg

from engine import archive, portfolio, profile_transfer, profiles, tr_repository, workspace

suffix = uuid4().hex[:8]
with psycopg.connect() as conn:
    for label in ("Source","Other"):
        profiles.update_profile(conn,"create",{"name":label+" "+suffix})
    items = profiles.available(conn)
    source = next(p["id"] for p in items if p["name"]=="Source "+suffix)
    other = next(p["id"] for p in items if p["name"]=="Other "+suffix)
    book = profiles.create_portfolio(conn,source,{"name":"Private","kind":"CTO"})
    assert not workspace.portfolios(conn,other)["portfolios"]
    instrument = workspace.add_instrument(conn,{"source":"manual","ticker":"SIM"+suffix,"venue":"XPAR",
        "currency":"EUR","name":"Synthetic","isin":"FR0000120271","asset_type":"action","confirmed":"yes"})
    portfolio.add_operation(conn,{"portfolio":book,"instrument":instrument,"kind":"opening","day":"2025-01-02",
        "quantity":"2.500001","price":"25.125","fee":"0"})
    clone = profiles.create_portfolio(conn,source,{"name":"Virtual","kind":"DEMO","copy_portfolio":str(book)})
    assert portfolio.entries(conn,clone) == portfolio.entries(conn,book)
    assert len(workspace.consolidated(conn,[source])["rows"]) == 1
    try:
        profiles.portfolio_id(conn,other,book)
    except ValueError:
        pass
    else:
        raise AssertionError("A different profile was able to resolve this portfolio.")
    try:
        workspace.profile_report(conn,source,"closing")
    except ValueError:
        pass
    else:
        raise AssertionError("An external report should require opt-in.")
    profiles.update_profile(conn,"update",{"id":source,"name":"Source "+suffix,"report_export":"totals"})
    assert workspace.profile_report(conn,source,"closing")["portfolios"] == [
        {"id":book,"name":"Private","type":"CTO","cost":62.812525125,"value":None,"holdings_count":1,"positions":[]}
    ]
    profiles.update_profile(conn,"update",{"id":source,"name":"Source "+suffix,"report_export":"holdings"})
    assert workspace.profile_report(conn,source,"closing")["portfolios"][0]["positions"][0]["isin"] == "FR0000120271"
    sample = tr_repository.summary(conn,other)
    assert not sample["history"]
    fixture = Path("/imports/qa24/tests/fixtures/trade_republic_fr.csv").read_text()
    fixture = re.sub(r"00000000-0000-4000-8000-[0-9]{12}",lambda _: str(uuid4()),fixture)
    pea = profiles.create_portfolio(conn,source,{"name":"PEA linked","kind":"PEA"})
    alias = "Broker " + suffix
    preview = tr_repository.preview(conn,source,{"account":alias,"csv":fixture,
        "pea_portfolio":str(pea),"default_portfolio":str(book)},workspace.isin_valid)
    assert preview.get("id")
    tr_repository.commit(conn,source,preview["id"])
    assert tr_repository.summary(conn,source,alias)["event_count"] == 10
    assert not tr_repository.summary(conn,other)["history"]
    try:
        tr_repository.revert(conn,other,preview["id"])
    except ValueError:
        pass
    else:
        raise AssertionError("Another profile must not be able to revert this import.")
    another_pea = profiles.create_portfolio(conn,other,{"name":"PEA","kind":"PEA"})
    another_cto = profiles.create_portfolio(conn,other,{"name":"CTO","kind":"CTO"})
    try:
        tr_repository.preview(conn,other,{"account":"Duplicate "+suffix,"csv":fixture,
            "pea_portfolio":str(another_pea),"default_portfolio":str(another_cto)},workspace.isin_valid)
    except ValueError as exc:
        assert "already exist" in str(exc)
    else:
        raise AssertionError("Real broker operations must not duplicate under an unrelated alias.")
    document = profile_transfer.export_subset(conn,source,"profile","")
    restored = archive.decode(archive.encode(document,"synthetic-profile-password"),"synthetic-profile-password")
    try:
        profile_transfer.import_subset(conn,other,restored,"Same "+suffix,workspace.set_setting)
    except ValueError as exc:
        assert "another installation" in str(exc)
    else:
        raise AssertionError("The source installation must reject its own transfer.")
    restored["metadata"]["origin"] = "0"*64
    result = profile_transfer.import_subset(conn,other,restored,"Imported "+suffix,workspace.set_setting)
    restored_books = workspace.portfolios(conn,result["profile_id"])["portfolios"]
    assert len(restored_books) == 3
    restored_real = next(item for item in restored_books if item["kind"]=="CTO")
    assert portfolio.entries(conn,restored_real["id"])[0][0] == instrument
    assert portfolio.entries(conn,restored_real["id"])[0][2] == Decimal("2.500001")
    try:
        profile_transfer.import_subset(conn,other,restored,"Duplicate "+suffix,workspace.set_setting)
    except ValueError as exc:
        assert "already been imported" in str(exc)
    else:
        raise AssertionError("Identical transfer should be rejected.")
    conn.rollback()
print("Profile scope, virtual consolidation, encrypted profile transfer, identifier remapping and duplicate rejection.")
