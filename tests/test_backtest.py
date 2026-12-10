from datetime import date, timedelta

import pytest

from engine.backtest import backtest


def sample():
    start = date(2025, 1, 1)
    return {
        "price_basis": "split_adjusted_with_separate_dividends",
        "sma_window": 2,
        "fee_bps": 100,
        "out_of_sample_from": "2025-01-04",
        "sessions": [
            {"day": (start + timedelta(days=index)).isoformat(),
             "open": opening, "close": closing, "dividend": dividend}
            for index, (opening, closing, dividend) in enumerate(
                [(10, 10, 0), (10, 11, 0), (11, 12, 0), (20, 20, 0), (20, 22, 1)]
            )
        ],
    }


def test_execution_uses_next_open_with_fees_and_dividend():
    result = backtest(sample())
    assert result["out_of_sample"]["trades"] == 1
    assert result["out_of_sample"]["net_return"] == pytest.approx((22 * 0.99 + 1) / 20.2 - 1)


def test_later_data_has_no_effect_on_in_sample_returns():
    data = sample()
    expected = backtest(data)["in_sample"]
    data["sessions"][-1]["close"] = 100
    assert backtest(data)["in_sample"] == expected


def test_reject_undeclared_or_missing_dividends():
    data = sample()
    with pytest.raises(ValueError):
        backtest(data | {"price_basis": "raw"})
    del data["sessions"][0]["dividend"]
    with pytest.raises(ValueError):
        backtest(data)
