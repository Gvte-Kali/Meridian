"""Evaluate explicit, user-supplied FCFF and multiples assumptions."""
import json
import sys


def number(data, key, *, minimum=-1e15, maximum=1e15):
    value = data.get(key)
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise ValueError(f"{key} doit être un nombre entre {minimum} et {maximum}")
    return float(value)


def equity_per_share(enterprise_value, net_debt, diluted_shares):
    return max(0.0, enterprise_value - net_debt) / diluted_shares


def dcf(fcff, net_debt, shares, assumptions):
    wacc = number(assumptions, "wacc", minimum=0.0001, maximum=1)
    terminal_growth = number(assumptions, "terminal_growth", minimum=-0.5, maximum=0.5)
    growth = assumptions.get("annual_growth")
    if wacc - terminal_growth < 0.0001:
        raise ValueError("Le WACC doit dépasser la croissance terminale d'au moins un point de base")
    if not isinstance(growth, list) or not 1 <= len(growth) <= 15:
        raise ValueError("Fournir entre 1 et 15 taux de croissance annuels")
    pv_cash_flows = 0.0
    for year, rate in enumerate(growth, 1):
        rate = number({"growth": rate}, "growth", minimum=-0.99, maximum=2)
        fcff *= 1 + rate
        pv_cash_flows += fcff / (1 + wacc)**year
    pv_terminal = (fcff * (1 + terminal_growth) / (wacc - terminal_growth)) / (1 + wacc)**len(growth)
    enterprise = pv_cash_flows + pv_terminal
    return {
        "enterprise_value": enterprise,
        "equity_value_per_share": equity_per_share(enterprise, net_debt, shares),
        "terminal_value_share": pv_terminal / enterprise,
    }


def valuation(data):
    net_debt = number(data, "net_debt")
    shares = number(data, "diluted_shares", minimum=1)
    price = number(data, "current_price", minimum=0.000001)
    margin = number(data, "margin_of_safety", minimum=0, maximum=0.95)
    result = {"method": {}, "market_price": price, "margin_of_safety": margin}
    if "scenarios" in data:
        fcff = number(data, "base_fcff", minimum=0.000001)
        scenarios = data["scenarios"]
        names = ("pessimistic", "central", "optimistic")
        if not isinstance(scenarios, dict) or set(scenarios) != set(names):
            raise ValueError("Fournir les trois scénarios DCF")
        if any(not isinstance(scenarios[name], dict) for name in names):
            raise ValueError("Chaque scénario doit contenir ses hypothèses")
        estimates = {name: dcf(fcff, net_debt, shares, scenarios[name]) for name in names}
        low, center, high = (estimates[name]["equity_value_per_share"] for name in names)
        if not low <= center <= high:
            raise ValueError("Les hypothèses doivent produire des scénarios ordonnés")
        result["method"]["dcf"] = {
            "scenarios": estimates,
            "fair_value_per_share": center,
            "range_per_share": [low, high],
            "range_width_relative_to_central": (high - low) / center if center else None,
            "margin_of_safety_price": center * (1 - margin),
            "above_optimistic_estimate": price > high,
        }
    if "peer_ev_ebitda" in data:
        ebitda = number(data, "ebitda", minimum=0.000001)
        multiple = number(data, "peer_ev_ebitda", minimum=0.000001, maximum=1000)
        enterprise = ebitda * multiple
        estimate = equity_per_share(enterprise, net_debt, shares)
        result["method"]["ev_ebitda"] = {
            "enterprise_value": enterprise,
            "equity_value_per_share": estimate,
            "margin_of_safety_price": estimate * (1 - margin),
        }
    if not result["method"]:
        raise ValueError("Fournir des scénarios DCF ou un multiple comparable EV/EBITDA")
    return result


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("Un objet JSON est attendu")
        print(json.dumps(valuation(data), indent=2, allow_nan=False))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
