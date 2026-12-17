"""Sell-side arithmetic in a single currency, before personal tax."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class ExitPrices:
    break_even: Decimal
    profitable: Decimal
    target: Decimal


def exit_prices(
    *,
    cost: Decimal,
    held: Decimal,
    sold: Decimal,
    fee: Decimal,
    tick: Decimal,
    rate: Decimal = Decimal(0),
    goal: Decimal = Decimal(0),
) -> ExitPrices:
    """Cost includes entry fees. Rate is a fraction of sale proceeds."""
    values = cost, held, sold, fee, tick, rate, goal
    if not all(isinstance(v, Decimal) and v.is_finite() for v in values):
        raise ValueError("Valeurs décimales finies requises.")
    if (
        min(cost, fee, goal) < 0
        or not 0 < sold <= held
        or tick <= 0
        or not 0 <= rate < 1
    ):
        raise ValueError("Paramètres de revente hors limites.")

    # Integer ratios preserve the exact boundary even for a recurring partial basis.
    basis = Fraction(cost) * Fraction(sold) / Fraction(held)
    net_per_tick = Fraction(tick) * Fraction(sold) * (1 - Fraction(rate))
    zero = (basis + Fraction(fee)) / net_per_tick
    target = zero + Fraction(goal) / net_per_tick

    def price(steps: int) -> Decimal:
        _, digits, exponent = tick.as_tuple()
        units = int("".join(map(str, digits))) * steps
        return Decimal((0, Decimal(units).as_tuple().digits, exponent))

    return ExitPrices(
        price(-(-zero // 1)), price(zero // 1 + 1), price(-(-target // 1))
    )
