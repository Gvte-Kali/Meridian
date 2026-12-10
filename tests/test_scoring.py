import json
from pathlib import Path

import pytest

from engine.scoring import decision, score


CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config/scoring.v1.json").read_text())


@pytest.fixture
def evidence():
    return {
        "as_of": "2025-03-10", "price_day": "2025-03-07", "fundamentals_day": "2025-02-20",
        "valuation_day": "2025-02-21", "held": False,
        "current_price": 100, "fair_value_per_share": 150,
        "price_return_1y": 0.5, "max_drawdown": -0.12,
        "fundamentals": {
            "revenue": 130, "previous_revenue": 100, "operating_income": 26, "net_income": 20,
            "operating_cash_flow": 24, "capital_expenditure": 4, "net_debt": 0, "ebitda": 30,
            "average_equity": 60, "average_invested_capital": 80, "effective_operating_tax_rate": 0.2,
        },
    }


def test_ratios_and_separate_price_attractiveness(evidence):
    high = score(evidence, CONFIG)
    low = score(evidence | {"current_price": 210}, CONFIG)
    assert high["fundamentals"]["roic"] == pytest.approx(0.26)
    assert high["fundamentals"]["roe"] == pytest.approx(20 / 60)
    assert high["fundamentals"]["operating_margin"] == pytest.approx(0.2)
    assert high["fundamentals"]["net_margin"] == pytest.approx(20 / 130)
    assert high["fundamentals"]["free_cash_flow"] == 20
    assert high["fundamentals"]["revenue_growth"] == pytest.approx(0.3)
    assert high["fundamentals"]["net_debt_to_ebitda"] == 0
    assert high["quality"] == low["quality"] == 100
    assert high["valuation"] == 100 and low["valuation"] == 0
    assert high["score"] == 100 and low["score"] == 75
    assert high["signal"] == "Acheter" and low["signal"] == "Attendre"


def test_reject_stale_future_or_unusable_financials(evidence):
    assert score(evidence | {"price_day": "2025-01-01"}, CONFIG)["signal"] is None
    with pytest.raises(ValueError, match="postérieure"):
        score(evidence | {"valuation_day": "2025-03-11"}, CONFIG)
    evidence["fundamentals"]["ebitda"] = -1
    result = score(evidence, CONFIG)
    assert result["evidence"]["coverage"] == 0.85
    assert result["score"] is result["signal"] is None


@pytest.mark.parametrize(("quality", "valuation", "expected"), [
    (100, 100, "Renforcer"), (20, 100, "Vendre"), (100, 20, "Alléger"), (50, 50, "Conserver"),
])
def test_held_signal(quality, valuation, expected):
    assert decision(quality, valuation, held=True) == expected
