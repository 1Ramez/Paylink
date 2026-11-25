# PayLink – User Stories (Phase 1)

## Summary

| ID   | Story                          | FRs                                          |
| ---- | ------------------------------ | -------------------------------------------- |
| US-1 | Pay a bill                     | FR-7, FR-8, FR-9, FR-16, FR-17, FR-22, FR-23 |
| US-2 | Idempotency (no double charge) | FR-10                                        |
| US-3 | Payment life cycle             | FR-11                                        |
| US-4 | Hold and release funds         | FR-3, FR-5, FR-12, FR-25                     |
| US-5 | Unknown payments and retries   | FR-13, FR-14, FR-26                          |
| US-6 | Limits and velocity block      | FR-18, FR-19, FR-24                          |
| US-7 | Support search and block       | FR-20, FR-21, FR-25                          |

---

## US-1: Pay a bill

|              |                                              |
| ------------ | -------------------------------------------- |
| **FRs**      | FR-7, FR-8, FR-9, FR-16, FR-17, FR-22, FR-23 |
| **Priority** | Must (FR-17 and FR-23 are Should)            |

**As a** customer, **I want to** see the billers, look up my bill and pay it from my wallet, **so that** I can settle my bills without leaving home.

**Acceptance criteria**

- **AC-1.1 (FR-7)** — **Given** I open the biller list, **then** I see only active billers and the input fields each one requires (e.g. meter number for ElectroCo, phone number for TopUpNet).
- **AC-1.2 (FR-8)** — **Given** I choose ElectroCo and enter a valid meter number, **when** I run a bill inquiry, **then** I see the amount due (350.00 EGP), the fee (2.50 EGP) and the total (352.50 EGP) **before** I confirm.
- **AC-1.3 (FR-8)** — **Given** I enter an invalid meter number or the biller is unavailable, **when** I run the inquiry, **then** I see a clear error and no payment is created.
- **AC-1.4 (FR-16)** — **Given** the biller type, **then** the fee follows section 2.6:
  - electricity / water → fixed 2.50 EGP;
  - mobile top-up of 50 EGP → 1.5% = 0.75, so the minimum **1.00 EGP** applies; top-up of 200 EGP → 3.00 EGP;
  - internet bill of 200 EGP → 2 EGP; 201 EGP → 4 EGP;
  - during an active promotion for that biller → fee is 0; outside the promotion dates → normal fee.
- **AC-1.5 (FR-9)** — **Given** I confirm the payment and all checks pass, **when** the biller confirms, **then** the payment is Completed, my wallet is charged 352.50 EGP and PayLink fee income is credited 2.50 EGP.
- **AC-1.6 (FR-17)** — **Given** an agent pays on behalf of a customer, **when** the payment completes, **then** the agent's wallet is credited 40% of the fee (1.00 EGP for a 2.50 EGP fee). **Given** the payment does not complete, **then** no commission is credited.
- **AC-1.7 (FR-22)** — **Given** the payment completes **or** fails, **then** I get an SMS **and** a push notification with the payment reference and the result.
- **AC-1.8 (FR-22)** — **Given** AquaCo refuses with an error code, **then** the payment becomes Failed, the hold is released, and I get an SMS with a clear reason.
- **AC-1.9 (FR-23)** — **Given** the SMS provider is down when a payment completes, **then** the payment still completes; the SMS is retried 3 times and then marked undelivered.

---

## US-2: Idempotency (no double charge)

|              |       |
| ------------ | ----- |
| **FRs**      | FR-10 |
| **Priority** | Must  |

**As a** customer, **I want** a repeated payment request to be processed only once, **so that** I am never charged twice when the network is slow or I tap "Pay" twice.

**Acceptance criteria**

- **AC-2.1** — **Given** the app sends the same payment twice with the same idempotency key because the network was slow, **then** there is **one payment and one charge**, and the second request returns the result of the first.
- **AC-2.2** — **Given** the first request is still in progress, **when** a duplicate with the same key arrives, **then** no second hold, charge, ledger entry or biller call is made.
- **AC-2.3** — **Given** the first request finished (Completed, Failed, Rejected …), **when** the same key arrives later, **then** the stored original result is returned unchanged.
- **AC-2.4** — **Given** a request with a new key, **then** it is treated as a new payment.
- **AC-2.5** — **Given** a request has no idempotency key, **then** it is refused with a clear error.

---

## US-3: Payment life cycle

|              |       |
| ------------ | ----- |
| **FRs**      | FR-11 |
| **Priority** | Must  |

**As a** finance manager, **I want** every payment to follow only the allowed state transitions, **so that** money is never in an undefined or contradictory state.

**Acceptance criteria**

- **AC-3.1** — **Given** any payment, **then** it is always in exactly one state: Initiated, FundsHeld, SentToBiller, Unknown, Completed, Failed, Rejected or Refunded.
- **AC-3.2** — **Given** a payment, **then** only these 9 transitions are allowed:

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

- **AC-3.3** — **Given** any other transition (e.g. Completed → Refunded, FundsHeld → Completed, Unknown → Refunded), **when** the system tries it, **then** it is refused and logged.
- **AC-3.4** — **Given** a payment is Completed, Rejected or Refunded, **then** its state never changes again.
- **AC-3.5** — **Given** any state change, **then** it is stored with a timestamp so the full history can be shown later (see US-7).

---

## US-4: Hold and release funds

|              |                          |
| ------------ | ------------------------ |
| **FRs**      | FR-3, FR-5, FR-12, FR-25 |
| **Priority** | Must                     |

**As a** customer, **I want** my money to be held, not spent, until the biller confirms, **so that** I only lose money for payments that really went through.

**Acceptance criteria**

- **AC-4.1 (FR-12)** — **Given** checks pass, **when** the payment starts, **then** 352.50 EGP moves from my available balance to my held balance **before** the biller is called.
- **AC-4.2 (FR-3)** — **Given** a payment is held, **when** I view my wallet, **then** I see both the available and the held balance, and the hold in my transaction history.
- **AC-4.3** — **Given** the biller confirms, **then** the hold becomes a final charge and the fee is credited to PayLink income.
- **AC-4.4 (FR-12)** — **Given** the biller refuses, **then** the hold is released to my available balance and the payment becomes Refunded.
- **AC-4.5 (FR-5)** — **Given** any balance change (hold, charge, release, fee, commission, top-up), **then** a ledger entry is created, and balances are **computed from the ledger**, never edited directly.
- **AC-4.6 (FR-25)** — **Given** any money movement, **then** it is written to the audit log.
- **AC-4.7** — **Given** two payments from the same wallet arrive at the same moment and the balance covers only one, **then** one succeeds and the other is Rejected; the balance **never goes negative**.
- **AC-4.8** — **Given** any amount calculation, **then** exact decimal types are used; e.g. 350.00 + 2.50 = 352.50 exactly.

---

## US-5: Unknown payments and retries

|              |                        |
| ------------ | ---------------------- |
| **FRs**      | FR-13, FR-14, FR-26    |
| **Priority** | Must (FR-26 is Should) |

**As a** customer, **I want** the system to find out the real result when the biller does not answer, **so that** I am neither charged for a failed payment nor refunded for a successful one.

**Acceptance criteria**

- **AC-5.1 (FR-13)** — **Given** ElectroCo takes 12 seconds to answer (timeout is 10 s), **then** the payment becomes Unknown, I am told it is being processed, and the money **stays held**.
- **AC-5.2 (FR-13)** — **Given** a payment is Unknown, **then** the biller is re-queried **up to 3 times**, after 1, 5 and 15 minutes.
- **AC-5.3** — **Given** a re-query returns "paid", **then** the payment becomes Completed and no further re-queries are made.
- **AC-5.4** — **Given** a re-query returns "refused", **then** the payment becomes Failed, the hold is released and the payment becomes Refunded.
- **AC-5.5** — **Given** all 3 re-queries get no answer, **then** the payment stays Unknown and waits for reconciliation.
- **AC-5.6** — **Given** a payment is Unknown, **then** it is **never refunded automatically**; money is only returned once the system is sure the biller did not receive it.
- **AC-5.7 (FR-14)** — **Given** TopUpNet calls the callback twice with "success", **then** the payment completes **once**; the second callback is ignored and logged.
- **AC-5.8 (FR-26)** — **Given** the nightly settlement file arrives, **then** the system compares it with its own records and produces a daily reconciliation report; Unknown payments found in the file become Completed, and those not found become Failed.
- **AC-5.9 (FR-26)** — **Given** the settlement file lists a payment that PayLink has as Failed, **then** the difference is flagged in the reconciliation report for support to review (the state is not changed automatically).

---

## US-6: Limits and velocity block

|              |                                   |
| ------------ | --------------------------------- |
| **FRs**      | FR-18, FR-19, FR-24               |
| **Priority** | Must (FR-19 and FR-24 are Should) |

**As a** risk officer, **I want** every payment checked against limits, rapid-fire attempts and blocked accounts, **so that** stolen accounts and abuse are stopped early.

**Acceptance criteria**

- **AC-6.1 (FR-18)** — **Given** a payment below 5 EGP or above 10,000 EGP, **then** it is Rejected with a clear reason (e.g. "amount above single-payment limit of 10,000 EGP").
- **AC-6.2 (FR-18)** — **Given** a basic account has already paid 4,900 EGP today, **when** it tries a 200 EGP payment, **then** it is Rejected with the reason "daily limit of 5,000 EGP exceeded".
- **AC-6.3 (FR-18)** — **Given** a verified account, **then** its daily limit is 30,000 EGP; exactly 5,000 / 30,000 EGP in a day is still allowed.
- **AC-6.4 (FR-19)** — **Given** an account makes more than 5 payments within 60 seconds, **then** it is blocked for 10 minutes, and every payment during the block is Rejected with the reason "account temporarily blocked".
- **AC-6.5 (FR-19)** — **Given** the 10 minutes have passed, **then** the account can pay again without support action.
- **AC-6.6** — **Given** an account blocked by support (US-7), **then** its payments are Rejected until it is unblocked.
- **AC-6.7** — **Given** the checks, **then** they run as a **chain of rules** (single limit, daily limit, velocity, blocked account) so a new rule can be added without changing the others.
- **AC-6.8 (FR-24)** — **Given** an admin changes a limit value in configuration, **then** the new value applies **without redeploying**.

---

## US-7: Support search and block

|              |                        |
| ------------ | ---------------------- |
| **FRs**      | FR-20, FR-21, FR-25    |
| **Priority** | Must (FR-21 is Should) |

**As a** support employee, **I want to** find a payment by its reference, see its full history, and block or unblock an account, **so that** I can answer customer complaints and stop suspicious activity quickly.

**Acceptance criteria**

- **AC-7.1 (FR-20)** — **Given** a payment reference, **when** I search, **then** I see the payment's details (customer, biller, amount, fee, total, agent if any) and its current state.
- **AC-7.2 (FR-20)** — **Given** the search result, **then** I see the **full history**: every state change with timestamp, biller responses, retries, callbacks and notification status.
- **AC-7.3 (FR-20)** — **Given** a reference that does not exist, **then** I see "payment not found".
- **AC-7.4 (FR-21)** — **Given** a suspicious account, **when** I block it, **then** new payments from it are Rejected until I unblock it; payments already in progress are not cancelled.
- **AC-7.5 (FR-21)** — **Given** a blocked account, **when** I unblock it, **then** it can pay again immediately.
- **AC-7.6 (FR-25)** — **Given** I block or unblock an account, **then** the action is written to the audit log with my user ID, the time, the account and the reason.
- **AC-7.7** — **Given** the reconciliation report flags a difference, **then** I can open the payment from the report and review it.
