# Non-functional requirements

Each row has an ID, the quality, a requirement with a number, and how it is measured. Team members add their own rows to the table.

| ID | Quality | Requirement (with number) | How measured |
|----|---------|---------------------------|--------------|
| NFR-TEST-01 | Testability | At least 70% line coverage on domain logic (`src/paylink/modules/`), reported on every push. Once real domain code exists, the pipeline fails the build when coverage is below 70%. | `build-test` CI job runs `pytest --cov=src/paylink/modules --cov-report=term-missing`; read the TOTAL line; enforce with `--cov-fail-under=70`. |
| NFR-DEPLOY-01 | Deployability | From a clean clone with Docker running, `docker compose up --build` brings every service (db and app) to a healthy state with no manual steps in at most 5 minutes on a first run (images not cached) and at most 60 seconds on a re-run (images cached). Proposed limits; replace with measured values. | Time `docker compose up -d --build --wait` (PowerShell: `Measure-Command { docker compose up -d --build --wait }`). Pass if it exits with code 0 within the limit, `docker compose ps` shows all services healthy, and `curl http://localhost:8000/health` returns `{"status":"ok"}`. Record the times from at least 2 team machines. |

## Notes

- The deployability limits cover only the app and db for now. Re-measure when mock billers and the message broker are added in Phase 2.
- The deployability numbers are proposed limits, not measurements. Replace them with the times measured on the team's machines.
