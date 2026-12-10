"""Daily raw price analytics. Returns are fractions, never total returns."""
import calendar
from bisect import bisect_right
from math import sqrt
from statistics import correlation, covariance, mean, pstdev, stdev, variance


def ema(values, period):
    if len(values) < period:
        return []
    result = [mean(values[:period])]
    alpha = 2 / (period + 1)
    for value in values[period:]:
        result.append(result[-1] + alpha * (value - result[-1]))
    return result


def wilder(values, period):
    if len(values) < period:
        return None
    average = mean(values[:period])
    for value in values[period:]:
        average += (value - average) / period
    return average


def analyze(rows):
    if not rows:
        return None
    days = [row[0] for row in rows]
    close = [float(row[3]) for row in rows]
    returns = [b / a - 1 for a, b in zip(close, close[1:])]
    changes = [b - a for a, b in zip(close, close[1:])]
    up = wilder([max(0, d) for d in changes], 14)
    down = wilder([max(0, -d) for d in changes], 14)
    rsi = None
    if up is not None:
        rsi = 100 - 100 / (1 + up / down) if down else (100 if up else 50)
    fast, slow = ema(close, 12), ema(close, 26)
    macd_values = [f - s for f, s in zip(fast[14:], slow)]
    signal = ema(macd_values, 9)
    peak = close[0]
    drawdown = 0.0
    for value in close:
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
    periods = {"max": close[-1] / close[0] - 1}
    for years in (1, 3, 5, 10):
        year = days[-1].year - years
        cutoff = days[-1].replace(year=year, day=min(
            days[-1].day, calendar.monthrange(year, days[-1].month)[1]
        ))
        index = bisect_right(days, cutoff) - 1
        periods[f"{years}y"] = (
            close[-1] / close[index] - 1
            if index >= 0 and (cutoff - days[index]).days <= 7 else None
        )
    sma = {p: mean(close[-p:]) if len(close) >= p else None for p in (20, 50, 100, 200)}
    midpoint = sma[20]
    width = 2 * pstdev(close[-20:]) if midpoint is not None else None
    true_ranges = [
        max(float(high) - float(low), abs(float(high) - previous), abs(float(low) - previous))
        for (_, high, low, _), previous in zip(rows[1:], close)
    ]
    duration = (days[-1] - days[0]).days
    reference_returns = returns[-21:-1]
    exceptional_move = None
    if len(reference_returns) == 20:
        reference_volatility = stdev(reference_returns)
        if reference_volatility:
            z_score = (returns[-1] - mean(reference_returns)) / reference_volatility
            exceptional_move = {"z_score": z_score, "flagged": abs(z_score) >= 3}
    levels = None
    if len(rows) >= 20:
        levels = {
            "support": float(min(row[2] for row in rows[-20:])),
            "resistance": float(max(row[1] for row in rows[-20:])),
        }
    return {
        "from": days[0].isoformat(),
        "as_of": days[-1].isoformat(),
        "observations": len(rows),
        "price_returns": periods,
        "annualized_return": (close[-1] / close[0])**(365.2425 / duration) - 1
            if duration >= 365 else None,
        "max_drawdown": drawdown,
        "volatility_252": stdev(returns) * sqrt(252) if len(returns) >= 2 else None,
        "sma": sma,
        "rsi14": rsi,
        "macd": dict(value=macd_values[-1], signal=signal[-1] if signal else None)
            if macd_values else None,
        "bollinger20": dict(lower=midpoint - width, middle=midpoint, upper=midpoint + width)
            if width is not None else None,
        "atr14": wilder(true_ranges, 14),
        "trailing_levels20": levels,
        "latest_exceptional_move": exceptional_move,
        "extremes": {
            "best": extreme(returns, days, max),
            "worst": extreme(returns, days, min),
        },
    }


def extreme(returns, days, select):
    if not returns:
        return None
    index = select(range(len(returns)), key=returns.__getitem__)
    return {"day": days[index + 1].isoformat(), "return": returns[index]}


def compare(rows, benchmark):
    """Match daily returns only when both series share both endpoints."""
    def intervals(series):
        return {
            (previous[0], current[0]): float(current[3] / previous[3]) - 1
            for previous, current in zip(series, series[1:])
        }

    asset, reference = intervals(rows), intervals(benchmark)
    common = sorted(asset.keys() & reference.keys())
    result = {"observations": len(common), "beta": None, "correlation": None}
    if len(common) >= 3:
        asset_returns = [asset[key] for key in common]
        reference_returns = [reference[key] for key in common]
        reference_variance = variance(reference_returns)
        if reference_variance:
            result["beta"] = covariance(asset_returns, reference_returns) / reference_variance
            if variance(asset_returns):
                result["correlation"] = correlation(asset_returns, reference_returns)
    return result
