# User stories

Stories are grouped by module and all use the same style: ID, FR link, priority, story, and acceptance criteria in Given / When / Then form. Tags: [Spec ...] comes from the brief, [Design] is a team design decision, [Assumption] goes beyond the brief. Questions and decisions are in `docs/questions-and-decisions.md`.

Payment states used: Initiated, FundsHeld, SentToBiller, Completed, Rejected, Failed, Unknown, Refunded.

## Accounts, wallet, fees and audit (US-01 to US-07)

### US-01: Customer registration

- **FR:** FR-1
- **Priority:** Must
- **Story:** As a customer, I want to register an account that starts at the Basic verification level, so that I can start using PayLink with the basic daily limit.
- **Acceptance criteria:**
  1. Given a person without a PayLink account, when they submit valid registration information, then the system creates a customer account with the Basic verification level. [Spec FR-1]
  2. Given a person without a PayLink account, when they submit valid registration information, then the system creates a wallet linked to that customer with an available balance of 0.00 EGP and a held balance of 0.00 EGP.
  3. Given a person without a PayLink account, when they submit valid registration information, then the customer receives a unique account identifier.

### US-02: Upgrade the customer verification level

- **FR:** FR-2, FR-25
- **Priority:** Should
- **Story:** As a customer, I want my account upgraded from Basic to Verified when an authorized admin approves it, so that the higher daily limit applies to my payments.
- **Acceptance criteria:**
  1. Given a customer with the Basic verification level, when an authorized user approves the upgrade to Verified, then the customer's verification level changes to Verified. [Spec FR-2]
  2. Given a customer with the Basic verification level, when an authorized user approves the upgrade to Verified, then the daily payment limit changes from 5,000 EGP to 30,000 EGP for later payments, read from configuration. [Spec section 2.6]
  3. Given a customer with the Basic verification level, when an authorized user approves the upgrade to Verified, then the change is written to the audit log with who, when and why. [Spec FR-25, administrative action]

### US-03: View wallet balance and transaction history

- **FR:** FR-3, FR-5
- **Priority:** Must
- **Story:** As a customer, I want to view my available balance, my held balance and my transaction history, so that I can see what money I have and where it went.
- **Acceptance criteria:**
  1. Given a customer with an active wallet, when the customer requests the wallet information, then the system shows the available balance and the held balance (held funds are reserved for payments that are not yet confirmed). [Spec FR-3]
  2. Given a customer with an active wallet, when the customer requests the wallet information, then the system shows the wallet's transaction history, each item backed by a ledger entry.
  3. Given a customer with an active wallet, when the customer requests the wallet information, then both balances are computed as the sum of ledger entries and no stored balance is overwritten. [Spec FR-5]

### US-04: Top up the wallet

- **FR:** FR-4, FR-5
- **Priority:** Must
- **Story:** As a customer, I want to add funds to my wallet by simulated card or agent cash, so that I have money to pay my bills.
- **Acceptance criteria:**
  1. Given a customer with an active wallet, when the customer completes a simulated card top-up or an agent cash top-up, then the system records the top-up as a financial transaction with a ledger entry for the exact amount. [Spec FR-4, FR-5]
  2. Given a customer with an active wallet, when the customer completes a top-up, then the available balance increases by exactly that amount and the held balance does not change.
  3. Given a customer with an active wallet, when the customer completes a top-up, then the top-up appears in the transaction history.
  4. [Assumption] Given a top-up request with a reference that was already applied, when the request is repeated, then it is applied once, so it cannot credit the wallet twice (the brief requires idempotency only for payments, FR-10).

### US-05: Keep an accurate financial ledger

- **FR:** FR-5, FR-12, FR-17, FR-25, FR-27
- **Priority:** Must
- **Story:** As the system, I want to keep an accurate, traceable record of every wallet balance change, so that no balance is ever wrong or unexplained.
- **Acceptance criteria:**
  1. Given an operation that changes a wallet balance (top-up, hold, release, final charge, refund or commission credit), when it is posted, then the system creates the ledger entries for that change and no balance change exists without a ledger entry. [Spec FR-5]
  2. Given such an operation, when balances are read, then they are derived from ledger entries. [Spec FR-5]
  3. Given a posted ledger entry, when someone tries to edit or delete it, then this is not possible and a correction is a new reversing transaction.
  4. Given a hold or charge that would make the available balance negative, when it is posted, then it is rejected. [Spec section 2.7 hard case 4, Correctness target]
  5. Given any amount calculation, when it runs, then all amounts use exact decimal arithmetic, never floating point. [Spec section 2.6, Rounding]
  6. [Design] Given any posted transaction, when it is saved, then it is balanced: total debits equal total credits (double-entry ledger).

### US-06: Apply service fees, promotions and agent commissions

- **FR:** FR-16, FR-17
- **Priority:** Must (fee rules and promotions); Should (agent commission)
- **Story:** As a customer or an agent, I want the correct service fee charged, any promotion applied and the agent commission paid, so that payments cost what the rules say and agents are paid fairly.
- **Acceptance criteria:**
  1. Given a customer pays a bill for a supported service with a configured fee rule, when the fee is calculated, then the system applies the rule: electricity and water fixed 2.50 EGP; mobile top-up 1.5% of the amount with a minimum of 1 EGP; internet 2 EGP up to and including 200 EGP and 4 EGP above 200 EGP. [Spec section 2.6]
  2. Given a promotion configured for one biller, when the payment is inside the promotion's start and end dates, then the fee is 0 for that biller and other billers keep their normal fee. [Spec section 2.6]
  3. Given a fee calculation, when the customer sees the quote, then the total equals the bill amount plus the fee.
  4. Given an agent made the payment, when the payment becomes Completed, then the commission is 40% of the actual service fee and is credited to the agent's wallet through the ledger. [Spec section 2.6, FR-17]
  5. [Design] Given the actual fee is 0, when the payment becomes Completed, then no commission is credited and no zero-value ledger entry is created.
  6. [Design] Given a payment was made, when the fee rule is changed later, then the payment keeps the actual fee charged and the version of the fee rule applied, so past payments never change.
  7. [Assumption] Given a fee or commission amount, when it is calculated, then it is rounded ROUND_HALF_UP to two decimal places (the brief gives no rounding mode).

### US-07: Manage configuration and audit financial and administrative actions

- **FR:** FR-24, FR-25
- **Priority:** Should (configuration editing); Must (audit logging)
- **Story:** As an admin, I want to change fee and limit values without redeploying, with a complete audit trail, so that rules can change quickly and every change can be traced.
- **Acceptance criteria:**
  1. Given an authorized admin, when the admin changes a configuration value, then the new value takes effect for payments created after the change, without redeploying. [Spec FR-24]
  2. Given an authorized admin, when the admin changes a configuration value, then the change is written to the audit log. [Spec FR-25]
  3. Given an audit record, when it is read, then it shows who acted, when, and why. [Spec Auditability target]
  4. Given any money movement, when it is posted, then it has an audit record, so 100% of money movements are covered. [Spec FR-25, Auditability target]
  5. [Design] Given an audit record, when someone tries to edit or delete it through the application, then this is not possible (records are append-only).

## Payment processing, wallet holds, fraud checks and support (US-08 to US-14)

### US-08: Pay a bill from the wallet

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

### US-09: No double charge for a repeated request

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

## Biller catalog, integration and refunds (US-15 to US-20)

### US-15: Admin manages billers and services

- **FR:** FR-6
- **Priority:** Must
- **Story:** As an admin, I want to add, edit and disable billers and their services, so that the available payment options can be maintained without changing the existing system.
- **Acceptance criteria:**
  1. Given an admin managing the Biller Catalog, when the admin adds a new biller or service, then the system saves its configuration so it can be retrieved. [Spec FR-6] [Design]
  2. Given an admin managing the Biller Catalog, when the admin edits an existing biller or service, then later retrieval returns the updated information. [Spec FR-6]
  3. Given an admin managing the Biller Catalog, when the admin disables a biller or service, then its status is saved as disabled and its configuration is not deleted. [Spec FR-6] [Design]

### US-16: Customer views billers and required input fields

- **FR:** FR-7
- **Priority:** Must
- **Story:** As a customer, I want to view the available billers and the information each service needs, so that I know what to enter to pay.
- **Acceptance criteria:**
  1. Given the Biller Catalog contains configured billers and services, when the customer requests the available billers, then the system returns the available billers and their services. [Spec FR-7]
  2. Given the Biller Catalog contains configured billers and services, when the customer requests the available billers, then each service shows its required input fields, such as meter number for utilities or phone number for mobile top-ups. [Spec FR-7]
  3. Given a selected biller and service, when the input fields are returned, then they match the requirements configured for that biller and service. [Design]

### US-17: Customer performs a bill inquiry

- **FR:** FR-8, FR-16
- **Priority:** Must
- **Story:** As a customer, I want to check the bill amount, the service fee and the total before paying, so that I know exactly what I will be charged.
- **Acceptance criteria:**
  1. Given the customer selected a biller and service and entered the required input information, when the customer requests a bill inquiry, then the system sends the inquiry to the appropriate biller and retrieves the bill amount. [Spec FR-8]
  2. Given the bill amount was retrieved, when the fee is calculated, then the system uses the configured rules: electricity and water fixed 2.50 EGP; mobile top-up 1.5% with a minimum fee of 1 EGP; internet 2 EGP up to and including 200 EGP and 4 EGP above 200 EGP. [Spec section 2.6]
  3. Given the bill amount and the fee are known, when the inquiry result is shown, then the system displays the bill amount, the service fee and the total (bill amount plus fee), using exact decimal arithmetic. [Spec FR-8] [Design]

### US-18: Integrate ElectroCo, AquaCo and TopUpNet

- **FR:** FR-15
- **Priority:** Must
- **Story:** As the system, I want to talk to each biller in its own format while the payment workflow stays independent of provider details, so that billers can be added or changed without touching the rest of the system.
- **Acceptance criteria:**
  1. Given a payment request for a supported biller, when Biller Integration processes the request, then the system uses a dedicated adapter for each biller: ElectroCo (REST JSON, immediate confirmation), AquaCo (SOAP-style XML, responses in about 2 to 4 seconds) and TopUpNet (REST JSON, returns accepted first and sends the final result through a callback). [Spec FR-15]
  2. Given a payment request for a supported biller, when an adapter receives the biller's answer, then it translates the request and response into a common internal result format, so the payment workflow can process the result independently of the biller's protocol. [Design]
  3. Given AquaCo rejects a payment with an error code (including a payment above the bill amount), when the refusal is received, then the system records the failure as Failed, releases the held funds following the defined Failed to Refunded transition, and sends the customer an SMS explaining the refusal. [Spec hard case #3] [Design]

### US-19: Handle TopUpNet asynchronous callbacks

- **FR:** FR-14
- **Priority:** Must
- **Story:** As the system, I want to process TopUpNet's final result once, even if the callback arrives twice, so that duplicate callbacks never repeat financial operations.
- **Acceptance criteria:**
  1. Given TopUpNet accepted a payment request and will send its final result to the callback URL, when PayLink receives a callback with success or failed, then the system processes the first valid callback and updates the payment: Completed for success, Failed for failed. [Spec FR-14] [Design]
  2. Given a callback was already processed for a payment, when the same callback is received again, then the system ignores the duplicate without repeating the payment processing or creating additional financial movements. [Spec FR-14]
  3. Given a duplicate callback is received, when it is ignored, then the system writes a log entry identifying the duplicate so it can be traced. [Spec hard case #6] [Design]

### US-20: Customer requests a refund with support approval

- **FR:** FR-27
- **Priority:** Could
- **Story:** As a customer, I want to request a refund for a Completed payment and have Support review the request, so that mistaken or disputed payments can be handled.
- **Acceptance criteria:**
  1. Given a payment in Completed, when the customer submits a refund request, then the system records the request and links it to the original payment, and the payment stays Completed while the request is reviewed. [Spec FR-27] [Design]
  2. Given a refund request, when Support approves it, then the system records the approval decision. [Spec FR-27] [Design]
  3. Given Support approved a refund request, when the approval is saved, then the payment state does not change to Refunded and no funds are released, because Completed is final and the only defined refund transition is Failed to Refunded. [Spec section 2.5]

## Notifications, reconciliation and admin totals (US-21 to US-25)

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
