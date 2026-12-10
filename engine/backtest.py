"""Evaluate a fixed single-listing SMA rule on user-supplied daily data."""
from collections import deque
from datetime import date
import json
import sys

from .valuation import number


def prepare(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Une série journalière est requise")
    result = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Chaque séance doit être un objet")
        try:
            day = date.fromisoformat(row.get("day", ""))
        except (TypeError, ValueError) as exc:
            raise ValueError("Date de séance invalide") from exc
        if result and day <= result[-1][0]:
            raise ValueError("Les séances doivent être uniques et croissantes")
        result.append((
            day,
            number(row, "open", minimum=0.000001),
            number(row, "close", minimum=0.000001),
            number(row, "dividend", minimum=0),
        ))
    return result


def simulate(rows, window, start, fee):
    cash = 1.0
    shares = 0.0
    history = deque(maxlen=window)
    previous_signal = False
    equity = []
    trades = 0
    for index, (_, opening, closing, dividend) in enumerate(rows):
        if index >= start:
            cash += shares * dividend
            if previous_signal and not shares:
                shares = cash / (opening * (1 + fee))
                cash = 0.0
                trades += 1
            elif not previous_signal and shares:
                cash += shares * opening * (1 - fee)
                shares = 0.0
                trades += 1
            equity.append(cash + shares * closing * (1 - fee))
        history.append(closing)
        previous_signal = len(history) == window and closing > sum(history) / window
    peak = 1.0
    drawdown = 0.0
    for value in equity:
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
    return {
        "from": rows[start][0].isoformat(),
        "to": rows[-1][0].isoformat(),
        "sessions": len(equity),
        "trades": trades,
        "net_return": equity[-1] - 1,
        "max_drawdown": drawdown,
    }


def backtest(data):
    if data.get("price_basis") != "split_adjusted_with_separate_dividends":
        raise ValueError("Fournir des prix ajustés des splits, avec dividendes sur la même base")
    window = data.get("sma_window")
    if type(window) is not int or not 2 <= window <= 250:
        raise ValueError("sma_window doit être un entier entre 2 et 250")
    fee = number(data, "fee_bps", minimum=0, maximum=1000) / 10_000
    try:
        split = date.fromisoformat(data.get("out_of_sample_from", ""))
    except (TypeError, ValueError) as exc:
        raise ValueError("Date hors échantillon invalide") from exc
    rows = prepare(data.get("sessions"))
    start = sum(row[0] < split for row in rows)
    if start <= window or len(rows) - start < 2:
        raise ValueError("Historique insuffisant avant ou après la date de séparation")
    return {
        "method": "fixed_sma_next_open_v1",
        "sma_window": window,
        "fee_bps": fee * 10_000,
        "in_sample": simulate(rows[:start], window, window, fee),
        "out_of_sample": simulate(rows, window, start, fee),
    }


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise ValueError("Un objet JSON est attendu")
        print(json.dumps(backtest(data), indent=2, allow_nan=False))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
