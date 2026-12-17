# Deployment: local Compose stack on the self-hosted runner

The only deployment target is Docker Compose on the self-hosted Linux runner (the team laptop
labelled `self-hosted` and `linux` in GitHub, with Docker and the Compose plugin installed).
No secrets live in the repository; the Compose file uses local defaults.

## How a deploy works

`.github/workflows/ci.yml` has two jobs:

1. **`build-test`** (GitHub-hosted, every push and pull request):
   - installs Python 3.12 and `requirements-dev.txt`,
   - runs `ruff check .`,
   - starts a `postgres:16` service and runs all tests against it with
     `pytest --cov=src/paylink/modules --cov-report=term-missing --cov-report=xml:coverage.xml --cov-fail-under=70`,
   - uploads `coverage.xml` as the `coverage-report` workflow artifact (also on failure),
   - builds every image with `docker compose build`.

2. **`deploy`** (only on pushes to `main`, `needs: build-test`, runs on `[self-hosted, linux]`):
   - runs `scripts/deploy.sh "${GITHUB_SHA}"`:
     - runs `docker compose -p paylink-local up -d --build`,
     - tags every built image with the commit SHA: `<project>-<service>:<sha>`,
     - copies the previous `~/.paylink-deploy/current_sha` to `~/.paylink-deploy/previous_sha`
       and writes the new SHA to `current_sha`;
   - runs `scripts/healthcheck.sh`, which polls `GET /health` every 5 s for up to 120 s and
     fails after 120 s;
   - on failure runs `scripts/rollback.sh` (see below).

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

Or run the same poller the pipeline uses: `bash scripts/healthcheck.sh` (exits 0 when healthy,
non-zero after 120 s).

## How to run the rollback by hand

Rollback restores the previous commit SHA saved by the last deploy on this runner:

```bash
bash scripts/rollback.sh
```

It reads `~/.paylink-deploy/previous_sha`, retags every `<project>-<service>:<previous-sha>`
image back to `:latest`, recreates the containers with
`docker compose -p paylink-local up -d --no-build --force-recreate`, runs
`scripts/healthcheck.sh`, and on success records the previous SHA as the current one.

To deploy or roll back a specific commit by hand:

```bash
# deploy a commit (also tags its images with the SHA)
bash scripts/deploy.sh "$(git rev-parse HEAD)"
bash scripts/healthcheck.sh

# or run the health check with another URL
APP_URL=http://localhost:8000 bash scripts/healthcheck.sh
```

The state files are plain text on the runner (`~/.paylink-deploy/current_sha` and
`~/.paylink-deploy/previous_sha`); override the directory with `STATE_DIR=/path` and the
project with `COMPOSE_PROJECT=name`.

## What to do when the health check fails

- The `deploy` job fails at the **Health check** step; the **Rollback to the previous commit**
  step then runs `scripts/rollback.sh` automatically.
- If rollback also fails (for example no previous SHA on a first deploy, or the previous image
  is not on the runner), the job fails and prints the reason. Then on the runner:
  - `docker compose -p paylink-local ps` and `docker compose -p paylink-local logs app` to see
    why the app is not healthy;
  - if a bad migration ran, `docker compose -p paylink-local down -v` removes the local volumes
    (`pgdata`, `brokerdata`, `settlements`) before rolling back to the previous SHA;
  - fix the commit on `main` through a pull request; the next push to `main` deploys again.

## Related

- `docker-compose.yml`: db, broker, app, two workers and three mock billers.
- `docs/deployment/comparison.md`: local Compose vs two cloud options.
