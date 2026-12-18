# Pattern note: Strategy (Fees, Member 1)

Folder: `src/paylink/modules/fees_commissions/domain/` (`strategies.py`, `fee_calculator.py`).

## Problem
Section 2.6 has three fee shapes: a fixed 2.50 (electricity, water), 1.5% with a 1.00 minimum
(mobile), and tiers (internet: 2.00 up to 200, then 4.00). There is also a promotion that sets
the fee to zero. Admins change rules without a redeploy (FR-24), and a payment must keep the
rule version it was charged with.

## Code before
```python
if category in ("ELECTRICITY", "WATER"): fee = Decimal("2.50")
elif category == "MOBILE": fee = max(amount * Decimal("0.015"), Decimal("1.00"))
elif category == "INTERNET": fee = Decimal("2.00") if amount <= 200 else Decimal("4.00")
```

## AI prompt and answer
Prompt (M3-13): "Fee calculator by TDD, then refactor to Strategy; rules stored as versioned
rows." Answer: `FixedFee`, `PercentageFee` and `TieredFee` behind `FeeStrategy.calculate`, plus
`strategy_for(type, parameters)` to build one from a `fee_rule` row.
`FeeCalculator.calculate_with(rule, promotion)` applies the promotion first.

## Critique
- Kept: a fee rule is data (`strategy_type` plus JSON parameters), so an admin creates a new
  version through `POST /admin/fee-rules` and no code changes. The table is append-only (a
  trigger refuses UPDATE and DELETE).
- Checked: money stays `Decimal` with ROUND_HALF_UP; the minimum fee is applied after rounding.
- Limit: a new kind of fee (not fixed, percentage or tiered) is still a new class plus one line in
  `STRATEGIES`.

## Final code (excerpts)
```python
# src/paylink/modules/fees_commissions/domain/strategies.py
class FeeStrategy(Protocol):
    def calculate(self, amount: Decimal) -> Decimal: ...

@dataclass(frozen=True)
class FixedFee:
    amount: Decimal
    def calculate(self, amount): return money(self.amount)

@dataclass(frozen=True)
class PercentageFee:
    rate: Decimal
    minimum: Decimal = Decimal("0.00")
    def calculate(self, amount): return max(money(amount * self.rate), money(self.minimum))

@dataclass(frozen=True)
class TieredFee:
    tiers: tuple[tuple[Decimal, Decimal], ...]
    above_fee: Decimal
    def calculate(self, amount):
        for up_to, fee in self.tiers:
            if amount <= up_to:
                return money(fee)
        return money(self.above_fee)

STRATEGIES = {"FIXED": _fixed, "PERCENTAGE": _percentage, "TIERED": _tiered}
def strategy_for(strategy_type, parameters) -> FeeStrategy:
    return STRATEGIES[strategy_type](parameters)
```
