# PayLink Requirements Pack

## 1. Problem summary (own words)

## 2. Stakeholders

## 3. User stories
Template (ID, FR link, priority):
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

## Open questions for the requirements pack

1. Who approves a verification upgrade, and what evidence is needed? The brief only says a customer can be upgraded (FR-2), so US-02 does not invent criteria.
2. Does top-up idempotency (US-04) extend FR-10 beyond payments? Confirm or drop the assumption.
3. Is ROUND_HALF_UP to two decimals acceptable as the rounding rule (US-06)?


**US-00 (FR-x, Must)**: As a <role>, I want <goal>, so that <benefit>.
- Given <context>, when <action>, then <outcome>.

## 4. Non-functional requirements (measurable, 6+)
| ID | Quality | Requirement with number | How it is measured | Owner |
|----|---------|-------------------------|--------------------|-------|
| NFR-01 | Correctness | Zero double charges and zero negative wallet balances in the concurrency and duplicate tests. [Spec section 3.3] Hard case 1 passes: the same payment sent twice creates 1 payment and 1 charge, and the second request returns the first result. Hard case 4 passes: two payments racing for a balance that covers only one give 1 success and 1 Rejected. [Spec section 2.7] Supporting rules: 0 unbalanced ledger transactions (total debits equal total credits), and a repeated idempotency key with the same payload returns the original result with 0 new money movements. [Design] | Verified in Phase 2 with Pytest. Unit tests cover ledger balancing and the payment state rules. PostgreSQL integration tests cover wallet locking. Concurrency test [Proposed]: 50 simultaneous payments against a wallet that covers exactly 10; expect 10 completed, 40 rejected, and available balance never below 0.00 EGP. Duplicate test [Proposed]: the same idempotency key sent 20 times at once; expect 1 payment and 1 hold. After each run, a ledger query returns 0 unbalanced transactions. | Member 1 |
| NFR-02 | Auditability | 100% of money movements have an audit record with who, when and why: 0 ledger transactions without an audit record and 0 audit records without a reason. [Spec section 3.3] 100% of admin actions (for example fee, limit, biller and promotion changes) also have an audit record. [Spec FR-25] If writing the audit record fails, the whole operation is rolled back, so no money movement or admin action succeeds without its record. Audit records are append-only through the application. [Design] | Verified in Phase 2 with Pytest integration tests. Each money operation (top-up, hold, capture, release, commission credit, reversal) and each admin action is run, then the test asserts the expected audit record with actor, timestamp and a non-empty reason. A coverage query returns 0 ledger transactions with no audit link. A test with a failing audit writer asserts the operation is rolled back. Tests that try to update or delete an audit record must fail. | Member 1 |

**Related requirements:**
NFR-01: FR-5, FR-9, FR-10, FR-12; hard cases 1 and 4 (section 2.7).
NFR-02: FR-5, FR-24, FR-25.

**Open questions:**
1. The brief gives no NFR numbering, so confirm the IDs with Member 3, who assembles the requirements pack, to avoid clashing with other members' NFR IDs.
2. The concurrency and duplicate test sizes (50 and 20) are proposals; confirm or change them.

## 5. Priorities
Must / Should / Could for each story.

## 6. Questions asked by the AI and ambiguities found, with decisions
| # | Question or ambiguity | Decision | Reason |
|---|------------------------|----------|--------|
