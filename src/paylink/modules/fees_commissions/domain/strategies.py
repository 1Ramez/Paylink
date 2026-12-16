"""Strategy pattern: the ways to compute a fee, chosen at run time from a fee rule.

A new kind of fee is one new class here plus one entry in STRATEGIES.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Protocol

CENT = Decimal("0.01")


def money(value: Decimal | str) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


class FeeStrategy(Protocol):
    def calculate(self, amount: Decimal) -> Decimal: ...


@dataclass(frozen=True)
class FixedFee:
    amount: Decimal

    def calculate(self, amount: Decimal) -> Decimal:
        return money(self.amount)


@dataclass(frozen=True)
class PercentageFee:
    rate: Decimal
    minimum: Decimal = Decimal("0.00")

    def calculate(self, amount: Decimal) -> Decimal:
        return max(money(amount * self.rate), money(self.minimum))


@dataclass(frozen=True)
class TieredFee:
    """tiers: (up_to inclusive, fee) in ascending order; above_fee beyond the last tier."""

    tiers: tuple[tuple[Decimal, Decimal], ...]
    above_fee: Decimal

    def calculate(self, amount: Decimal) -> Decimal:
        for up_to, fee in self.tiers:
            if amount <= up_to:
                return money(fee)
        return money(self.above_fee)


def _fixed(p: Mapping[str, Any]) -> FeeStrategy:
    return FixedFee(Decimal(p["amount"]))


def _percentage(p: Mapping[str, Any]) -> FeeStrategy:
    return PercentageFee(Decimal(p["rate"]), Decimal(p.get("minimum", "0")))


def _tiered(p: Mapping[str, Any]) -> FeeStrategy:
    tiers = tuple((Decimal(t["up_to"]), Decimal(t["fee"])) for t in p["tiers"])
    return TieredFee(tiers, Decimal(p["above_fee"]))


STRATEGIES = {"FIXED": _fixed, "PERCENTAGE": _percentage, "TIERED": _tiered}


def strategy_for(strategy_type: str, parameters: Mapping[str, Any]) -> FeeStrategy:
    try:
        build = STRATEGIES[strategy_type]
    except KeyError as exc:
        raise ValueError(f"unknown fee strategy {strategy_type!r}") from exc
    return build(parameters)
