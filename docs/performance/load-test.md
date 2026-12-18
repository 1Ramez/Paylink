# Load test: 100 payments per second for 1 minute (NFR-03)

**Result so far: target not met in the test environment. 50 payments/s completed, 0.03% errors,
and every answered payment Completed.** The run below is honest about what limited it.

## How to run
```
# PayLink, its database and the ElectroCo mock running (docker compose, or uvicorn as below)
python loadtest/pay_bills.py --url http://localhost:8000 --rate 100 --seconds 60 --payers 1200
```
The script seeds 1,200 customers with 5,000 EGP each (so velocity, max 5 per 60 s, and the
daily limit are never hit). It then starts one `POST /payments` (10.00 EGP ElectroCo bill,
unique Idempotency-Key) every 1/rate seconds whatever the answers take, like k6's
constant-arrival-rate. Finally it prints the achieved rate, latency percentiles, errors and the
final states.

## Environment (16 Dec 2026)
- One cloud container: 4 vCPU and 15 GB RAM, shared by everything below.
- PostgreSQL 16 (local, `max_connections` 100).
- PayLink: `uvicorn paylink.main:app --workers 4`, `EVENT_BUS=inprocess`.
- ElectroCo mock: `uvicorn mock_billers.electroco:app`, normal mode, 0 ms latency.
- The load generator ran on the same 4 vCPUs.
- This run was made before the full Compose stack with the mock billers was merged; the Compose
  stack now starts the app, db, broker, workers and three mock billers.

## Results
| Run | Tuning | Offered rate | Completed rate | p50 | p95 | p99 | Errors | Final states |
|---|---|---|---|---|---|---|---|---|
| 1 | default pool (5 + 10 per worker) | 55.6/s | 48.1/s | 15.5 s | 25.5 s | 35.8 s | 3 read errors (0.05%) | 5,997 Completed |
| 2 | `DB_POOL_SIZE=20 DB_MAX_OVERFLOW=0` | 59.9/s | 50.2/s | 12.1 s | 20.1 s | 21.2 s | 2 read errors (0.03%) | 5,998 Completed |

**Latencies are queueing.** With no load, one payment takes about 65 ms end to end. The large
p50 and p95 above come from requests waiting while arrivals outpaced completions.

## What limits it
- **The machine is saturated.** The generator could only offer about 60 requests/s, because it
  shares the 4 vCPUs with 4 app workers, PostgreSQL and the mock. That means the numbers measure
  the box, not only PayLink.
- **Where the time goes.** A profile of the payment flow in-process shows most of the time in
  SQLAlchemy round trips: catalog lookups with lazy loads, fraud reads, and the ledger. The
  biller call through the reused gateway takes about 2 ms.
- **Next steps, in order:**
  1. Run the generator on another machine.
  2. Cache the catalog's `ServiceInfo` for a few seconds.
  3. Load the catalog's input fields eagerly.
  4. Raise the number of app workers to the number of CPUs.

  Each step should be measured again with this script.

## Tuning added
`DB_POOL_SIZE` and `DB_MAX_OVERFLOW` (per process, `shared/db.py`). Keep
workers x (size + overflow) under PostgreSQL's `max_connections`.
