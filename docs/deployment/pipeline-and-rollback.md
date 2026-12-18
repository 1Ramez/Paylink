# CI pipeline, health check and rollback (one page)

## What runs on every push

Every `push` and `pull_request` runs the `build-test` job on a GitHub-hosted `ubuntu-latest` runner:

1. checks out the repository (`actions/checkout@v4`) and sets up Python 3.12 with a pip cache keyed on
   `requirements-dev.txt` (`actions/setup-python@v5`);
2. installs `requirements-dev.txt`;
3. runs `ruff check .`;
4. starts a `postgres:16` service container (database `paylink_test`, user and password `paylink`, port
   5432, with a `pg_isready` health check) and runs
   `pytest --cov=src/paylink/modules --cov-report=term-missing --cov-report=xml:coverage.xml --cov-fail-under=70`
   with `TEST_DATABASE_URL` pointing at that service, so the database tests run on PostgreSQL and the
   job fails below 70% coverage on the module code;
5. uploads `coverage.xml` as the `coverage-report` workflow artifact (`actions/upload-artifact@v4`),
   even when the earlier steps failed (`if: always()`);
6. builds every image with `docker compose build` (app, three workers and three mock billers).

## What runs on main

Only a push to `main` runs the `deploy` job, and only after `build-test` passes (`needs: build-test`).
It runs on the self-hosted Linux runner with Docker and Compose (`runs-on: [self-hosted, linux]`):

1. checks out the repository;
2. runs `bash scripts/deploy.sh "${GITHUB_SHA}"`: `docker compose -p paylink-local up -d --build`
   starts the stack, each of the seven built service images (`app`, `notifications-worker`,
   `reconciliation-worker`, `requery-worker`, `mock-biller-electroco`, `mock-biller-aquaco`,
   `mock-biller-topupnet`) is tagged `<project>-<service>:<commit-sha>`, the old `current_sha` (if
   present) is copied to `previous_sha`, and the new SHA is written to `pending_sha`;
3. runs `bash scripts/healthcheck.sh`;
4. on success runs `bash scripts/record-deploy.sh "${GITHUB_SHA}"`, which writes the new SHA to
   `current_sha` and removes `pending_sha`;
5. if any previous step failed, runs `bash scripts/rollback.sh`.

Pull requests never run `deploy`.

## How the health check works

`scripts/healthcheck.sh` polls `GET http://localhost:8000/health` (`APP_URL` overrides the app
address) and `GET /health` on the three mock billers at `http://localhost:8101`, `:8102` and `:8103`
(`MOCK_URLS` overrides the list), every 5 seconds with a 3-second timeout per request, for up to
120 seconds. The first round in which every endpoint answers without an HTTP error prints the
application's response body and exits 0. If no round succeeds before the deadline, it prints
`Health check failed: the stack did not become healthy within 120s.` to stderr and exits 1. The
loop stops at the deadline (the final sleep is capped at the remaining time). Workers have no HTTP
endpoint and are not polled.

## The rollback step

- **When it runs:** automatically, as the last step of the `deploy` job, whenever an earlier step
  in the job failed (`if: failure()`). It can also be run by hand.
- **What it restores:** the images of the previous commit SHA recorded by the last healthy deploy
  in `~/.paylink-deploy/previous_sha` (`STATE_DIR` overrides the directory). It checks that every
  one of the seven `<project>-<service>:<previous-sha>` images exists on the runner, retags them
  `:latest`, and runs `docker compose -p paylink-local up -d --no-build --force-recreate` to
  recreate the containers from those images. It then runs `scripts/healthcheck.sh`; on success it
  writes the previous SHA to `current_sha` and removes `pending_sha`, else it prints an error and
  exits 1. It exits 1 immediately if `previous_sha` is missing or any previous image is not on the
  runner. It does not rebuild images, does not delete `previous_sha`, does not revert database
  migrations or data, and leaves the failed SHA's images on the runner.
- **By hand:** from the repository root, `bash scripts/rollback.sh` (environment overrides:
  `COMPOSE_PROJECT`, default `paylink-local`; `STATE_DIR`, default `$HOME/.paylink-deploy`). To
  deploy a commit by hand: `bash scripts/deploy.sh "$(git rev-parse HEAD)"`, then
  `bash scripts/healthcheck.sh`, then `bash scripts/record-deploy.sh "$(git rev-parse HEAD)"`.
