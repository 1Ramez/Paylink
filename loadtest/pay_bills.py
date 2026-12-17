"""Load test for NFR-03: a constant arrival rate of payments against a running PayLink.

    python loadtest/pay_bills.py --url http://localhost:8000 --rate 100 --seconds 60 --payers 1200

Seeds `payers` customers with a large card top-up (so velocity, 5 per 60 s, and daily limits are
never hit), then starts one POST /payments every 1/rate seconds whatever the answers take
(open model, like k6's constant-arrival-rate), each with a unique Idempotency-Key and a 10.00
ElectroCo bill. Prints the achieved rate, latency percentiles, errors and final states.
"""
import argparse
import asyncio
import statistics
import time
import uuid
from collections import Counter

import httpx

ELECTROCO_SERVICE_ID = "5e000000-0000-4000-8000-000000000001"


async def seed(client: httpx.AsyncClient, payers: int) -> list[str]:
    async def one(i: int) -> str:
        phone = f"+2010{i:08d}"[:15]
        user = (await client.post("/customers", json={"name": f"Load {i}", "phone": phone}))
        user.raise_for_status()
        user_id = user.json()["user_id"]
        top_up = await client.post(
            "/wallets/me/topups", json={"amount": "5000.00", "reference": f"LOAD-{user_id}"},
            headers={"X-User-Id": user_id, "X-Role": "CUSTOMER"})
        top_up.raise_for_status()
        return user_id

    ids: list[str] = []
    for start in range(0, payers, 50):
        ids += await asyncio.gather(*(one(i) for i in range(start, min(start + 50, payers))))
    return ids


async def run(url: str, rate: float, seconds: int, payers: int) -> None:
    limits = httpx.Limits(max_connections=1000, max_keepalive_connections=1000)
    async with httpx.AsyncClient(base_url=url, timeout=60, limits=limits) as client:
        started = time.monotonic()
        ids = await seed(client, payers)
        print(f"seeded {len(ids)} payers in {time.monotonic() - started:.1f} s")

        latencies: list[float] = []
        codes: Counter = Counter()
        states: Counter = Counter()

        async def pay(n: int) -> None:
            payer = ids[n % len(ids)]
            sent = time.monotonic()
            try:
                answer = await client.post(
                    "/payments",
                    json={"service_id": ELECTROCO_SERVICE_ID,
                          "input_values": {"meter_number": "12345678"}, "bill_amount": "10.00"},
                    headers={"X-User-Id": payer, "X-Role": "CUSTOMER",
                             "Idempotency-Key": uuid.uuid4().hex})
                codes[answer.status_code] += 1
                if answer.status_code in (201, 202):
                    states[answer.json()["state"]] += 1
            except httpx.HTTPError as error:
                codes[type(error).__name__] += 1
            latencies.append(time.monotonic() - sent)

        total = int(rate * seconds)
        tasks = []
        start = time.monotonic()
        for n in range(total):
            await asyncio.sleep(max(0.0, start + n / rate - time.monotonic()))
            tasks.append(asyncio.create_task(pay(n)))
        sending = time.monotonic() - start
        await asyncio.gather(*tasks)
        elapsed = time.monotonic() - start

    q = statistics.quantiles(latencies, n=100)
    ok = sum(v for k, v in codes.items() if k in (201, 202))
    print(f"requests: {total} sent in {sending:.1f} s ({total / sending:.1f}/s offered), "
          f"all answered after {elapsed:.1f} s ({total / elapsed:.1f}/s completed)")
    print(f"latency: p50 {q[49] * 1000:.0f} ms, p95 {q[94] * 1000:.0f} ms, "
          f"p99 {q[98] * 1000:.0f} ms, max {max(latencies) * 1000:.0f} ms")
    print(f"status codes: {dict(codes)}; error rate {(total - ok) / total:.2%}")
    print(f"final states: {dict(states)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--rate", type=float, default=100)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--payers", type=int, default=1200)
    args = parser.parse_args()
    asyncio.run(run(args.url, args.rate, args.seconds, args.payers))
