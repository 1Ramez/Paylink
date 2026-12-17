# Pattern note: Command (re-queries of Unknown payments, Member 2)

Folder: `src/paylink/modules/payment_processing/application/requery.py`. Member 4 uses the same
pattern for notification retries.

## Problem
A payment the biller did not answer stays Unknown with the money held. It must be asked about
again after 1, 5 and 15 minutes (US-12), even after a restart. The answer must be applied exactly
once, even if a TopUpNet callback arrives at the same moment.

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
