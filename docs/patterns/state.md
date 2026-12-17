# Pattern note: State (Payment life cycle, Member 2)

Folder: `src/paylink/modules/payment_processing/domain/` (`states.py`, `payment.py`).

## Problem
A payment has 8 states (brief section 2.5) and only some moves are legal: for example Completed is
final, and an Unknown payment may still complete after a re-query but is never refunded
automatically. Callbacks, re-queries and the PayBill flow all move payments, so the rules must
live in one place. A wrong move would charge someone twice or release money that the biller has
already taken.

## Code before
```python
def move(payment, to):
    if payment.state == "SentToBiller" and to in ("Unknown", "Failed", "Completed"): ...
    elif payment.state == "Unknown" and to in ("Failed", "Completed"): ...
    elif payment.state == "Failed" and to == "Refunded": ...
    else: raise IllegalTransition
```
Every caller repeats checks like `if state in (...)`, and nothing stops two callers from
disagreeing.

## AI prompt and answer
Prompt (Claude Code, Claude Opus 5.5, M3-14): "Payment state machine with the State pattern,
one class per state; TDD red, green, then refactor." Answer: a green step with a transition table,
then a refactor to `PaymentState` subclasses. Each subclass answers `can_move_to`, `is_final` and
`awaits_biller_result`, and `Payment.move_to` asks the current state.

## Critique
- Kept: `awaits_biller_result` is a state question, which lets `ApplyBillerResult` ignore late
  results for final payments (hard case 6) without listing states.
- Added after review: the database repeats the same table as a CHECK on
  `payment_state_history`, so even a hand-written SQL row cannot record Completed -> Refunded.
- Limit: the transition list exists twice, in `states.py` and in the migration. A test (72
  cases) pins the Python side, and a database test checks one illegal row.

## Final code (excerpt)
```python
class SentToBiller(PaymentState):
    name = "SentToBiller"
    allowed = ("Unknown", "Failed", "Completed")
    awaits_biller_result = True
```
