"""Calculate inspectable ratios and scores from locally supplied evidence."""
import argparse
from datetime import date
import json
from pathlib import Path
import sys

from .valuation import number


def divide(numerator, denominator):
    return numerator / denominator if denominator > 0 else None


def ratios(fundamentals):
    fields = (
        "revenue", "previous_revenue", "operating_income", "net_income",
        "operating_cash_flow", "capital_expenditure", "net_debt", "ebitda",
        "average_equity", "average_invested_capital", "effective_operating_tax_rate",
    )
    numbers = {field: number(fundamentals, field) for field in fields}
    tax = number(fundamentals, "effective_operating_tax_rate", minimum=0, maximum=1)
    if numbers["capital_expenditure"] < 0:
        raise ValueError("capital_expenditure est un décaissement positif")
    revenue = numbers["revenue"]
    growth = divide(revenue - numbers["previous_revenue"], numbers["previous_revenue"])
    return {
        "revenue_growth": growth,
        "operating_margin": divide(numbers["operating_income"], revenue),
        "net_margin": divide(numbers["net_income"], revenue),
        "roe": divide(numbers["net_income"], numbers["average_equity"]),
        "roic": divide(numbers["operating_income"] * (1 - tax), numbers["average_invested_capital"]),
        "net_debt_to_ebitda": divide(numbers["net_debt"], numbers["ebitda"]),
        "free_cash_flow": numbers["operating_cash_flow"] - numbers["capital_expenditure"],
    }


def freshness(data, config):
    try:
        as_of = date.fromisoformat(data.get("as_of", ""))
        ages = {
            field: (as_of - date.fromisoformat(data.get(field, ""))).days
            for field in ("price_day", "fundamentals_day", "valuation_day")
        }
    except (TypeError, ValueError) as exc:
        raise ValueError("Indiquer les dates de disponibilité des données au format ISO") from exc
    if any(age < 0 for age in ages.values()):
        raise ValueError("Une source est postérieure à la date d'évaluation")
    flags = {
        field: age <= config[f"{field.removesuffix('_day')}_days"] for field, age in ages.items()
    }
    return {"ages_days": ages, "fresh": flags}


def decision(quality, valuation, held):
    if quality >= 65 and valuation >= 70:
        return "Renforcer" if held else "Acheter"
    if held and quality < 30:
        return "Vendre"
    if held and valuation < 25:
        return "Alléger"
    return "Conserver" if held else "Attendre"


def score(data, configuration):
    if not isinstance(data.get("fundamentals"), dict) or type(data.get("held")) is not bool:
        raise ValueError("Indiquer fundamentals et held")
    fundamentals = ratios(data["fundamentals"])
    market_price = number(data, "current_price", minimum=0.000001)
    fair_price = number(data, "fair_value_per_share", minimum=0)
    inputs = {
        **fundamentals,
        "fair_value_upside": fair_price / market_price - 1,
        "price_return_1y": number(data, "price_return_1y", minimum=-1),
        "max_drawdown": number(data, "max_drawdown", minimum=-1, maximum=0),
    }
    quality_names = ("profitability", "growth", "balance_sheet")
    specs = configuration["components"]
    if set(specs) != {*quality_names, "valuation", "momentum", "resilience"}:
        raise ValueError("Composantes de score incomplètes")
    component_scores, weights = {}, {}
    for name, spec in specs.items():
        field = spec["field"]
        value = inputs[field]
        poor, strong = (number(spec, key) for key in ("poor", "strong"))
        weights[name] = number(spec, "weight", minimum=0.000001)
        if poor == strong:
            raise ValueError(f"Seuils identiques pour {name}")
        component_scores[name] = (
            min(100, max(0, 100 * (value - poor) / (strong - poor))) if value is not None else None
        )
    evidence = freshness(data, configuration["freshness"])
    total_weight = sum(weights.values())
    covered_weight = sum(weights[name] for name, value in component_scores.items() if value is not None)
    all_fresh = all(evidence["fresh"].values())
    quality = None
    if all(component_scores[name] is not None for name in quality_names):
        quality = sum(component_scores[name] * weights[name] for name in quality_names) / sum(
            weights[name] for name in quality_names
        )
    overall = None
    if covered_weight == total_weight and all_fresh:
        overall = sum(value * weights[name] for name, value in component_scores.items()) / total_weight
    return {
        "version": configuration["version"],
        "as_of": data["as_of"],
        "fundamentals": fundamentals,
        "inputs": inputs,
        "components": component_scores,
        "weights": weights,
        "quality": quality,
        "valuation": component_scores["valuation"],
        "score": overall,
        "evidence": {"coverage": covered_weight / total_weight, **evidence},
        "signal": decision(quality, component_scores["valuation"], data["held"])
            if overall is not None else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[1] / "config" / "scoring.v1.json"
    parser.add_argument("--config", type=Path, default=default)
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("Un objet JSON est attendu")
        print(json.dumps(score(data, json.loads(args.config.read_text())), indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
