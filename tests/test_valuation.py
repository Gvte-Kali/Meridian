import pytest

from engine.valuation import valuation


@pytest.fixture
def assumptions():
    return {
        "base_fcff": 100,
        "net_debt": 100,
        "diluted_shares": 10,
        "current_price": 80,
        "margin_of_safety": 0.2,
        "ebitda": 150,
        "peer_ev_ebitda": 8,
        "scenarios": {
            "pessimistic": {"annual_growth": [0], "wacc": 0.15, "terminal_growth": 0},
            "central": {"annual_growth": [0], "wacc": 0.1, "terminal_growth": 0},
            "optimistic": {"annual_growth": [0], "wacc": 0.08, "terminal_growth": 0},
        },
    }


def test_dcf_perpetuity_and_multiple(assumptions):
    estimates = valuation(assumptions)["method"]
    dcf = estimates["dcf"]
    assert dcf["scenarios"]["central"]["enterprise_value"] == pytest.approx(1000)
    assert dcf["fair_value_per_share"] == pytest.approx(90)
    assert dcf["margin_of_safety_price"] == pytest.approx(72)
    assert dcf["range_per_share"] == pytest.approx([56.6666667, 115])
    assert not dcf["above_optimistic_estimate"]
    assert estimates["ev_ebitda"]["equity_value_per_share"] == 110


@pytest.mark.parametrize("changes", [
    {"diluted_shares": 0}, {"current_price": True}, {"ebitda": float("nan")},
    {"scenarios": {"central": {}}},
])
def test_bad_input(assumptions, changes):
    with pytest.raises(ValueError):
        valuation(assumptions | changes)


def test_reject_undefined_terminal_value(assumptions):
    assumptions["scenarios"]["central"]["terminal_growth"] = 0.1
    with pytest.raises(ValueError, match="WACC"):
        valuation(assumptions)


def test_reject_misordered_scenarios(assumptions):
    assumptions["scenarios"]["pessimistic"]["wacc"] = 0.05
    with pytest.raises(ValueError, match="ordonnés"):
        valuation(assumptions)
