from datetime import date, timedelta
from io import StringIO

import pytest

from engine.analytics import analyze, ema, wilder
from engine.provider import HEADER, rows


def csv_rows(*values):
    return StringIO("\n".join([",".join(HEADER), *values]))


VALID = "test,TEST,XNAS,USD,2025-01-02,10,12,8,11,0"


def test_csv_normalization():
    assert list(rows(csv_rows(VALID))) == [
        ("test", "TEST", "XNAS", "USD", date(2025, 1, 2), 10, 12, 8, 11, 0)
    ]


@pytest.mark.parametrize("line", [
    VALID.replace(",12,", ",9,"),
    VALID.replace(",12,", ",NaN,"),
    VALID.replace("USD", "usd"),
    VALID.replace("2025-01-02", "2025-02-31"),
    VALID[:-1] + "-1",
])
def test_bad_row(line):
    with pytest.raises(ValueError, match="Ligne CSV invalide"):
        list(rows(csv_rows(line)))


def test_duplicate():
    with pytest.raises(ValueError, match="dupliquée"):
        list(rows(csv_rows(VALID, VALID)))


def test_seeded_averages():
    assert ema([1, 2, 3, 5], 3) == [2, 3.5]
    assert wilder([2, 4, 6], 2) == 4.5


def make_prices(prices):
    start = date(2024, 1, 1)
    return [(start + timedelta(days=i), p + 1, p - 1, p) for i, p in enumerate(prices)]


def test_constant_prices():
    result = analyze(make_prices([10] * 201))
    assert result["rsi14"] == 50
    assert result["macd"] == {"value": 0, "signal": 0}
    assert result["sma"] == {20: 10, 50: 10, 100: 10, 200: 10}
    assert result["bollinger20"] == {"lower": 10, "middle": 10, "upper": 10}
    assert result["atr14"] == 2
    assert result["max_drawdown"] == result["volatility_252"] == 0
    assert result["price_returns"] == {"max": 0, "1y": None, "3y": None, "5y": None, "10y": None}


def test_drawdown_extremes_and_annual_returns():
    result = analyze(make_prices([100, 120, 60] + [120] * 363 + [200]))
    assert result["max_drawdown"] == -0.5
    assert result["extremes"]["worst"] == {"day": "2024-01-03", "return": -0.5}
    assert result["extremes"]["best"]["return"] == 1
    assert result["volatility_252"] > 0
    assert result["price_returns"]["max"] == result["price_returns"]["1y"] == 1
    assert result["annualized_return"] == pytest.approx(2 ** (365.2425 / 366) - 1)


def test_short_series():
    assert analyze([]) is None
    result = analyze(make_prices([10]))
    assert all(result[field] is None for field in (
        "rsi14", "macd", "atr14", "bollinger20", "volatility_252", "annualized_return"
    ))


def test_benchmark_only_aligned_intervals():
    from engine.analytics import compare

    asset = make_prices([100, 120, 108, 108])
    reference = make_prices([100, 110, 104.5, 104.5])
    result = compare(asset, reference)
    assert result["observations"] == 3
    assert result["beta"] == pytest.approx(2)
    assert result["correlation"] == pytest.approx(1)
    assert compare(asset, reference[:1] + reference[2:]) == {
        "observations": 1, "beta": None, "correlation": None,
    }


def test_alpha_vantage_compact_mapping():
    from engine.alpha_vantage import normalize

    fixture = {"Time Series (Daily)": {"2025-01-02": {
        "1. open": "10", "2. high": "12", "3. low": "8",
        "4. close": "11", "5. volume": "25",
    }}}
    record, = rows(StringIO(normalize(fixture, "TEST", "XNAS", "USD")))
    assert record == ("alpha_vantage", "TEST", "XNAS", "USD", date(2025, 1, 2), 10, 12, 8, 11, 25)


@pytest.mark.parametrize("response", [{"Note": "quota"}, {"Information": "quota"}, {"Error Message": "symbol"}])
def test_alpha_vantage_unavailable(response):
    from engine.alpha_vantage import normalize

    with pytest.raises(ValueError):
        normalize(response, "TEST", "XNAS", "USD")


def test_trailing_levels_and_exceptional_move():
    series = make_prices([100, 101] * 11 + [130])
    result = analyze(series)
    assert result["trailing_levels20"] == {"support": 99, "resistance": 131}
    assert result["latest_exceptional_move"]["flagged"]
    assert result["latest_exceptional_move"]["z_score"] > 3
    assert analyze(make_prices([100] * 22))["latest_exceptional_move"] is None
