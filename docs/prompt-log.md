# Prompt log

Rules:

- Log every AI prompt that shapes something we commit (requirements, diagrams, code, tests, pipeline, ADRs).
- Be honest. Rejected or fixed answers earn marks when the reason is explained.
- Phase 1 needs 5+ entries, including 2+ where the first AI answer was wrong and the prompt was improved.
- Add rows only to your own member section to avoid merge conflicts. Long prompts go in the "Full prompts" part of your section, referenced by ID.
- Verdicts: accepted, fixed, or rejected, always with the reason.

## Member 1

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M1-01 | 2026-11-24 | Member 1 | Design (domain class diagram) | Claude Code, claude-sonnet-5-5 (configured)* | Structured prompt: senior-architect role, stack, Clean Architecture, DDD and SOLID constraints, agreed decisions (User hierarchy, Wallet, double-entry ledger, State pattern) and 8 tasks. Analyse first and wait for approval before the Mermaid file; it ends with "use lucid and make a new file on it" (abridged, full text below). | Analysis only, no diagram: class table with responsibilities, attributes and methods, multiplicities, how Wallet posts to the ledger (top-up, hold, capture, commission, release), 5 repository ports, SOLID mapping and 9 ambiguities. | Fixed: the core was kept (abstract User with Customer and Agent, ledger-derived Wallet with available and held accounts, State pattern, a small set of repository ports). Parts were corrected later: no Service concept (M1-04), no audit design although FR-25 is Must (M1-05), the refund request record never reached the files (M1-06). |
| M1-02 | 2026-11-24 | Member 1 | Design (class.mmd, first version) | Claude Code, claude-sonnet-5-5 (configured)* | approve (reply to the analysis in M1-01, which also asked for a Lucid file) | Wrote the first class.mmd (all classes, the 8 PaymentState classes, FeeRule with Fixed, Percentage and Tiered strategies, repository ports). Two Lucid Mermaid imports (full and simplified syntax) failed with HTTP 500, so no Lucid document was created; the AI reported this and suggested importing the file manually. | Fixed: usable as a first draft but replaced by later revisions because Payment pointed to Biller (M1-04). The Lucid part produced nothing (tool error, not a design error); no Lucid file exists yet. |
| M1-03 | 2026-11-24 | Member 1 | Design (class and ER diagrams) | Claude Code, claude-sonnet-5-5 (configured)* | Revised-design prompt "Revised Domain Class Diagram and ER Design": role, context, stack, architecture rules, confirmed decisions A to H (Service, versioned FeeRule, Promotion, AgentCommission, audit logging), business rules, Parts A to F, and "do not blindly accept previous AI suggestions" (abridged, full text below). | Rewrote class.mmd and wrote er.mmd (15 tables): Service and ServiceInputField, FeeStrategy with versioned FeeRule, Promotion, FeeCalculator, AgentCommission, AuditLog port, UnitOfWork, BillerGateway adapters. Also gave a table of corrections to the first design, SOLID and integrity notes and 10 open questions. Mermaid parser check: class.mmd passed, er.mmd failed. | Fixed: the first er.mmd did not parse because it contained empty %% comment lines, which Mermaid's ER parser rejects; they were replaced with non-empty comments, both files re-checked and then delivered. Content problems in this answer were found later in review: M1-05 and M1-06. |
| M1-04 | 2026-11-24 | Member 1 | Design (Payment, Biller and Service) | Claude Code, claude-sonnet-5-5 (configured)* | Original task: M1-01, which did not mention Billers or Services but required consistency with the brief. Improved prompt: M1-03 sections C and D (excerpt below): "Payment should reference a Service rather than duplicating Biller information"; one Biller provides many Services; Service holds required input fields and minimum and maximum amounts; no protocol logic in Biller. | Initial answer (M1-01, M1-02): Payment many-to-one Biller; Biller held required_fields, min and max amounts and the active flag, and owned the fee rules. After the improved prompt (M1-03): Biller 1 to many Service (composition); Service owns min and max and its ServiceInputField list; Payment references Service; fee rules belong to a Service; BillerGateway interface with one adapter per biller. | Fixed: the first answer had no Service concept although the brief lists billers and services separately (section 3.1, FR-6, FR-7), so one biller with several services, or per-service limits and fields, could not be modelled. Final decision: Payment references Service, kept in revision 2 of class.mmd and er.mmd (service and service_input_field tables). |
| M1-05 | 2026-11-24 | Member 1 | Design (audit logging and staff identity) | Claude Code, claude-sonnet-5-5 (configured)* | Original task: M1-03 decision H (audit logging mandatory, FR-25; Auditability target: 100% of money movements with who, when and why). Improved prompt: architecture-review prompt, sections 3 and 4 (full text below): AuditLogger port, DatabaseAuditLogger in Infrastructure, AuditEntry with actor, timestamp, reason, action type and resource; no overly restrictive one-to-one link with ledger transactions; separate StaffAccount; no polymorphic foreign keys. | Initial answers: M1-01 had no audit design at all. M1-03 added an AuditLog port and an audit_log table with a UNIQUE ledger_transaction_id (one audit row per ledger transaction), a free uuid actor_id with no foreign key ("staff are not users") and no staff identity. After the improved prompt (revision 2): AuditLogger and DatabaseAuditLogger, AuditEntry with ActorRef (CUSTOMER, AGENT, STAFF, SYSTEM), StaffAccount, audit_log with separate nullable actor_user_id and actor_staff_id foreign keys, many-to-many audit_log_ledger_link, and AuditFailure rolling back the UnitOfWork so money and admin actions cannot succeed without an audit record. | Fixed: M1-01 left out FR-25 (Must) and the auditability target; M1-03 tied each audit record to at most one ledger transaction, which the review judged too restrictive (one record could not cover several postings), and its actor column could not be checked by the database. Final decision: the revision 2 design. Revision 2 was written on 2026-11-24 but had not been syntax-checked or rendered when this entry was written. |
| M1-06 | 2026-11-24 | Member 1 | Design (refund, idempotency, commission, promotion) | Claude Code, claude-sonnet-5-5 (configured)* | Same review prompt as M1-05, sections 1, 5, 7 and 8 (excerpt below): completed-payment refunds as a separate Refund entity with the Payment staying Completed; idempotency scoped to the payer with a canonical request hash; preserve CommissionStatus PENDING, PAID, CANCELLED; do not invent a global promotion-overlap restriction. | Earlier answers (M1-01, M1-03): completed-payment refund only as a REVERSAL transaction type with no Refund entity; payment.idempotency_key unique across all accounts and no request hash; CommissionStatus CREDITED and REVERSED; an open question suggesting only one biller may be promoted at a time. Revision 2: Refund aggregate (REQUESTED, APPROVED, REJECTED) with a refund table and an approve-refund use case that posts reversal transactions while the Payment stays Completed; UNIQUE (initiator_id, idempotency_key) plus request_hash; PENDING, PAID, CANCELLED; no overlap rule. | Fixed: M1-01 proposed a refund request record but the files dropped it; a global idempotency key lets one account's key collide with another's and cannot detect a changed payload; the AI replaced the already approved commission statuses without being asked; the overlap rule was an invented business rule (the brief, section 2.6, only says one chosen biller and configurable dates). Final decision: revision 2, not yet validated when this entry was written. |

## Member 2

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|

## Member 3

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M3-01 | 2026-11-25 | Member 3 | Design (seq-refund.puml) | Claude Sonnet 5.5 | Structured prompt (role, context, modules, exact states, constraints, output format) asking for a PlantUML sequence diagram for "refund a failed payment" (AquaCo refusal, hold release, ledger entry, SMS, audit log, and `Unknown` branch). Full text: M3-01 below. | PlantUML sequence diagram covering `FundsHeld -> SentToBiller -> Failed -> Refunded`, hold release and ledger entry in `Accounts and Wallet`, audit log write, customer SMS, an `alt` branch keeping `Unknown` unrefunded, and a 3-line explanation. | Fixed: the first version missed the explicit `FundsHeld -> SentToBiller` transition before AquaCo responded; added `Set payment state to SentToBiller` so every transition matches Section 2.5 of the brief. |
| M3-02 | 2026-11-25 | Member 3 | Requirements (summary, stakeholders, ambiguities) | Claude Sonnet 5.5 | Structured prompt asking for a <=150-word problem summary, stakeholder table (needs and fears), and ambiguities/decisions table covering 5 teammate questions plus FR-27 vs. state table, refund approvals, fee/commission reversals, and missing TopUpNet callbacks. Full text: M3-02 below. | Plain-language problem summary, a 6-row stakeholder table, and a 10-row ambiguities and decisions table marking assumptions beyond the brief with `[Assumption]`. | Accepted: covered all 10 required questions, stayed within the word limit, cleanly separated FR-27 completed-payment refunds from failed-payment hold releases, and flagged assumptions accurately. |
| M3-03 | 2026-11-25 | Member 3 | Requirements (US-15 to US-20, NFR-05, NFR-06) | Claude Sonnet 5.5 | Structured prompt asking for 6 testable user stories (`US-15` to `US-20` covering FR-6, FR-7, FR-8, FR-15, FR-14, FR-27), 2 measurable NFRs (`NFR-05` resilience and `NFR-06` modifiability), and an ambiguities list matching the team template. Full text: M3-03 below. | Six Given/When/Then user stories (`US-15` to `US-20`) with priority and FR tags, a measurable NFR table for `NFR-05` and `NFR-06`, and a numbered list of remaining ambiguities. | Fixed: tightened acceptance criteria wording to match exact state names (`SentToBiller`, `Failed`, `Refunded`) and verified `[Assumption]` tags on numbers not specified in the brief before merging into `requirements.md`. |

## Member 4

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M4-01 | 2026-11-24 | Member 4 | DevOps (repo foundation) | Claude Sonnet 5.5 | Structured prompt (role, context, constraints, output format) asking for the repo folder and file structure as a zip, click-by-click steps to protect `main`, and whether to protect before or after the first push. Full text: M4-01 below. | A zip with the repo skeleton (8 empty module packages, docs with glossary, requirements template and 6 PlantUML stubs, PR template, README, .gitignore, .env.example), a tree view, numbered first-push and branch-protection steps, plan limitations for private repos (flagged as uncertain), and a verification checklist. | Accepted: the structure matched what was asked, it contained no Dockerfile, compose file, CI or app code as the constraints required, and it answered the push-before-protection question (push first, because protection blocks the first commit). |
| M4-02 | 2026-11-25 | Member 4 | DevOps (runnable app and containers) | Claude Sonnet 5.5 | Structured prompt asking for the minimum runnable app and containers: FastAPI `/health`, `config.py`, one pytest test, requirements files, `pyproject.toml`, Dockerfile, `docker-compose.yml` (app + postgres:16 with healthcheck), `.dockerignore`, plus verification commands. Full text: M4-02 below. | Nine files, each in its own code block, plus commands to verify (`docker compose up --build`, a curl to `/health`, `pip install` and `pytest`). It used compatible version ranges and noted that image tags are floating. | Accepted: the file contents were used unchanged; `ruff check .` and `pytest` (1 passed) ran clean on my machine and the stack started. The verification commands needed Windows fixes: `source .venv/bin/activate` does not work in Command Prompt (use `.venv\Scripts\activate`), the curl must use `localhost` not `0.0.0.0`, and Docker Desktop must be running first. |
| M4-03 | 2026-11-25 | Member 4 | DevOps (CI pipeline) | Claude Sonnet 5.5 | Structured prompt asking for `.github/workflows/ci.yml` with one job named exactly `build-test` (checkout, Python 3.12 with pip cache, install, `ruff check .`, pytest with coverage, `docker build`), under 40 lines, plus where to see runs, what to do on failure, and a note on a 70% coverage threshold. Full text: M4-03 below. | A 22-line workflow with a comment per step, pinned `actions/checkout@v4` and `actions/setup-python@v5`, where to see runs, a failure table, and how to add `--cov-fail-under=70` later (not implemented). It said it was unsure whether those action versions are the newest majors. | Accepted: the file was used unchanged; the first run on `feat/ci` passed green in 37 seconds and the job is named `build-test`, so it can be required on `main`. The uncertain action versions worked, and I can bump them later if newer majors exist. |
| M4-04 | 2026-11-25 | Member 4 | Requirements (user stories and NFRs) | Claude Sonnet 5.5 | Structured prompt (business-analyst role): write exactly 5 user stories (US-21 to US-25) for FR-22, FR-23, FR-26 and FR-28 with Given/When/Then acceptance criteria, plus 2 measurable NFRs (testability with 70% line coverage, deployability with `docker compose up`), and list ambiguities instead of guessing. The output format asked for the stories, then an NFR table, then the ambiguities. Full text: M4-04 below. | One markdown document with 5 stories (US-21 to US-25, 2 to 3 criteria each, using the exact payment state names), an NFR table (70% line coverage on `src/paylink/modules/` measured with pytest-cov in CI; stack healthy within 5 minutes on a first run and 60 seconds on a re-run, measured with `docker compose up -d --build --wait`), and 7 ambiguities. | Fixed: the answer followed my prompt's output format, but I needed the stories and the NFRs as separate files so teammates can add their own sections without merge conflicts, and my prompt did not ask for that. I improved the prompt by adding the file split (see M4-05). The deployability limits (5 minutes and 60 seconds) were the AI's proposal and still have to be replaced with times I measure. |
| M4-05 | 2026-11-25 | Member 4 | Requirements (file structure) | Claude Sonnet 5.5 | Follow-up prompts: "can you give me the stories and nfr as seperated markdowns", then "make them as the main file not member4 file, and tell me where to place them in the folders structure". | The content was split into two team-wide files without member names: `docs/user-stories.md` (stories under the module heading "Notifications, reconciliation and admin totals", plus ambiguities 1 to 6) and `docs/non-functional-requirements.md` (the NFR table plus notes). The NFR IDs were changed to `NFR-TEST-01` and `NFR-DEPLOY-01` so they cannot clash with teammates' IDs. | Accepted: the stories, acceptance criteria and NFR numbers are unchanged from M4-04; only the file structure and IDs changed, and both files go in `docs/` next to `requirements.md`. |


## Full prompts (Member 1)

<details>
<summary>M1-01: Domain Class Diagram and SOLID analysis (initial prompt)</summary>

```text
PayLink – Domain Class Diagram (Initial Design)
Act as a senior software architect specializing in financial systems, Clean Architecture, Domain-Driven Design, and SOLID principles.
We are designing the Domain Class Diagram for PayLink, a bill payment and digital wallet backend.
Technology Stack

* Python
* FastAPI
* PostgreSQL
* Pytest

Architectural Requirements
The design must follow:

* Clean Architecture.
* All five SOLID principles.
* Dependency Inversion Principle.
* Dependency Injection.
* Repository interfaces separated from their concrete implementations.
* Domain logic independent of FastAPI, PostgreSQL, and infrastructure concerns.

Do not create unnecessary abstractions or repositories for every class. Introduce them only when justified.
Agreed Domain Decisions
1. User Hierarchy

* User is an abstract base class.
* Customer and Agent inherit from User.
* Every User owns exactly one Wallet.
* Every Wallet belongs to exactly one User.

2. Wallet
Wallet is responsible for wallet-related domain operations, not database access.
It manages:

* Available funds.
* Held funds.

Operations:

* holdFunds(amount)
* releaseFunds(amount)
* captureHeldFunds(amount)
* getBalance()

The ledger, not independently mutable wallet balance fields, is the single source of truth.
3. Double-Entry Ledger
We decided to use double-entry accounting.
Introduce these domain concepts:

* LedgerTransaction: represents a complete financial transaction.
* LedgerEntry: represents an individual debit or credit posting.
* LedgerAccount: represents an account affected by ledger postings.

Rules:

* Every posted financial transaction must balance.
* Total debits must equal total credits.
* Posted entries must not be edited or deleted.
* Corrections must use reversal transactions.
* All monetary calculations must use Decimal, never float.
* Wallet balances must be derived from ledger postings.

4. Payment State Pattern
Payment uses the State Design Pattern.
PaymentState is an abstract interface/base class.
Each concrete payment state must be represented separately.
Only valid transitions are allowed.
Do not invent or change the project's required payment states or transitions.
Tasks

1. Propose the domain classes and their responsibilities.
2. Propose attributes and domain methods.
3. Define associations, inheritance, composition, and multiplicities.
4. Explain how Wallet interacts with the double-entry ledger.
5. Identify the necessary repository interfaces and explain why they are needed.
6. Explain how the design satisfies SOLID.
7. Identify ambiguities or conflicting decisions before implementing them.
8. Provide a Mermaid class diagram source file.

Strict Constraints

* Do not implement the FastAPI application yet.
* Do not generate database tables or migrations yet.
* Do not invent business requirements.
* Distinguish explicit project requirements from architectural recommendations.
* Avoid unnecessary classes and overengineering.
* Preserve consistency with the original PayLink project specification.

First analyze the design and present your recommendations.
Wait for approval before producing the final Mermaid diagram.
use lucid and make a new file on it
```

</details>

<details>
<summary>M1-03: Revised Domain Class Diagram and ER Design (full prompt)</summary>

```text
# PayLink – Revised Domain Class Diagram and ER Design

## 1. Your Role

Act as a Senior Software Architect specializing in:

- Clean Architecture
- Domain-Driven Design (DDD)
- SOLID Principles
- Financial and Wallet Systems
- UML and Database Design
- Python, FastAPI, PostgreSQL, and Pytest

Your task is to design and refine the PayLink domain model and ER diagram based on the project specification and the decisions listed below.

Do not blindly accept previous AI suggestions. Critically evaluate them and correct architectural mistakes.

## 2. Project Context

PayLink is an Egyptian bill-payment and digital wallet backend.

Customers can pay utility bills using their wallets. Agents can perform payments on behalf of customers and earn commissions.

The system supports:
- Customer accounts and verification levels.
- Agent accounts.
- Wallets with available and held balances.
- Financial ledger.
- Billers and services.
- Payment processing.
- Configurable fees and promotions.
- Agent commissions.
- Administrative configuration.
- Audit logging.

## 3. Technology Stack

- Backend: Python with FastAPI.
- Database: PostgreSQL.
- Testing: Pytest.
- Monetary calculations: Decimal, never float.
- Diagram format: Mermaid source files.

## 4. Architecture Requirements

The architecture must follow:

- Clean Architecture.
- All five SOLID principles.
- Dependency Inversion Principle.
- Dependency Injection.
- Separation of Domain, Application, Infrastructure, and Presentation layers.
- Repository interfaces must be independent of their implementations.
- Domain classes must not depend on FastAPI, SQLAlchemy, PostgreSQL, or external APIs.

Use a modular monolith architecture.

Avoid unnecessary abstractions, excessive inheritance, and overengineering.

## 5. Confirmed Domain Decisions

### A. User and Wallet

- User is an abstract base class.
- Customer and Agent inherit from User.
- Every User owns exactly one Wallet.
- Every Wallet belongs to exactly one User.
- Wallet supports available and held balances.
- Wallet balances must be derived from ledger records, not independently overwritten.

### B. Ledger

The Ledger is the single source of truth for financial movements.

We selected a Double-Entry Ledger architecture as an architectural enhancement.

Introduce:

1. LedgerTransaction: represents a complete financial transaction.
2. LedgerEntry: represents an individual debit or credit posting.
3. LedgerAccount: represents the financial account affected by a posting.

Rules:
- Each posted transaction must have balanced debit and credit totals.
- Total debits must equal total credits.
- Posted entries are immutable.
- Corrections use reversal transactions.
- Use Decimal for all monetary calculations.
- Every wallet balance change must be represented in the ledger.

Do not assume that Double-Entry is an explicit project requirement. Identify it as an architectural decision.

### C. Payment

Payment represents a bill payment.

It must include:
- Unique payment reference.
- Idempotency key.
- Amount.
- Service fee.
- Total amount.
- Creation timestamp.
- Current payment state.

Payment must follow the exact lifecycle in Section 2.5 of the original specification.

Use the State Design Pattern, but do not invent additional states or transitions.

Payment should reference a Service rather than duplicating Biller information.

### D. Biller and Service

- One Biller can provide multiple Services.
- Each Service belongs to exactly one Biller.
- Each Payment references one Service.
- Service contains required input fields and minimum/maximum payment amounts.
- Biller must not contain HTTP, SOAP, CSV, or protocol-specific integration logic.

Use a BillerGateway abstraction in the Application/Integration boundary, with separate adapters for each biller.

Adding a new biller must not require modifying existing business modules.

### E. FeeRule

FeeRule represents configurable fee calculation rules.

Implement the Strategy Design Pattern for fee calculation.

The required business rules are:

- Electricity and Water: fixed 2.50 EGP.
- Mobile Top-up: 1.5% of the amount, minimum 1 EGP.
- Internet: 2 EGP up to 200 EGP, 4 EGP above 200 EGP.
- Promotion: zero service fee for one selected biller during a configurable start and end period.
- Agent commission: 40% of the service fee, credited to the agent wallet when payment completes.

All values must be configurable, not hardcoded.

Use versioning for fee rules so changes never alter historical payment calculations.

A Payment must preserve the actual fee charged and the applied fee-rule version.

### F. Promotion

Promotion is a separate domain concept.

It must represent:
- Selected Biller.
- Start date.
- End date.
- Active status.

It must not introduce business rules beyond the original specification.

### G. AgentCommission

AgentCommission is a separate domain concept.

It represents the commission earned by an agent for a completed payment.

It must preserve:
- Agent reference.
- Payment reference.
- Commission amount.
- Commission rate.
- Commission status.
- Relevant timestamps.

Commission is calculated at 40% of the service fee and credited to the agent's wallet when the payment completes.

The commission must be recorded through ledger movements, never by directly changing wallet balances.

### H. Audit Logging

Audit logging is mandatory under FR-25.

Every money movement and every administrative action must produce an audit record.

The auditability target is 100% of money movements recorded with:
- Who performed the action.
- When it happened.
- Why it happened.

Architectural decision:

- Audit logging is a separate cross-cutting infrastructure capability, not a financial domain entity.
- Define an appropriate application-facing abstraction/port.
- Implement it in Infrastructure.
- Application use cases must ensure the required audit records are created.
- Audit failures must not be silently ignored for financial or administrative operations.
- Audit records should be append-only through normal application operations.

Do not require old/new values unless justified by a specific requirement.

## 6. Important Project Business Rules

Use the original PayLink specification as the source of truth.

Include:
- Basic daily payment limit: 5,000 EGP.
- Verified daily payment limit: 30,000 EGP.
- Minimum single payment: 5 EGP.
- Maximum single payment: 10,000 EGP.
- Velocity rule: more than 5 payments in 60 seconds blocks an account for 10 minutes.
- Live biller timeout: 10 seconds.
- Unknown payment retries after 1, 5, and 15 minutes, up to three retries.
- Exact payment state transitions from Section 2.5.
- No automatic refund while payment is Unknown.

Put configurable business values in configuration rather than hardcoding them.

## 7. Payment State Lifecycle

Use only these states:

- Initiated
- FundsHeld
- SentToBiller
- Completed
- Failed
- Rejected
- Unknown
- Refunded

Use exactly the transitions from Section 2.5:

- Initiated -> FundsHeld
- Initiated -> Rejected
- FundsHeld -> SentToBiller
- SentToBiller -> Completed
- SentToBiller -> Failed
- SentToBiller -> Unknown
- Unknown -> Completed
- Unknown -> Failed
- Failed -> Refunded

Completed, Rejected, and Refunded are final states.

Unknown must never be refunded automatically.

## 8. Required Design Deliverables

### Part A: Domain Class Diagram

Produce `design/class.mmd`.

Include:
- Required classes.
- Attributes and important domain methods.
- Abstract classes and interfaces.
- Inheritance.
- Associations.
- Multiplicities.
- Composition where justified.
- Design patterns and their responsibilities.

Distinguish required classes from architectural recommendations.

### Part B: ER Diagram

Produce `design/er.mmd`.

Include the necessary persistence entities, primary keys, foreign keys, unique constraints, and important relationships.

Ensure consistency with the class diagram.

Do not create a database table for every domain class automatically.

The ER design must support PostgreSQL and preserve financial correctness.

### Part C: SOLID Analysis

Explain how each SOLID principle is satisfied.

Give concrete examples from the proposed classes.

### Part D: Repository and Application Interfaces

Identify required repository interfaces and application services.

Do not put persistence or HTTP logic inside domain entities.

### Part E: Auditability and Financial Integrity

Explain how the system guarantees:
- No double charging.
- No negative wallet balances.
- Balanced ledger transactions.
- Immutable posted financial records.
- 100% audit records for money movements.
- Correct handling of concurrent wallet operations.

### Part F: Design Review

Review the earlier AI design critically.

Identify:
- Missing requirements.
- Incorrect assumptions.
- Unnecessary abstractions.
- Violations of SOLID.
- Conflicts with the original project specification.

Provide a correction table with the original suggestion, the problem, and the final decision.

## 9. Strict Constraints

- The original PayLink PDF is the authoritative source for business requirements.
- The Work Breakdown PDF defines Member 1 responsibilities.
- Do not invent business rules.
- Do not silently change confirmed design decisions.
- Clearly label architectural recommendations versus explicit requirements.
- Preserve exact monetary values and payment transitions.
- Avoid implementing the application or database migrations at this stage.
- Do not generate unrelated diagrams owned by other team members.
- Keep the class diagram and ER diagram consistent.

## 10. Output Process

Work in this order:

1. Analyze the two project PDFs.
2. Review the previous AI-generated prompt and design decisions.
3. Identify contradictions and missing requirements.
4. Present the corrected architecture and explain important decisions.
5. Generate the Mermaid domain class diagram.
6. Generate the Mermaid ER diagram.
7. Provide a SOLID compliance review.
8. Provide a list of unresolved ambiguities, if any.

Do not claim the design is correct without checking it against the project specification.

The final result must be understandable, implementable, testable with Pytest, and suitable for a FastAPI/PostgreSQL backend.

Wait for approval before generating implementation code.
```

</details>

<details>
<summary>M1-04: Improved prompt, excerpt (sections C and D of the M1-03 prompt)</summary>

```text
### C. Payment

Payment represents a bill payment.

It must include:
- Unique payment reference.
- Idempotency key.
- Amount.
- Service fee.
- Total amount.
- Creation timestamp.
- Current payment state.

Payment must follow the exact lifecycle in Section 2.5 of the original specification.

Use the State Design Pattern, but do not invent additional states or transitions.

Payment should reference a Service rather than duplicating Biller information.

### D. Biller and Service

- One Biller can provide multiple Services.
- Each Service belongs to exactly one Biller.
- Each Payment references one Service.
- Service contains required input fields and minimum/maximum payment amounts.
- Biller must not contain HTTP, SOAP, CSV, or protocol-specific integration logic.

Use a BillerGateway abstraction in the Application/Integration boundary, with separate adapters for each biller.

Adding a new biller must not require modifying existing business modules.
```

</details>

<details>
<summary>M1-05: Architecture Review and Required Revisions (full prompt)</summary>

```text
# PayLink – Architecture Review and Required Revisions

You have already created:
- class.mmd
- er.mmd

Do not recreate the design from scratch. Revise the existing files based on the following decisions.

## 1. Payment and Refund
- Preserve the exact Section 2.5 Payment state machine.
- Failed → Refunded remains the specified transition.
- Completed, Rejected and Refunded remain final Payment states.
- FR-27 allows refunds of completed payments with support approval.
- Model completed-payment refunds as a separate Refund domain entity/process.
- A completed Payment must remain Completed; an approved refund creates appropriate reversal ledger transactions.
- Do not introduce an illegal Completed → Refunded Payment transition.

## 2. Wallet and Ledger
- Wallet must not directly access PostgreSQL or perform database queries.
- Keep LedgerBalanceReader as a read abstraction.
- Keep LedgerTransaction responsible for balanced postings.
- Application Use Cases coordinate wallet operations, ledger posting and UnitOfWork.
- Ensure atomicity for financial operations.
- Preserve available and held wallet accounts.
- Maintain the Ledger as the single source of truth.

## 3. Audit Logging
- Keep Audit Logging outside the financial Domain.
- Define an AuditLogger application-facing port.
- Implement DatabaseAuditLogger in Infrastructure.
- AuditEntry must support:
  - actor
  - timestamp
  - reason
  - action type
  - relevant resource/reference
- Support auditing financial movements and administrative actions.
- Do not enforce an overly restrictive one-to-one relationship between all audit records and ledger transactions.
- Ensure financial and administrative actions cannot silently succeed without their required audit records.

## 4. Staff Identity
- Introduce StaffAccount as a separate identity concept for Admin and Support.
- Do not make StaffAccount inherit from Customer/Agent User unless justified.
- Support role-based authorization.
- Ensure audit records can identify Customer, Agent, Staff and System actors.
- Avoid invalid polymorphic foreign-key relationships in the ER diagram.

## 5. Idempotency
- Scope idempotency keys to the authenticated payer/account.
- Store a canonical request hash.
- Same key + same payload: return the original result.
- Same key + different payload: return a conflict error.
- Enforce the required uniqueness at database level.

## 6. Monetary Precision
- Use Decimal throughout.
- The specification requires exact decimal arithmetic but does not specify a rounding mode.
- Document ROUND_HALF_UP to two decimal places as an architectural assumption, not an explicit project requirement.
- Never create zero-value ledger entries.
- Do not create a zero-value commission posting when the service fee is zero.

## 7. Agent Commission
Preserve the previously approved CommissionStatus:
- PENDING
- PAID
- CANCELLED

Do not silently replace these with CREDITED and REVERSED.

The commission remains 40% of the actual service fee and is credited to the agent wallet on payment completion.

Any approved financial reversal must use new ledger transactions, not modifications of posted entries.

## 8. Promotions and Fee Configuration
- Keep Promotion separate from FeeRule.
- Preserve FeeRule versioning.
- A Payment must retain its applied fee-rule version and actual fee.
- Admin must be able to edit fee and limit configuration without redeployment.
- Configuration changes must be auditable.
- Do not invent a global promotion-overlap restriction.

## 9. Balance Performance
- Ledger remains the source of truth.
- Any cached balance or snapshot must be rebuildable from ledger entries.
- Do not introduce independently authoritative wallet balance columns.
- Explain how concurrency is handled without negative balances.

## 10. ER Diagram
- Maintain consistency with the revised domain model.
- Do not add tables merely to reach an arbitrary table count.
- Do not claim that a minimum of 10 tables is required unless you can cite the actual project requirement.
- Include appropriate constraints, unique indexes, foreign keys and financial integrity rules.
- Clearly distinguish Member 1 tables from other members' modules.
- Keep the final ER ready for merging with the team's remaining table lists.

## 11. Deliverables and Validation

Revise:
- /docs/design/class.mmd
- /docs/design/er.mmd

Then:
1. Validate both Mermaid files syntactically.
2. Render both diagrams visually.
3. Inspect the rendered diagrams for readability and relationship clarity.
4. Verify class/ER consistency.
5. Verify all Payment transitions against Section 2.5.
6. Verify all business rules against Sections 2.6 and 3.2.
7. Provide a change log showing every important modification.
8. List any remaining genuine ambiguities.

Return the complete contents of both revised Mermaid files, not just a summary.

Do not start implementation code.
```

</details>

<details>
<summary>M1-06: Improved prompt, excerpt (sections 1, 5, 7 and 8 of the M1-05 prompt)</summary>

```text
## 1. Payment and Refund
- Preserve the exact Section 2.5 Payment state machine.
- Failed → Refunded remains the specified transition.
- Completed, Rejected and Refunded remain final Payment states.
- FR-27 allows refunds of completed payments with support approval.
- Model completed-payment refunds as a separate Refund domain entity/process.
- A completed Payment must remain Completed; an approved refund creates appropriate reversal ledger transactions.
- Do not introduce an illegal Completed → Refunded Payment transition.

## 5. Idempotency
- Scope idempotency keys to the authenticated payer/account.
- Store a canonical request hash.
- Same key + same payload: return the original result.
- Same key + different payload: return a conflict error.
- Enforce the required uniqueness at database level.

## 7. Agent Commission
Preserve the previously approved CommissionStatus:
- PENDING
- PAID
- CANCELLED

Do not silently replace these with CREDITED and REVERSED.

The commission remains 40% of the actual service fee and is credited to the agent wallet on payment completion.

Any approved financial reversal must use new ledger transactions, not modifications of posted entries.

## 8. Promotions and Fee Configuration
- Keep Promotion separate from FeeRule.
- Preserve FeeRule versioning.
- A Payment must retain its applied fee-rule version and actual fee.
- Admin must be able to edit fee and limit configuration without redeployment.
- Configuration changes must be auditable.
- Do not invent a global promotion-overlap restriction.
```

</details>


### Full prompts (Member 4)

<details>
<summary>M4-01: repo structure and branch protection</summary>

```
ROLE
You are a senior DevOps engineer helping a 4-student university team set up the repository foundation of a project.

CONTEXT
- Project: "PayLink", a bill-payment and wallet backend.
- Stack decided by the team: Python 3.12, FastAPI, PostgreSQL, pytest, ruff. Diagrams use PlantUML.
- One private GitHub repository; all work goes through pull requests, reviewed by a teammate.
- Modules (one package each): accounts_wallet, biller_catalog, payment_processing, biller_integration,
  fees_commissions, notifications, fraud_checks, reconciliation.

TASK (repository structure and branch protection only)
1. Give me the folder and file structure: src/paylink/ with one empty package per module, tests/, docs/
   (requirements.md, glossary.md, design/ with empty PlantUML stubs: usecase, class, seq-pay, seq-refund, state, er),
   .github/ (pull request template), plus README.md, .gitignore and .env.example. Give the content of every file.
2. Give me exact, click-by-click steps to protect the main branch: pull request required with 1 approval, no bypass
   for admins or the owner, force pushes and deletions blocked.
3. Tell me whether to protect main before or after pushing the first commit, and why.

CONSTRAINTS
- Do NOT write the Dockerfile, docker-compose file, CI workflow or application code. Those come in later steps.
- No real passwords, personal data or secrets.
- Say which protection settings need a paid GitHub plan for private repos, and what the free options are for
  students.
- If you are unsure about a GitHub UI label or plan limitation, say so instead of guessing.

OUTPUT FORMAT
1. A tree view of the repository.
2. A .zip file contains all the files.
3. Numbered steps for the first push and for protecting main.
4. A short checklist to verify it worked.
```

</details>

<details>
<summary>M4-02: runnable app and containers</summary>

```
ROLE
You are a senior backend and DevOps engineer.

CONTEXT
- Project "PayLink": FastAPI (Python 3.12) with PostgreSQL 16, tested with pytest, linted with ruff.
- The repo already has: src/paylink/ (empty module packages), tests/, docs/, README.md, .gitignore.
- A teammate must be able to clone the repo and run "docker compose up" to see the app start.

TASK
Add the minimum runnable application and containers:
1. src/paylink/main.py: FastAPI app with GET /health returning {"status": "ok"}.
2. src/paylink/config.py: settings read from environment variables (DATABASE_URL).
3. tests/test_health.py: one pytest test for /health.
4. requirements.txt (fastapi, uvicorn) and requirements-dev.txt (httpx, pytest, pytest-cov, ruff).
5. pyproject.toml: pytest config (pythonpath src) and ruff config (line length 100).
6. Dockerfile for the app (python slim image, runs uvicorn on port 8000).
7. docker-compose.yml: services app and db (postgres:16). The db needs a healthcheck and the app must wait for it
   (service_healthy). Use default values for credentials so it works with no .env file. Add a named volume for the
   database.
8. .dockerignore.

CONSTRAINTS
- No application features, no ORM, no migrations yet.
- No real secrets; defaults are for local development only.
- Use compatible version ranges, not guesses at exact versions; tell me if you are unsure about any version.
- Everything must work from a clean clone.

OUTPUT FORMAT
Each file as a code block with its path as the heading, then the exact commands to verify: docker compose up
--build, a curl to /health with the expected output, pip install and pytest locally with the expected output.
```

</details>

<details>
<summary>M4-03: GitHub Actions CI workflow</summary>

```
ROLE
You are a DevOps engineer who writes GitHub Actions workflows.

CONTEXT
- Project "PayLink": FastAPI on Python 3.12. The repo has requirements-dev.txt, pyproject.toml (ruff and pytest
  config), a Dockerfile, and tests in tests/.
- GitHub-hosted runners (ubuntu-latest). The repository is private.

TASK
Write .github/workflows/ci.yml that runs on every push and every pull_request, with ONE job named exactly
"build-test" that:
1. checks out the code,
2. sets up Python 3.12 with pip caching,
3. installs requirements-dev.txt,
4. runs "ruff check ." (lint),
5. runs pytest with coverage for src/paylink and prints the missing lines,
6. builds the Docker image (docker build).

CONSTRAINTS
- No deployment yet and no secrets.
- Use the official actions at a pinned major version (for example actions/checkout@v4).
- The job name must be exactly build-test, because it will become a required status check on main.
- Keep the file under 40 lines and explain each step in one short line.
- If you are unsure about an action version, say so.

OUTPUT FORMAT
1. The workflow file in one code block.
2. Where to see the run in GitHub.
3. What to do when lint or tests fail.
4. A note (do not implement) on how to add a 70% coverage threshold later.
```

</details>

<details>
<summary>M4-04: user stories and NFRs (Notifications, Reconciliation, admin totals)</summary>

```
ROLE
You are a business analyst who writes testable user stories and measurable non-functional requirements.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Customers pay utility bills from a
  wallet. Billers: ElectroCo (REST, fast), AquaCo (XML, slow), TopUpNet (async callback), NetCo (daily batch CSV).
- My modules: Notifications and Reconciliation, plus admin totals.
- Requirements I must cover:
  FR-22 (Must): customer receives an SMS and a push message on completion and on failure.
  FR-23 (Should): a failed notification is retried 3 times, then marked undelivered. The payment still completes if
  the SMS provider is down.
  FR-26 (Should): the system produces a daily reconciliation report from the biller's settlement file. Differences
  are flagged for support, for example the settlement file lists a payment that PayLink has as Failed.
  FR-28 (Could): an admin can view daily totals: payments, fees earned, commissions paid, failures per biller.
- Payment states: Initiated, FundsHeld, SentToBiller, Completed, Rejected, Failed, Unknown, Refunded.

TASK
1. Write exactly 5 user stories, IDs US-21 to US-25, one per requirement above (FR-22 can have two: completion and
   failure). Each story has: ID, FR link, priority, "As a / I want / so that", and 2 to 3 acceptance criteria in
   Given / When / Then form.
2. Write 2 non-functional requirements with measurable numbers and how each is measured:
   a) Testability: at least 70% line coverage on domain logic, measured in CI.
   b) Deployability: the full stack starts with the command docker compose up and reaches a healthy state. Suggest
      a realistic time limit and say how to measure it.

CONSTRAINTS
- Each acceptance criterion must be testable (a clear pass or fail).
- Use the exact state names and terms above; do not invent new features.
- If something is ambiguous, list it as a question at the end instead of guessing.

OUTPUT FORMAT
Markdown: the 5 stories, then a table for the 2 NFRs (ID, quality, requirement with number, how measured), then a
short list of ambiguities.
```

</details>
