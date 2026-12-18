# ADR 0001: Broker for Notifications and Reconciliation

- **Status:** Accepted (verified in the Compose stack on 2026-12-17)
- **Date:** 2026-12-16

## Context

Payment Processing publishes events consumed independently by Notifications and Reconciliation. Payment completion
must not wait for SMS delivery or a consumer to be available. Consumers must tolerate duplicate delivery. The stack
runs in Docker Compose on one machine.

## Options

| Option | Durability, acknowledgements and retries | Dead letters | Compose effort | Python clients and two consumers |
|---|---|---|---|---|
| **RabbitMQ** | Durable queues and persistent messages, publisher confirms, and manual consumer acknowledgements. Bounded retries need retry queues or equivalent configuration. | Dead-letter exchanges support routing exhausted messages to a DLQ. | Adds a broker service to configure, monitor and persist. | Pika is an established client; `aio-pika` is an async option whose current Python 3.12 compatibility should be checked. Separate queues can deliver each event independently to both consumers. |
| **Redis Streams** | Persistence depends on Redis configuration. Consumer groups support acknowledgements and pending-message recovery; retry policy needs application logic. | A dead-letter stream and retry limits must be implemented by the application. | Adds a Redis service; effort is moderate if Redis is already operated. | `redis-py` is a mature client. Consumer groups can serve both consumers, but their retry and recovery behavior needs more application code. |
| **In-process bus** | No durable storage or broker acknowledgements. Delivery is synchronous and limited to the running process. | No durable DLQ; retry state is lost if the process stops. | No additional service. | Standard-library implementation is enough, but it cannot independently serve worker processes. Both handlers run in the app process. |

## Decision

Recommend RabbitMQ for broker-enabled deployments, while retaining the in-process bus for tests and local development.
Publish persistent messages to a durable exchange and independent durable queues for Notifications and Reconciliation.
Use publisher confirms and acknowledge a consumer message only after its work commits. Retry a bounded number of times,
then route the message to a DLQ. Consumers remain idempotent because delivery can be repeated; this is not exactly-once
processing.

## Consequences

RabbitMQ adds an operational dependency and requires queue, retry, DLQ, health-check and persistence configuration in
Compose. It isolates the two consumers, so a stopped consumer can process its queued events after recovery. It does not
by itself guarantee that an event is saved if the broker is unavailable when the app publishes; Step 6 must define
publish-failure behavior without making a completed payment depend on consumer availability.

Reconsider Redis Streams if Redis is already a supported team service and the team accepts implementing its retry and
DLQ policy. Keep only the in-process bus if the deployment no longer needs independent consumers or durable delivery.
The repository now includes Pika and broker settings, and `docker compose up --build` runs RabbitMQ (3.13),
the app and both workers with health checks and persistent volumes. The broker path was verified end to end on
2026-12-17: a payment event crossed RabbitMQ to the Notifications worker (SMS and PUSH `SENT`) and the
Reconciliation worker consumed `SettlementFileReceived`. The in-process bus remains the default for tests.
