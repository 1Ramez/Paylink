# Local deployment, health check and rollback

The pipeline `.github/workflows/ci.yml` has the `deploy` job only on `main`. It runs on a
self-hosted Linux runner (the team laptop, labelled `self-hosted` and `linux` in GitHub, with
Docker and the Compose plugin installed) and calls two small scripts in `scripts/`:

## Deploy (`scripts/deploy.sh`)

1. Tags the currently running images as `<project>-<service>:previous` so a rollback is possible.
2. Runs `docker compose -p "${COMPOSE_PROJECT:-paylink-local}" up -d --build --wait`. The `--wait`
   flag waits for every service with a healthcheck (db, broker, app, the three mock billers) and
   fails the job if any of them does not become healthy.
3. Checks `GET /health` on the app (port 8000) and on each mock biller (ports 8101, 8102, 8103).

If a health check fails, the job fails and the next step runs the rollback.

## Health check

- App: `curl -fsS http://localhost:8000/health` returns `{"status":"ok"}`.
- Mock billers: `http://localhost:8101/health` (ElectroCo), `8102` (AquaCo), `8103` (TopUpNet).
- The workers have no HTTP healthcheck; they are up when the compose `--wait` returns, and
  a broker message is only acknowledged after it has been handled.

## Rollback (`scripts/rollback.sh`)

If the deploy or health check fails, the workflow automatically runs:

```bash
bash scripts/rollback.sh
```

It re-points every `<project>-<service>:latest` image to `:previous`, recreates the containers
with `docker compose up -d --no-build --force-recreate --wait`, and re-checks the app health.

To roll back by hand after a bad deploy:

```bash
# the previous image tags were saved by the last deploy
docker tag paylink-local-app:previous paylink-local-app:latest
docker compose -p paylink-local up -d --no-build --force-recreate --wait
curl -fsS http://localhost:8000/health
```

Or stop the stack completely: `docker compose -p paylink-local down` (add `-v` to also drop the
`pgdata`, `brokerdata` and `settlements` volumes). Migrations are applied by the app container
on start (`alembic upgrade heads`); if a deploy added a migration that breaks startup, roll back
the images and, if the schema change already ran, drop the local database volume with `down -v`
before the previous image starts again.

## Manual run outside GitHub

```bash
bash scripts/deploy.sh        # deploy and check the stack
bash scripts/rollback.sh      # restore the previous images
```
