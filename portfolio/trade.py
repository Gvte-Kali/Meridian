"""Native Trade Republic FR CSV parser and Decimal-only accounting."""

import csv
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext
from io import StringIO
from uuid import UUID

HEADERS = (
    "datetime",
    "date",
    "account_type",
    "category",
    "type",
    "asset_class",
    "name",
    "symbol",
    "shares",
    "price",
    "amount",
    "fee",
    "tax",
    "currency",
    "original_amount",
    "original_currency",
    "fx_rate",
    "description",
    "transaction_id",
    "counterparty_name",
    "counterparty_iban",
    "payment_reference",
    "mcc_code",
)
TYPES = {
    "BUY": ("TRADING", "security"),
    "SELL": ("TRADING", "security"),
    "CUSTOMER_INPAYMENT": ("CASH", "funding"),
    "TRANSFER_IN": ("CASH", "transfer"),
    "TRANSFER_OUT": ("CASH", "transfer"),
    "TRANSFER_INSTANT_INBOUND": ("CASH", "transfer"),
    "REFERRAL": ("CASH", "reward"),
    "PEA_MARKETING": ("CASH", "reward"),
    "TRANSFER_INSTANT_OUTBOUND": ("CASH", "transfer"),
    "CARD_ORDERING_FEE": ("CASH", "spending"),
    "CARD_TRANSACTION": ("CASH", "spending"),
    "CUSTOMER_INBOUND": ("CASH", "funding"),
    "TRANSFER_DIRECT_DEBIT_INBOUND": ("CASH", "transfer"),
    "DIVIDEND": ("CASH", "income"),
    "DISTRIBUTION": ("CASH", "income"),
    "INTEREST_PAYMENT": ("CASH", "income"),
    "BENEFITS_SAVEBACK": ("CASH", "reward"),
    "CARD_TRANSACTION_INTERNATIONAL": ("CASH", "spending"),
    "TAX_OPTIMIZATION": ("CASH", "tax"),
}
NUMERIC = ("shares", "price", "amount", "fee", "tax", "original_amount", "fx_rate")
STAMP = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,12}))?(?:Z|\+00:00)"
)
ZERO = Decimal(0)
CENT = Decimal("0.01")


def decimal_field(value):
    if not value:
        return None
    if not re.fullmatch(r"[+-]?\d{1,20}(?:\.\d{1,10})?", value):
        raise ValueError("Nombre décimal invalide")
    number = Decimal(value)
    if not number:
        return "0"
    canonical = format(number, "f")
    return canonical.rstrip("0").rstrip(".") if "." in canonical else canonical


CASH_CLASSES = ("funding", "transfer", "spending", "reward", "income", "tax", "other")


def benefit(item):
    """Only explicit broker codes or a complete, unambiguous purchase label."""
    if item["type"] == "BENEFITS_SAVEBACK":
        return "Saveback"
    if item["type"] != "BUY":
        return ""
    label = " ".join(item.get("description", "").casefold().split())
    return {"round up": "Round-up", "round-up": "Round-up", "roundup": "Round-up",
            "saveback": "Saveback"}.get(label, "")


def parse(source, validate_isin, rules=None, *, review=None):
    reader = csv.reader(StringIO(source.lstrip("\ufeff"), newline=""), strict=True)
    headers = tuple(next(reader, []))
    if len(headers) != len(HEADERS) or set(headers) != set(HEADERS):
        raise ValueError("En-têtes Trade Republic FR non reconnus.")
    events, issues, marks = {}, [], {}
    for line, row in enumerate(reader, 2):
        if line > 20001:
            raise ValueError("Limite de 20 000 opérations par aperçu.")
        try:
            if len(row) != len(HEADERS):
                raise ValueError("Nombre de colonnes invalide")
            item = dict(zip(headers, row))
            kind = item["type"]
            if not kind.strip() or len(kind) > 120 or not kind.isprintable():
                raise ValueError("Code d’opération absent ou invalide")
            unknown = kind not in TYPES and kind not in (rules or {})
            if unknown and review is not None:
                # A pending cash event must pass every other check first.
                event = parse_event(item, validate_isin, {kind: "other"})
                event["classification"] = "pending"
            else:
                event = parse_event(item, validate_isin, rules)
            if review is not None and event["currency"] != "EUR":
                raise ValueError("Seuls les relevés en euros sont pris en charge")
            uid = event["transaction_id"]
            marker = benefit(item)
            if uid in events and (events[uid] != event or marks[uid] != marker):
                raise ValueError("Même identifiant avec des données différentes")
            if review is not None:
                review.append(dict(line=line, uid=uid, duplicate=uid in events, benefit=marker))
            events[uid], marks[uid] = event, marker
        except ValueError as exc:
            issue = {"line": line, "reason": str(exc)}
            if len(row) == len(headers) and item["type"] not in TYPES and item["category"] == "CASH" and not item["shares"] and not item["price"]:
                issue.update(type=item["type"], date=item["date"], amount=item["amount"])
            issues.append(issue)
    return sorted(events.values(), key=lambda event: (event["datetime"], event["transaction_id"])), issues


def parse_event(item, validate_isin, rules=None):
    kind = item["type"]
    if kind not in TYPES:
        classification = (rules or {}).get(kind)
        if item["category"] != "CASH" or classification not in CASH_CLASSES or item["shares"] or item["price"]:
            raise ValueError(f"Type de transaction inconnu : {kind[:80]} (revue nécessaire)")
        category = "CASH"
    else:
        category, classification = TYPES[kind]
    if item["category"] != category or item["account_type"] not in ("PEA", "DEFAULT"):
        raise ValueError("Catégorie ou type de compte non reconnu")
    if item["asset_class"] not in ("STOCK", "FUND", ""):
        raise ValueError("Classe d’actif inconnue")
    stamp = STAMP.fullmatch(item["datetime"])
    if not stamp:
        raise ValueError("Horodatage UTC ISO 8601 invalide")
    try:
        datetime.fromisoformat(stamp[1])
        session = date.fromisoformat(item["date"]).isoformat()
        uid = str(UUID(item["transaction_id"]))
    except ValueError as exc:
        raise ValueError("Date ou UUID invalide") from exc
    if session != item["date"] or str(UUID(uid)) != item["transaction_id"].lower():
        raise ValueError("Date ou UUID invalide")
    event = {
        key: item[key]
        for key in (
            "account_type",
            "category",
            "type",
            "asset_class",
            "currency",
            "original_currency",
        )
    }
    event.update({field: decimal_field(item[field]) for field in NUMERIC})
    event.update(
        datetime=f"{stamp[1]}.{(stamp[2] or '').ljust(12, '0')}Z",
        date=session,
        transaction_id=uid,
        classification=classification,
    )
    for field in ("currency", "original_currency"):
        if (field == "currency" or event[field]) and not re.fullmatch(
            r"[A-Z]{3}", event[field]
        ):
            raise ValueError("Code devise invalide")
    if event["amount"] is None:
        raise ValueError("Montant déclaré manquant pour ce type d’opération")
    if event["fx_rate"] and Decimal(event["fx_rate"]) <= 0:
        raise ValueError("Taux de change non positif")
    if classification == "security":
        if not validate_isin(item["symbol"]):
            raise ValueError("ISIN invalide pour une opération sur titres")
        if not item["asset_class"] or not event["shares"] or not event["price"]:
            raise ValueError("Quantité, prix ou classe d’actif manquant")
        shares, price, amount = (
            Decimal(event[key]) for key in ("shares", "price", "amount")
        )
        if (
            price <= 0
            or (kind == "BUY" and not (shares > 0 and amount < 0))
            or (kind == "SELL" and not (shares < 0 and amount > 0))
        ):
            raise ValueError(
                "Signe ou montant incompatible avec l’opération sur titres"
            )
        event["isin"] = item["symbol"]
    return event


def timestamp(event):
    return datetime.fromisoformat(event["datetime"][:19]).replace(tzinfo=UTC)


def transfers(events):
    # Match only mutually unique pairs. Equal recurring amounts remain unresolved.
    groups = defaultdict(list)
    for event in events:
        amount = Decimal(event["amount"])
        incoming = event["type"] == "TRANSFER_IN" and amount > 0
        outgoing = event["type"] == "TRANSFER_OUT" and amount < 0
        if incoming or outgoing:
            key = (event["currency"], abs(amount), event["account_type"], event["type"])
            groups[key].append((timestamp(event), event["transaction_id"]))
    indexed = {}
    for key, group in groups.items():
        group.sort()
        indexed[key] = ([at for at, _ in group], [uid for _, uid in group])
    candidates = {}
    window = timedelta(hours=72)
    for (currency, amount, account, kind), group in groups.items():
        other_account = "PEA" if account == "DEFAULT" else "DEFAULT"
        other_type = "TRANSFER_OUT" if kind == "TRANSFER_IN" else "TRANSFER_IN"
        times, ids = indexed.get(
            (currency, amount, other_account, other_type), ([], [])
        )
        for at, uid in group:
            left, right = (
                bisect_left(times, at - window),
                bisect_right(times, at + window),
            )
            if right - left == 1:
                candidates[uid] = ids[left]
    return {
        origin: destination
        for origin, destination in candidates.items()
        if candidates.get(destination) == origin
    }


def trade_cash(event):
    shares, price, cash = (Decimal(event[key]) for key in ("shares", "price", "amount"))
    extras = sum((Decimal(event.get(key) or "0") for key in ("fee", "tax")), ZERO)
    notional = -shares * price
    inclusive = abs(cash - (notional + extras)) <= CENT
    exclusive = abs(cash - notional) <= CENT
    if inclusive and exclusive and extras:
        return None
    if inclusive:
        return cash
    if exclusive:
        return cash + extras
    return None


def reconstruct(events):
    matched = transfers(events)
    positions = {}
    cash = defaultdict(
        lambda: {
            "declared": ZERO,
            "identified_deposits": ZERO,
            "internal_transfers": ZERO,
            "unresolved_transfers": ZERO,
            "spending": ZERO,
            "rewards": ZERO,
            "income": ZERO,
            "tax": ZERO,
            "other": ZERO,
        }
    )
    coverage = {}
    with localcontext() as context:
        context.prec = 70
        for event in sorted(
            events, key=lambda event: (event["datetime"], event["transaction_id"])
        ):
            account, currency = event["account_type"], event["currency"]
            beginning, ending = coverage.get(account, (event["date"], event["date"]))
            coverage[account] = (
                min(beginning, event["date"]),
                max(ending, event["date"]),
            )
            bucket = cash[(account, currency)]
            amount = Decimal(event["amount"])
            bucket["declared"] += amount
            kind = event["classification"]
            if kind != "security":
                if kind == "funding":
                    bucket["identified_deposits"] += amount
                elif kind == "transfer":
                    category = (
                        "internal_transfers"
                        if event["transaction_id"] in matched
                        else "unresolved_transfers"
                    )
                    bucket[category] += amount
                elif kind == "spending":
                    bucket["spending"] += amount
                elif kind == "reward":
                    bucket["rewards"] += amount
                elif kind in ("income", "tax", "other"):
                    bucket[kind] += amount
                else:
                    raise ValueError("Catégorie non comptabilisée : " + str(kind))
                continue
            key = (account, event["isin"], currency)
            position = positions.setdefault(
                key,
                {
                    "quantity": ZERO,
                    "cost": ZERO,
                    "realized": ZERO,
                    "incomplete": False,
                    "fees": ZERO,
                    "taxes": ZERO,
                    "uncertain": False,
                    "buy_units": ZERO,
                    "buy_notional": ZERO,
                },
            )
            shares = Decimal(event["shares"])
            if shares > 0:
                position["buy_units"] += shares
                position["buy_notional"] += shares * Decimal(event["price"])
            position["fees"] += Decimal(event.get("fee") or "0")
            position["taxes"] += Decimal(event.get("tax") or "0")
            execution = trade_cash(event)
            if execution is None:
                position["uncertain"] = True
            if shares < 0 and -shares > position["quantity"]:
                position["incomplete"] = True
            if not position["incomplete"] and not position["uncertain"]:
                if shares > 0:
                    position["cost"] -= execution
                else:
                    remainder = position["quantity"] + shares
                    removed = (
                        position["cost"]
                        if not remainder
                        else position["cost"] * -shares / position["quantity"]
                    )
                    position["cost"] -= removed
                    position["realized"] += execution - removed
            position["quantity"] += shares
        for position in positions.values():
            if position["incomplete"] or position["uncertain"]:
                position["cost"] = position["realized"] = None
    return {
        "coverage": coverage,
        "matched_pairs": len(matched) // 2,
        "positions": [
            {"account_type": key[0], "isin": key[1], "currency": key[2], **value}
            for key, value in sorted(positions.items())
        ],
        "cash": [
            {"account_type": key[0], "currency": key[1], **value}
            for key, value in sorted(cash.items())
        ],
    }


def instrument_names(source, validate_isin):
    """Names declared by the broker; no invented ticker or exchange."""
    result = {}
    for item in csv.DictReader(StringIO(source.lstrip("\ufeff"), newline="")):
        code = item.get("symbol", "")
        name = item.get("name", "").strip()
        if validate_isin(code) and name:
            result[code] = name[:160]
    return result


def transfer_hints(source):
    """Store only a normalized explicit Livret A marker, never bank identifiers."""
    result={}
    for item in csv.DictReader(StringIO(source.lstrip("\ufeff"),newline="")):
        if item.get("type") not in ("TRANSFER_OUT","TRANSFER_IN","TRANSFER_INSTANT_OUTBOUND","TRANSFER_INSTANT_INBOUND"):
            continue
        text=" ".join(item.get(k,"") or "" for k in ("description","counterparty_name","payment_reference"))
        if re.search(r"\blivret[ -]+a\b",text,re.I):
            try:
                result[str(UUID(item["transaction_id"]))]="Livret A mentionné dans le CSV"
            except (ValueError,KeyError):
                pass
    return result
