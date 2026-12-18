# ADR 0003: Architecture style (layered modular monolith with event-driven edges)

- **Status:** Accepted
- **Date:** 2026-12-16
- **Owner:** Member 3 (architecture lead)
- **Numbering:** 0002 is left for Member 1's data-ownership ADR; renumber at merge if needed.

## Context

PayLink moves money: the wallet hold, the payment state and its audit record must commit
together (NFR-01, NFR-02). It must survive slow or failing billers (NFR-05: a biller outage does
not stop payments to other billers), absorb a biller API change in one place (ElectroCo v2), and
let a new biller be added without touching other modules (NFR-06, hard case 8). The team is four
students with about 168 hours, one Docker host and a Friday deadline. The Lab 8 sheet offers
layered, monolith, microservices, DDD and event-driven styles.

## Options

| Option | Money consistency | Change isolation | Operations for a 4-person team |
|---|---|---|---|
| **Layered modular monolith, DDD contexts, events at the edges** | One PostgreSQL transaction covers hold + state + audit. | Each context owns its tables and exposes only `api.py`; billers are hidden behind `BillerGateway`. | One app image plus two workers and the mock billers in one compose file. |
| Microservices (one service per context) | Hold and state live in different databases: needs sagas or two-phase commit. | Strong, but every contract becomes a network API with versioning. | Many images, service discovery, distributed tracing; too much for the time we have. |
| Plain layered monolith without contexts | Same as the first option. | Weak: any module may import any other; a biller change can spread. | Simplest, but hard cases 8 and the v2 change would touch payment code. |

## Decision

Keep **one FastAPI application and one PostgreSQL database**, cut into the **8 bounded contexts**
of the work-division document, each with `routes/` (presentation), `application/` and `domain/`
(business logic) and `infrastructure/` (data access, adapters, migrations). Contexts call each
other only through `api.py` and never read another context's tables. **Inside the money path
calls are synchronous** (fraud, fees, wallet, catalog, billers); **outside it they are events**
(Notifications and Reconciliation behind the bus, ADR 0001).

For the billers this means: Payment Processing only knows `biller_integration.api.Billers` and
`BillerResult`; ElectroCo, AquaCo and TopUpNet each sit behind an adapter created by its own
`BillerIntegration` subclass (Adapter + Factory Method, see
`docs/patterns/adapter-factory-method.md`). TopUpNet's asynchronous answer comes back through
`POST /callbacks/topupnet`, stored once in the integration's own `biller_callback` table.

## Consequences

- Positive: one transaction for money, simple deployment, clear owner per folder; the ElectroCo v2
  change touched 2 files in `biller_integration/infrastructure/`, and adding GasCo in hard case 8
  needs one class and its settings.
- Negative: the whole app scales as one unit (acceptable: 100 payments/s is a single-app load);
  a slow biller holds a worker thread until the 10 s timeout, so the timeout decorator runs biller
  calls in a bounded thread pool.
- Rules that keep it true: imports across contexts go through `api.py`; no foreign keys or SQL
  across contexts (the three documented exceptions owned by M4 are `notification.payment_id` →
  `payment.id`, `settlement_file.biller_id` → `biller.id` and `reconciliation_difference.payment_id`
  → `payment.id`, see ADR 0002); every new external dependency gets a fake in `tests/fakes/`.
- Revisit if one context needs independent scaling or a separate team: Biller Integration is the
  first candidate to extract, because it already talks to the rest only through `Billers` and the
  callback route.
