# Design patterns: where they are

| Pattern | Where (folder) | Problem it solves | Note |
|---|---|---|---|
| Adapter + Factory Method | `modules/biller_integration/` | three biller protocols behind one `BillerGateway`; a new biller is one subclass | [adapter-factory-method.md](adapter-factory-method.md) |
| Decorator | `modules/biller_integration/application/decorators.py` | one timeout and logging for every adapter | in the Adapter note |
| State | `modules/payment_processing/domain/` | the 8-state payment life cycle in one place | [state.md](state.md) |
| Facade | `modules/payment_processing/application/pay_bill.py` | one entry point for the 9-step payment | [facade.md](facade.md) |
| Command | `modules/payment_processing/application/requery.py` | re-query attempts that survive restarts | [command.md](command.md) |
| Chain of Responsibility | `modules/fraud_checks/application/` | independent fraud rules, one handler each | [chain-of-responsibility.md](chain-of-responsibility.md) |
| Strategy | `modules/fees_commissions/domain/` | fixed, percentage and tiered fees as data | [strategy.md](strategy.md) |
| Observer | `events/`, `modules/notifications/` | notifications react to payment events (Member 4) | [observer.md](observer.md) |
| Template Method | `modules/reconciliation/` | one reconciliation algorithm, per-biller file parsing (Member 4) | [template-method.md](template-method.md) |
