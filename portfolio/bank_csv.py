"""Local bank statements. Never persist free text or raw identifiers."""

import csv
import hashlib
import io
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal

LIMIT = 4 * 1024 * 1024


def money(raw):
    value = raw.strip().replace("\u202f", " ").replace("\xa0", " ")
    if re.fullmatch(r"[+-]?[0-9]{1,3}( [0-9]{3})+([.,][0-9]{1,2})?", value):
        value = value.replace(" ", "")
    for group, point in ((",", "."), (".", ",")):
        if re.fullmatch(
            r"[+-]?[0-9]{1,3}("
            + re.escape(group)
            + r"[0-9]{3})+"
            + re.escape(point)
            + r"[0-9]{1,2}",
            value,
        ):
            value = value.replace(group, "")
    if not re.fullmatch(r"[+-]?[0-9]{1,15}([.,][0-9]{1,2})?", value):
        raise ValueError("montant invalide ou ambigu")
    return Decimal(value.replace(",", "."))


def day(value):
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError("date invalide")


def generic(row):
    return row["date"], money(row["montant"]), row["devise"], row.get("libellé", "")


def revolut(row):
    if row["state"].upper() != "COMPLETED":
        raise ValueError("opération Revolut non finalisée")
    if row["fee"] and money(row["fee"]):
        raise ValueError("frais Revolut non nuls, montant net à vérifier")
    return (
        row["completed date"],
        money(row["amount"]),
        row["currency"],
        row["description"],
    )


def credit_mutuel(row):
    debit, credit = row["débit"], row["crédit"]
    if bool(debit) == bool(credit):
        raise ValueError("renseigner soit le débit soit le crédit")
    amount = -abs(money(debit)) if debit else money(credit)
    if credit and amount < 0:
        raise ValueError("crédit négatif")
    return row["date"], amount, row["devise"], row["libellé"]


ADAPTERS = {
    "Revolut (expérimental)": (
        {"completed date", "amount", "currency", "description", "state", "fee"},
        revolut,
    ),
    "Crédit Mutuel (expérimental)": (
        {"date", "débit", "crédit", "devise", "libellé"},
        credit_mutuel,
    ),
    "CSV générique": ({"date", "montant", "devise"}, generic),
}


def digest(*values):
    return hashlib.sha256("\0".join(values).encode()).hexdigest()


def parse(raw, currency):
    if not raw or len(raw) > LIMIT or b"\0" in raw:
        raise ValueError("CSV vide, binaire ou supérieur à 4 Mio.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeError:
        try:
            text = raw.decode("cp1252")
        except UnicodeError:
            raise ValueError("Encodage illisible.") from None
    for delimiter in (",", ";", "\t"):
        reader = csv.reader(
            io.StringIO(text, newline=""), delimiter=delimiter, strict=True
        )
        try:
            header = [k.strip().casefold() for k in next(reader)]
        except (csv.Error, StopIteration):
            continue
        if {"transaction_id", "account_type", "asset_class", "datetime"} <= set(header):
            raise ValueError(
                "Export Trade Republic détecté. Utilisez Historique pour les comptes PEA et DEFAULT."
            )
        matches = [
            (name, fn) for name, (keys, fn) in ADAPTERS.items() if keys <= set(header)
        ]
        if matches:
            break
    else:
        raise ValueError("En-têtes non reconnus.")
    if len(matches) != 1 or len(header) != len(set(header)) or "" in header:
        raise ValueError("Colonnes ambiguës.")
    source, adapt = matches[0]
    rows, counts, seen = [], Counter(), {}
    try:
        for cells in reader:
            if not cells:
                continue
            if len(cells) != len(header) or len(rows) >= 10000:
                raise ValueError(
                    "nombre de colonnes incorrect ou limite de 10 000 opérations"
                )
            row = dict(zip(header, (s.strip() for s in cells)))
            stamp, amount, code, label = adapt(row)
            if code.upper() != currency or not amount:
                raise ValueError("devise différente ou montant nul")
            when, value = day(stamp), format(amount, ".2f")
            content = digest(when, stamp[10:], value, currency, label)
            counts[content] += 1
            ref = row.get("id")
            key = digest("id", ref) if ref else digest(content, str(counts[content]))
            if key in seen:
                raise ValueError("identifiant répété dans le fichier")
            seen[key] = content
            rows.append(
                dict(
                    uid=key,
                    fingerprint=content,
                    booked=when,
                    amount=value,
                    inferred=not ref,
                )
            )
    except (csv.Error, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "syntaxe CSV invalide"
        raise ValueError(f"Ligne {reader.line_num} — {reason}.") from None
    if not rows:
        raise ValueError("Aucune opération.")
    return source, sorted(rows, key=lambda x: x["booked"])
