# PayLink

Bill-payment and wallet backend (Python 3.12, FastAPI, PostgreSQL). Year Work Project.

Customers pay utility bills (electricity, water, mobile, internet) from a digital wallet. Phase 2 adds the working system: accounts and a double-entry wallet, fees, the biller catalog and three biller integrations (with mock billers), payments with fraud checks, re-queries, notifications and reconciliation.

## Start the stack

Docker Desktop (or Docker Engine) must be running.

```bash
git clone https://github.com/1Ramez/Paylink.git
cd Paylink && docker compose up --build
```

Check services and endpoints:

- `docker compose ps` shows service state and health.
- When the app is healthy, its health endpoint is http://localhost:8000/health and its API docs are
  http://localhost:8000/docs.
- Mock biller health checks use ports 8101 (ElectroCo), 8102 (AquaCo) and 8103 (TopUpNet).
- RabbitMQ management UI: http://localhost:15672 (`paylink` / `paylink-local` local defaults).

Stop it with `Ctrl+C`, then `docker compose down`. Add `-v` to also delete the database, broker,
and settlement data.

The Compose file works without configuration. To change local database or broker credentials, copy
`.env.example` to `.env` and edit it (never commit a real `.env`). These defaults are for local
development only.

## Demo accounts (auth stub)

There is no login in Phase 2: send `X-User-Id` (UUID) and `X-Role` headers. The migrations seed
two staff accounts (`src/paylink/modules/accounts_wallet/domain/staff.py`):

| Role | X-User-Id |
|------|-----------|
| ADMIN | `11111111-1111-4111-8111-111111111111` |
| SUPPORT | `22222222-2222-4222-8222-222222222222` |

Customers register with `POST /customers` (no headers) and then use the returned `user_id` with
`X-Role: CUSTOMER`. Agents are created by the admin with `POST /admin/agents`.

## Try a payment (5 minutes)

The three real mock billers start with the stack. The app reaches them at their Compose service
names; from the host, their health checks use ports 8101, 8102 and 8103. Use curl or Swagger at
http://localhost:8000/docs:

```bash
# 1. register a customer (keep the user_id)
curl -s -X POST localhost:8000/customers -H 'Content-Type: application/json' \
  -d '{"name": "Mona", "phone": "+201001234567"}'
U=<user_id>; H=(-H "X-User-Id: $U" -H "X-Role: CUSTOMER" -H 'Content-Type: application/json')

# 2. top up the wallet (simulated card)
curl -s -X POST localhost:8000/wallets/me/topups "${H[@]}" -d '{"amount": "500.00", "reference": "CARD-1"}'

# 3. billers and services, then ask ElectroCo what is owed (amount, fee, total)
curl -s localhost:8000/billers "${H[@]}"
curl -s -X POST localhost:8000/inquiries "${H[@]}" \
  -d '{"service_id": "5e000000-0000-4000-8000-000000000001", "input_values": {"meter_number": "12345678"}}'

# 4. pay (the same Idempotency-Key again returns the same payment, never a second charge)
curl -s -X POST localhost:8000/payments "${H[@]}" -H 'Idempotency-Key: demo-1' \
  -d '{"service_id": "5e000000-0000-4000-8000-000000000001", "input_values": {"meter_number": "12345678"}, "bill_amount": "350.00"}'

# 5. see it and the wallet
curl -s localhost:8000/payments "${H[@]}"
curl -s localhost:8000/wallets/me/transactions "${H[@]}"
```

**Make a biller misbehave** (hard cases):
- `curl -X POST localhost:8101/_control -H 'Content-Type: application/json' -d '{"mode": "slow", "delay_ms": 12000}'`: the payment
  becomes Unknown and is re-queried.
- Send `{"mode": "refuse", "code": "40"}` to `http://localhost:8101/_control` to refuse payments.
- Send `{"mode": "down"}` to `http://localhost:8101/_control` to make the biller unavailable.
- Send `{"mode": "normal"}` to restore it. AquaCo and TopUpNet controls use ports 8102 and 8103.

**Re-queries** of Unknown payments run in a worker: the Compose stack includes a `requery-worker`
service, and it can also run by hand with
`python -m paylink.modules.payment_processing.requery_worker`.

**Staff** use the demo headers above: `PUT /admin/settings/{key}` changes a business rule for
the next payment, `POST /admin/fee-rules` adds a fee version,
`POST /support/accounts/{id}/block` blocks an account, and
`GET /support/payments/{reference}` returns a payment (SUPPORT/ADMIN) with its state history,
re-queries, biller callbacks and notification statuses (FR-20).

Seeded services: ElectroCo `5e000000-0000-4000-8000-000000000001` (meter_number),
AquaCo `...0002` (account_number `AQ` + digits), TopUpNet `...0003` (phone_number, amount you
choose). Mock contract: `mock_billers/CONTRACT.md`.

## Tests, coverage and load test

```bash
pytest                                   # unit tests; integration tests need TEST_DATABASE_URL
pytest --cov=src/paylink                 # coverage
pytest -m "not slow"                     # skip the 10 s real-timeout hard case
python loadtest/pay_bills.py --rate 100 --seconds 60   # NFR-03, see docs/performance/load-test.md
```

## Documents

- ADRs: `docs/adr/`.
- Design patterns and where they are: `docs/patterns/README.md`.
- Quality analysis: `docs/architecture/quality-analysis.md`.
- Deployment: `docs/deployment.md`.
- Deployment comparison: `docs/deployment/comparison.md`.
- Pipeline, health check and rollback section: `docs/deployment/pipeline-and-rollback.md`.
- ElectroCo v2 change: `docs/change-requests/electroco-v2.md`.
- Demo video script: `docs/demo-script.md`.
- AI use: `docs/prompt-log.md`.

## Develop locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows (Command Prompt): .venv\Scripts\activate
pip install -r requirements-dev.txt
ruff check .
pytest --cov=src/paylink/modules --cov-report=term-missing --cov-fail-under=70
```

### Integration tests against a local PostgreSQL

Tests marked `integration` are skipped unless `TEST_DATABASE_URL` points at an empty test
database. The test session runs `alembic upgrade heads` on it first.

```bash
docker compose up -d db                                    # or any local PostgreSQL 16
docker compose exec db createdb -U paylink paylink_test
export TEST_DATABASE_URL=postgresql://paylink:paylink-local@localhost:5432/paylink_test
# Windows (PowerShell): $env:TEST_DATABASE_URL="postgresql://paylink:paylink-local@localhost:5432/paylink_test"
pytest -m integration
```

The `db` service does not publish port 5432 by default; to reach it from your machine add
`ports: ["5432:5432"]` to it in a `docker-compose.override.yml` (not committed).

### Database migrations

Each module has its own Alembic branch. `alembic upgrade heads` applies all of them (the app
container runs it on start). See `docs/api-conventions.md` for how to add a migration.

## CI

The workflow `.github/workflows/ci.yml` has two jobs. `build-test` runs on every push and pull request and:

1. installs the dependencies,
2. lints with `ruff check .`,
3. runs all tests against a `postgres:16` service with coverage and fails below 70% on the domain
   modules (`src/paylink/modules`),
4. uploads the `coverage-report` artifact (coverage.xml),
5. builds every image with `docker compose build`.

`deploy` runs on `main` after `build-test` on a self-hosted Linux runner with Docker: it runs
`scripts/deploy.sh "${GITHUB_SHA}"` (tags images with the commit SHA, starts the full stack), then
`scripts/healthcheck.sh` (polls `GET /health` every 5 s for up to 120 s) and rolls back to the
previous commit with `scripts/rollback.sh` if the health check fails. See `docs/deployment.md`.

## Project structure

```
.github/
  workflows/ci.yml            CI pipeline (jobs: build-test, deploy on main)
  pull_request_template.md
alembic.ini, migrations/      Alembic (one branch per module, versions in each module)
docs/
  api-conventions.md          error shape, auth headers, status codes, migrations
  requirements.md             problem summary, stakeholders, priorities
  user-stories.md             25 user stories
  non-functional-requirements.md
  questions-and-decisions.md  decisions and open questions
  glossary.md
  prompt-log.md               AI prompt log
  design/                     PlantUML sources (use case, class, sequences, state, ER)
src/paylink/
  main.py                     FastAPI app, OpenAPI tags, register_routers()
  config.py                   settings from environment variables
  shared/                     db (unit of work), errors, auth stub, money, clock
  modules/                    one package per module (accounts_wallet, biller_catalog,
                              payment_processing, biller_integration, fees_commissions,
                              notifications, fraud_checks, reconciliation)
tests/                        unit and integration tests
scripts/                      deploy.sh, healthcheck.sh, record-deploy.sh and rollback.sh
mock_billers/                 three protocol-faithful mock billers
Dockerfile                    FastAPI app image
Dockerfile.worker             worker image (notifications, reconciliation, re-query)
docker-compose.yml            app, PostgreSQL 16, RabbitMQ, workers and mock billers
```

## Design diagrams

The diagrams in `docs/design/` are PlantUML source files. Render them with the VS Code PlantUML extension or the PlantUML jar (`java -jar plantuml.jar docs/design/*.puml`).

## Team rules

- Never push to `main`; open a pull request and get a review from a teammate.
- Name the AI tool in the commit message when AI wrote more than half of a change.
- Log AI use in `docs/prompt-log.md`.
- Never commit secrets or real personal data.
