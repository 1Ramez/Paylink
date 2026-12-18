# Pattern note: Facade (PayBill, Member 2)

Folder: `src/paylink/modules/payment_processing/application/pay_bill.py`.

## Problem
Paying a bill touches six modules in a strict order (seq-pay.puml): idempotency, catalog, fees,
fraud, wallet, biller, then capture or release, commission and events. The route, a future
mobile backend and the tests should not each repeat this order or know which transaction each
step belongs to.

## Code before
The route would call `catalog.validate_payment`, `fees.quote`, `fraud.check`, `wallet.hold`,
`billers.pay` and `wallet.capture` one after another. It would also have to remember that the
biller call needs no open transaction and that events go out only after the commit.

## AI prompt and answer
Prompt (M3-17): "PayBill as a Facade: one entry point calling fraud checks, fees, wallet hold,
biller gateway and event publishing in the right order." Answer: `PayBill.execute(actor, key,
service_id, inputs, amount, customer_id)`, which returns a `PaymentOutcome` with the HTTP status.
It works in three units of work, with the biller call outside any transaction, and
`PaymentTools` gives the collaborators of one transaction.

## Critique
- Kept: the late-result logic is reused from `ApplyBillerResult` (callbacks and re-queries use
  it too), so "PAID captures and records the fee" is written once.
- Fixed in review: when the catalog refused the amount, no Rejected record was left. Out-of-range
  amounts now go to the fraud chain, which records the rejection.
- Fixed by hard case 1: 20 identical requests at the same moment hit the unique idempotency key.
  The loser's hold is rolled back with its insert, and it replays the winner.
- Limit: a replay while the first request is still at the biller answers "being processed", not
  the final result.

## Final code (excerpt)
```python
# src/paylink/modules/payment_processing/application/pay_bill.py
class PayBill:
    def execute(self, actor, idempotency_key, service_id, input_values, bill_amount,
                customer_id=None) -> PaymentOutcome:
        payer_id, agent_id = _payer_of(actor, customer_id)
        ...
        with self.unit_of_work() as tools:
            ...                       # idempotency replay, catalog, fees, fraud, hold
            payment = self._start(...)  # FundsHeld -> SentToBiller, commit
        if payment.state == "Rejected":
            return PaymentOutcome.of(payment)
        result = self.billers.pay(payment.reference, service, input_values, bill_amount)
        return self._finish(payment.reference, payment.biller_code, result)

    def _finish(self, reference, biller_code, result) -> PaymentOutcome:
        events = _Collecting()
        with self.unit_of_work() as tools:
            ...                       # ApplyBillerResult: capture/release, fee, commission
        for event in events.events:   # after the commit
            self.publisher.publish(event)
        return PaymentOutcome.of(payment)
```
