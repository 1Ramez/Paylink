# API conventions

Every member follows these rules for endpoints, errors and migrations. Owner: Member 1 (quality lead).

## Module layout

```
src/paylink/modules/<module>/
  api.py            the module's ONLY public interface (protocols, dataclasses, exceptions)
  routes/           FastAPI routers (presentation layer); exposes `routers: list[APIRouter]`
  application/      use cases and ports
  domain/           entities and business rules, no framework imports
  infrastructure/   SQLAlchemy models (own DeclarativeBase), repositories, migrations/
```

The presentation folder is `routes/`, not `api/`: Python cannot have both an `api.py` module and an
`api/` package in the same folder. Modules import only each other's `api.py`.

Register a module's routers in `register_routers()` in `src/paylink/main.py`, one block per module.

## Authentication stub

| Header | Value |
|--------|-------|
| `X-User-Id` | UUID. Customers and agents: their `app_user.id`. Staff: their `staff_account.id`. |
| `X-Role` | `CUSTOMER`, `AGENT`, `ADMIN` or `SUPPORT` (case-insensitive) |

- Missing header, bad UUID or unknown role: `401 UNAUTHENTICATED`.
- Wrong role for the endpoint: `403 FORBIDDEN`.
- In a route: `actor: CurrentActor` (any role) or
  `actor: Annotated[Actor, Depends(require_role(Role.ADMIN))]`
  (from `paylink.shared.auth`).

Demo staff accounts are listed in the README.

## Error shape

Every error, including validation errors and unknown routes, has this body:

```json
{"error": {"code": "INSUFFICIENT_FUNDS", "message": "Human readable text.", "details": {}}}
```

- Raise `paylink.shared.errors.DomainError(code, message, http_status, details)` or a subclass
  defined in your module's `api.py`. Do not raise `HTTPException` for business errors.
- `code` is UPPER_SNAKE_CASE and stable (clients and tests rely on it); `message` may change.
- Request validation errors: `422 VALIDATION_ERROR`, `details.errors` lists the fields.

## Status codes

| Code | When |
|------|------|
| 200 | Read or idempotent replay that returns an existing result |
| 201 | Something was created (account, top-up, refund request) |
| 202 | Payment accepted but not final yet (`Unknown`, waiting for a callback) |
| 400 | Business rule broken that is not a conflict |
| 401 / 403 | Auth stub, see above |
| 404 | Resource not found (`ACCOUNT_NOT_FOUND`, ...) |
| 409 | Conflict with current state (`PHONE_ALREADY_REGISTERED`, `INSUFFICIENT_FUNDS`, reused reference) |
| 422 | Request body or parameters are not valid |

## Naming

- Paths: plural nouns, kebab-case, no verbs where a noun works: `/customers`, `/wallets/me`,
  `/wallets/me/topups`, `/admin/agents`. Admin endpoints under `/admin`, support under `/support`.
- JSON fields: snake_case. Money: string with two decimals (`"352.50"`), currency `EGP`.
  Use `paylink.shared.money.to_money()`; never float.
- Times: ISO 8601 with time zone (UTC in the database, `timestamptz`).
- Tags: `system, accounts, wallet, fees, admin, support, billers, payments, callbacks,
  notifications, reconciliation` (defined in `main.py`; do not add new ones without the team).

## Database and migrations

- Each module owns its tables and has its own Alembic branch, labelled with the module name.
  Never read or write another module's tables; never add a foreign key to them, except the
  three documented exceptions in ADR 0002 (notifications/reconciliation to payment/biller). Store
  the other module's id or code as a plain column instead.
- Each module declares its own `DeclarativeBase` in `infrastructure/models.py`.
- Apply all branches: `alembic upgrade heads` (the app container does this on start).
- Add a revision on your branch (run from the repository root, `DATABASE_URL` set):

  ```bash
  alembic revision -m "create wallet tables" --head=accounts_wallet@head
  ```

  For autogenerate, add `--autogenerate` and review the file: autogenerate misses CHECK
  constraints and triggers.
- Show heads: `alembic heads` (one per module). History of one branch:
  `alembic history -r accounts_wallet@base:accounts_wallet@head`.
- A use case runs in one `unit_of_work()`: the business change and its audit record commit
  together or not at all.

## Tests

- Unit tests need nothing. Integration tests use the marker `@pytest.mark.integration` and the
  `db_session` / `session_factory` fixtures from `tests/conftest.py`; they are skipped when
  `TEST_DATABASE_URL` is not set and run in CI against PostgreSQL 16.
- Each test runs in a transaction that is rolled back. Tests that need committed data (threads)
  must clean up after themselves.
