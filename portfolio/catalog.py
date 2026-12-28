"""Instrument facts shared across profiles. Watch selections remain local."""

import re
from datetime import date
from . import registry

TYPES = ("", "Action", "ETF", "Fonds", "Obligation", "Autre")


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS instrument_fact(
        isin TEXT PRIMARY KEY REFERENCES instrument(isin), asset TEXT NOT NULL,
        sector TEXT, country TEXT, benchmark TEXT, pea TEXT NOT NULL,
        evidence TEXT, checked TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS market_listing(
        isin TEXT NOT NULL REFERENCES instrument(isin), mic TEXT NOT NULL,
        currency TEXT NOT NULL, symbol TEXT NOT NULL, provider TEXT,
        PRIMARY KEY(isin,mic,currency))""")
    db.execute("""CREATE TABLE IF NOT EXISTS watch_item(
        owner INTEGER NOT NULL REFERENCES profile, isin TEXT NOT NULL REFERENCES instrument(isin),
        PRIMARY KEY(owner,isin))""")


def save(db, owner, form):
    isin = form["isin"]
    if str(owner) != form["scope_profile"] or isin not in registry.known_codes(db):
        raise ValueError("Profil ou instrument indisponible.")
    db.execute("INSERT OR IGNORE INTO instrument(isin,name) VALUES(?,?)", (isin, isin))
    if form["action"] == "watch":
        if form.get("follow") == "yes":
            db.execute("INSERT OR IGNORE INTO watch_item VALUES(?,?)", (owner, isin))
        else:
            db.execute("DELETE FROM watch_item WHERE owner=? AND isin=?", (owner, isin))
        return
    if form["action"] == "market_listing":
        mic, currency, symbol = (
            form[k].strip().upper() for k in ("mic", "currency", "symbol")
        )
        if (
            not re.fullmatch("[A-Z0-9]{4}", mic)
            or not re.fullmatch("[A-Z]{3}", currency)
            or not re.fullmatch("[A-Z0-9. /_-]{1,24}", symbol)
            or len(form["provider"]) > 100
        ):
            raise ValueError("Cotation invalide.")
        db.execute(
            """INSERT INTO market_listing VALUES(?,?,?,?,?)
            ON CONFLICT(isin,mic,currency) DO UPDATE SET symbol=excluded.symbol,provider=excluded.provider""",
            (isin, mic, currency, symbol, form["provider"]),
        )
        return
    pea, checked, evidence = form["pea"], form["checked"], form["evidence"].strip()
    if (
        form["asset"] not in TYPES
        or pea not in ("Inconnu", "Oui", "Non")
        or any(len(form[k]) > 100 for k in ("sector", "country", "benchmark"))
        or len(evidence) > 300
    ):
        raise ValueError("Données de référence invalides.")
    try:
        if checked and date.fromisoformat(checked) > date.today():
            raise ValueError
        if pea != "Inconnu" and not (checked and evidence):
            raise ValueError
    except ValueError:
        raise ValueError(
            "Indiquez une source et une date de vérification passée ou du jour."
        ) from None
    db.execute(
        """INSERT INTO instrument_fact VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(isin) DO UPDATE SET asset=excluded.asset,sector=excluded.sector,
        country=excluded.country,benchmark=excluded.benchmark,pea=excluded.pea,
        evidence=excluded.evidence,checked=excluded.checked""",
        (
            isin,
            form["asset"],
            form["sector"],
            form["country"],
            form["benchmark"],
            pea,
            evidence,
            checked,
        ),
    )


def view(db, owner):
    listings = {}
    for row in db.execute("SELECT * FROM market_listing ORDER BY mic,currency"):
        listings.setdefault(row["isin"], []).append(row)
    return dict(
        types=TYPES,
        markets=listings,
        facts={r["isin"]: dict(r) for r in db.execute("SELECT * FROM instrument_fact")},
        watch=[
            r[0]
            for r in db.execute(
                "SELECT isin FROM watch_item WHERE owner=? ORDER BY isin", (owner,)
            )
        ],
    )
