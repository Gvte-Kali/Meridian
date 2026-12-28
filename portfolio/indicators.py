"""Indicators calculated on one ordered, homogeneous price series."""

from decimal import Decimal as D
from .performance import pct


def ema(values, n):
    if len(values) < n:
        return None
    average = sum(values[:n]) / n
    alpha = D(2) / (n + 1)
    for x in values[n:]:
        average += alpha * (x - average)
    return average


def rsi(values, n=14):
    if len(values) <= n:
        return None
    moves = [b - a for a, b in zip(values, values[1:])]
    gain = sum((max(x, D(0)) for x in moves[:n]), D(0)) / n
    loss = sum((max(-x, D(0)) for x in moves[:n]), D(0)) / n
    for x in moves[n:]:
        gain = (gain * (n - 1) + max(x, D(0))) / n
        loss = (loss * (n - 1) + max(-x, D(0))) / n
    return 100 * gain / (gain + loss) if gain + loss else None


def deviation(values, ddof=0):
    mean = sum(values) / len(values)
    return (sum((x - mean) ** 2 for x in values) / (len(values) - ddof)).sqrt()


def indicators(rows):
    if not rows:
        return {}
    values = [D(r["close"]) for r in rows]
    peak = values[0]
    drawdown = D(0)
    for x in values:
        peak = max(x, peak)
        drawdown = min(drawdown, x / peak - 1)
    change = [b / a - 1 for a, b in zip(values, values[1:])]
    summary = {
        "RSI 14": rsi(values),
        "EMA 50": ema(values, 50),
        "EMA 200": ema(values, 200),
        "Variation (%)": pct(values[-1] / values[0] - 1) if change else None,
        "Repli maximal (%)": pct(drawdown) if change else None,
        "Volatilité par observation (%)": (
            pct(deviation(change, 1)) if len(change) > 1 else None
        ),
    }
    upper = lower = high = low = volume = None
    if len(values) >= 20:
        tail = values[-20:]
        mean = sum(tail) / 20
        distance = 2 * deviation(tail)
        upper, lower = mean + distance, mean - distance

        def window(key, fn):
            if all(r[key] is not None for r in rows[-20:]):
                return fn([D(r[key]) for r in rows[-20:]])

        high = window("high", max)
        low = window("low", min)
        volume = window("volume", lambda xs: sum(xs) / 20)
    summary.update(
        {
            "Bollinger haute": upper,
            "Bollinger basse": lower,
            "Donchian haut": high,
            "Donchian bas": low,
            "Volume moyen 20": volume,
        }
    )
    return summary
