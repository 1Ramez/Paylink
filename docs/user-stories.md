# User stories

Stories are grouped by module. Each module owner adds a section below with their own stories, keeping the IDs unique. Acceptance criteria use Given / When / Then.

Payment states used: Initiated, FundsHeld, SentToBiller, Completed, Rejected, Failed, Unknown, Refunded.

## Payment processing, wallet holds, fraud checks and support

### US-8: Pay a bill from the wallet

- **FR:** FR-9, FR-16, FR-17
- **Priority:** Must (FR-17: Should)
- **Story:** As a customer, I want to pay my bill from my wallet with the correct fee, so that I can settle my bills without leaving home.
- **Acceptance criteria:**
  1. Given a bill inquiry showed 350.00 EGP plus a 2.50 EGP fee (total 352.50 EGP), when the customer confirms, all checks pass and the biller confirms, then the payment is Completed, the wallet is charged 352.50 EGP and PayLink fee income is credited 2.50 EGP.
  2. Given an electricity or water bill, when the fee is calculated, then it is a fixed 2.50 EGP.
  3. Given a mobile top-up of 50 EGP, when the fee is calculated, then it is 1.00 EGP (1.5% is 0.75, below the 1 EGP minimum); given a top-up of 200 EGP, then it is 3.00 EGP.
  4. Given an internet bill of 200 EGP, when the fee is calculated, then it is 2.00 EGP; given 201 EGP, then it is 4.00 EGP.
  5. Given an active promotion for the biller, when the fee is calculated inside the promotion dates, then it is 0.00 EGP; outside the dates the normal fee applies.
  6. Given an agent pays on behalf of a customer, when the payment becomes Completed, then 40% of the fee (1.00 EGP for a 2.50 EGP fee) is credited to the agent's wallet.
  7. Given an agent payment that ends Failed, Rejected or Unknown, when its state changes, then no commission is credited.

### US-9: No double charge for a repeated request

- **FR:** FR-10
- **Priority:** Must
- **Story:** As a customer, I want a repeated payment request to be processed only once, so that I am never charged twice when the network is slow or I tap "Pay" twice.
- **Acceptance criteria:**
  1. Given the app sends the same payment twice with the same idempotency key because the network was slow, when the second request arrives, then there is one payment and one charge, and the second request returns the result of the first.
  2. Given the first request is still in progress, when a duplicate with the same key arrives, then no second hold, charge, ledger entry or biller call is made.
  3. Given the first request has finished (Completed, Failed, Rejected or another state), when the same key arrives later, then the stored original result is returned unchanged.
  4. Given a request with a new idempotency key, when it arrives, then it is treated as a new payment.
  5. [Assumption] Given a payment request without an idempotency key, when it arrives, then it is refused with a clear error.

### US-10: Payment follows only the allowed life cycle

- **FR:** FR-11
- **Priority:** Must
- **Story:** As a finance manager, I want every payment to follow only the allowed state transitions, so that money is never in an undefined or contradictory state.
- **Acceptance criteria:**
  1. Given any payment, when its state is read, then it is exactly one of: Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected, Refunded.
  2. Given a payment, when its state changes, then the change is one of these 9 transitions (section 2.5):

     | From         | Event                                                      | To           |
     | ------------ | ---------------------------------------------------------- | ------------ |
     | Initiated    | Fraud checks pass and wallet has enough funds              | FundsHeld    |
     | Initiated    | Fraud check fails or funds are insufficient                | Rejected     |
     | FundsHeld    | Request sent to biller                                     | SentToBiller |
     | SentToBiller | Biller confirms                                            | Completed    |
     | SentToBiller | Biller refuses                                             | Failed       |
     | SentToBiller | No answer within the timeout                               | Unknown      |
     | Unknown      | Biller later confirms (callback, retry or settlement file) | Completed    |
     | Unknown      | Biller later refuses, or reconciliation finds no payment   | Failed       |
     | Failed       | Hold released to the wallet                                | Refunded     |

  3. Given any other transition (for example Completed to Refunded, FundsHeld to Completed, Unknown to Refunded), when the system tries it, then it is refused and logged.
  4. Given a payment in Completed, Rejected or Refunded, when any event arrives, then its state does not change.
  5. Given any state change, when it happens, then it is stored with a timestamp so the full history can be shown (US-14).

### US-11: Hold the money until the biller confirms

- **FR:** FR-3, FR-5, FR-12, FR-25
- **Priority:** Must
- **Story:** As a customer, I want my money held, not spent, until the biller confirms, so that I only lose money for payments that really went through.
- **Acceptance criteria:**
  1. Given checks pass, when the payment starts, then 352.50 EGP moves from the available balance to the held balance before the biller is called, and the payment becomes FundsHeld.
  2. Given a payment in FundsHeld, when the customer views the wallet, then both the available and the held balance are shown, and the hold appears in the transaction history.
  3. Given the biller confirms, when the payment becomes Completed, then the hold becomes a final charge and the fee is credited to PayLink income.
  4. Given the biller refuses, when the payment becomes Failed, then the hold is released to the available balance and the payment becomes Refunded.
  5. Given any balance change (hold, charge, release, fee, commission, top-up), when it happens, then a ledger entry is created, and balances are computed from the ledger, never edited directly.
  6. Given any money movement, when it happens, then it is written to the audit log.
  7. Given two payments from the same wallet arrive at the same moment and the balance covers only one, when both are processed, then one succeeds and the other is Rejected, and the balance never goes negative.
  8. Given any amount calculation, when it runs, then exact decimal types are used (350.00 + 2.50 = 352.50 exactly).

### US-12: Unknown payments and re-queries

- **FR:** FR-13
- **Priority:** Must
- **Story:** As a customer, I want the system to find out the real result when the biller does not answer, so that I am neither charged for a failed payment nor refunded for a successful one.
- **Acceptance criteria:**
  1. Given ElectroCo takes 12 seconds to answer (timeout 10 seconds), when the timeout passes, then the payment becomes Unknown, the customer is told it is being processed, and the money stays held.
  2. Given a payment in Unknown, when time passes, then the biller is re-queried up to 3 times, after 1, 5 and 15 minutes.
  3. Given a re-query returns "paid", when the answer arrives, then the payment becomes Completed and no further re-queries are made.
  4. Given a re-query returns "refused", when the answer arrives, then the payment becomes Failed, the hold is released and the payment becomes Refunded.
  5. Given all 3 re-queries get no answer, when the last one times out, then the payment stays Unknown and waits for reconciliation.
  6. Given a payment in Unknown, when any amount of time passes, then it is never refunded automatically.

### US-13: Payment limits and velocity block

- **FR:** FR-18, FR-19, FR-24
- **Priority:** Must (FR-19 and FR-24: Should)
- **Story:** As a risk officer, I want every payment checked against limits, rapid-fire attempts and blocked accounts, so that stolen accounts and abuse are stopped early.
- **Acceptance criteria:**
  1. Given a payment below 5 EGP or above 10,000 EGP, when it is checked, then it is Rejected with a clear reason (for example "amount above single-payment limit of 10,000 EGP").
  2. Given a basic account has already paid 4,900 EGP today, when it tries a 200 EGP payment, then it is Rejected with the reason "daily limit of 5,000 EGP exceeded".
  3. Given a verified account, when its daily total is checked, then the limit is 30,000 EGP instead of 5,000 EGP.
  4. [Assumption] Given a payment that brings the daily total to exactly 5,000 EGP (basic) or 30,000 EGP (verified), when it is checked, then it is allowed.
  5. Given an account makes more than 5 payments within 60 seconds, when the next payment arrives, then the account is blocked for 10 minutes and every payment during the block is Rejected with the reason "account temporarily blocked".
  6. [Assumption] Given the 10-minute block has passed, when the account pays, then the payment is allowed without support action.
  7. Given an account blocked by support (US-14), when it tries to pay, then the payment is Rejected until it is unblocked.
  8. Given the checks, when a new rule is added, then it is added to the chain of rules (single limit, daily limit, velocity, blocked account) without changing the other rules.
  9. Given an admin changes a limit value in configuration, when the next payment is checked, then the new value applies without redeploying.

### US-14: Support searches payments and blocks accounts

- **FR:** FR-20, FR-21, FR-25
- **Priority:** Must (FR-21: Should)
- **Story:** As a support employee, I want to find a payment by its reference, see its full history, and block or unblock an account, so that I can answer customer complaints and stop suspicious activity quickly.
- **Acceptance criteria:**
  1. Given a payment reference, when support searches, then the payment's details (customer, biller, amount, fee, total, agent if any) and its current state are shown.
  2. Given the search result, when support opens it, then the full history is shown: every state change with its timestamp, biller responses, re-queries, callbacks and notification status.
  3. Given a reference that does not exist, when support searches, then "payment not found" is shown.
  4. Given a suspicious account, when support blocks it, then new payments from it are Rejected until it is unblocked.
  5. [Assumption] Given an account is blocked while a payment is already in progress, when the block is applied, then that payment is not cancelled.
  6. Given a blocked account, when support unblocks it, then it can pay again immediately.
  7. Given support blocks or unblocks an account, when the action is saved, then it is written to the audit log with the support user ID, the time, the account and the reason.

### Open questions: payment processing, wallet holds, fraud checks and support

1. Must a payment request without an idempotency key be refused (US-9 criterion 5)?
2. Is the daily limit inclusive, so a payment that reaches exactly 5,000 or 30,000 EGP is allowed (US-13 criterion 4)?
3. Does the velocity block end by itself after 10 minutes (US-13 criterion 6)? Does "more than 5 payments" count every attempt, or only payments that pass the other checks?
4. When support blocks an account, are payments already in progress left to finish (US-14 criterion 5)?
5. When a payment is Rejected, is the customer told only in the API response, or also by SMS or push?

## Notifications, reconciliation and admin totals

### US-21: SMS and push message when a payment completes

- **FR:** FR-22
- **Priority:** Must
- **Story:** As a customer, I want an SMS and a push message when my payment is Completed, so that I have a receipt and know my bill was paid.
- **Acceptance criteria:**
  1. Given a payment in SentToBiller, when the biller confirms and the payment becomes Completed, then the customer is sent one SMS and one push message for that payment.
  2. Given a payment that is already Completed, when a duplicate "success" callback arrives for it (TopUpNet), then the callback is ignored and no additional SMS or push message is sent.
  3. Given a payment that becomes Failed, Rejected or Unknown, when its state changes, then no "payment completed" message is sent.

### US-22: SMS and push message when a payment fails

- **FR:** FR-22
- **Priority:** Must
- **Story:** As a customer, I want an SMS and a push message with a clear reason when my payment fails, so that I know my bill was not paid and why.
- **Acceptance criteria:**
  1. Given a payment in SentToBiller, when the biller refuses (for example an AquaCo error code) and the payment becomes Failed, then the customer is sent one SMS and one push message that include a reason for the failure.
  2. Given a payment in SentToBiller, when no answer arrives within the 10-second biller timeout and the payment becomes Unknown, then no failure message is sent.

### US-23: Notification retries and payment not affected by SMS outage

- **FR:** FR-23
- **Priority:** Should
- **Story:** As a customer, I want a payment to stay Completed even if the SMS provider is down, and I want failed notifications retried, so that my payment is not lost and I still get my receipt when the provider recovers.
- **Acceptance criteria:**
  1. Given the SMS provider is down, when a payment becomes Completed, then the payment stays Completed and the SMS failure does not change its state.
  2. Given an SMS that failed to send, when every retry also fails, then the system retries 3 times (after the first failed attempt) and then marks the notification undelivered.
  3. Given an SMS that failed to send, when one of the retries succeeds, then no further retries are made and the notification is not marked undelivered.

### US-24: Daily reconciliation report from the settlement file

- **FR:** FR-26
- **Priority:** Should
- **Story:** As a support employee, I want a daily reconciliation report that compares PayLink's payments with the biller's settlement file and flags differences, so that I can review and resolve mismatches.
- **Acceptance criteria:**
  1. Given a settlement file that lists a payment that PayLink has as Failed, when the daily reconciliation runs, then the report flags that payment as a difference for support to review.
  2. Given a payment that PayLink has as Completed and that is missing from the settlement file, when the daily reconciliation runs, then the report lists it as a difference.
  3. Given a settlement file whose payments all match PayLink's records, when the daily reconciliation runs, then a report is produced and shows zero differences.

### US-25: Admin daily totals

- **FR:** FR-28
- **Priority:** Could
- **Story:** As an admin, I want to view daily totals of payments, fees earned, commissions paid and failures per biller, so that I can monitor the business each day.
- **Acceptance criteria:**
  1. Given two Completed ElectroCo payments on a day (100 EGP and 200 EGP, each with a 2.50 EGP service fee, one made at an agent's terminal), when the admin views the totals for that day, then payments show a count of 2 and a total of 300.00 EGP, fees earned show 5.00 EGP, and commissions paid show 1.00 EGP (40% of 2.50).
  2. Given two Failed ElectroCo payments and one Failed AquaCo payment on a day, when the admin views the totals for that day, then failures per biller show ElectroCo 2 and AquaCo 1.
  3. Given a day with no payments, when the admin views the totals for that day, then payments, fees earned, commissions paid and failures per biller are all 0.

### Open questions: notifications, reconciliation and admin totals

1. Does "failure" in FR-22 and FR-28 mean only Failed, or also Rejected?
2. What must the SMS and push messages contain (payment reference, amount, reason) and in which language? What is the delivery time limit after the state changes?
3. Retry rule: does "retried 3 times" mean the first attempt plus 3 retries (4 attempts)? What is the interval between retries? Does it apply to push, or only to SMS and email as written in section 2.6 of the brief?
4. The brief says the customer is told a payment is being processed when it becomes Unknown. Is that a notification (SMS or push) or only the API response? Should a message also be sent on Refunded?
5. Does reconciliation only report differences, or does it also resolve Unknown payments (Unknown to Completed or Failed, as the state table allows)? Which billers produce a settlement file, and who receives the report?
6. Admin totals: is "payments" a count, an amount, or both? Are fees earned gross or net of commissions? Which day boundary applies (Cairo time or UTC), and are only Completed payments counted?
