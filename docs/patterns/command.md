# Pattern note: Command (re-queries of Unknown payments, Member 2)

Folder: `src/paylink/modules/payment_processing/application/requery.py`. Member 4 uses the same
pattern for notification retries.

## Problem
A payment the biller did not answer stays Unknown with the money held. It must be asked about
again after 1, 5 and 15 minutes (US-12), even after a restart. The answer must be applied exactly
once, even if a TopUpNet callback arrives at the same moment.

## Code before
A direct retry loop inside the request or a background thread would lose its state on a restart
and could re-apply an answer twice:

```python
def requery_later(reference, biller_code):
    time.sleep(60)
    result = billers.query(reference, biller_code)
    apply_result(reference, result)  # lost on a crash; no claim between two workers
```

## AI prompt and answer
Prompt (M3-18): "Re-queries of Unknown payments as stored Command objects: claim due commands with
SKIP LOCKED, run the biller call with no transaction open, apply the answer through
ApplyBillerResult, next attempt after 1, 5 and 15 minutes." Answer: `RequeryCommand` with
`execute(billers)`, `RequeryRunner.run_due()`/`_run()` and `SqlRequeries` over `payment_requery`.

## Solution
Each attempt is a stored command (`payment_requery` row: attempt, due time, status), executed by
`RequeryRunner.run_due()`:
1. claim the due commands (`SKIP LOCKED`, so two workers never take the same one);
2. `command.execute(billers)` with no transaction open;
3. apply PAID or REFUSED through `ApplyBillerResult`, or store NO_ANSWER and queue the next
   attempt.

After the last attempt the payment stays Unknown for reconciliation.

## Critique
- Kept: the commands survive a restart and can be inspected by support, because they are rows.
- Limit: the re-queries are kept in `payment_requery`, not in the state history, because Unknown
  to Unknown is not a transition.
- Limit: a worker that dies after claiming a command leaves it RUNNING.

## Final code (excerpts)
```python
# src/paylink/modules/payment_processing/application/requery.py
@dataclass(frozen=True)
class RequeryCommand:
    id: UUID
    reference: str
    biller_code: str
    attempt: int

    def execute(self, billers: Billers) -> BillerResult:
        return billers.query(self.reference, self.biller_code)

class RequeryRunner:
    def run_due(self, limit: int = 50) -> int:
        with self.unit_of_work() as tools:
            commands = tools.requeries.claim_due(limit)   # SKIP LOCKED claim
        for command in commands:
            self._run(command, command.execute(self.billers))  # no open transaction
        return len(commands)
```
Member 4 applies the same Command pattern to notification retries in
`src/paylink/modules/notifications/application/commands.py` (`SendNotificationCommand.execute`
records each attempt and schedules up to three retries via the `RetryScheduler`).
