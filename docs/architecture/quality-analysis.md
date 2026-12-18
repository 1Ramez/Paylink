# Quality analysis: performance, availability, modifiability (one page)

Architecture: a layered modular monolith with events at the edges (ADR 0003, ADR 0004).

## Performance (NFR-03: 100 payments/s for 1 minute)
- **Measured** (docs/performance/load-test.md): 50 payments/s completed, 0.03% errors, every
  answered payment Completed. That was 4 app workers on one 4-vCPU box that also ran PostgreSQL,
  the ElectroCo mock and the load generator. **The target is not met yet.** The generator itself
  could only offer about 60/s, so the box, not only PayLink, was the limit.
- **What helps by design:**
  - No transaction stays open during the biller call (three short units of work).
  - Balances are summed from the ledger with indexed queries.
  - The app is stateless, so more workers or more instances scale out against one PostgreSQL.
- **Known cost:**
  - Each payment makes about 14 SQL round trips (catalog, fraud reads, ledger, audit).
  - Next: cache `ServiceInfo` for a few seconds, load the catalog eagerly, run the generator
    elsewhere and measure again.

## Availability
- **A biller is slow or down:**
  - Each adapter has a 10 s timeout from the rules (`TimeoutGateway`).
  - "Never reached" is REFUSED, so the money is released.
  - Anything else is TIMEOUT, so the payment is Unknown with the money held, and it is
    re-queried after 1, 5 and 15 minutes (hard case 2).
  - Other billers are not affected: the gateways are separate and the thread pool is shared but
    bounded.
- **SMS or push is down:**
  - Payment events are published only after the payment commits (ADR 0004).
  - Notifications retry on their side (Member 4, Command pattern), so a failed channel never
    fails a payment.
- **Duplicates and races:**
  - Idempotency keys and the unique index make a double tap pay once (hard case 1).
  - The wallet row lock prevents overspending (hard case 4, 50 vs 10).
  - Callbacks are deduplicated (hard case 6).
- **Single points of failure:** one PostgreSQL and one host in the course setup. See the
  deployment comparison for what a real launch would change.
- **Accepted gap:** an event can be lost if the process dies between commit and publish.
  Reconciliation still finds the payment; an outbox would close the gap.

## Modifiability
- **New biller (hard case 8):** one `BillerIntegration` subclass, its adapter, one line in
  `wiring.py` and its settings. The test adds GasCo without touching payments, wallet or fees.
- **ElectroCo API v2:** only `biller_integration/infrastructure/electroco_v2.py` (new),
  `electroco.py` (version choice) and a new test changed; switching back is configuration
  (docs/change-requests/electroco-v2.md).
- **Business rules:**
  - Limits, velocity and re-query delays live in `app_setting` and apply to the next payment
    (FR-24).
  - Fee rules are versioned rows built into Strategy objects; a new fee shape is one class.
- **New fraud rule:** one Chain of Responsibility handler.
- **Module boundaries:** modules see each other only through `api.py`, with no cross-module
  foreign keys by default (the three exceptions owned by M4 are documented in ADR 0002). That
  keeps changes inside a module, at the cost of a few copied columns.
