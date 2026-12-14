# PayLink

Bill-payment and wallet backend (Python 3.12, FastAPI, PostgreSQL). Year Work Project.

Customers pay utility bills (electricity, water, mobile, internet) from a digital wallet. This repository currently holds the Phase 1 foundation: requirements, design diagrams, a runnable app skeleton with a health endpoint, Docker, and the CI pipeline.

## Run it (two commands)

Docker Desktop (or Docker Engine) must be running.

```bash
git clone https://github.com/1Ramez/Paylink.git
cd Paylink && docker compose up --build
```

Then check:

- Health check: http://localhost:8000/health returns `{"status":"ok"}`
- API documentation (OpenAPI): http://localhost:8000/docs

Stop it with `Ctrl+C`, then `docker compose down`. Add `-v` to also delete the database volume.

The compose file works without any configuration. To change the database credentials, copy `.env.example` to `.env` and edit it (never commit a real `.env`).

## Demo accounts (auth stub)

There is no login in Phase 2: send `X-User-Id` (UUID) and `X-Role` headers. The migrations seed
two staff accounts (`src/paylink/modules/accounts_wallet/domain/staff.py`):

| Role | X-User-Id |
|------|-----------|
| ADMIN | `11111111-1111-4111-8111-111111111111` |
| SUPPORT | `22222222-2222-4222-8222-222222222222` |

Customers register with `POST /customers` (no headers) and then use the returned `user_id` with
`X-Role: CUSTOMER`. Agents are created by the admin with `POST /admin/agents`.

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
export TEST_DATABASE_URL=postgresql://paylink:paylink@localhost:5432/paylink_test
# Windows (PowerShell): $env:TEST_DATABASE_URL="postgresql://paylink:paylink@localhost:5432/paylink_test"
pytest -m integration
```

The `db` service does not publish port 5432 by default; to reach it from your machine add
`ports: ["5432:5432"]` to it in a `docker-compose.override.yml` (not committed).

### Database migrations

Each module has its own Alembic branch. `alembic upgrade heads` applies all of them (the app
container runs it on start). See `docs/api-conventions.md` for how to add a migration.

## CI

The workflow `.github/workflows/ci.yml` has one job, `build-test`. It runs on every push and pull request and does the following:

1. installs the dependencies,
2. lints with `ruff check .`,
3. runs the tests with coverage and fails below 70% on the domain modules (`src/paylink/modules`),
4. builds the Docker image.

## Project structure

```
.github/
  workflows/ci.yml            CI pipeline (job: build-test)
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
Dockerfile
docker-compose.yml            app + PostgreSQL 16
```

## Design diagrams

The diagrams in `docs/design/` are PlantUML source files. Render them with the VS Code PlantUML extension or the PlantUML jar (`java -jar plantuml.jar docs/design/*.puml`).

## Team rules

- Never push to `main`; open a pull request and get a review from a teammate.
- Name the AI tool in the commit message when AI wrote more than half of a change.
- Log AI use in `docs/prompt-log.md`.
- Never commit secrets or real personal data.
