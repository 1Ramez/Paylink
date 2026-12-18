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
6. builds every image with `docker compose build` (app, two workers and three mock billers).

## What runs on main

Only a push to `main` runs the `deploy` job, and only after `build-test` passes (`needs: build-test`).
It runs on the self-hosted Linux runner with Docker and Compose (`runs-on: [self-hosted, linux]`):

1. checks out the repository;
2. runs `bash scripts/deploy.sh "${GITHUB_SHA}"`: `docker compose -p paylink-local up -d --build`
   starts the stack, each of the six images (`app`, `notifications-worker`,
   `reconciliation-worker`, `mock-biller-electroco`, `mock-biller-aquaco`, `mock-biller-topupnet`) is
   tagged `<project>-<service>:<commit-sha>`, and the SHA state on the runner is advanced: the old
   `~/.paylink-deploy/current_sha` (if present) becomes `~/.paylink-deploy/previous_sha` and
   `${GITHUB_SHA}` is written to `current_sha`;
3. runs `bash scripts/healthcheck.sh`;
4. if that health-check step fails, runs `bash scripts/rollback.sh`.

Pull requests never run `deploy`.

## How the health check works

`scripts/healthcheck.sh` polls `GET http://localhost:8000/health` (`APP_URL` overrides the address), every
5 seconds, for up to 120 seconds, with a 3-second timeout on each request. The first response without an
HTTP error (curl `-f`: status below 400) prints the application's response body and exits 0. If no
attempt succeeds, it prints
`Health check failed: ... did not return 200 within 120s.` to stderr and exits 1. The script runs under
`set -euo pipefail`, so an unexpected shell error also fails the step. It checks only the app's `/health`
endpoint; the mock billers and workers are not polled by the pipeline.

## The rollback step

- **When it runs:** automatically, as the last step of the `deploy` job, only when the job is failing
  and the health-check step's outcome is `failure`
  (`if: failure() && steps.healthcheck.outcome == 'failure'`). A failure before the health check
  (for example `scripts/deploy.sh` failing) does not trigger it. It can also be run by hand.
- **What it restores:** the previous commit SHA recorded by the last deploy in
  `~/.paylink-deploy/previous_sha` (`STATE_DIR` overrides the directory). For each of the six services
  it checks that the image `<project>-<service>:<previous-sha>` exists on the runner and retags it as
  `:latest`, then runs `docker compose -p paylink-local up -d --no-build --force-recreate` to recreate
  the containers from those images. It then runs `scripts/healthcheck.sh`; on success it writes the
  previous SHA to `current_sha`, deletes `previous_sha`, and prints `Rollback to <sha> is healthy.`;
  otherwise it prints an error and exits 1. It exits 1 immediately if `previous_sha` is missing or any
  previous image is not on the runner. It does not rebuild images, does not revert database migrations
  or data, and does not delete the failed SHA's images.
- **By hand:** from the repository root, `bash scripts/rollback.sh` (environment overrides:
  `COMPOSE_PROJECT`, default `paylink-local`; `STATE_DIR`, default `$HOME/.paylink-deploy`). To deploy a
  specific commit by hand: `bash scripts/deploy.sh "$(git rev-parse HEAD)"` then
  `bash scripts/healthcheck.sh`.

---

## Mismatches between the files and this description (not part of the report section)

1. **`docs/deployment.md` says rollback runs "on failure"** (deploy job, second bullet). `ci.yml` guards
   the rollback step with `if: failure() && steps.healthcheck.outcome == 'failure'`, so rollback runs
   only when the health-check step fails; a failure of `scripts/deploy.sh` (build or start error) leaves
   the job failed without a rollback. (The same document's "What to do when the health check fails"
   section says this correctly.)
2. **"To deploy or roll back a specific commit by hand"** (`docs/deployment.md`): only the deploy
   command is given. `scripts/rollback.sh` takes no SHA argument and always restores the SHA in
   `previous_sha`; there is no command in the files to roll back to an arbitrary commit.
3. **`docs/deployment.md` omits that rollback deletes `previous_sha`**: it says rollback "records the
   previous SHA as the current one", but `scripts/rollback.sh` also runs `rm -f previous_sha`, so a
   second rollback on the runner fails with "no previous commit SHA".
4. **"Check the stack is healthy"** (`docs/deployment.md`) lists curls to the mock billers on ports
   8101–8103 and `docker compose ps`; the pipeline's `scripts/healthcheck.sh` polls only the app
   (`APP_URL`, default `http://localhost:8000/health`). The mock-biller checks are manual only and are
   not part of the automated health check.
5. **"For up to 120 s"** (`scripts/healthcheck.sh` header and message): the loop tests `SECONDS < 120`
   only before each attempt, and the final failed attempt is followed by a full 5-second `sleep` before
   the loop exits, so the failure exit happens around 120–123 s rather than exactly at 120 s.
6. **Rollback "restores the previous commit SHA"** (`docs/deployment.md`): what is actually restored is
   the six images and the containers rebuilt from them; the database (migrations already applied) and
   the volumes are untouched. The document's own advice to run `docker compose ... down -v` is a manual,
   destructive step (it also removes `brokerdata` and `settlements`), not part of `scripts/rollback.sh`.
7. **`deploy.sh` advances `current_sha` before the health check** (`docs/deployment.md` describes the
   state update as part of the deploy, then the health check, then rollback "on success records the
   previous SHA as the current one"). If the health check fails and rollback also fails, the state
   files still show the failed SHA as `current_sha` and the old SHA as `previous_sha`, so the next
   deploy's `previous_sha` becomes the failed SHA rather than the last healthy one.
8. **README `scripts/` line** (not one of the four pasted files, same pipeline): it says
   `deploy.sh (local deploy + health) and rollback.sh (previous images)`; `deploy.sh` does not run the
   health check and `scripts/healthcheck.sh` is missing from that line.
