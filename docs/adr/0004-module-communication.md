# ADR 0004: Module communication (synchronous `api.py` calls in the money path, events after it)

- **Status:** Accepted
- **Date:** 2026-12-16
- **Owner:** Member 2

## Context
A payment touches fraud checks, fees, the wallet and a biller. Notifications and reconciliation
react to its result. The hold, the state change and the audit record must commit together
(NFR-01, NFR-02). A failing SMS provider must never fail a payment (NFR-05), and a slow biller
must not keep a database transaction open (hard case 2).

## Options
| Option | Money consistency | Coupling | Failure isolation |
|---|---|---|---|
| **Direct calls to `api.py` protocols inside one transaction; events published after commit** | Hold, state and audit commit or roll back together. | Callers depend on a small protocol, not on classes. | Listeners run after the money is safe; their failures are retried on their side. |
| Events for every step (choreography) | Needs sagas and compensation for a hold. | Lowest | High, but much harder to test and to explain in the demo. |
| HTTP between modules | Same problems as microservices (ADR 0003). | Network contracts | Each call can fail independently. |

## Decision
- **Money path, synchronous:**
  - PayBill (Facade) calls `Catalog`, `Fees`, `FraudService`, `Wallet` and `Billers` through
    their `api.py` protocols, passing the session where a call must join the transaction.
  - Wiring happens in composition roots (`infrastructure/wiring.py`, FastAPI dependencies);
    tests replace any part with a fake from `tests/fakes/`.
- **No transaction during I/O:**
  - The biller call happens between two units of work; the 10 s timeout is inside the adapter.
  - Re-queries follow the same rule (`RequeryRunner`).
- **Events after commit:**
  - `PaymentCompleted`, `PaymentFailed` and `PaymentUnknown` are collected during the unit of
    work and published only once it has committed.
  - Notifications and Reconciliation subscribe through Member 4's bus (Observer; in-process or
    RabbitMQ, ADR 0001).
- **Calls back into payments:**
  - Biller Integration's TopUpNet callback reaches Payment Processing only through
    `PaymentResults.apply_biller_result`. It is idempotent and ignores results for final
    payments (hard case 6).
  - Fraud checks need payment history, so they get a `PaymentActivity` port and do not import
    payment_processing, which avoids an import cycle.

## Consequences
- A crash between the commit and the publish loses an event. The payment itself is correct, and
  reconciliation still sees it. An outbox table would close this gap and is left as future work.
- Modules can be unit-tested with fakes; the hard-case tests run the real chain end to end.
