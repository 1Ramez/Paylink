# Pattern note: Chain of Responsibility (Fraud checks, Member 2)

Folder: `src/paylink/modules/fraud_checks/application/` (`handlers.py`, `chain.py`).

## Problem
Before money is held, a payment must pass four independent rules (FR-18, FR-19, US-13): the
account is not blocked, the amount is within the global and service limits, the daily limit is
not exceeded, and the payer is not going too fast. The velocity rule also blocks the account.
New rules are expected, and every rule must return a reason the customer can read.

## Code before
```python
def check(payment):
    if account.blocked: return reject(...)
    if amount < 5 or amount > 10000: return reject(...)
    if today + amount > limit: return reject(...)
    if recent >= 5: block(...); return reject(...)
```
One function that grows with every rule, with the numbers written into the code.

## AI prompt and answer
Prompt (M3-16): "fraud_checks with Chain of Responsibility: AccountBlocked, SingleAmount,
DailyLimit, Velocity; numbers from RulesProvider at check time." Answer: a `Handler` base whose
`handle` calls `check` and passes to `next` only if the request passed, the four handlers,
`build_chain(list)`, and `FraudService`/`PaymentActivity` in `api.py`.

## Critique
- Kept: the order is chosen in one place (`default_chain`). Velocity comes last because it has a
  side effect (it blocks the account), so a payment that is already rejected never blocks anyone.
- Fixed: the payer's recent payments live in Payment Processing's table. Instead of letting
  fraud_checks read it, the chain receives a `PaymentActivity` port, and PayBill passes the
  implementation in (no import cycle).
- Limit: the checks are not serialized. Under true concurrency several payments can pass
  Velocity at the same moment (seen in the 50-payment hard-case test); the wallet lock still
  stops any overspend.
- Test: a fifth handler is added in a test with no change to the other four.

## Final code (excerpts)
```python
# src/paylink/modules/fraud_checks/application/handlers.py
class Handler:
    next: "Handler | None" = None

    def handle(self, request: FraudRequest) -> FraudDecision:
        decision = self.check(request)
        if not decision.allowed or self.next is None:
            return decision
        return self.next.handle(request)

    def check(self, request: FraudRequest) -> FraudDecision:
        raise NotImplementedError

# src/paylink/modules/fraud_checks/application/chain.py
def default_chain(accounts, activity, rules, clock) -> FraudChain:
    return build_chain([
        AccountBlocked(accounts, clock), SingleAmount(rules),
        DailyLimit(accounts, activity, clock), Velocity(accounts, activity, rules, clock),
    ])
```
