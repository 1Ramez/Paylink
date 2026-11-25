# User stories

Stories are grouped by module. Each module owner adds a section below with their own stories, keeping the IDs unique. Acceptance criteria use Given / When / Then.

Payment states used: Initiated, FundsHeld, SentToBiller, Completed, Rejected, Failed, Unknown, Refunded.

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
