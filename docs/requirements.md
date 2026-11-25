# PayLink Requirements Pack

## 1. Problem summary (own words)

PayLink is a bill-payment and digital wallet system in Egypt that allows customers to pay electricity, water, mobile, and internet bills. Customers can also add money to their wallets, while agents can make payments on their behalf and earn commissions. Its main challenges are maintaining accurate wallet balances, preventing duplicate charges, handling failed or uncertain payments, and ensuring that all financial transactions are traceable. PayLink's backend is developed using FastAPI, with PostgreSQL as its database and Pytest for automated testing. The system also compares its transaction records with nightly settlement files received from billers.

## 2. Stakeholders

| Stakeholder | What they need | What they fear |
|-------------|----------------|----------------|
| Customers | Pay bills, add money, view available and held balances, and track transactions. | [Assumption] Being charged twice, losing money, or having funds stuck in a pending payment. |
| Agents (Small Shops) | Make payments on behalf of customers and receive the correct commission. | [Assumption] Incorrect commission calculations or not receiving earned commissions. |
| PayLink Admins | Manage system configuration, billers, verification upgrades, and administrative operations with an audit trail. | [Assumption] Unauthorized changes, incorrect configurations, or untraceable actions. |
| Support Employees | Search a payment by reference, see its full history, block and unblock accounts, review refund requests and reconciliation differences. [Spec FR-20, FR-21, FR-27] | [Assumption] Missing payment history, or unclear differences between PayLink records and biller records. |
| Billers (ElectroCo, AquaCo, TopUpNet, NetCo) | Receive payment requests and provide payment results or settlement information through their supported methods. | [Assumption] Duplicate requests, incorrect payment information, or settlement mismatches. |
| PayLink Finance / Operations | Monitor financial transactions and reconcile PayLink records with nightly settlement files. | [Assumption] Financial discrepancies, missing transactions, or incorrect settlement records. |

## 3. User stories

Template (ID, FR link, priority): each story has Role, Goal, Given / When / Then (2 to 6 criteria), Priority and FR links. Source tags: [Spec ...] comes from the brief, [Design] is a team design decision, [Assumption] goes beyond the brief and is listed in Section 6.

## US-01 – Customer Registration

**Role:** Customer
**Goal:** Register a new account that starts at the Basic verification level.
**Given:** A person does not already have a PayLink account.
**When:** They submit valid registration information.
**Then:**

- The system creates a customer account with the Basic verification level. [Spec FR-1]
- The system creates a wallet linked to that customer, with an available balance of 0.00 EGP and a held balance of 0.00 EGP.
- The customer receives a unique account identifier.

**Priority:** Must
**FR links:** FR-1

## US-02 – Upgrade Customer Verification Level

**Role:** Customer / Admin
**Goal:** Upgrade a customer from Basic to Verified so that the higher daily limit applies.
**Given:** A customer account has the Basic verification level.
**When:** An authorized user approves the upgrade to Verified.
**Then:**

- The customer's verification level changes to Verified. [Spec FR-2]
- The customer's daily payment limit changes from 5,000 EGP to 30,000 EGP for later payments, read from configuration. [Spec section 2.6]
- The change is written to the audit log with who, when and why. [Spec FR-25, administrative action]

**Priority:** Should
**FR links:** FR-2, FR-25

## US-03 – View Wallet Balance and Transaction History

**Role:** Customer
**Goal:** View the available balance, the held balance and the transaction history.
**Given:** The customer has an active PayLink wallet.
**When:** The customer requests their wallet information.
**Then:**

- The system shows the available balance and the held balance (held funds are reserved for payments that are not yet confirmed). [Spec FR-3]
- The system shows the wallet's transaction history, each item backed by a ledger entry.
- Both balances are computed as the sum of ledger entries; no stored balance is overwritten. [Spec FR-5]

**Priority:** Must
**FR links:** FR-3, FR-5

## US-04 – Top Up Wallet

**Role:** Customer
**Goal:** Add funds to the wallet by simulated card or agent cash.
**Given:** The customer has an active wallet.
**When:** The customer completes a simulated card top-up or an agent cash top-up.
**Then:**

- The system records the top-up as a financial transaction with a ledger entry for the exact amount. [Spec FR-4, FR-5]
- The available balance increases by exactly that amount and the held balance does not change.
- The top-up appears in the transaction history.
- [Assumption] A repeated top-up request with the same reference is applied once, so it cannot credit the wallet twice. The brief requires idempotency only for payments (FR-10).

**Priority:** Must
**FR links:** FR-4, FR-5

## US-05 – Maintain Accurate Financial Ledger

**Role:** System
**Goal:** Keep an accurate, traceable record of every wallet balance change.
**Given:** An operation changes a wallet balance: a top-up, a fund hold, a release, a final charge, a refund or a commission credit.
**When:** The operation is posted.
**Then:**

- The system creates the ledger entries for that change; no balance change exists without a ledger entry. [Spec FR-5]
- Balances are derived from ledger entries. [Spec FR-5]
- Posted entries cannot be edited or deleted; a correction is a new reversing transaction.
- A hold or charge that would make the available balance negative is rejected. [Spec section 2.7 hard case 4, Correctness target]
- All amounts use exact decimal arithmetic, never floating point. [Spec section 2.6, Rounding]
- [Design] Every posted transaction is balanced: total debits equal total credits (double-entry ledger).

**Priority:** Must
**FR links:** FR-5, FR-12, FR-17, FR-25, FR-27

## US-06 – Apply Service Fees, Promotions and Agent Commissions

**Role:** Customer / Agent
**Goal:** Charge the correct service fee, apply any promotion, and pay the agent commission when an agent is involved.
**Given:** A customer pays a bill for a supported service, a fee rule exists for it, and a promotion may be configured.
**When:** The system calculates the fee and determines whether an agent made the payment.
**Then:**

- The system applies the configured fee rule. [Spec section 2.6]
  - Electricity and water: fixed 2.50 EGP.
  - Mobile top-up: 1.5% of the amount, minimum 1 EGP.
  - Internet: 2 EGP up to and including 200 EGP, 4 EGP above 200 EGP.
- During the configured start and end dates of a promotion, the fee is 0 for the one chosen biller; other billers keep their normal fee. [Spec section 2.6]
- The customer sees the correct fee and a total equal to the bill amount plus the fee.
- If an agent made the payment, the commission is 40% of the actual service fee and is credited to the agent's wallet through the ledger when the payment completes. [Spec section 2.6, FR-17]
- When the actual fee is 0, no commission is credited and no zero-value ledger entry is created. [Design]
- The payment keeps the actual fee charged and the version of the fee rule applied, so later configuration changes never alter past payments. [Design]
- [Assumption] Fee and commission amounts are rounded ROUND_HALF_UP to two decimal places; the brief gives no rounding mode.

**Priority:** Must for fee rules and promotions; Should for agent commission
**FR links:** FR-16, FR-17

## US-07 – Manage Configuration and Audit Financial and Administrative Actions

**Role:** Admin / System
**Goal:** Let an authorized admin change fee and limit values without redeployment, with a complete audit trail.
**Given:** An authorized admin is allowed to change fee or limit configuration.
**When:** The admin changes a configuration value.
**Then:**

- The new value takes effect for payments created after the change, without redeploying. [Spec FR-24]
- The change is written to the audit log. [Spec FR-25]
- Every audit record shows who acted, when, and why. [Spec Auditability target]
- Every money movement has an audit record; 100% of money movements are covered. [Spec FR-25, Auditability target]
- [Design] Audit records are append-only: no application operation edits or deletes them.

**Priority:** Should for configuration editing; Must for audit logging
**FR links:** FR-24, FR-25

## US-08 – Pay a Bill

**Role:** Customer
**Goal:** See the billers, look up my bill and pay it from my wallet, so that I can settle my bills without leaving home.
**Given:** The customer is authenticated with an active PayLink wallet and selects an active biller.
**When:** The customer views billers, runs a bill inquiry, and confirms payment of the bill.
**Then:**

- **AC-08.1 (FR-7):** Given I open the biller list, then I see only active billers and the input fields each one requires (e.g. meter number for ElectroCo, phone number for TopUpNet).
- **AC-08.2 (FR-8):** Given I choose ElectroCo and enter a valid meter number, when I run a bill inquiry, then I see the amount due (350.00 EGP), the fee (2.50 EGP) and the total (352.50 EGP) before I confirm.
- **AC-08.3 (FR-8):** Given I enter an invalid meter number or the biller is unavailable, when I run the inquiry, then I see a clear error and no payment is created.
- **AC-08.4 (FR-16):** Given the biller type, then the fee follows section 2.6:
  - Electricity / water → fixed 2.50 EGP.
  - Mobile top-up of 50 EGP → 1.5% = 0.75, so the minimum 1.00 EGP applies; top-up of 200 EGP → 3.00 EGP.
  - Internet bill of 200 EGP → 2 EGP; 201 EGP → 4 EGP.
  - During an active promotion for that biller → fee is 0; outside the promotion dates → normal fee.
- **AC-08.5 (FR-9):** Given I confirm the payment and all checks pass, when the biller confirms, then the payment is Completed, my wallet is charged 352.50 EGP and PayLink fee income is credited 2.50 EGP.
- **AC-08.6 (FR-17):** Given an agent pays on behalf of a customer, when the payment completes, then the agent's wallet is credited 40% of the fee (1.00 EGP for a 2.50 EGP fee). Given the payment does not complete, then no commission is credited.
- **AC-08.7 (FR-22):** Given the payment completes or fails, then I get an SMS and a push notification with the payment reference and the result.
- **AC-08.8 (FR-22):** Given AquaCo refuses with an error code, then the payment becomes Failed, the hold is released, and I get an SMS with a clear reason.
- **AC-08.9 (FR-23):** Given the SMS provider is down when a payment completes, then the payment still completes; the SMS is retried 3 times and then marked undelivered.

**Priority:** Must (FR-17 and FR-23 are Should)
**FR links:** FR-7, FR-8, FR-9, FR-16, FR-17, FR-22, FR-23



## US-09 – Idempotency (No Double Charge)

**Role:** Customer
**Goal:** Have a repeated payment request processed only once, so that I am never charged twice when the network is slow or I tap "Pay" twice.
**Given:** The customer submits a payment request to the PayLink API.
**When:** A duplicate request with the same idempotency key or a request without an idempotency key arrives.
**Then:**

- **AC-09.1:** Given the app sends the same payment twice with the same idempotency key because the network was slow, then there is one payment and one charge, and the second request returns the result of the first.
- **AC-09.2:** Given the first request is still in progress, when a duplicate with the same key arrives, then no second hold, charge, ledger entry or biller call is made.
- **AC-09.3:** Given the first request finished (Completed, Failed, Rejected …), when the same key arrives later, then the stored original result is returned unchanged.
- **AC-09.4:** Given a request with a new key, then it is treated as a new payment.
- **AC-09.5:** Given a request has no idempotency key, then it is refused with a clear error.

**Priority:** Must
**FR links:** FR-10



## US-10 – Payment Life Cycle

**Role:** Finance Manager
**Goal:** Ensure every payment follows only the allowed state transitions, so that money is never in an undefined or contradictory state.
**Given:** A payment record exists in PayLink.
**When:** A lifecycle event occurs or a state transition is attempted.
**Then:**

- **AC-10.1:** Given any payment, then it is always in exactly one state: Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected or Refunded.
- **AC-10.2:** Given a payment, then only these 9 transitions are allowed:

  | From | Event | To |
  | :--- | :--- | :--- |
  | Initiated | Fraud checks pass and wallet has enough funds | FundsHeld |
  | Initiated | Fraud check fails or funds are insufficient | Rejected |
  | FundsHeld | Request sent to biller | SentToBiller |
  | SentToBiller | Biller confirms | Completed |
  | SentToBiller | Biller refuses | Failed |
  | SentToBiller | No answer within the timeout | Unknown |
  | Unknown | Biller later confirms (callback, retry or settlement file) | Completed |
  | Unknown | Biller later refuses, or reconciliation finds no payment | Failed |
  | Failed | Hold released to the wallet | Refunded |

- **AC-10.3:** Given any other transition (e.g. Completed → Refunded, FundsHeld → Completed, Unknown → Refunded), when the system tries it, then it is refused and logged.
- **AC-10.4:** Given a payment is Completed, Rejected or Refunded, then its state never changes again.
- **AC-10.5:** Given any state change, then it is stored with a timestamp so the full history can be shown later (see US-14).

**Priority:** Must
**FR links:** FR-11



## US-11 – Hold and Release Funds

**Role:** Customer
**Goal:** Have my money held, not spent, until the biller confirms, so that I only lose money for payments that really went through.
**Given:** The customer initiates a bill payment from their wallet.
**When:** Checks pass and the biller either confirms or refuses the payment.
**Then:**

- **AC-11.1 (FR-12):** Given checks pass, when the payment starts, then 352.50 EGP moves from my available balance to my held balance before the biller is called.
- **AC-11.2 (FR-3):** Given a payment is held, when I view my wallet, then I see both the available and the held balance, and the hold in my transaction history.
- **AC-11.3:** Given the biller confirms, then the hold becomes a final charge and the fee is credited to PayLink income.
- **AC-11.4 (FR-12):** Given the biller refuses, then the hold is released to my available balance and the payment becomes Refunded.
- **AC-11.5 (FR-5):** Given any balance change (hold, charge, release, fee, commission, top-up), then a ledger entry is created, and balances are computed from the ledger, never edited directly.
- **AC-11.6 (FR-25):** Given any money movement, then it is written to the audit log.
- **AC-11.7:** Given two payments from the same wallet arrive at the same moment and the balance covers only one, then one succeeds and the other is Rejected; the balance never goes negative.
- **AC-11.8:** Given any amount calculation, then exact decimal types are used; e.g. 350.00 + 2.50 = 352.50 exactly.

**Priority:** Must
**FR links:** FR-3, FR-5, FR-12, FR-25



## US-12 – Unknown Payments and Retries

**Role:** Customer
**Goal:** Find out the real result when the biller does not answer, so that I am neither charged for a failed payment nor refunded for a successful one.
**Given:** A payment has been sent to a biller (`SentToBiller`).
**When:** The biller times out, a retry/callback occurs, or the nightly settlement file is processed.
**Then:**

- **AC-12.1 (FR-13):** Given ElectroCo takes 12 seconds to answer (timeout is 10 s), then the payment becomes Unknown, I am told it is being processed, and the money stays held.
- **AC-12.2 (FR-13):** Given a payment is Unknown, then the biller is re-queried up to 3 times, after 1, 5 and 15 minutes.
- **AC-12.3:** Given a re-query returns "paid", then the payment becomes Completed and no further re-queries are made.
- **AC-12.4:** Given a re-query returns "refused", then the payment becomes Failed, the hold is released and the payment becomes Refunded.
- **AC-12.5:** Given all 3 re-queries get no answer, then the payment stays Unknown and waits for reconciliation.
- **AC-12.6:** Given a payment is Unknown, then it is never refunded automatically; money is only returned once the system is sure the biller did not receive it.
- **AC-12.7 (FR-14):** Given TopUpNet calls the callback twice with "success", then the payment completes once; the second callback is ignored and logged.
- **AC-12.8 (FR-26):** Given the nightly settlement file arrives, then the system compares it with its own records and produces a daily reconciliation report; Unknown payments found in the file become Completed, and those not found become Failed.
- **AC-12.9 (FR-26):** Given the settlement file lists a payment that PayLink has as Failed, then the difference is flagged in the reconciliation report for support to review (the state is not changed automatically).

**Priority:** Must (FR-26 is Should)
**FR links:** FR-13, FR-14, FR-26



## US-13 – Limits and Velocity Block

**Role:** Risk Officer
**Goal:** Have every payment checked against limits, rapid-fire attempts and blocked accounts, so that stolen accounts and abuse are stopped early.
**Given:** A customer initiates a bill payment.
**When:** Fraud and limit checks evaluate the payment against configured rules and account status.
**Then:**

- **AC-13.1 (FR-18):** Given a payment below 5 EGP or above 10,000 EGP, then it is Rejected with a clear reason (e.g. "amount above single-payment limit of 10,000 EGP").
- **AC-13.2 (FR-18):** Given a basic account has already paid 4,900 EGP today, when it tries a 200 EGP payment, then it is Rejected with the reason "daily limit of 5,000 EGP exceeded".
- **AC-13.3 (FR-18):** Given a verified account, then its daily limit is 30,000 EGP; exactly 5,000 / 30,000 EGP in a day is still allowed.
- **AC-13.4 (FR-19):** Given an account makes more than 5 payments within 60 seconds, then it is blocked for 10 minutes, and every payment during the block is Rejected with the reason "account temporarily blocked".
- **AC-13.5 (FR-19):** Given the 10 minutes have passed, then the account can pay again without support action.
- **AC-13.6:** Given an account blocked by support (US-14), then its payments are Rejected until it is unblocked.
- **AC-13.7:** Given the checks, then they run as a chain of rules (single limit, daily limit, velocity, blocked account) so a new rule can be added without changing the others.
- **AC-13.8 (FR-24):** Given an admin changes a limit value in configuration, then the new value applies without redeploying.

**Priority:** Must (FR-19 and FR-24 are Should)
**FR links:** FR-18, FR-19, FR-24



## US-14 – Support Search and Block

**Role:** Support Employee
**Goal:** Find a payment by its reference, see its full history, and block or unblock an account, so that I can answer customer complaints and stop suspicious activity quickly.
**Given:** An authenticated support employee is investigating a payment or customer account.
**When:** The support employee searches by payment reference, blocks/unblocks an account, or reviews a flagged reconciliation difference.
**Then:**

- **AC-14.1 (FR-20):** Given a payment reference, when I search, then I see the payment's details (customer, biller, amount, fee, total, agent if any) and its current state.
- **AC-14.2 (FR-20):** Given the search result, then I see the full history: every state change with timestamp, biller responses, retries, callbacks and notification status.
- **AC-14.3 (FR-20):** Given a reference that does not exist, then I see "payment not found".
- **AC-14.4 (FR-21):** Given a suspicious account, when I block it, then new payments from it are Rejected until I unblock it; payments already in progress are not cancelled.
- **AC-14.5 (FR-21):** Given a blocked account, when I unblock it, then it can pay again immediately.
- **AC-14.6 (FR-25):** Given I block or unblock an account, then the action is written to the audit log with my user ID, the time, the account and the reason.
- **AC-14.7:** Given the reconciliation report flags a difference, then I can open the payment from the report and review it.

**Priority:** Must (FR-21 is Should)
**FR links:** FR-20, FR-21, FR-25

## US-15 – Admin Manages Billers and Services

**Role:** Admin
**Goal:** Add, edit, and disable billers and their services so that the available payment options can be maintained without changing the existing system.
**Given:** An Admin is managing the Biller Catalog.
**When:** The Admin performs an operation on a biller or service.
**Then:**

- The system allows the Admin to add a new biller or service and saves its configuration so it can be retrieved. [Spec FR-6] [Design]
- The system allows the Admin to edit an existing biller or service, and subsequent retrieval returns the updated information. [Spec FR-6]
- The system allows the Admin to disable a biller or service and persists its status as disabled without deleting its configuration. [Spec FR-6] [Design]

**Priority:** Must
**FR links:** FR-6

## US-16 – Customer Views Billers and Required Input Fields

**Role:** Customer
**Goal:** View available billers and understand which information is required to pay each service.
**Given:** The Biller Catalog contains configured billers and services.
**When:** The customer requests the available billers.
**Then:**

- The system returns the available billers and their associated services. [Spec FR-7]
- Each service displays its required input fields, such as meter number for utilities or phone number for mobile top-ups. [Spec FR-7]
- The returned input fields match the requirements configured for the selected biller and service. [Design]

**Priority:** Must
**FR links:** FR-7

## US-17 – Customer Performs a Bill Inquiry

**Role:** Customer
**Goal:** Check the bill amount and understand the service fee and total amount before paying.
**Given:** The customer has selected a biller/service and provided its required input information.
**When:** The customer requests a bill inquiry.
**Then:**

- The system sends the inquiry to the appropriate biller and retrieves the bill amount. [Spec FR-8]
- The system calculates the service fee using the configured rules: [Spec section 2.6]
  - Electricity and water: fixed 2.50 EGP.
  - Mobile top-up: 1.5% of the amount, with a minimum fee of 1 EGP.
  - Internet: 2 EGP up to and including 200 EGP, 4 EGP above 200 EGP.
- The system displays the bill amount, service fee, and total amount (bill amount + fee), using exact decimal arithmetic. [Spec FR-8] [Design]

**Priority:** Must
**FR links:** FR-8, FR-16

## US-18 – Integrate ElectroCo, AquaCo and TopUpNet

**Role:** System / Biller Integration
**Goal:** Communicate with different billers using their individual communication formats while keeping the existing payment workflow independent of provider-specific details.
**Given:** The customer initiates a payment request for a supported biller.
**When:** Biller Integration processes the request.
**Then:**

- The system uses a dedicated adapter for each biller: [Spec FR-15]
  - ElectroCo: REST JSON with immediate confirmation.
  - AquaCo: SOAP-style XML, with responses taking approximately 2 to 4 seconds.
  - TopUpNet: REST JSON, returning accepted before sending the final result through a callback.
- Each adapter translates the biller's request and response into a common internal result format so the existing payment workflow can process the result independently of the biller's protocol. [Design]
- When AquaCo rejects a payment with an error code (including a payment above the bill amount), the system records the failure as Failed, releases the held funds following the defined Failed -> Refunded transition, and sends the customer an SMS explaining the refusal. [Spec hard case #3] [Design]

**Priority:** Must
**FR links:** FR-15

## US-19 – Handle TopUpNet Asynchronous Callbacks

**Role:** System / Biller Integration
**Goal:** Process TopUpNet payment results correctly and prevent duplicate callbacks from causing repeated financial operations.
**Given:** TopUpNet has accepted a payment request and will send its final result through the callback URL.
**When:** PayLink receives a callback containing success or failed.
**Then:**

- The system processes the first valid callback and updates the payment according to its result: Completed for success or Failed for failure. [Spec FR-14] [Design]
- If the same callback is received again for the same payment, the system ignores the duplicate without repeating the payment processing or creating additional financial movements. [Spec FR-14]
- The system writes a log entry identifying the duplicate callback so that it can be traced. [Spec hard case #6] [Design]

**Priority:** Must
**FR links:** FR-14

## US-20 – Customer Requests a Refund with Support Approval

**Role:** Customer / Support
**Goal:** Allow a customer to request a refund for a completed payment and have Support review the request.
**Given:** The customer has a payment in the Completed state.
**When:** The customer submits a refund request and Support reviews it.
**Then:**

- The system records the refund request and links it to the original payment. The payment remains in Completed while the request is being reviewed. [Spec FR-27] [Design]
- Support can approve the refund request, and the system records the approval decision. [Spec FR-27] [Design]
- Approval does not automatically change the payment state to Refunded or release funds because Completed is final and the only defined refund transition is Failed -> Refunded. [Spec section 2.5]

**Priority:** Could
**FR links:** FR-27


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


## 4. Non-functional requirements (measurable, 6+)

| ID | Quality | Requirement with number | How it is measured | Owner |
|----|---------|-------------------------|--------------------|-------|
| NFR-01 | Correctness | Zero double charges and zero negative wallet balances in the concurrency and duplicate tests. [Spec section 3.3] Hard case 1 passes: the same payment sent twice creates 1 payment and 1 charge, and the second request returns the first result. Hard case 4 passes: two payments racing for a balance that covers only one give 1 success and 1 Rejected. [Spec section 2.7] Supporting rules: 0 unbalanced ledger transactions (total debits equal total credits), and a repeated idempotency key with the same payload returns the original result with 0 new money movements. [Design] | Verified in Phase 2 with Pytest. Unit tests cover ledger balancing and the payment state rules. PostgreSQL integration tests cover wallet locking. Concurrency test [Proposed]: 50 simultaneous payments against a wallet that covers exactly 10; expect 10 completed, 40 rejected, and available balance never below 0.00 EGP. Duplicate test [Proposed]: the same idempotency key sent 20 times at once; expect 1 payment and 1 hold. After each run, a ledger query returns 0 unbalanced transactions. | Member 1 |
| NFR-02 | Auditability | 100% of money movements have an audit record with who, when and why: 0 ledger transactions without an audit record and 0 audit records without a reason. [Spec section 3.3] 100% of admin actions (for example fee, limit, biller and promotion changes) also have an audit record. [Spec FR-25] If writing the audit record fails, the whole operation is rolled back, so no money movement or admin action succeeds without its record. Audit records are append-only through the application. [Design] | Verified in Phase 2 with Pytest integration tests. Each money operation (top-up, hold, capture, release, commission credit, reversal) and each admin action is run, then the test asserts the expected audit record with actor, timestamp and a non-empty reason. A coverage query returns 0 ledger transactions with no audit link. A test with a failing audit writer asserts the operation is rolled back. Tests that try to update or delete an audit record must fail. | Member 1 |
| NFR-03 | Performance | **[PENDING – Member 2]** 100 payments per second sustained for 1 minute against the mock billers. [Spec section 3.3] | **[PENDING – Member 2]** | Member 2 |
| NFR-04 | Timeout behaviour | **[PENDING – Member 2]** A payment becomes Unknown when the biller does not answer within 10 seconds. [Spec section 2.6] | **[PENDING – Member 2]** | Member 2 |
| NFR-05 | Resilience | When 1 of the 3 supported billers is unavailable, requests to the other 2 billers must continue working. 0 requests to healthy billers may fail solely because another biller is unavailable. Each live biller request must respect the configured 10-second timeout. For TopUpNet, the immediate accepted response is measured separately from its later callback. [Spec section 3.3, section 2.6] | Use the three mock billers. Run 3 outage scenarios, disabling a different biller in each scenario. Send requests to the other 2 billers and verify that each returns its expected protocol-level response within 10 seconds. Pass if zero healthy-biller requests fail because of the unavailable biller. | Member 3 |
| NFR-06 | Modifiability | Adding 1 new biller must require only a new adapter in Biller Integration and a configuration change, with 0 code changes to existing modules such as Payment Processing, Accounts and Wallet, and Notifications. [Spec section 3.3, hard case #8] | Introduce an additional mock biller. Implement its adapter and configuration, then run the existing integration workflow. Inspect the code changes. Pass if the new biller works without modifying existing modules outside Biller Integration or changing the existing payment workflow. | Member 3 |
| NFR-07 | Testability | **[PENDING – Member 4]** At least 70% line coverage on domain logic, measured in CI. [Spec section 3.3] | **[PENDING – Member 4]** | Member 4 |
| NFR-08 | Deployability | **[PENDING – Member 4]** The full stack starts with the command docker compose up and reaches a healthy state within a time limit to be agreed. | **[PENDING – Member 4]** | Member 4 |

**Related requirements:**
NFR-01: FR-5, FR-9, FR-10, FR-12; hard cases 1 and 4 (section 2.7).
NFR-02: FR-5, FR-24, FR-25.
NFR-05: FR-13, FR-15; hard case 2 (section 2.7).
NFR-06: FR-6, FR-15; hard case 8 (section 2.7).

NFR numbering and the proposed test sizes in NFR-01 are settled as decisions 4 and 5 in Section 6.

## 5. Priorities

| Story | Title | Priority | FR links |
|-------|-------|----------|----------|
| US-01 | Customer Registration | Must | FR-1 |
| US-02 | Upgrade Customer Verification Level | Should | FR-2, FR-25 |
| US-03 | View Wallet Balance and Transaction History | Must | FR-3, FR-5 |
| US-04 | Top Up Wallet | Must | FR-4, FR-5 |
| US-05 | Maintain Accurate Financial Ledger | Must | FR-5, FR-12, FR-17, FR-25, FR-27 |
| US-06 | Apply Service Fees, Promotions and Agent Commissions | Must (fees, promotions); Should (agent commission) | FR-16, FR-17 |
| US-07 | Manage Configuration and Audit | Should (configuration); Must (audit logging) | FR-24, FR-25 |
| US-08 to US-14 | **[PENDING – Member 2]** | **[PENDING]** | **[PENDING]** |
| US-15 | Admin Manages Billers and Services | Must | FR-6 |
| US-16 | Customer Views Billers and Required Input Fields | Must | FR-7 |
| US-17 | Customer Performs a Bill Inquiry | Must | FR-8, FR-16 |
| US-18 | Integrate ElectroCo, AquaCo and TopUpNet | Must | FR-15 |
| US-19 | Handle TopUpNet Asynchronous Callbacks | Must | FR-14 |
| US-20 | Customer Requests a Refund with Support Approval | Could | FR-27 |
| US-21 to US-25 | **[PENDING – Member 4]** | **[PENDING]** | **[PENDING]** |

## 6. Questions asked by the AI and ambiguities found, with decisions

| # | Question or ambiguity | Decision | Reason |
|---|------------------------|----------|--------|
| 1 | Who approves a verification upgrade, and what evidence is needed? (US-02) | An authorized Admin approves the upgrade. [Assumption] Evidence requirements stay undefined, so US-02 does not invent criteria. | US-02 names an authorized user and includes Admin as a role. The brief defines no approval authority or evidence. |
| 2 | Does top-up idempotency extend FR-10 beyond payments? (US-04) | Keep the US-04 criterion that a repeated top-up reference is applied once, as an [Assumption]. | The brief requires idempotency only for payments (FR-10), but a double credit would break the zero-double-charge goal. Confirm or drop with the team. |
| 3 | Is ROUND_HALF_UP to two decimals acceptable as the rounding rule? (US-06) | Use ROUND_HALF_UP to two decimals. [Assumption] | The brief requires exact decimals but names no rounding mode. |
| 4 | How should NFR IDs be allocated between members? | Member 1: NFR-01 and 02. Member 2: NFR-03 and 04. Member 3: NFR-05 and 06. Member 4: NFR-07 and 08. [Assumption] | The brief gives no numbering. This avoids clashes and gives 8 NFRs, above the minimum of 6. |
| 5 | Are the concurrency test (50 payments against a wallet covering 10) and duplicate test (same key 20 times) sizes acceptable? | Keep both sizes as proposed targets for NFR-01. [Assumption] | The brief requires correctness under concurrency but gives no test sizes. Change them if the team agrees on other numbers. |
| 6 | FR-27 asks for a refund of a completed payment, but Completed is final and only Failed to Refunded is allowed. Should Completed to Refunded be added, or FR-27 changed? | Follow the brief's state table for now. A refund request on a Completed payment is recorded and can be approved, but the payment stays Completed (US-20). Do not add Completed to Refunded until the team and Member 2 (state diagram) agree. [Assumption] | The two parts of the brief conflict. FR-27 is only Could priority, so the state table wins until resolved. |
| 7 | Who approves refunds? | For a refund request on a Completed payment, Support approves it. [Spec FR-27] For a Failed payment, no approval is needed: the hold is released automatically and the payment becomes Refunded. [Spec section 2.5] | FR-27 states that support approves, and section 2.5 defines the Failed to Refunded event as the hold release. |
| 8 | Is the service fee refunded when a payment fails? | Yes. The held amount is the bill amount plus the fee, so the whole held amount returns to the wallet on failure. PayLink credits its fee income only when the payment completes. [Spec section 2.2 steps 5 and 7, section 2.5] | The brief holds the total (for example 352.50 EGP) and records fee income only at confirmation. |
| 9 | After an AquaCo refusal (hard case 3), is the final state Failed or Refunded? | Both, in sequence: SentToBiller to Failed on refusal, then Failed to Refunded when the hold is released. Failed is a short step, and Refunded is the final state. [Spec section 2.5] | The state table defines both transitions and the hold release triggers the second one. |
| 10 | What happens if TopUpNet accepts a payment but never sends the callback? | No period is given in the brief. Proposal: apply the Unknown rules after the timeout, re-query after 1, 5 and 15 minutes, then wait for the settlement file. The payment is never refunded automatically while Unknown. [Assumption] [Spec section 2.5, 2.6] | Section 2.5 allows Unknown to resolve by callback, retry or settlement file. How the timeout applies to an asynchronous biller is not stated, so confirm with the instructors. |
| 11 | Does TopUpNet send a unique callback ID? How are duplicates identified, and what if two callbacks conflict? | Identify a duplicate by payment reference plus result. The first valid callback wins. A later callback with a different result is ignored, logged and flagged for support. [Assumption] | The brief only covers the same "success" arriving twice (hard case 6). The mock contract may add an event ID. |
| 12 | What exact input fields does each biller need? Does TopUpNet need a bill inquiry? | Input fields are configuration data in the Biller Catalog, not code. The brief fixes only meter number (electricity) and phone number (mobile top-up). Other fields are defined with the mock contracts. For TopUpNet the customer enters the top-up amount directly. [Assumption] | FR-7 and FR-8 give examples only. The brief describes inquiry for ElectroCo, and NetCo has no live inquiry. |
| 13 | Do the 5 EGP minimum and 10,000 EGP maximum apply to the bill amount or to the total with fee? When are they checked? | Apply them to the bill amount and check them before the hold, so a rejected payment gets a clear reason. [Assumption] [Spec FR-18] | Section 2.6 says "single payment" without defining it. |
| 14 | When an Admin disables a biller or service, does it leave the customer catalog? What happens to payments in progress? | A disabled biller or service is hidden from customers and cannot start new payments. Payments already in progress finish their normal life cycle. The configuration is kept. [Assumption] [Spec FR-6] | The brief only says billers can be disabled. US-15 requires the configuration to stay stored. |
| 15 | Where is the mapping from AquaCo error codes to customer messages defined, and in which language are SMS messages written? | The mapping is part of the AquaCo adapter and its configuration. SMS texts use message templates in the Notifications module, in English for Phase 1, so Arabic can be added later as configuration. [Assumption] | The brief asks for a clear reason in the SMS (hard case 3) but names no language or mapping. |
| 16 | When a Completed payment refund is supported later, is the service fee refunded and is the agent commission reversed? | Undecided. Define the rule before refunds of Completed payments are built. Whatever is decided, the ledger uses new reversing entries and never edits posted entries. [Spec FR-5] [Design US-05] | The brief does not cover fee or commission treatment for refunds of Completed payments. |
