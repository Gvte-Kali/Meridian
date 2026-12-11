from decimal import Decimal as D

import pytest

from engine.profitability import calculate, compare_capital, display


BASE = {"buy_price":"10","quantity":"10","sell_price":"12","account":"none"}
TAX = {"cto_income":"12.8","cto_social":"18.6","pea_early_income":"12.8","pea_social":"18.6"}


def test_no_fees_break_even_and_rounding():
    result = calculate(BASE)
    assert result["break_even"] == D(10)
    assert result["net_gain"] == D(20)
    assert result["gross_return"] == D(20)
    assert display(D("1.005")) == "1.01"


def test_fixed_fees_and_after_tax_target():
    result = calculate({**BASE,"buy_fixed":"1","sell_fixed":"1","account":"cto","target_eur":"10"},tax_rule=TAX)
    assert result["unit_basis"] == D("10.1")
    assert result["break_even"] == D("10.2")
    assert result["tax"] == D("5.652")
    assert result["net_gain"] == D("12.348")
    price = result["target_price"]
    assert calculate({**BASE,"buy_fixed":"1","sell_fixed":"1","account":"cto","sell_price":str(price)},tax_rule=TAX)["net_gain"] >= 10
    assert calculate({**BASE,"buy_fixed":"1","sell_fixed":"1","account":"cto","sell_price":str(price-D(".000001"))},tax_rule=TAX)["net_gain"] < 10


def test_scheduled_requires_eligibility_and_uses_its_own_fee_version():
    schedule = {
        "manual":{"buy_fixed":"1","sell_fixed":"1","buy_percent":"0","sell_percent":"0"},
        "scheduled":{"buy_fixed":"0","sell_fixed":"1","buy_percent":"0","sell_percent":"0"},
    }
    small = {**BASE,"quantity":".5","order":"scheduled"}
    with pytest.raises(ValueError,match="disponibilité"):
        calculate(small,schedule)
    assert calculate({**small,"scheduled_confirmed":"yes"},schedule)["break_even"] == 12
    assert calculate({**small,"order":"manual"},schedule)["break_even"] == 14


def test_spread_fx_and_transaction_tax_are_separate():
    result = calculate({**BASE,"currency":"USD","buy_fx":".9","sell_fx":".85","buy_spread":"1",
                        "sell_spread":"2","transaction_tax":".4","buy_fx_fee":".25","sell_fx_fee":".5"})
    assert result["buy_costs"] == D("1.49085")
    assert result["gross_sale"] == D(102)
    assert result["sell_costs"] == D("2.5398")


def test_partial_sale_with_existing_basis_and_reinforcement():
    result = calculate({**BASE,"existing_basis":"105","buy_fixed":"9","sell_quantity":"4","sell_fixed":"1",
                        "additional_quantity":"5","additional_price":"8","additional_costs":"1"})
    assert result["sold_basis"] == 42
    assert result["buy_costs"] is None
    assert result["net_gain"] == 5
    assert result["reinforcement"]["basis"] == 146
    assert result["reinforcement"]["quantity"] == 15
    assert result["reinforcement"]["break_even"] == D("9.800000")


def test_cto_losses_and_tax_version_change():
    first = calculate({**BASE,"account":"cto","sell_price":"7"},tax_rule=TAX)
    assert first["tax"] == 0 and first["net_gain"] == -30
    second = calculate({**BASE,"account":"cto","loss_offset":"10"},tax_rule={**TAX,"cto_social":"17.2"})
    assert second["tax"] == 3


def test_pea_withdrawal_uses_plan_gain_and_dates():
    within = {**BASE,"account":"pea_withdrawal","pea_opened":"2021-08-03","withdrawal_gain":"40"}
    assert calculate({**BASE,"account":"pea"},tax_rule=TAX)["tax"] == 0
    early = calculate({**within,"date":"2026-08-02"},tax_rule=TAX)
    mature = calculate({**within,"date":"2026-08-03"},tax_rule=TAX)
    assert early["tax"] == D("12.56") and early["tax_status"] == "pea_early"
    assert mature["tax"] == D("7.44") and mature["tax_status"] == "pea_mature"


def test_dividends_with_explicit_withholding_and_credit():
    result = calculate({**BASE,"account":"cto","gross_dividends":"4","foreign_withholding":"1","dividend_credit":".5"},tax_rule=TAX)
    assert result["tax"] == D("8.036")
    assert result["net_gain"] == D("15.964")


def test_missing_rates_and_compare_small_capital():
    result = calculate({**BASE,"account":"cto"})
    assert result["net_gain"] is None and result["target_price"] is None
    with pytest.raises(ValueError,match="buy_fx"):
        calculate({**BASE,"currency":"USD"})
    values = compare_capital({**BASE,"buy_fixed":"1","sell_fixed":"1","custom_capital":"30"})
    assert values[0]["fee_weight"] == 40
    assert values[-1]["capital"] == D(30)
