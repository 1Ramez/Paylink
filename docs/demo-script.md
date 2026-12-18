# Demo video script (8 minutes)

1. **Show the stack starting with two commands** (0:00–1:00): `git clone ... && cd Paylink && docker compose up --build`.
   Show `docker compose ps` with app, db, broker, notifications-worker, reconciliation-worker,
   requery-worker and the three mock billers healthy; show `/health` and `/docs`.
2. **Pay a bill through a mock biller** (1:00–3:00): register a customer, top up the wallet
   (`POST /wallets/me/topups`), inquire ElectroCo (`POST /inquiries`, meter `12345678`), pay
   (`POST /payments`, Idempotency-Key `demo-1`), show the payment Completed and the wallet ledger
   transactions. Show the notification statuses (`GET /payments/{reference}/notifications`: SMS and
   PUSH SENT) delivered through RabbitMQ, and `GET /support/payments/{reference}` (history,
   re-queries, callbacks, notifications).
3. **Refused payment is refunded** (3:00–4:30): set AquaCo mock to refuse
   (`POST http://localhost:8102/_control {"mode":"refuse","code":"40"}`), pay the AquaCo service
   (service `...0002`, account `AQ123456`), show state `Refunded`, the HOLD + RELEASE ledger
   entries and the failure SMS/PUSH (`GET /payments/{reference}/notifications`). Reset the mock to
   `normal`.
4. **Reconciliation from a settlement file** (4:30–5:30): publish the ElectroCo settlement file
   (`POST http://localhost:8101/_settlements/<date>/publish`); wait a few seconds for the watcher
   event and show `GET /reconciliation/reports?date=<date>&biller=ELECTROCO` with zero differences;
   optionally flag hard case 7 by listing a Failed payment.
5. **Hard cases** (5:30–6:30): set ElectroCo slow (`delay_ms: 12000`) to show Unknown + re-query
   worker; or run `pytest tests/hard_cases -q` (with Postgres) to show all hard-case tests pass.
6. **Pipeline and deployment** (6:30–8:00): show the GitHub Actions **CI** run: `build-test`
   (ruff, PostgreSQL tests, coverage report artifact, `docker compose build`) and the `deploy` job
   on main (`scripts/deploy.sh` tags images with the commit SHA, `scripts/healthcheck.sh` polls
   the app and mock billers, `scripts/record-deploy.sh` records the healthy SHA, and
   `scripts/rollback.sh` runs on failure). Show `docs/deployment/pipeline-and-rollback.md` and
   finish with the pattern catalogue (`docs/patterns/README.md`) and prompt log.
