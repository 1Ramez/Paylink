# Deployment: local Compose stack on the self-hosted runner

The only deployment target is Docker Compose on a self-hosted Linux runner with the labels
`self-hosted` and `linux` (Docker + Compose plugin installed). No secrets live in the repository;
the Compose file uses local defaults. The stack runs the app, PostgreSQL 16, RabbitMQ, the
notifications/reconciliation/requery workers and the three mock billers.

## How a deploy works

`.github/workflows/ci.yml` has two jobs:

1. **`build-test`** (GitHub-hosted, every push and pull request):
   - checks out the code and installs Python 3.12 with a pip cache keyed on `requirements-dev.txt`;
   - installs `requirements-dev.txt`, runs `ruff check .`;
   - starts a `postgres:16` service (`paylink_test`, `TEST_DATABASE_URL`) and runs all tests with
     `pytest --cov=src/paylink/modules --cov-report=term-missing --cov-report=xml:coverage.xml --cov-fail-under=70`;
   - uploads `coverage.xml` as the `coverage-report` artifact (`if: always()`);
   - builds every image with `docker compose build`.

2. **`deploy`** (only on pushes to `main`, `needs: build-test`, runs on `[self-hosted, linux]`):
   - `bash scripts/deploy.sh "${GITHUB_SHA}"`: runs `docker compose -p paylink-local up -d --build`,
     tags every built service image (`app`, `notifications-worker`, `reconciliation-worker`,
     `requery-worker`, `mock-biller-electroco`, `mock-biller-aquaco`, `mock-biller-topupnet`) as
     `<project>-<service>:<sha>`, copies the old `current_sha` to `previous_sha` (if one exists)
     and writes the new SHA to `pending_sha`;
   - `bash scripts/healthcheck.sh`: polls `GET /health` on the app (`APP_URL`, default
     `http://localhost:8000`) and on the three mock billers (`MOCK_URLS`, default
     `http://localhost:8101`, `:8102`, `:8103`), every 5 s with a 3 s timeout per request, for at
     most 120 s; exits 0 only when all four answer, otherwise exits 1 with an error;
   - `bash scripts/record-deploy.sh "${GITHUB_SHA}"`: writes `current_sha` and removes
     `pending_sha` (only after the health check passed);
   - if any previous step failed, `bash scripts/rollback.sh`.

Where to see the runs in GitHub: the **Actions** tab → **CI** workflow → the run for the commit
→ the `build-test` or `deploy` job. The coverage report is under the run's **Artifacts**.

## How to check the stack is healthy

```bash
curl -fsS http://localhost:8000/health            # {"status":"ok"}
curl -fsS http://localhost:8101/health            # ElectroCo mock
curl -fsS http://localhost:8102/health            # AquaCo mock
curl -fsS http://localhost:8103/health            # TopUpNet mock
docker compose -p paylink-local ps                # status and health of all services
```

Or run the pipeline poller: `bash scripts/healthcheck.sh` (exits 0 when the app and the three
mock billers answer; exits 1 after 120 s). Note that workers have no HTTP endpoint and their
health is covered by the Compose healthchecks/dependencies and the broker consumers.

## How to run the rollback by hand

Rollback restores the images of the previous commit SHA saved by the last deploy on this runner:

```bash
bash scripts/rollback.sh
```

It reads `~/.paylink-deploy/previous_sha`, verifies every `<project>-<service>:<previous-sha>`
image exists locally, retags them as `:latest`, recreates the containers with
`docker compose -p paylink-local up -d --no-build --force-recreate`, then runs
`scripts/healthcheck.sh`. On success it records the previous SHA as `current_sha` and removes
`pending_sha`. It does not rebuild images, delete `previous_sha`, revert database migrations or
touch Docker volumes; it exits 1 if `previous_sha` is missing (first deploy) or any previous image
is absent.

The state files are plain text on the runner: `~/.paylink-deploy/current_sha`,
`previous_sha` and `pending_sha`. Override the directory with `STATE_DIR=/path` and the Compose
project with `COMPOSE_PROJECT=name`.

To deploy a commit by hand and record it when healthy:

```bash
bash scripts/deploy.sh "$(git rev-parse HEAD)"
bash scripts/healthcheck.sh
bash scripts/record-deploy.sh "$(git rev-parse HEAD)"
```

To run the health check against another host, set `APP_URL`/`MOCK_URLS`, e.g.
`APP_URL=http://localhost:8000 MOCK_URLS="http://localhost:8101" bash scripts/healthcheck.sh`.

## What to do when the health check fails

- The `deploy` job fails at the **Health check** step; the **Rollback to the previous commit**
  step then runs `scripts/rollback.sh` automatically (it runs on any failure of the job).
- If rollback also fails (no previous SHA on a first deploy, a previous image is not on the
  runner, or the previous stack is not healthy), the job fails and prints the reason. Then on the
  runner:
  - `docker compose -p paylink-local ps` and `docker compose -p paylink-local logs app` (and the
    worker logs) to see why the stack is not healthy;
  - if a bad migration ran, `docker compose -p paylink-local down -v` removes the local volumes
    (`pgdata`, `brokerdata`, `settlements`) — destructive — before rolling back to the previous SHA;
  - fix the commit on `main` through a pull request; the next push to `main` deploys again.

## Related

- `docker-compose.yml`: db, broker, app, three workers and three mock billers.
- `docs/deployment/comparison.md`: local Compose vs two cloud options.
- `docs/deployment/pipeline-and-rollback.md`: the one-page pipeline description for the report.
