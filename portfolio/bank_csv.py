"""Local bank statements. Store bounded transaction labels locally; hash raw identifiers."""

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
    if row["state"].upper() not in ("COMPLETED", "TERMINÉ", "TERMINÉE", "TERMINÉES", "TERMINÉS", "EFFECTUÉ", "EFFECTUÉE"):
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


def excel_csv(raw):
    from zipfile import BadZipFile
    from defusedxml.common import DefusedXmlException
    try:
        return _read_excel(raw)
    except (BadZipFile, SyntaxError, DefusedXmlException, KeyError, IndexError,
            TypeError, OSError, OverflowError, EOFError) as exc:
        raise ValueError("Classeur XLSX illisible.") from exc


def _read_excel(raw):
    """Convert a single visible Crédit Mutuel transaction sheet to canonical CSV."""
    from zipfile import ZipFile, BadZipFile
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(x.file_size for x in entries) > 32 * 1024 * 1024:
                raise ValueError("Classeur Excel trop volumineux après décompression.")
            if len({x.filename for x in entries}) != len(entries) or any(
                x.flag_bits & 1 or x.compress_type not in (0, 8)
                or x.filename.lower().endswith("vbaproject.bin") for x in entries
            ):
                raise ValueError("Classeur ambigu, protégé ou avec macros.")
        book = load_workbook(io.BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, InvalidFileException, OSError, KeyError) as exc:
        raise ValueError("Classeur XLSX illisible.") from exc
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "débit", "crédit", "devise", "libellé"])
    found = 0
    count = 0
    try:
        for sheet in book:
            if sheet.sheet_state != "visible":
                continue
            if (sheet.max_row or 0) > 20000 or (sheet.max_column or 0) > 100:
                raise ValueError("Dimensions Excel excessives.")
            header = None
            for index, cells in enumerate(sheet.iter_rows(values_only=True),1):
                if index > 20000 or len(cells)>100:
                    raise ValueError("Dimensions Excel excessives.")
                if header is None:
                    keys = [str(x or "").strip().casefold() for x in cells]
                    keys = ["dev" if k=="devise" else k for k in keys]
                    if {"date", "débit", "crédit", "libellé", "dev"} <= set(keys):
                        if any(keys.count(k)!=1 for k in ("date","débit","crédit","libellé","dev")):
                            raise ValueError("Colonnes Excel ambiguës.")
                        header = {k: keys.index(k) for k in ("date","débit","crédit","libellé","dev")}
                        found += 1
                        if found > 1:
                            raise ValueError("Plusieurs comptes dans ce classeur : importez un compte à la fois.")
                    continue
                for key, column in header.items():
                    value = cells[column]
                    if isinstance(value, str) and value.startswith("="):
                        raise ValueError(f"Formule Excel non prise en charge : ligne {index}, colonne {key}.")
                stamp = cells[header["date"]]
                if stamp is None and any(cells[header[k]] is not None for k in ("débit","crédit")):
                    raise ValueError("Montant Excel sans date.")
                if stamp is None or stamp == "Liste de vos comptes":
                    continue
                if isinstance(stamp, datetime):
                    stamp = stamp.date().isoformat()
                else:
                    stamp = str(stamp).strip()
                    day(stamp)
                def cell(key):
                    v = cells[header[key]]
                    return "" if v is None else str(v)
                writer.writerow([stamp, cell("débit"), cell("crédit"), cell("dev"), cell("libellé")])
                count += 1
                if count > 10000:
                    raise ValueError("Limite de 10 000 opérations.")
    finally:
        book.close()
    if not found or not count:
        raise ValueError("Aucune feuille d’opérations Crédit Mutuel reconnue.")
    return output.getvalue().encode("utf-8")


def parse(raw, currency):
    if raw.startswith(b"PK"):
        if len(raw) > LIMIT:
            raise ValueError("Classeur supérieur à 4 Mio.")
        source, rows = parse(excel_csv(raw), currency)
        return "Crédit Mutuel XLSX", rows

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
            aliases = {
                "date de fin": "completed date", "date de réalisation": "completed date",
                "date d’achèvement": "completed date", "date d'achèvement": "completed date",
                "montant": "amount", "devise": "currency", "description": "description",
                "état": "state", "statut": "state", "frais": "fee",
            }
            if "débit" in header and "crédit" in header:
                header = ["devise" if k=="dev" else k for k in header]
            if ("état" in header or "statut" in header) and "frais" in header:
                header = [aliases.get(k, k) for k in header]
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
        for number, cells in enumerate(reader, 1):
            if not cells:
                continue
            if len(cells) != len(header) or number > 10000:
                raise ValueError(
                    "nombre de colonnes incorrect ou limite de 10 000 opérations"
                )
            row = dict(zip(header, (s.strip() for s in cells)))
            if adapt is revolut and row["state"].upper() in ("PENDING", "EN ATTENTE", "REVERTED", "ANNULÉ", "ANNULÉE", "FAILED", "ÉCHOUÉ", "ÉCHOUÉE"):
                continue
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
            statement_balance = (row.get("balance") or row.get("solde") or "") if adapt is revolut else ""
            if statement_balance:
                money(statement_balance)
            rows.append(
                dict(
                    uid=key,
                    fingerprint=content,
                    booked=when,
                    label=" ".join(label.split())[:250],
                    amount=value,
                    inferred=not ref,
                    statement_balance=statement_balance,
                    statement_stamp=stamp,
                )
            )
    except (csv.Error, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "syntaxe CSV invalide"
        raise ValueError(f"Ligne {reader.line_num} — {reason}.") from None
    if not rows:
        raise ValueError("Aucune opération.")
    return source, sorted(rows, key=lambda x: x["booked"])
