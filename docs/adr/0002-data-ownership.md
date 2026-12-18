# ADR 0002: Data ownership (one owner per table, no cross-module foreign keys)

- **Status:** Accepted
- **Date:** 2026-12-16
- **Owner:** Member 1 (data lead)

## Context
The 8 modules share one PostgreSQL database (ADR 0003). If any module could read or join any
table, the contexts would only be folders: a change to `payment` could break Reconciliation's
SQL, and nobody would know who may change a column. Money tables (ledger, audit) must also stay
correct when other modules have bugs (NFR-01, NFR-02).

## Options
| Option | Isolation | Consistency | Cost |
|---|---|---|---|
| **One owner per table; others go through `api.py`; no foreign keys across modules** | Module boundaries hold; a schema change stays inside its module. | Inside one module the database enforces everything (FKs, CHECKs, triggers); across modules the ids are plain uuid/text columns. | Some data is copied (e.g. `biller_code` on `payment`). |
| Shared tables, foreign keys everywhere | Weak | The database checks every reference. | Migrations of one module break others; every module depends on every schema. |
| One database (schema) per module | Strongest | Same as the first option. | More setup, and no single transaction across modules, which the hold + state + audit commit needs. |

## Decision
- Each module owns its tables (er.puml lists them) and its own Alembic branch (`<module>_NNNN`).
- Other modules use the owner's `api.py` (for example `wallet_for(session)`,
  `payment_results_for(session)`). They never import its models or write SQL on its tables.
- Across modules there are **no cross-module foreign keys by default**: `agent_commission.payment_reference`
  is text, `payment.service_id` and `fee_rule.service_id` are plain uuids. The three dated exceptions
  are the ones owned by Member 4's notifications and reconciliation migrations: `notification.payment_id`
  → `payment.id` (notifications_0001), `settlement_file.biller_id` → `biller.id` and
  `reconciliation_difference.payment_id` → `payment.id` (reconciliation_0001). Their migrations declare
  `depends_on` on the owner revisions so the constraints are created after the owner tables; their
  ORM models keep plain UUID columns because each module has its own SQLAlchemy metadata.
- Writes from several modules can still share **one transaction**: every `*_for(session)` works
  in the caller's session.
- Append-only data (ledger, audit, fee rules) is protected by triggers in the owner's migration.

## Consequences
- A test compares each module's models with its migrated schema, and ignores other modules'
  tables and indexes.
- References across modules can dangle if a row is deleted; nothing is deleted in PayLink
  (disable flags instead), so this is accepted.
- Reconciliation needs a biller's payments of a day without reading the catalog, so
  `biller_code` is copied onto `payment` [Guess, to confirm with Member 2].
