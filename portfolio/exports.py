"""Explicit, profile-scoped, one-way snapshots. Never send comments or payment references."""

from datetime import datetime, UTC
from . import accounts, allocation, budget, ledger, persistence, plans, wealth, journal

TABS = (
    "Positions",
    "Patrimoine",
    "Comptes",
    "Plans",
    "Instruments",
    "Statistiques",
    "Watchlist",
    "Allocations",
    "Synchronisation",
    "Budget",
    "Transactions",
)


def build(db, owner, tabs):
    if not tabs or not set(tabs) <= set(TABS):
        raise ValueError("Sélection d’onglets invalide.")
    rows = list(ledger.positions(db, owner).values())
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    result = {}

    def table(title, columns, lines):
        if title in tabs:
            result[title] = [["Profil", *columns]] + [
                [owner, *("" if x is None else str(x) for x in line)] for line in lines
            ]

    table(
        "Positions",
        ["Portefeuille", "ISIN", "Quantité", "Coût EUR", "Valeur EUR"],
        (
            (p["book"], p["isin"], p["quantity"], p["cost"], p.get("value"))
            for p in rows
        ),
    )
    if "Patrimoine" in tabs:
        table(
            "Patrimoine",
            ["Devise", "Brut", "Dettes", "Net connu", "Valeurs manquantes"],
            (
                (code, g["gross"], g["debt"], g["net"], len(g["missing"]))
                for code, g in wealth.totals(db, owner, rows).items()
                if g["observed"]
            ),
        )
    if "Comptes" in tabs:
        table(
            "Comptes",
            ["Compte manuel", "Type", "Devise", "Quote-part valorisée", "Date"],
            (
                (a["id"], a["kind"], a["currency"], a["amount"], a["latest"]["valued"])
                for a in accounts.overview(db, owner)["rows"]
                if not a["archived"]
            ),
        )
    if "Plans" in tabs:
        table(
            "Plans",
            ["Portefeuille", "ISIN", "Nature", "Fréquence", "Montant EUR", "Actif"],
            (
                (
                    r["book"],
                    r["isin"],
                    r["kind"],
                    r["frequency"],
                    r["current"]["amount"],
                    r["current"]["enabled"],
                )
                for r in plans.view(db, owner, datetime.now(UTC).date())["plans"]
            ),
        )
    codes = sorted(
        {p["isin"] for p in rows}
        | {
            r[0]
            for r in db.execute("SELECT isin FROM watch_item WHERE owner=?", (owner,))
        }
    )
    table(
        "Instruments",
        ["ISIN", "Nom", "Ticker"],
        (
            (
                code,
                *tuple(
                    db.execute(
                        "SELECT name,ticker FROM instrument WHERE isin=?", (code,)
                    ).fetchone()
                    or ("", "")
                ),
            )
            for code in codes
        ),
    )
    table(
        "Watchlist",
        ["ISIN"],
        db.execute("SELECT isin FROM watch_item WHERE owner=? ORDER BY isin", (owner,)),
    )
    table(
        "Statistiques",
        ["Portefeuille", "ISIN", "Réalisé EUR", "Latent EUR", "Frais source"],
        ((p["book"], p["isin"], p["realized"], p.get("gain"), p["fees"]) for p in rows),
    )
    if "Allocations" in tabs:
        table(
            "Allocations",
            ["ISIN", "Poids connu %", "Cible %"],
            (
                (a["isin"], a["weight"], a["target"])
                for a in allocation.view(db, owner, rows)["assets"]
            ),
        )
    table("Synchronisation", ["UTC", "Onglets"], [(stamp, ", ".join(sorted(tabs)))])
    if "Budget" in tabs:
        table(
            "Budget",
            ["Mois", "Devise", "Revenus", "Dépenses nettes", "À classer"],
            (
                (
                    g["now"]["month"],
                    g["currency"],
                    g["now"]["revenue"],
                    g["now"]["expenses"],
                    g["now"]["missing"],
                )
                for g in budget.view(db, owner, stamp[:7])["groups"]
            ),
        )
    if "Transactions" in tabs:
        table(
            "Transactions",
            ["Compte", "Date", "Montant", "Devise", "Catégorie"],
            (
                (e["account"], e["booked"], e["amount"], e["currency"], e["category"])
                for e in journal.entries(db, owner, " ORDER BY e.booked,e.id")
            ),
        )
    return result


def last(db, uid, owner):
    return persistence.get(db, uid, f"export:{owner}", {})


def ensure_private(db, uid, owner, sheet):
    import json

    for user, scope, payload in db.execute(
        "SELECT uid,scope,payload FROM user_setting WHERE scope LIKE 'export:%'"
    ):
        if (user, scope) != (uid, f"export:{owner}") and json.loads(payload).get(
            "sheet"
        ) == sheet:
            raise ValueError("Classeur déjà associé à un autre utilisateur ou profil.")


def scheduled(uid, owner, key):
    from . import admin, sheets
    from contextlib import closing

    with closing(admin.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        settings = last(db, uid, owner)
        if (
            not settings.get("scheduled")
            or not db.execute(
                """SELECT 1 FROM login_user,profile
            WHERE login_user.id=? AND enabled=1 AND access_profile IS NULL AND profile.id=? AND archived=0""",
                (uid, owner),
            ).fetchone()
        ):
            raise ValueError("Planification non autorisée.")
        ensure_private(db, uid, owner, settings["sheet"])
        data = build(db, owner, settings["tabs"])
        sheets.synchronize(key, settings["sheet"], data)
        settings["sent"] = datetime.now(UTC).isoformat(timespec="seconds")
        persistence.put(db, uid, f"export:{owner}", settings)


if __name__ == "__main__":
    import json, sys

    try:
        scheduled(
            int(sys.argv[1]), int(sys.argv[2]), json.loads(sys.stdin.buffer.read(16384))
        )
    except Exception:
        sys.exit("Envoi non réalisé. Vérifiez le compte, les droits et les onglets.")
