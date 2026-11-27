# PayLink Requirements Pack

The pack is split into separate files. This file holds the problem summary, the stakeholders and the priorities.

| File | Content |
|------|---------|
| `docs/user-stories.md` | 25 user stories (US-01 to US-25) with acceptance criteria in Given / When / Then form |
| `docs/non-functional-requirements.md` | 8 measurable non-functional requirements (NFR-01 to NFR-08) |
| `docs/questions-and-decisions.md` | Questions the AI asked, ambiguities found, and the decisions made |
| `docs/glossary.md` | Shared names for the diagrams and stories |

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

See `docs/user-stories.md`.

## 4. Non-functional requirements

See `docs/non-functional-requirements.md`.

## 5. Priorities

| Story | Title | Priority | FR links |
|-------|-------|----------|----------|
| US-01 | Customer registration | Must | FR-1 |
| US-02 | Upgrade the customer verification level | Should | FR-2, FR-25 |
| US-03 | View wallet balance and transaction history | Must | FR-3, FR-5 |
| US-04 | Top up the wallet | Must | FR-4, FR-5 |
| US-05 | Keep an accurate financial ledger | Must | FR-5, FR-12, FR-17, FR-25, FR-27 |
| US-06 | Apply service fees, promotions and agent commissions | Must (fee rules and promotions); Should (agent commission) | FR-16, FR-17 |
| US-07 | Manage configuration and audit financial and administrative actions | Should (configuration editing); Must (audit logging) | FR-24, FR-25 |
| US-08 | Pay a bill from the wallet | Must (FR-17: Should) | FR-9, FR-16, FR-17 |
| US-09 | No double charge for a repeated request | Must | FR-10 |
| US-10 | Payment follows only the allowed life cycle | Must | FR-11 |
| US-11 | Hold the money until the biller confirms | Must | FR-3, FR-5, FR-12, FR-25 |
| US-12 | Unknown payments and re-queries | Must | FR-13 |
| US-13 | Payment limits and velocity block | Must (FR-19 and FR-24: Should) | FR-18, FR-19, FR-24 |
| US-14 | Support searches payments and blocks accounts | Must (FR-21: Should) | FR-20, FR-21, FR-25 |
| US-15 | Admin manages billers and services | Must | FR-6 |
| US-16 | Customer views billers and required input fields | Must | FR-7 |
| US-17 | Customer performs a bill inquiry | Must | FR-8, FR-16 |
| US-18 | Integrate ElectroCo, AquaCo and TopUpNet | Must | FR-15 |
| US-19 | Handle TopUpNet asynchronous callbacks | Must | FR-14 |
| US-20 | Customer requests a refund with support approval | Could | FR-27 |
| US-21 | SMS and push message when a payment completes | Must | FR-22 |
| US-22 | SMS and push message when a payment fails | Must | FR-22 |
| US-23 | Notification retries and payment not affected by SMS outage | Should | FR-23 |
| US-24 | Daily reconciliation report from the settlement file | Should | FR-26 |
| US-25 | Admin daily totals | Could | FR-28 |

## 6. Questions and decisions

See `docs/questions-and-decisions.md`.
