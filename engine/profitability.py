"""Indicative profitability, in EUR, with explicit execution and tax assumptions."""
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext

ZERO = Decimal(0)
ONE = Decimal(1)
CENT = Decimal("0.01")
PRICE_TICK = Decimal("0.000001")
ORDER_TYPES = ("manual", "scheduled")
ACCOUNT_TYPES = ("none", "cto", "pea", "pea_withdrawal")
CAPITALS = (5, 10, 20, 25, 50, 75, 100, 150, 200, 500, 1000)
FEE_FIELDS = ("buy_fixed", "sell_fixed", "buy_percent", "sell_percent")
TAX_FIELDS = ("cto_income", "cto_social", "pea_early_income", "pea_social")


def number(fields, name, default=None, *, lower=ZERO, upper=Decimal("1000000000")):
    value = fields.get(name)
    if value in ("", None):
        if default is not None:
            return Decimal(default)
        raise ValueError(f"{name}: required")
    if type(value) not in (str, int) or len(str(value)) > 40:
        raise ValueError(f"{name}: invalid decimal")
    raw = str(value).strip().replace(",", ".")
    try:
        result = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{name}: invalid decimal") from exc
    if not result.is_finite() or not lower <= result <= upper or result.as_tuple().exponent < -12:
        raise ValueError(f"{name}: out of range")
    return result


def percent(fields, name, default="0", maximum="90"):
    return number(fields, name, default, upper=Decimal(maximum)) / 100


def rule_percent(fields, name):
    return number(fields, name, upper=Decimal(90))


def anniversary(opened):
    try:
        return opened.replace(year=opened.year + 5)
    except ValueError:
        if opened.month != 2 or opened.day != 29:
            raise
        return opened.replace(year=opened.year + 5, day=28)


def tax_amount(fields, rule, gain):
    account = fields["account"]
    if account in ("none", "pea"):
        return ZERO, "none" if account == "none" else "inside_pea"
    if account == "cto":
        override = fields.get("cto_rate")
        if override not in ("", None):
            rate = percent(fields, "cto_rate")
        elif rule:
            rate = (rule_percent(rule, "cto_income") + rule_percent(rule, "cto_social")) / 100
        else:
            return None, "missing_cto"
        if rate >= ONE:
            raise ValueError("cto_rate: out of range")
        losses = number(fields, "loss_offset", "0")
        return max(ZERO, gain - losses) * rate, "cto"
    if any(fields.get(key) in ("", None) for key in ("pea_opened", "withdrawal_gain", "date")):
        return None, "missing_pea"
    opened = date.fromisoformat(fields["pea_opened"])
    withdrawn = date.fromisoformat(fields["date"])
    if withdrawn < opened or opened.year > 9994:
        raise ValueError("pea_opened: invalid date")
    early = withdrawn < anniversary(opened)
    override = fields.get("withdrawal_rate")
    if override not in ("", None):
        rate = percent(fields, "withdrawal_rate")
    elif rule:
        rate = rule_percent(rule, "pea_social") / 100
        if early:
            rate += rule_percent(rule, "pea_early_income") / 100
    else:
        return None, "missing_pea"
    if rate >= ONE:
        raise ValueError("withdrawal_rate: out of range")
    # Gain attributed to the withdrawal is a plan-level input. It is not the gain of the sale.
    return number(fields, "withdrawal_gain") * rate, "pea_early" if early else "pea_mature"


def fees_for(fields, schedule, order):
    preset = schedule.get(order, {}) if schedule else {}
    result = {}
    for key in FEE_FIELDS:
        if fields.get(key) not in ("", None):
            result[key] = number(fields, key, upper=Decimal(90) if key.endswith("percent") else Decimal("1000000000"))
        elif key in preset:
            result[key] = number(preset, key, upper=Decimal(90) if key.endswith("percent") else Decimal("1000000000"))
        elif schedule is None:
            result[key] = ZERO
        else:
            raise ValueError(f"{key}: required")
    return result


def calculate(fields, schedule=None, tax_rule=None, *, include_chart=True):
    """Prices are reference prices in listing currency, fees and results in EUR."""
    with localcontext() as ctx:
        ctx.prec = 48
        return _calculate(fields, schedule, tax_rule, include_chart)


def _calculate(fields, schedule, tax_rule, include_chart):
    account = fields.get("account", "none")
    order = fields.get("order", "manual")
    if account not in ACCOUNT_TYPES or order not in ORDER_TYPES:
        raise ValueError("Configuration de simulation invalide.")
    if order == "scheduled" and fields.get("scheduled_confirmed") != "yes":
        raise ValueError("Confirmez la disponibilité du plan pour cet instrument.")
    fields = {**fields, "account": account}
    buy = number(fields, "buy_price", lower=PRICE_TICK)
    currency = fields.get("currency") or "EUR"
    if not isinstance(currency,str) or len(currency) != 3 or not currency.isascii() or not currency.isupper() or not currency.isalpha():
        raise ValueError("Invalid listing currency.")
    fx_in = number(fields, "buy_fx", "1" if currency == "EUR" else None, lower=PRICE_TICK, upper=Decimal("100000"))
    fx_out = number(fields, "sell_fx", "1" if currency == "EUR" else None, lower=PRICE_TICK, upper=Decimal("100000"))
    # Invested amount is the nominal EUR exposure, before execution costs.
    if fields.get("quantity") in ("", None):
        quantity = number(fields, "capital", lower=CENT) / (buy * fx_in)
    else:
        if fields.get("capital") not in ("", None):
            raise ValueError("Indiquez la quantité ou le montant investi.")
        quantity = number(fields, "quantity", lower=Decimal("0.000000000001"))
    quantity_sold = number(fields, "sell_quantity", str(quantity), lower=Decimal("0.000000000001"), upper=quantity) if fields.get("sell_quantity") not in ("", None) else quantity
    price = number(fields, "sell_price", str(buy), lower=ZERO)
    fees = fees_for(fields, schedule, order)
    buy_reference = buy * quantity * fx_in
    adjusted_buy = buy_reference * (ONE + percent(fields, "buy_spread"))
    buy_fee = fees["buy_fixed"] + adjusted_buy * fees["buy_percent"] / 100
    buy_costs = (adjusted_buy - buy_reference + buy_fee
                 + adjusted_buy * (percent(fields, "buy_fx_fee") + percent(fields, "transaction_tax")))
    basis = buy_reference + buy_costs
    if fields.get("existing_basis") not in ("", None):
        basis = number(fields, "existing_basis", lower=CENT)
        buy_costs = None
    share = quantity_sold / quantity
    sold_basis = basis * share
    proceeds = quantity_sold * fx_out * (ONE - percent(fields, "sell_spread"))
    sell_variable = fees["sell_percent"] / 100 + percent(fields, "sell_fx_fee")
    if sell_variable >= ONE:
        raise ValueError("sell_percent: out of range")
    factor = proceeds * (ONE - sell_variable)
    reference_factor = quantity_sold * fx_out
    fixed = fees["sell_fixed"]
    dividends = number(fields,"gross_dividends","0")
    withholding = number(fields,"foreign_withholding","0",upper=dividends)
    credit = number(fields,"dividend_credit","0",upper=withholding)
    dividend_rate = fields.get("dividend_rate")
    if account == "cto" and dividends:
        if dividend_rate not in ("",None):
            domestic_dividend_due = max(ZERO,dividends * percent(fields,"dividend_rate") - credit)
        elif tax_rule:
            domestic_dividend_due = max(ZERO,dividends * (
                rule_percent(tax_rule,"cto_income") + rule_percent(tax_rule,"cto_social")) / 100 - credit)
        else:
            domestic_dividend_due = None
    else:
        domestic_dividend_due = ZERO

    def estimate(at):
        gross_sale = at * reference_factor
        sell_costs = gross_sale - at * factor + fixed
        sale_gain = at * factor - fixed - sold_basis
        before_tax = sale_gain + dividends
        tax, tax_status = tax_amount(fields, tax_rule, sale_gain)
        if tax is not None and domestic_dividend_due is not None:
            tax += withholding + domestic_dividend_due
        else:
            tax = None
        return {
            "gross_sale": gross_sale, "gross_gain": gross_sale - buy_reference * share,
            "sell_costs": sell_costs, "before_tax": before_tax, "tax": tax, "tax_status": tax_status,
            "net_gain": before_tax - tax if tax is not None else None,
            "gross_return": (gross_sale - buy_reference * share) / (buy_reference * share) * 100,
            "net_return": (before_tax - tax) / sold_basis * 100 if tax is not None else None,
        }

    def target_for(goal):
        if estimate(price)["tax"] is None:
            return None
        lo, hi = ZERO, max(ONE, (sold_basis + fixed + goal) / factor)
        if estimate(lo)["net_gain"] >= goal:
            return ZERO
        while estimate(hi)["net_gain"] < goal:
            hi *= 2
        for _ in range(120):
            mid = (lo + hi) / 2
            if estimate(mid)["net_gain"] >= goal:
                hi = mid
            else:
                lo = mid
        # The value shown must not fall short of the target at the chosen precision.
        candidate = lo.quantize(PRICE_TICK, rounding=ROUND_CEILING)
        if estimate(candidate)["net_gain"] < goal:
            candidate += PRICE_TICK
        return candidate

    pretax = (max(ZERO,sold_basis + fixed - dividends) / factor).quantize(PRICE_TICK, rounding=ROUND_CEILING)
    target_eur = fields.get("target_eur")
    if target_eur not in ("", None) and fields.get("target_percent") not in ("", None):
        raise ValueError("Indiquez un objectif en euros ou en pourcentage.")
    goal = number(fields,"target_eur") if target_eur not in ("", None) else sold_basis * number(
        fields, "target_percent", "0", upper=Decimal("10000")) / 100
    result = estimate(price)
    result.update({
        "quantity": quantity, "quantity_sold": quantity_sold, "invested": basis,
        "unit_basis": basis / quantity, "sold_basis": sold_basis, "buy_costs": buy_costs,
        "total_costs": result["sell_costs"] + buy_costs * share if buy_costs is not None else None,
        "break_even": pretax, "break_even_rise": (pretax / buy - ONE) * 100,
        "net_break_even": target_for(ZERO), "target_price": target_for(goal),
        "target_gain": goal, "assumed_fees": fees, "dividends": dividends, "foreign_withholding": withholding,
    })
    if include_chart:
        upper = max(price, result["target_price"] or ZERO, pretax, buy) * Decimal("1.2")
        lower = min(buy, pretax) * Decimal("0.8")
        result["chart"] = [
            [point, projection["net_gain"] if projection["net_gain"] is not None else projection["before_tax"]]
            for i in range(25)
            for point in (lower + (upper - lower) * i / 24,)
            for projection in (estimate(point),)
        ]
    additional = fields.get("additional_quantity")
    if additional not in ("", None):
        addition = number(fields, "additional_quantity", lower=Decimal("0.000000000001"))
        added_basis = number(fields, "additional_price", lower=PRICE_TICK) * addition * fx_in
        added_basis += number(fields, "additional_costs", "0")
        new_basis = basis + added_basis
        result["reinforcement"] = {
            "quantity": quantity + addition, "basis": new_basis, "unit_basis": new_basis / (quantity + addition),
            "break_even": ((new_basis + fixed) / (factor / quantity_sold * (quantity + addition)))
                .quantize(PRICE_TICK, rounding=ROUND_CEILING),
        }
    return result


def compare_capital(fields, schedule=None, rule=None):
    rows = []
    capitals = list(CAPITALS)
    if fields.get("custom_capital") not in ("", None):
        custom = number(fields, "custom_capital", lower=CENT)
        if custom not in capitals:
            capitals.append(custom)
    for capital in capitals:
        case = {**fields, "quantity": "", "sell_quantity": "", "capital": str(capital),
                "existing_basis": "", "additional_quantity": "", "target_eur": "", "target_percent": "",
                "gross_dividends": "", "foreign_withholding": "", "dividend_credit": ""}
        base = calculate(case, schedule, rule, include_chart=False)
        buy = number(case, "buy_price", lower=PRICE_TICK)
        scenarios = [calculate({**case, "sell_price": str(buy * (ONE + Decimal(change)/100))},
                               schedule, rule, include_chart=False)["net_gain"] for change in (-5, 5, 10)]
        rows.append({"capital": capital, "fee_weight": base["total_costs"] / Decimal(capital) * 100,
                     "break_even": base["break_even"], "rise": base["break_even_rise"], "scenarios": scenarios})
    return rows


def display(value, places="0.01"):
    return None if value is None else format(value.quantize(Decimal(places), rounding=ROUND_HALF_UP), "f")
