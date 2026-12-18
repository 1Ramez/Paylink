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
| M1-07 | 2026-12-14 | Member 1 | Phase 2 Step 1 (shared foundation) | Claude Code, Claude Opus 5.5 | Member 1 plan, Step 1 prompt: SQLAlchemy 2 + Alembic with one branch per module, unit_of_work, error model, X-User-Id/X-Role auth stub, money helper, Postgres test fixtures, CI service. | shared/ (db, errors, auth, money, clock), alembic.ini + migrations/env.py, 8 empty base revisions with branch labels, OpenAPI tags, register_routers(), conftest with rolled-back transactions, postgres:16 in CI, alembic upgrade heads in the image, docs/api-conventions.md. | Fixed (verdict to confirm by Member 1): (1) the plan's layout puts routers in api/ next to api.py, which Python cannot import (the package hides the module), so routers live in routes/; (2) the first alembic.ini used path_separator = space with one path per line, so Alembic found no revisions; changed to newline after the branch test failed; (3) Depends() in defaults broke ruff B008, rewritten with Annotated. |
| M1-08 | 2026-12-14 | Member 1 | Phase 2 Step 2 (contracts and fakes) | Claude Code, Claude Opus 5.5 | Step 2 prompt: AccountInfo, Accounts, Wallet, FeeQuote, Fees, BusinessRules, RulesProvider, fakes and reusable contract tests. | accounts_wallet/api.py and fees_commissions/api.py, FakeWallet, FakeFees, FakeRulesProvider, FakeAccounts extended, reusable Wallet contract checks in tests/contracts/wallet_contract.py. | Fixed (to confirm): the agreed Wallet shape gives capture no way to know the biller, so hold got an optional keyword biller_code [Guess]; HoldNotFound and HoldAlreadyFinal added so capture-after-release and release-after-capture have defined errors. M2 must approve these in review. |
| M1-09 | 2026-12-14 | Member 1 | Phase 2 Step 3 (accounts and audit log) | Claude Code, Claude Opus 5.5 | Step 3 prompt: app_user, staff_account, wallet, append-only audit_log, seeded staff, POST /customers, POST /admin/agents, AccountsService, AuditLogger, rollback on audit failure. | Migration accounts_wallet_0001 with CHECKs and an UPDATE/DELETE trigger, RegisterCustomer/RegisterAgent use cases behind an AccountRepository port, AccountsService, DatabaseAuditLogger, GET /accounts/me, test that models match the migrated schema. | Accepted with one addition (to confirm): an ADMIN X-User-Id that is not a seeded staff row would break the audit foreign key with a 500, so RegisterAgent checks the staff account first and returns 403 STAFF_NOT_FOUND. |
| M1-10 | 2026-12-14 | Member 1 | Phase 2 Step 4 (ledger and wallet) | Claude Code, Claude Opus 5.5 | Step 4 prompt: ledger tables with deferred balance trigger, LedgerWallet (hold with SELECT FOR UPDATE, capture, fee, release), top-ups applied once, wallet endpoints, contract tests on the real wallet. | Migration accounts_wallet_0002, posting builder, Ledger port + SqlLedger, LedgerWallet, TopUpWallet, GET /wallets/me, GET /wallets/me/transactions, POST /wallets/me/topups, POST /agent/deposits. | Fixed (to confirm): (1) balances came back as "0" instead of "0.00" because SUM of no rows is an integer, caught by the API test and fixed by quantizing in signed_balance; (2) a global UNIQUE (TOPUP, reference) would let one customer's card reference block another's, so top-up references are scoped per customer (card) or per agent (cash); (3) the deferred audit-link check was added to the balance trigger so a ledger transaction cannot commit without its audit record. |
| M1-11 | 2026-12-14 | Member 1 | Phase 2 Step 5 (concurrency tests) | Claude Code, Claude Opus 5.5 | Step 5 prompt: 50 concurrent holds against a balance for 10, the same ref 20 times, hard case 4 at wallet level, real threads and connections, committed data cleaned up, run 5 times. | tests/accounts_wallet/test_wallet_concurrency.py, tests/hard_cases/test_hc4_wallet_level.py, committed-data fixture with TRUNCATE clean-up, assert_ledger_consistent helper. All pass 5 times in a row. | Accepted (to confirm): no LedgerWallet change was needed. To show the test really tests the lock, the FOR UPDATE was removed on purpose: the 50-holds test then failed with 50 holds instead of 10. |

## Member 2

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M2-01 | 2026-11-24 | Member 2 | Design (usecase.puml, first version) | Claude, Claude Opus 5.5 | "make usecase diagram using PlantUML 3.2 Functional requirements", with the brief PDF attached. Full text: M2-01 below. | PlantUML use case diagram covering FR-1 to FR-28: 4 primary actors, 4 biller actors plus SMS/Push and Scheduler, use cases grouped in packages per module, include/extend relations, notes for FR-11 and FR-18. The AI said it could not render the file in its environment. | Fixed: complete, but when rendered the arrows overlapped and the diagram was hard to read; improved in M2-02. |
| M2-02 | 2026-11-24 | Member 2 | Design (usecase.puml layout) | Claude, Claude Opus 5.5 | "The arrows overlap each other, try to improve the look." Full text: M2-02 below. | Re-laid out the diagram so all arrows flow left to right (primary actors left, external systems right), removed the packages and used colours with a legend, merged the 4 billers into one "Biller System" actor, wrote extends as `Base <.. Extension`, and moved the long audit-log arrows into a legend note. Layout was checked with Graphviz because PlantUML could not run in the AI's environment. | Accepted: far fewer crossings and every FR still present. The trade-off (audit-log includes for admin and support actions shown only as a legend note) was reviewed and kept. |
| M2-03 | 2026-11-24 | Member 2 | Design (usecase.puml, FR-4) | Claude, Claude Opus 5.5 | "In FR-4 the agent and the customer have the same use case and that is wrong, can you separate them?" Full text: M2-03 below. | Split "Top Up Wallet (card / agent cash)" into "Top Up Wallet by Card (simulated)" for the Customer and "Deposit Cash into Customer Wallet" for the Agent; both include "Record Ledger Entry". The AI also tried splitting Pay Bill the same way, but kept it shared because the split produced a long crossing arrow, and said so. | Fixed: the first answer modelled two different actor goals (self top-up by card, agent taking cash at the counter) as one use case. Pay Bill stays shared on purpose: FR-17 says the agent pays on behalf of the customer, and commission is an extend. |
| M2-04 | 2026-11-24 | Member 2 | Design (usecase.puml, FR-8) | Claude, Claude Opus 5.5 | First: "Why are the customer and the biller system both linked to FR-8?" Then: "Shouldn't this FR be broken down more because it is important?" Full text: M2-04 below. | Explained primary actor (customer starts the inquiry) versus secondary actor (PayLink asks the biller for the amount, section 2.2 step 2). Then split Inquire Bill into include "Validate Bill Reference", include "Fetch Bill from Biller" (now the only use case linked to the Biller), include "Calculate Service Fee", and extend "Show Inquiry Error". Warned against decomposing further into UI steps. | Accepted: the explanation matched the brief, and the breakdown shows exactly where the biller takes part. A legend note was added that NetCo has no live inquiry. |
| M2-05 | 2026-11-24 | Member 2 | Design (usecase.puml, FR-11) | Claude, Claude Opus 5.5 | "You did not do the FR-11 life cycle in detail, please do it." Then: "I want it inside the one use case diagram, all of them." Full text: M2-05 below. | First answer: a separate detailed state diagram, saying a life cycle belongs in a state diagram. After the follow-up: a version of the use case diagram with one use case per allowed transition (e.g. "Hold Funds: Initiated -> FundsHeld") linked by include/extend with guard conditions. | Rejected: the merged version made the use case diagram much larger and mixed state behaviour into a diagram meant to show actors and goals. I went back to the previous version (FR-11 in the legend) and kept the life cycle in its own state diagram (M2-08). |
| M2-06 | 2026-11-24 | Member 2 | Design (usecase.puml, FR-19) | Claude, Claude Opus 5.5 | "Why does FR-19 extend FR-18? Shouldn't it extend FR-9 and FR-11?" Full text: M2-06 below. | Explained that the velocity rule is part of the Fraud Checks module (section 3.1: daily limits, velocity rules, blocking), so the extension point is in "Run Fraud Checks", which Pay Bill already includes. FR-11 is not a use case in the chosen version, so nothing can extend it. Extending Pay Bill directly was called acceptable but less precise. | Accepted: kept FR-19 extending FR-18, because the explanation matches the module definition in the brief. |
| M2-07 | 2026-11-24 | Member 2 | Design (usecase.puml, FR-26) | Claude, Claude Opus 5.5 | "Isn't FR-26 done by the system? It has no actor?" Then: "So it was a mistake?" Full text: M2-07 below. | Agreed and fixed: the Scheduler (time) is now the primary actor of "Reconcile Nightly Settlement File", the Biller System is the secondary actor that sends the settlement file, and a new use case "Review Reconciliation Report" was added for the Support Employee (hard case 7). The AI confirmed that linking Support as the initiator was its mistake. | Fixed: the earlier answers showed the Support Employee as the one who starts reconciliation, but the brief says the system produces the report every night and support only reviews the flagged differences. |
| M2-08 | 2026-11-24 | Member 2 | Design (state.puml and PDF) | Claude, Claude Opus 5.5 | "payment state diagram (exactly the sec. 2.5 transitions)", then "no, I want it as PDF", then "I want the payment state code in puml". Full text: M2-08 below. | First version (from M2-05) added entry actions, guards and hard-case notes. Rewritten with only the 8 states and the 9 transitions of section 2.5, event names worded as in the table, plus one note that Unknown is never refunded automatically. PDF drawn with Graphviz, because PlantUML could not run in the AI's environment; the .puml code was given separately. | Fixed: the first version went beyond section 2.5 (entry actions and notes not in the table); the improved prompt asked for exactly the section 2.5 transitions. The PDF is a Graphviz rendering, so it is close to, but not identical with, the PlantUML output. |
| M2-09 | 2026-11-24 | Member 2 | Design (seq-pay.puml and PDF) | Claude, Claude Opus 5.5 | "'pay a bill' sequence diagram (9 steps incl. hold, biller call, timeout to Unknown), pdf". Full text: M2-09 below. | PlantUML sequence diagram of Sara's 350.00 EGP electricity payment with the 9 steps of section 2.2 as dividers, 11 participants following the modules in section 3.1, an `alt` for biller confirms / refuses / no answer within 10 s (Unknown, money stays held, `loop` re-query after 1, 5 and 15 min), and notes for rejection and notification retry. PDF drawn by a small script that reads the same .puml file. | Accepted: covers all 9 steps, uses the same state names as the state diagram, and shows hold, biller call and timeout to Unknown as asked. The .puml still has to be rendered in PlantUML to confirm the layout. |
| M2-10 | 2026-11-25 | Member 2 | Requirements (US-1 to US-7) | Claude, Claude Opus 5.5 | "7 user stories (pay a bill, idempotency, life cycle, hold and release, Unknown and retries, limits, velocity block, support search and block; merge related FRs)", then "I want it in a .md file". Improved prompt: "There are more details you are not mentioning." Then 4 trimming prompts (remove the business rules table; remove the Priority, Hard cases and Module columns; remove hard cases from every story; remove the intro). Full text: M2-10 below. | First answer: 7 stories in As a / I want / so that form with Given / When / Then criteria, limits and velocity merged into one story. After the improved prompt: added fee types with worked examples, minimum single payment 5 EGP, agent commission 40% on completion, notification on failure, SMS provider down, up to 3 re-queries, exact decimals, fraud checks as a chain of rules, FR-3, FR-24 and FR-25 links, and the full section 2.5 transition table. The AI listed 6 assumptions not in the brief. | Fixed: the first answer missed several rules from sections 2.6, 2.7 and 3.2 (fee types, 5 EGP minimum, commission, failure notification). The final file keeps the detailed criteria but drops the extra tables. The 6 assumptions (AC-2.5, AC-5.8, AC-5.9, AC-6.3, AC-6.5, AC-7.4) still need team approval. |
| M2-11 | 2026-11-25 | Member 2 | Requirements (NFR-1, NFR-2) | Claude, Claude Opus 5.5 | "NFRs: performance (100 payments/sec for 1 min), Unknown within 10 s timeout". Improved prompt: "I want NFR only." Full text: M2-11 below. | First answer: 2 NFRs with acceptance criteria and how to measure them (k6 / JMeter / Locust load test, mock biller with a 12 s delay), including 2 numbers not in the brief (0% HTTP 5xx, at least 20 test runs). After the improved prompt: a single table with ID, quality and requirement. | Fixed: the first answer added measurement details and invented targets I did not ask for; only the two NFR statements from the brief were kept. |

## Member 3

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M3-01 | 2026-11-25 | Member 3 | Design (seq-refund.puml) | Claude Sonnet 5.5 | Structured prompt (role, context, modules, exact states, constraints, output format) asking for a PlantUML sequence diagram for "refund a failed payment" (AquaCo refusal, hold release, ledger entry, SMS, audit log, and `Unknown` branch). Full text: M3-01 below. | PlantUML sequence diagram covering `FundsHeld -> SentToBiller -> Failed -> Refunded`, hold release and ledger entry in `Accounts and Wallet`, audit log write, customer SMS, an `alt` branch keeping `Unknown` unrefunded, and a 3-line explanation. | Fixed: the first version missed the explicit `FundsHeld -> SentToBiller` transition before AquaCo responded; added `Set payment state to SentToBiller` so every transition matches Section 2.5 of the brief. |
| M3-02 | 2026-11-25 | Member 3 | Requirements (summary, stakeholders, ambiguities) | Claude Sonnet 5.5 | Structured prompt asking for a <=150-word problem summary, stakeholder table (needs and fears), and ambiguities/decisions table covering 5 teammate questions plus FR-27 vs. state table, refund approvals, fee/commission reversals, and missing TopUpNet callbacks. Full text: M3-02 below. | Plain-language problem summary, a 6-row stakeholder table, and a 10-row ambiguities and decisions table marking assumptions beyond the brief with `[Assumption]`. | Accepted: covered all 10 required questions, stayed within the word limit, cleanly separated FR-27 completed-payment refunds from failed-payment hold releases, and flagged assumptions accurately. |
| M3-03 | 2026-11-25 | Member 3 | Requirements (US-15 to US-20, NFR-05, NFR-06) | Claude Sonnet 5.5 | Structured prompt asking for 6 testable user stories (`US-15` to `US-20` covering FR-6, FR-7, FR-8, FR-15, FR-14, FR-27), 2 measurable NFRs (`NFR-05` resilience and `NFR-06` modifiability), and an ambiguities list matching the team template. Full text: M3-03 below. | Six Given/When/Then user stories (`US-15` to `US-20`) with priority and FR tags, a measurable NFR table for `NFR-05` and `NFR-06`, and a numbered list of remaining ambiguities. | Fixed: tightened acceptance criteria wording to match exact state names (`SentToBiller`, `Failed`, `Refunded`) and verified `[Assumption]` tags on numbers not specified in the brief before merging into `requirements.md`. |
| M3-05 | 2026-12-16 | Member 3 | Phase 2 catalog (domain, tables, seed) | Claude Code, Claude Opus 5.5 | Task prompt (Arabic, summarised): "Start Member 3's work on a member-3 branch from main, re-read the repo, stop and tell me when something is needed from another member." Claude planned from the work-division PDF and er.puml. | Biller aggregate, Service with min/max and input-field validation, Catalog interface (get_service + validate_payment [Guess]), FakeCatalog, Alembic biller_catalog_0001/0002 (tables, ElectroCo/AquaCo/TopUpNet seed), SqlBillerRepository. | Fixed: the first seed migration passed UUID strings with text() and PostgreSQL refused varchar for uuid; rewritten with op.bulk_insert and typed columns. The models-vs-migrations test first compared every module's indexes and failed on audit_log; filtered to this module's tables. |
| M3-06 | 2026-12-16 | Member 3 | Phase 2 catalog endpoints | Claude Code, Claude Opus 5.5 | Follow-up: customer listing (FR-7) and admin add/edit/disable (FR-6), every admin change audited (FR-25). | GET /billers, /billers/{code}, /services/{id}; /admin/billers (GET, POST, PATCH), /admin/billers/{id}/services, PATCH /admin/services/{id}; AdminAuditLog port. | Fixed: the service detail response was built from the subclass's own factory and failed validation (biller fields missing); built from ServiceResponse then extended. Audit: M1's api.py had no audit entry point, so audit_for was added to accounts_wallet/api.py (M3-12). |
| M3-07 | 2026-12-16 | Member 3 | Phase 2 biller integration core (Adapter, Factory Method, Decorator) | Claude Code, Claude Opus 5.5 | Follow-up: one BillerGateway, one integration subclass per biller, 10 s timeout from RulesProvider applied once. | BillerResult/BillInquiry, Billers protocol for M2, IntegrationRegistry, TimeoutGateway (slow -> TIMEOUT, never delivered -> REFUSED, other errors -> TIMEOUT), LoggingGateway. | Fixed: the test stub stored its adapter in a class attribute called gateway, which hid BillerIntegration.gateway(); renamed. Reviewed the error mapping: only a request that never reached the biller may be REFUSED, anything else stays Unknown so no money is released early. |
| M3-08 | 2026-12-16 | Member 3 | Phase 2 mock billers and adapters | Claude Code, Claude Opus 5.5 | Follow-up: mock servers per brief 2.4 with POST /_control and settlement CSVs, then one adapter per biller tested against them. | mock_billers/ (ElectroCo JSON, AquaCo XML with result codes and 2-4 s latency, TopUpNet 202 + signed callback), CONTRACT.md, Dockerfile; ElectroCo, AquaCo, TopUpNet adapters and env settings. | Accepted after review: every adapter maps to the same BillerResult; AquaCo codes get customer-readable reasons for hard case 3. |
| M3-09 | 2026-12-16 | Member 3 | Change request: ElectroCo API v2 | Claude Code, Claude Opus 5.5 | Follow-up: new field names, piasters, signed requests; only the ElectroCo integration may change. | electroco_v2.py (exact pounds/piasters conversion, HMAC signing) and the factory method choosing v1/v2 from ELECTROCO_API_VERSION. | Accepted: only 2 files of biller_integration changed (listed in the commit), payment code untouched. |
| M3-10 | 2026-12-16 | Member 3 | TDD feature: duplicate callback handling | Claude Code, Claude Opus 5.5 | Follow-up: red, green and cleanup commits; first callback applied once, duplicates ignored and logged, signed callbacks, concurrency. | biller_callback table (unique biller + reference, ON CONFLICT DO NOTHING), HandleCallback, POST /callbacks/topupnet, PaymentResults port (M2's planned shape); refactor to shared signing.py. | Fixed: one red test expected "applied" for the same reference at another biller, but the fake payment side had already made it final; the test now checks it is not treated as a duplicate. |
| M3-11 | 2026-12-16 | Member 3 | Bill inquiry and hard cases 3, 6, 8 | Claude Code, Claude Opus 5.5 | Follow-up: POST /inquiries with amount, fee and total; hard-case tests for the billers' part. | InquireBill, POST /inquiries, tests/hard_cases/test_hc3, hc6 (mock -> app end to end), hc8 (GasCo added with one subclass). | Fixed: the endpoint test overrode a dependency with a lambda whose default argument was the exception; FastAPI deep-copies defaults and could not copy it. Replaced with a closure. |
| M3-12 | 2026-12-16 | Member 3 (for Member 1's module) | audit_for in accounts_wallet/api.py | Claude Code, Claude Opus 5.5 | Instruction (Arabic, summarised): when Member 3 needs something from another member, report it and build it too, except Member 4's (Ramez's) parts. | AdminAudit protocol and audit_for(session, actor) over the existing DatabaseAuditLogger (ADMINISTRATIVE, caller's transaction), with tests. | Accepted: reuses M1's logger, no new table. |
| M3-13 | 2026-12-16 | Member 3 (for Member 1's module) | Fee calculator, M1 Step 6 (TDD) | Claude Code, Claude Opus 5.5 | Instruction (Arabic, summarised): build the other members' parts Member 3 depends on; the team chose both M1 Fees and M2 payment results. | Red, green and refactor commits for FeeCalculator (section 2.6 numbers, promotion window), Strategy classes (Fixed, Percentage, Tiered), FeesService, append-only fee_rule and promotion tables with seeded rules, fees_for(session); POST /inquiries now quotes real fees. | Accepted, to confirm by Member 1: the seeded rule ids and the 409 FEE_RULE_NOT_FOUND error are this work's choices. Agent commission (credit_commission) is still not implemented in the wallet. |
| M3-14 | 2026-12-16 | Member 3 (for Member 2's module) | Payment state machine, persistence and apply_biller_result (TDD) | Claude Code, Claude Opus 5.5 | Same instruction as M3-13: PaymentResults.apply_biller_result so TopUpNet callbacks reach a real payment. | State pattern (one class per state), payment and payment_state_history tables with a CHECK listing every legal transition, SqlPaymentRepository (FOR UPDATE), ApplyBillerResult (PAID captures and records the fee, REFUSED releases and ends Refunded, a second result is ignored and logged), SqlPaymentQuery for Reconciliation; hard case 6 end to end on the real wallet. | Fixed: the history query ordered rows by occurred_at then a random id, so changes made in the same instant came back in any order; history ids are now time ordered (UUIDv7). An accounts_wallet schema test broke on the new index and now skips other modules' indexes. To confirm by Member 2: biller_code kept on payment [Guess], business day taken as UTC [Guess]. |
| M3-15 | 2026-12-16 | Member 3 (for Member 1's module) | Agent commission, M1 Step 8 money part (TDD) | Claude Code, Claude Opus 5.5 | Same instruction as M3-13: payments by agents failed because credit_commission was not implemented. | agent_commission table (accounts_wallet_0003, payment_reference as text, no FK into M2), LedgerWallet.credit_commission: COMMISSION FEE_INCOME -> agent available, audited, PAID row with rate snapshot, idempotent by ref; checks capture, fee income, 0 < amount <= fee, agent only. | Fixed: the new foreign key from agent_commission to ledger_transaction broke the concurrency tests' TRUNCATE clean-up; agent_commission was added to it. Block/unblock and verification from Step 8 are not built. |
| M3-16 | 2026-12-16 | Member 3 (for Member 2's module) | Fraud checks, M2 Step 4 (TDD) | Claude Code, Claude Opus 5.5 | Instruction (Arabic, summarised): keep going on the remaining M1 and M2 work, Ramez's parts report only. | fraud_checks module: Chain of Responsibility (AccountBlocked, SingleAmount, DailyLimit, Velocity), FraudService and PaymentActivity in api.py so fraud_checks never imports payment_processing; rules read at check time. | Fixed: the AI's own test for rules-read-at-check-time used 8000 EGP, above the basic daily limit, so the daily-limit handler rejected it first; the amounts were lowered. |
| M3-17 | 2026-12-16 | Member 3 (for Member 2's module) | PayBill facade and payment endpoints, M2 Step 5 (TDD) | Claude Code, Claude Opus 5.5 | Same instruction as M3-16. | PayBill: idempotency (initiator + key, SHA-256 request hash), catalog, fee, fraud, hold and SentToBiller in one unit of work, biller call with no transaction open, result in a second unit of work, events after commit; POST /payments (201/202), GET /payments/{id}, GET /payments. | Fixed: calling the catalog's validate_payment raised AmountOutOfRange before the fraud chain, so an over-limit payment left no Rejected record; the facade now lets the chain reject it. The fraud check runs before the payment row is added, so velocity and daily totals do not count the payment being checked. |
| M3-18 | 2026-12-16 | Member 3 (for Member 2's module) | Re-queries of Unknown payments, M2 Step 6 (TDD) | Claude Code, Claude Opus 5.5 | Same instruction as M3-16. | payment_requery table, RequeryCommand and RequeryRunner (claim with SKIP LOCKED, query outside a transaction, apply via ApplyBillerResult, next attempt at 1/5/15 minutes, stay Unknown after the third), worker loop module. | Accepted with a limit: re-queries are recorded in payment_requery, not in payment_state_history (Unknown to Unknown is not a legal transition); a runner that crashes mid-command leaves it RUNNING. |
| M3-19 | 2026-12-16 | Member 3 (for Member 1's module) | Block/unblock and verification, M1 Step 8 (TDD) | Claude Code, Claude Opus 5.5 | Same instruction as M3-16. | SupportActions with POST /support/accounts/{id}/block and /unblock and POST /admin/customers/{id}/verify, audited with the staff actor and reason. | Accepted. |
| M3-20 | 2026-12-16 | Member 3 (for Members 1 and 2) | Hard cases 1, 2 and 4 end to end | Claude Code, Claude Opus 5.5 | Same instruction as M3-16: steps 7-13 of Members 1 and 2. | HC1 sequential and 20 concurrent identical requests, HC2 fake timeout and real ElectroCo adapter against a 12 s mock, HC4 two payments racing and 50 against a wallet for 10. | Fixed: the concurrent HC1 test failed; the losing requests hit the unique idempotency key and raised. The repository now raises DuplicatePayment and PayBill replays the winner. Seen but not fixed: under true concurrency several payments pass Velocity together. |
| M3-21 | 2026-12-16 | Member 3 (for Member 1's module) | Editable business rules and admin fee endpoints, M1 Step 7 | Claude Code, Claude Opus 5.5 | Same instruction as M3-16. | app_setting seeded with section 2.6, rules_for(session) used by accounts, wallet, fees, fraud and re-queries; /admin/settings, /admin/fee-rules, /admin/promotions, audited. | Accepted with a limit: the biller timeout still reads the static provider because the gateway has no session. |
| M3-22 | 2026-12-16 | Member 3 (for Members 1 and 2) | Pattern notes, ADRs 0002 and 0004, load test | Claude Code, Claude Opus 5.5 | Same instruction as M3-16. | Five pattern notes and a pattern-to-folder table, ADR 0002 data ownership, ADR 0004 module communication, loadtest/pay_bills.py and docs/performance/load-test.md. | Rejected as a result, kept as a measurement: the load test reached 50 payments/s, not 100; the 4-vCPU box was saturated (the generator could only offer 60/s). The report says so and lists the next steps instead of claiming the target. |

## Member 4

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M4-01 | 2026-11-24 | Member 4 | DevOps (repo foundation) | Claude Sonnet 5.5 | Structured prompt (role, context, constraints, output format) asking for the repo folder and file structure as a zip, click-by-click steps to protect `main`, and whether to protect before or after the first push. Full text: M4-01 below. | A zip with the repo skeleton (8 empty module packages, docs with glossary, requirements template and 6 PlantUML stubs, PR template, README, .gitignore, .env.example), a tree view, numbered first-push and branch-protection steps, plan limitations for private repos (flagged as uncertain), and a verification checklist. | Accepted: the structure matched what was asked, it contained no Dockerfile, compose file, CI or app code as the constraints required, and it answered the push-before-protection question (push first, because protection blocks the first commit). |
| M4-02 | 2026-11-25 | Member 4 | DevOps (runnable app and containers) | Claude Sonnet 5.5 | Structured prompt asking for the minimum runnable app and containers: FastAPI `/health`, `config.py`, one pytest test, requirements files, `pyproject.toml`, Dockerfile, `docker-compose.yml` (app + postgres:16 with healthcheck), `.dockerignore`, plus verification commands. Full text: M4-02 below. | Nine files, each in its own code block, plus commands to verify (`docker compose up --build`, a curl to `/health`, `pip install` and `pytest`). It used compatible version ranges and noted that image tags are floating. | Accepted: the file contents were used unchanged; `ruff check .` and `pytest` (1 passed) ran clean on my machine and the stack started. The verification commands needed Windows fixes: `source .venv/bin/activate` does not work in Command Prompt (use `.venv\Scripts\activate`), the curl must use `localhost` not `0.0.0.0`, and Docker Desktop must be running first. |
| M4-03 | 2026-11-25 | Member 4 | DevOps (CI pipeline) | Claude Sonnet 5.5 | Structured prompt asking for `.github/workflows/ci.yml` with one job named exactly `build-test` (checkout, Python 3.12 with pip cache, install, `ruff check .`, pytest with coverage, `docker build`), under 40 lines, plus where to see runs, what to do on failure, and a note on a 70% coverage threshold. Full text: M4-03 below. | A 22-line workflow with a comment per step, pinned `actions/checkout@v4` and `actions/setup-python@v5`, where to see runs, a failure table, and how to add `--cov-fail-under=70` later (not implemented). It said it was unsure whether those action versions are the newest majors. | Accepted: the file was used unchanged; the first run on `feat/ci` passed green in 37 seconds and the job is named `build-test`, so it can be required on `main`. The uncertain action versions worked, and I can bump them later if newer majors exist. |
| M4-04 | 2026-11-25 | Member 4 | Requirements (user stories and NFRs) | Claude Sonnet 5.5 | Structured prompt (business-analyst role): write exactly 5 user stories (US-21 to US-25) for FR-22, FR-23, FR-26 and FR-28 with Given/When/Then acceptance criteria, plus 2 measurable NFRs (testability with 70% line coverage, deployability with `docker compose up`), and list ambiguities instead of guessing. The output format asked for the stories, then an NFR table, then the ambiguities. Full text: M4-04 below. | One markdown document with 5 stories (US-21 to US-25, 2 to 3 criteria each, using the exact payment state names), an NFR table (70% line coverage on `src/paylink/modules/` measured with pytest-cov in CI; stack healthy within 5 minutes on a first run and 60 seconds on a re-run, measured with `docker compose up -d --build --wait`), and 7 ambiguities. | Fixed: the answer followed my prompt's output format, but I needed the stories and the NFRs as separate files so teammates can add their own sections without merge conflicts, and my prompt did not ask for that. I improved the prompt by adding the file split (see M4-05). The deployability limits (5 minutes and 60 seconds) were the AI's proposal and still have to be replaced with times I measure. |
| M4-05 | 2026-11-25 | Member 4 | Requirements (file structure) | Claude Sonnet 5.5 | Follow-up prompts: "can you give me the stories and nfr as seperated markdowns", then "make them as the main file not member4 file, and tell me where to place them in the folders structure". | The content was split into two team-wide files without member names: `docs/user-stories.md` (stories under the module heading "Notifications, reconciliation and admin totals", plus ambiguities 1 to 6) and `docs/non-functional-requirements.md` (the NFR table plus notes). The NFR IDs were changed to `NFR-TEST-01` and `NFR-DEPLOY-01` so they cannot clash with teammates' IDs. | Accepted: the stories, acceptance criteria and NFR numbers are unchanged from M4-04; only the file structure and IDs changed, and both files go in `docs/` next to `requirements.md`. |
| M4-06 | 2026-12-14 | Member 4 | Phase 2 Step 1 (contracts, Observer event bus and fakes) | Claude Sonnet 5.5 | Structured prompt defining event dataclasses, module Protocols, test fakes, in-process publish/subscribe behavior and tests. Full text: M4-06 below. | Added payment and settlement event types, an in-process Observer bus, the Notifications and Reconciliation public Protocols, test fakes, and event/bus/interface tests. Tests confirmed frozen events, exact Decimal amounts, subscription behavior, handler-failure isolation, and fake conformance. | Accepted: the Step 1 contracts, bus and fakes are implemented; `pytest --cov=src/paylink/modules --cov-report=term-missing --cov-fail-under=70` passed (16 tests; 100% measured module coverage), and `ruff check .` passed. |
| M4-07 | 2026-12-15 | Member 4 | Phase 2 Step 2 (Notifications and Reconciliation persistence) | Claude Sonnet 5.5 | Structured prompt defining the SQLAlchemy 2 models, PostgreSQL columns and constraints, per-module Alembic revisions, and migration requirements. Full text: M4-07 below. | Requested typed ORM models and one upgrade/downgrade migration per module for notification delivery and settlement reconciliation data. | Integration needed a follow-up after M1 merged the shared Alembic framework: the models and revisions were adjusted to use each module's metadata and branch base (see M4-08). The PostgreSQL migration execution remains pending the M2/M3 payment and biller tables. |
| M4-08 | 2026-12-15 | Member 4 | Phase 2 Step 2 (Alembic integration) | Copilot Chat, GPT-6 Luna | "fix the integration problem" — align the Notifications and Reconciliation models and revisions with M1's merged per-module Alembic setup. | Gave each module its own declarative metadata, connected its first migration to the existing branch base, removed duplicate branch labels, and updated metadata tests to use each module's Base. | Fixed: the original shared `paylink.db.Base` and root revisions did not match M1's per-module metadata and revision branches. Verified with `pytest tests\notifications\test_models.py tests\reconciliation\test_models.py tests\test_migrations.py -m "not integration"` (10 passed), `alembic heads` (eight module heads), and Ruff (passed). PostgreSQL upgrade remains unverified until M2/M3 create the referenced payment and biller tables. |
| M4-09 | 2026-12-15 | Member 4 | Phase 2 Step 2 (temporary CI integration workaround) | Copilot Chat, GPT-6 Luna | User reported the `build-test` checks failed and selected a temporary workaround while M2/M3's referenced table migrations are pending. Full text: M4-09 below. | Kept PostgreSQL-backed integration tests enabled for available module branches while deferring only the Notifications and Reconciliation Alembic branches in CI. | Temporary: CI had been applying all migration heads, but `settlement_file` references the not-yet-created `biller.id` and notification references the not-yet-created `payment.id`. The CI workflow now identifies the two deferred branches explicitly; remove the setting and restore full-head migration testing after M2/M3 migrations land. |
| M4-10 | 2026-12-16 | Member 4 | Phase 2 Step 3 (notification delivery tests, TDD red phase) | Copilot Chat (model not recorded) | TDD-coach prompt asking for failing pytest cases and minimal importable `NotImplementedError` stubs for notification event handling, duplicate suppression, provider isolation, retries, and statuses. Full text: M4-10 below. | Added eight focused behavior tests, notification collaborators/fakes, and a listener stub. | Red phase verified: all eight tests failed at the unimplemented `NotificationListener.handle()` with `NotImplementedError`, not import errors; Ruff passed. |
| M4-11 | 2026-12-16 | Member 4 | Phase 2 Step 3 (notification delivery implementation, TDD green phase) | Copilot Chat (model not recorded) | Senior Python engineer prompt asking to implement the supplied tests/stubs using Observer for subscription and Command for sending/retrying, without changing tests. Full text: M4-11 below. | Implemented `NotificationListener`, `SendNotificationCommand`, provider-error handling, retry scheduling, and duplicate-event suppression; the fake provider failure now uses the explicit `ChannelProviderError` type. | Accepted: the eight focused notification tests pass; the full suite passed (107 passed, 62 skipped), Ruff passed, and an event-bus smoke check confirmed delivery to both channels. |
| M4-12 | 2026-12-16 | Member 4 | Phase 2 Step 4 (providers, templates, Observer wiring, Command, status endpoint) | Copilot Chat (model not recorded) | Structured implementation prompt specifying the SQLAlchemy repository, SMS/push mocks and environment modes, English templates, notification status endpoint, and event-bus registration. Full text: M4-12 below. | Added the SQL repository with duplicate suppression and attempt-error persistence, mock providers, English message templates, authenticated status route, Observer registration function, and focused tests. | Verified locally: `pytest` passed (117 passed, 62 skipped), Ruff passed, and the endpoint appears in OpenAPI. The prompt did not define endpoint authorization; after clarification, CUSTOMER access is scoped to the caller's payment and SUPPORT can inspect any payment. The route assumes the external payment table has `reference` and `payer_id`; confirm those columns with M2. |
| M4-13 | 2026-12-16 | Member 4 | Phase 2 Step 5 (Reconciliation, Template Method and nightly job) | Copilot Chat, model not recorded | Structured prompt requesting tests first, CSV reconciliation, nightly scheduling and report/run endpoints. Full text: M4-13 below. Follow-ups: "what is the amount mismatch ?", "what do you think is the best solution here ?", and "okay do that". | Added tests and a Template Method settlement reconciler, SQLAlchemy report repository, nightly job, and ADMIN/SUPPORT routes. The follow-up decision made amount mismatches reportable as `AMOUNT_MISMATCH`, with exact PayLink and settlement amounts stored and returned. | Accepted with clarifications: added `payment_id` to `PaymentView`, used `biller.code`, validated `paid_at`, and injected the file-path resolver. Amount mismatches now add a report difference rather than aborting the run; migration `reconciliation_0002` adds the type and PayLink amount column. Full suite: 113 passed, 62 skipped; Ruff passed; PostgreSQL migration execution remains unverified. Non-completed/non-failed payment states still fail fast pending agreement with M2. |
| M4-14 | 2026-12-16 | Member 4 | Phase 2 Step 6 (event-broker architecture decision) | Copilot Chat, model not recorded | Structured architecture-decision prompt comparing RabbitMQ, Redis Streams and the in-process bus across durability, acknowledgements/retries, dead letters, Compose operations, Python client maturity and two-consumer fit; requested Context, Options, Decision and Consequences, with uncertainties stated. Full text: M4-14 below. | Created `docs/adr/0001-event-driven-broker.md`, comparing all three options and recommending RabbitMQ for broker-enabled deployments while retaining the in-process bus for local use and tests. | Used as the basis for the Step 6 implementation. The ADR remains Proposed; live broker behavior and Python 3.12 deployment compatibility have not been verified. |
| M4-15 | 2026-12-16 | Member 4 | Phase 2 Step 6 (RabbitMQ bus and workers) | Copilot Chat, model not recorded | Structured implementation prompt requesting a broker-backed event bus, JSON event serialization, durable consumer queues, manual ack, retry/DLQ handling, separate worker entrypoints, settings, and fake-channel tests. Full text: M4-15 below. The ADR recommendation resolved the broker choice to RabbitMQ. | Added Pika-backed `BrokerEventBus`, factory/settings, Notifications and Reconciliation worker entrypoints, Reconciliation event wiring, and focused tests. | Implemented and locally verified: full suite 145 passed, 62 skipped; Ruff, compileall and worker imports passed. Retries are three after the initial attempt, then DLQ. Live RabbitMQ testing is pending; M2 still needs to wire the publisher and expose `payment_query_for_worker()`, and notification provider retries use in-memory timers. |
| M4-16 | 2026-12-17 | Member 4 | Phase 2 Step 7 (full Compose stack) | Claude Code | Senior DevOps engineer prompt: Dockerfile (app), Dockerfile.worker and the complete docker-compose.yml with db, broker, app, notifications-worker, reconciliation-worker and three mock billers; healthchecks, depends_on service_healthy, named volumes, local defaults, `alembic upgrade heads` before uvicorn. Full text: M4-16 below. | Six images (app, worker, three mock billers) started with `docker compose up -d --build --wait` under RabbitMQ; app reaches the mocks on port 9000 inside the network, host ports 8101-8103. | Fixed: the first run caught three real bugs the unit tests missed: `httpx` was only in requirements-dev.txt so the app image failed to import the biller adapters; ORM cross-module ForeignKeys (`notification.payment_id`, `settlement_file.biller_id`, `reconciliation_difference.payment_id`) crashed the workers because each module has its own metadata; PostgreSQL typed-parameter error on `:biller_code IS NULL`. All fixed; stack verified end-to-end (payment completes, SMS and push delivered through RabbitMQ, refund path, reconciliation API and reports). |
| M4-17 | 2026-12-17 | Member 4 | Phase 2 Step 8 (CI deploy workflow) | Claude Code | DevOps engineer prompt: update `.github/workflows/ci.yml` (build-test adds postgres:16 service, runs all tests, publishes the coverage artifact, builds every image with `docker compose build`; deploy on main, needs build-test, self-hosted, tags images with the commit SHA, runs `scripts/healthcheck.sh` polling `/health` every 5 s for up to 120 s, rolls back on failure), `scripts/rollback.sh` redeploying the previous commit SHA from a file on the runner, and `docs/deployment.md`. Full text: M4-17 below. | Updated the workflow (build-test + deploy with SHA image tags, healthcheck and rollback), added `scripts/healthcheck.sh` and commit-SHA state in `scripts/rollback.sh`, wrote `docs/deployment.md` and the reference in the README. | Accepted: the workflow has `build-test` (postgres:16 service, all tests with the 70% gate, `coverage.xml` uploaded as the `coverage-report` artifact even on failure, `docker compose build` for every image) and `deploy` (main only, `needs: build-test`, `[self-hosted, linux]`, tag images with `${GITHUB_SHA}`, `scripts/healthcheck.sh` polling `/health` every 5 s for up to 120 s, `scripts/rollback.sh` when the health check fails). Rollback uses the previous SHA in `~/.paylink-deploy/previous_sha`, recreates the stack without rebuilding and re-runs the health check. Scripts tested against Docker: deploy tagged every image with the SHA and recorded `current_sha`/`previous_sha`; rollback restored the previous tags and re-checked health; a closed port made the health check exit 1 after 120 s; `deploy.sh` without a SHA exits 2. `actions/checkout@v4`, `actions/setup-python@v5`, `actions/upload-artifact@v4` are the pinned majors used (checkout/setup-python already worked in the earlier runs; upload-artifact v4 is the current major). docs/deployment.md replaces the Step 7 local-deploy note; the README links to it. The workflow itself was not run on GitHub from here (no self-hosted runner in this session). |
| M4-18 | 2026-12-17 | Member 4 | Phase 2 Step 9 (hard cases 5 and 7 tests) | Claude Code | QA engineer prompt: one pytest file per hard case. Hard case 5 (SMS provider down when a payment completes): assert publishing returns normally, the fake payment state is still Completed, the SMS has 4 attempts and status UNDELIVERED, the push is SENT. Hard case 7 (settlement file lists a payment PayLink has as Failed): assert the report exists, exactly one difference of type LISTED_BUT_FAILED, naming the right payment reference. Then list any other untested behaviour of Notifications and Reconciliation. Full text: M4-18 below. | Added `tests/hard_cases/test_hc5_sms_provider_down.py` and `tests/hard_cases/test_hc7_settlement_lists_failed_payment.py`, plus a small `tests/fakes/payment_service.py` (`FakePaymentService` was named in the prompt but did not exist in the repo). | Accepted: both hard-case files pass with the existing production code unchanged; the untested behaviour list is in the reply. |
| M4-19 | 2026-12-18 | Member 4 | Phase 2 Step 10 (Observer pattern note) | Claude Code | Senior software engineer prompt explaining the Observer pattern: three sentences on what is wrong with the direct-call payment handler (a payment handler calling the SMS and push providers directly), refactor to Observer (payment code publishes an event, SMS and push handlers subscribe), and list the risks (errors in a handler, ordering, duplicates). Full text: M4-19 below. | Wrote `docs/patterns/observer.md` with the problem, the direct-call code before, the AI prompt and answer, the critique and the final code from `events/bus.py`, `events/events.py`, `notifications/application/listener.py` and `payment_processing`; linked it in `docs/patterns/README.md`. | Accepted: the Observer refactor already exists in the code (`InProcessEventBus`/`BrokerEventBus`, `PaymentCompleted`/`PaymentFailed`/`PaymentUnknown`, `NotificationListener.subscribe`, publishing after commit), so this step records the note the README already promised ("Member 4's note"); no production code changed. |
| M4-20 | 2026-12-18 | Member 4 | Phase 2 Step 10 (pipeline and rollback report section) | Claude Code | Technical writer prompt: one-page description for the final report of the CI pipeline — what runs on every push, what runs on main, how the health check works, and the rollback step (when it runs, what it restores, how to run it by hand) — describing only what is in `ci.yml`, `scripts/healthcheck.sh`, `scripts/rollback.sh` and `docs/deployment.md`, then listing mismatches between the files and the description. Full text: M4-20 below. | Wrote `docs/pipeline-and-rollback.md` from the four files plus `scripts/deploy.sh` (which `ci.yml` calls; the context placeholders were not pasted, so the repo files were used), with the mismatch list. | Accepted: no pipeline or production files changed; mismatches found are listed in the reply (rollback runs only when the health-check step fails, rollback deletes `previous_sha`, the poller checks only the app and not the mock billers, rollback does not revert database migrations). |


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


### Full prompts (Member 2)

Prompts were written in Egyptian Arabic; the English translation used in the table is given under each original.

<details>
<summary>M2-01: use case diagram (initial prompt)</summary>

```text
@"PayLink_Year_Work_Project.pdf" make usecase digram using PlantUML 3.2 Functional requirements
```

</details>

<details>
<summary>M2-02: improve the layout</summary>

```text
الاسهم متداخله في بعض حاول تحسن الشكل
(The arrows overlap each other, try to improve the look.)
```

</details>

<details>
<summary>M2-03: separate the FR-4 use case</summary>

```text
في fr 4 ال agent and coustomer عندهم نفس اليوز كيس و دا غلط ممكن تفصلهم
(In FR-4 the agent and the customer have the same use case and that is wrong, can you separate them?)
```

</details>

<details>
<summary>M2-04: FR-8 actors and breakdown</summary>

```text
ليه في fr 8 الكستمر و ال billers sys مرتبطين بيها ؟
(Why are the customer and the biller system both linked to FR-8?)

مش المفروض ال fr تتفصل اكتر عشان مهمه؟
(Shouldn't this FR be broken down more because it is important?)
```

</details>

<details>
<summary>M2-05: FR-11 life cycle in the use case diagram</summary>

```text
fr 11 معملتش انت اللايف سايكل بالتفصيل ياريت تعملها
(You did not do the FR-11 life cycle in detail, please do it.)

انا عايزها جوا ال يوز كيس ديجرام واحد كلهم
(I want it inside the one use case diagram, all of them.)

[then the previous version was re-uploaded with:]
هنشتغل ع دا خلاص
(We will work on this one.)
```

</details>

<details>
<summary>M2-06: FR-19 extend target</summary>

```text
ليه fr 19 بت اسكتند 18 مش المفروض من 9 و 11
(Why does FR-19 extend FR-18? Shouldn't it extend FR-9 and FR-11?)
```

</details>

<details>
<summary>M2-07: FR-26 actor</summary>

```text
مش 26 السيتم هو اللي بيعمله ملهاش اكتور ؟
(Isn't FR-26 done by the system? It has no actor?)

كانت غلطه يعني ؟
(So it was a mistake?)
```

</details>

<details>
<summary>M2-08: payment state diagram</summary>

```text
payment state diagram (exactly the sec. 2.5 transitions)

لا انا عايزها pdf
(No, I want it as PDF.)

عايز payment state code بتاع puml
(I want the payment state code in puml.)
```

</details>

<details>
<summary>M2-09: pay-a-bill sequence diagram</summary>

```text
"pay a
bill" sequence diagram (9 steps incl. hold, biller call, timeout to Unknown)
pdf
```

</details>

<details>
<summary>M2-10: user stories</summary>

```text
7 user
stories (pay a bill, idempotency, life cycle, hold and release, Unknown and retries,
limits, velocity block, support search and block; merge related FRs);

عايزها في فايل .md
(I want it in a .md file.)

في تفاصيل اكتر انت مش ذاكرها
(There are more details you are not mentioning.)

[then 4 trimming prompts, each quoting the part to remove, followed by:]
شيل دي ملهاش لزمه      (Remove this, it is not needed.)   -> Business rules table
شيل دول                 (Remove these.)                     -> Priority, Hard cases and Module(s) columns
شيل الهارد كيس في كل يوزر استوري (Remove the hard cases in every user story.)
شيل دول                 (Remove these.)                     -> Source line and intro notes
```

</details>

<details>
<summary>M2-11: NFRs</summary>

```text
NFRs:
performance (100 payments/sec for 1 min), Unknown within 10 s timeout

انا عايز nfr بس
(I want NFR only.)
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

<details>
<summary>M4-07: Phase 2 Step 2 (Notifications and Reconciliation persistence)</summary>

```
ROLE
You are a senior backend engineer who knows SQLAlchemy 2 and Alembic.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/
  (presentation), application/ and domain/ (business logic), infrastructure/ (data access) and an
  api.py public interface. Notifications and Reconciliation are event-driven: Payment Processing
  publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add
  other patterns.
- All money uses exact Decimal, never float.
- Each bounded context owns its tables and has its own Alembic branch label (notifications,
  reconciliation).
- Tables to create (PostgreSQL types, NUMERIC(19,2) for money, TIMESTAMPTZ for times, UUID primary
  keys):
  notification: id, payment_id (FK payment.id), channel (SMS, PUSH or EMAIL), event_type
  (PAYMENT_COMPLETED or PAYMENT_FAILED), template_code, body text, status (PENDING, SENT or
  UNDELIVERED), attempt_count int (0 to 4), created_at, updated_at. UNIQUE (payment_id, channel,
  event_type).
  notification_attempt: id, notification_id (FK notification.id), attempt_number (1 = first attempt,
  2 to 4 = retries), outcome (SENT or FAILED), provider_error nullable, attempted_at. UNIQUE
  (notification_id, attempt_number).
  settlement_file: id, biller_id (FK biller.id), business_date date, file_name, received_at. UNIQUE
  (biller_id, business_date).
  settlement_entry: id, settlement_file_id (FK settlement_file.id), payment_reference, amount
  NUMERIC(19,2). UNIQUE (settlement_file_id, payment_reference). No FK to payment (the file may list
  unknown references).
  reconciliation_report: id, settlement_file_id (FK settlement_file.id, UNIQUE), generated_at.
  reconciliation_difference: id, report_id (FK reconciliation_report.id), payment_id nullable
  (FK payment.id), settlement_entry_id nullable (FK settlement_entry.id), difference_type
  (LISTED_BUT_FAILED, COMPLETED_NOT_LISTED or UNKNOWN_REFERENCE). CHECK that payment_id or
  settlement_entry_id is not null.

TASK
Write the SQLAlchemy 2 models (typed Mapped columns) in
modules/notifications/infrastructure/models.py and
modules/reconciliation/infrastructure/models.py, and one Alembic revision per module with upgrade
and downgrade.

CONSTRAINTS
- The payment, biller tables belong to other members: reference them by name only, do not define
  them.
- Use CHECK and UNIQUE constraints exactly as listed. No data migrations.
- If anything is unclear, list it as a question at the end instead of guessing.

OUTPUT FORMAT
Each file in its own code block with its path as the heading, then the commands to apply and revert
the migration
```

</details>

<details>
<summary>M4-06: Phase 2 Step 1 (contracts, Observer event bus and fakes)</summary>

```
ROLE
You are a senior Python backend engineer.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/
  (presentation), application/ and domain/ (business logic), infrastructure/ (data access) and an
  api.py public interface. Notifications and Reconciliation are event-driven: Payment Processing
  publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add
  other patterns.
- All money uses exact Decimal, never float.
- I own Notifications and Reconciliation. M1 owns Accounts and Wallet, M2 owns Payment Processing,
  M3 owns the mock billers. I must work without them, using fakes.
- Events (frozen dataclasses): PaymentCompleted(payment_id, reference, payer_id, biller_code,
  amount: Decimal, occurred_at), PaymentFailed(same fields + reason), PaymentUnknown(same fields as
  PaymentCompleted), SettlementFileReceived(biller_code, business_date, file_path).
- Interfaces (typing.Protocol): EventPublisher.publish(event); EventBus.subscribe(event_type,
  handler); PaymentQuery.payments_for_day(biller_code, date) ->
  list[PaymentView(reference, state, amount)]; Accounts.get_contact(user_id) ->
  Contact(phone, push_token).

TASK
1. src/paylink/events/events.py with the events above and src/paylink/events/bus.py with
   InProcessEventBus: the Observer pattern (subscribe and publish). A handler that raises must not
   stop the other handlers and must not raise to the publisher; log the error.
2. api.py Protocols in modules/notifications and modules/reconciliation, using the interfaces above.
3. tests/fakes/: FakePaymentQuery, FakeAccounts, FakeEventPublisher (records published events).
4. pytest tests for the bus: all subscribers are called, a failing handler does not stop the others,
   an event with no subscribers is fine.

CONSTRAINTS
- Standard library and pytest only. No database yet. Type hints everywhere. Small files.
- Do not add any pattern other than Observer.

OUTPUT FORMAT
A tree, then each file in its own code block with its path as the heading, then the exact commands to
run the tests.
```

</details>

<details>
<summary>M4-09: Temporary CI workaround for pending cross-module migrations</summary>

```
The build-test checks fail because the Notifications and Reconciliation migrations reference
payment.id and biller.id before the migrations that create those tables exist. Keep the PostgreSQL
integration tests running for the other modules, but temporarily defer only the Notifications and
Reconciliation migration branches in CI. Make the workaround explicit and easy to remove when M2/M3
add their table revisions; do not create placeholder payment or biller tables.
```

</details>

<details>
<summary>M4-13: Phase 2 Step 5 (Reconciliation, Template Method and nightly job)</summary>

```text
ROLE
You are a senior Python backend engineer who writes tests first.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.
- All money uses exact Decimal, never float.
- Reconciliation module. PayLink payments come from PaymentQuery.payments_for_day(biller_code, date) ->
  list[PaymentView(reference, state, amount)]. States: Initiated, FundsHeld, SentToBiller, Completed, Rejected,
  Failed, Unknown, Refunded.
- Settlement file: CSV with the header payment_reference,amount,paid_at, one file per biller per day.
- Tables: settlement_file, settlement_entry, reconciliation_report (one per settlement file, created even with zero
  differences), reconciliation_difference. Difference types: LISTED_BUT_FAILED (the file lists a payment that PayLink
  has as Failed: hard case 7), COMPLETED_NOT_LISTED (PayLink has it Completed but the file does not list it),
  UNKNOWN_REFERENCE (the file lists a reference PayLink does not have).

TASK
1. Write pytest tests first: one per difference type, a file where everything matches (report with zero
   differences), a malformed row (raise SettlementFileError and save no report), and running the same file twice
   (still one report).
2. Implement the Template Method pattern: an abstract SettlementReconciler.run(biller_code, business_date,
   file_path) that calls load(), parse() (abstract), match(), build_report() and save() in a fixed order, and
   CsvSettlementReconciler that implements parse().
3. A nightly job function run_nightly(biller_codes, date) and a FastAPI router: GET
   /reconciliation/reports?date=&biller= and POST /reconciliation/runs with biller_code and business_date.

CONSTRAINTS
- Amounts are Decimal. Compare amounts exactly. No pattern other than Template Method.
- Do not call other modules except through PaymentQuery.
- If anything is ambiguous (for example amount differences), list it as a question at the end instead of guessing.

OUTPUT FORMAT
Tests first, then the code. Each file in its own code block with its path as the heading, then the command to run
the tests.
```

Follow-up decision: treat amount mismatches as a reportable `AMOUNT_MISMATCH` difference, persist and return both
amounts, and continue the reconciliation run rather than aborting it.
</details>

<details>
<summary>M4-10: Phase 2 Step 3 (notification delivery tests, TDD red phase)</summary>

```
ROLE
You are a test-driven-development coach who writes tests before code.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/
  (presentation), application/ and domain/ (business logic), infrastructure/ (data access) and an
  api.py public interface. Notifications and Reconciliation are event-driven: Payment Processing
  publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add
  other patterns.
- All money uses exact Decimal, never float.
- Notifications module. A listener receives payment events from the event bus and sends messages
  through a channel provider (SMS and push). Providers are injected, so tests use fakes.
- Rules: PaymentCompleted -> one SMS and one push. PaymentFailed -> one SMS and one push, the body
  includes the failure reason. PaymentUnknown -> no message. A duplicate event for the same payment
  sends nothing more. If a provider fails, retry 3 times after the first failed attempt (4 attempts
  in total), then mark the notification UNDELIVERED. If a retry succeeds, stop and mark it SENT. A
  provider failure must never raise to the publisher and never change the payment.- Notification
  statuses: PENDING, SENT, UNDELIVERED. Retries use an injected scheduler, so tests need no waiting.

TASK
Write ONLY failing pytest tests (no implementation) for the rules above, plus the smallest stubs
needed so the tests import (classes and methods that raise NotImplementedError). Use fakes:
FakeSmsProvider (a queue of outcomes: ok, ProviderDown), FakePushProvider,
InMemoryNotificationRepository, FakeRetryScheduler (records the delays), and
FakeAccounts.get_contact. Name each test after the rule it checks.

CONSTRAINTS
- Tests must fail because the behaviour is missing (NotImplementedError or an assertion), not
  because of an import error.
- Cover each rule above, including: exactly 4 attempts then UNDELIVERED; stop early when a retry
  succeeds; the push is still SENT when the SMS fails; a duplicate event sends nothing.
- No implementation logic in the stubs.

OUTPUT FORMAT
Each file in its own code block with its path as the heading, then the command that runs the tests
and the failures I should expect to see.
```

</details>

<details>
<summary>M4-11: Phase 2 Step 3 (notification delivery implementation, TDD green phase)</summary>

```
ROLE
You are a senior Python engineer practising test-driven development.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/
  (presentation), application/ and domain/ (business logic), infrastructure/ (data access) and an
  api.py public interface. Notifications and Reconciliation are event-driven: Payment Processing
  publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add
  other patterns.
- All money uses exact Decimal, never float.
- Here are my failing tests and the stubs: [PASTE THE TESTS AND STUBS]

TASK
Write the minimum code that makes all tests pass. Use the Observer pattern for the listener that
subscribes to the event bus, and the Command pattern for sending and retrying: a
SendNotificationCommand object with an attempt counter that the retry scheduler can run again.

CONSTRAINTS
- Do not change the tests. If a test looks wrong, say so and explain instead of editing it.
- Exact Decimal for amounts. No new libraries. No pattern other than Observer and Command.
- Small functions, type hints, ruff line length 100.

OUTPUT FORMAT
1. Each changed file in its own code block with its path as the heading.
2. A short list of what you would refactor next (do not do it yet).
```

</details>

<details>
<summary>M4-12: Phase 2 Step 4 (providers, templates, Observer wiring, Command, status endpoint)</summary>

```
ROLE
You are a senior Python backend engineer.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/
  (presentation), application/ and domain/ (business logic), infrastructure/ (data access) and an
  api.py public interface. Notifications and Reconciliation are event-driven: Payment Processing
  publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add
  other patterns.
- All money uses exact Decimal, never float.
- Notifications module with tested domain logic (the retry policy and SendNotificationCommand
  already exist).
- Tables: notification and notification_attempt (SQLAlchemy models already exist).
- Recipient data comes from Accounts.get_contact(user_id) -> Contact(phone, push_token).

TASK
1. infrastructure/repository.py: SQLAlchemy 2 repository implementing the existing repository
   Protocol. It must rely on the UNIQUE (payment_id, channel, event_type) constraint to ignore a
   duplicate notification.
2. infrastructure/providers.py: MockSmsProvider and MockPushProvider. Mode from the environment
   variable SMS_PROVIDER_MODE (ok, down, flaky). They only log the message; down raises ProviderDown;
   flaky fails every second call.
3. domain/templates.py: English message templates for completed and failed (include reference,
   amount, and the reason for failed). Templates are plain data so a new language is a new dictionary.
4. api/router.py: FastAPI router GET /payments/{reference}/notifications returning channel,
   event_type, status, attempt_count, last_error for each notification.
5. Wire the listeners to the event bus (Observer) in one function register_notifications(bus, ...).

CONSTRAINTS
- No pattern other than Observer and Command (already used).
- Handlers must never raise to the publisher.
- If something is unclear, list it as a question at the end instead of guessing.

OUTPUT FORMAT
PayLink Phase 2: Member 4 Steps and Prompts Page 5
Each file in its own code block with its path as the heading, then curl commands to try the endpoint.
```


</details>

<details>
<summary>M4-14: Phase 2 Step 6 (event-broker architecture decision)</summary>

```text
ROLE
You are a software architect writing an architecture decision record.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.
- All money uses exact Decimal, never float.
- Two consumers (Notifications, Reconciliation) must receive events from the app. A payment must complete even when
  the SMS provider or a consumer is down. Consumers must tolerate duplicate events. Everything runs in Docker
  Compose on one machine.
- Options to compare: RabbitMQ, Redis Streams, and keeping the in-process bus.

TASK
Write an ADR with: Context, Options (at least these 3, each with pros and cons), Decision, Consequences. Compare on:
durability, acknowledgements and retries, dead-letter handling, operations effort in Compose, Python client
maturity, and fit with two consumers. Recommend one and say what would make you change the decision.

CONSTRAINTS
- Maximum one page. Plain words. Do not invent benchmark numbers.
- Say clearly where you are unsure.

OUTPUT FORMAT
Markdown for docs/adr/000X-event-driven-broker.md.
```

Result: the ADR recommends RabbitMQ for broker-enabled deployments and retains the in-process bus for tests and local
development. It describes operational costs and open questions without inventing performance figures.
</details>

<details>
<summary>M4-15: Phase 2 Step 6 (RabbitMQ bus and workers)</summary>

```text
ROLE
You are a senior Python backend engineer.

CONTEXT
- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.
- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.
- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.
- All money uses exact Decimal, never float.
- An EventPublisher/EventBus interface and an InProcessEventBus already exist. Events: PaymentCompleted,
  PaymentFailed, PaymentUnknown, SettlementFileReceived (frozen dataclasses).
- Broker chosen in the ADR: [RABBITMQ OR REDIS STREAMS]. Notifications and Reconciliation become worker processes
  that run the same code base in separate containers.

TASK
1. BrokerEventBus implementing the same interface: JSON serialisation of events (Decimal as string), a topic
   exchange or stream per event type, durable queues notifications and reconciliation.
2. Consumers: manual acknowledgement, 3 retries then a dead-letter queue. Consumers are idempotent because the
   database has UNIQUE constraints; a duplicate event is acknowledged and ignored.
3. Worker entry points: python -m paylink.workers.notifications and
   python -m paylink.workers.reconciliation.
4. Settings: EVENT_BUS=inprocess|broker (default inprocess) and BROKER_URL.
5. Tests: a serialisation round-trip for every event, and consumer behaviour with a fake channel (ack on success,
   retry on error, dead-letter after 3 failures). Skip any test that needs a real broker unless the broker is
   available.

CONSTRAINTS
- Do not change the Observer interface that other modules already use.
- No pattern other than Observer. State your assumptions and any library you add.

OUTPUT FORMAT
Each file in its own code block with its path as the heading, then how to run a worker locally.
```

Result: RabbitMQ was selected based on the ADR recommendation. The implementation adds Pika, a broker bus, worker
entrypoints, queue retries and DLQs, and fake-channel tests. Retry behavior is three retries after the initial
delivery. Live RabbitMQ testing remains pending; Payment Processing producer wiring and M2's worker-safe
`PaymentQuery` factory are not yet available.
</details>

<details>
<summary>M4-16: Phase 2 Step 7 (full Compose stack)</summary>

```text
ROLE
You are a senior DevOps engineer who writes Docker Compose files.

CONTEXT- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.- All money uses exact Decimal, never float.- Components: app (FastAPI on port 8000), db (postgres:16), broker ([RABBITMQ OR REDIS]), notifications-worker and
  reconciliation-worker (same code, command python -m paylink.workers.<name>), and three mock billers built from
  mock_billers/electroco, mock_billers/aquaco and mock_billers/topupnet (each has its own Dockerfile and listens on
  its own port).- The mock billers write settlement files into a shared named volume settlements; the reconciliation worker reads it.- A Dockerfile and docker-compose.yml already exist with app and db only; the compose file works with no .env file.

TASK
Write Dockerfile (app, python:3.12-slim), Dockerfile.worker, and the complete docker-compose.yml with: healthchecks for
db, broker and app; depends_on with condition service_healthy; named volumes for the database and settlements;
environment variables with safe local defaults; the app runs alembic upgrade heads before uvicorn starts.

CONSTRAINTS- Everything must work from a clean clone with docker compose up --build and no .env file.- No real secrets. Compatible version ranges; say if you are unsure about a version.- Keep images small (slim, no build tools in the final image).

OUTPUT FORMAT
Each file in its own code block with its path as the heading, then the commands to start, check and stop the stack.
```

Result: the Compose stack runs db (postgres:16), broker (RabbitMQ 3.13), app, both workers and the three
protocol-faithful mock billers (M3's shared `mock_billers/Dockerfile` with `BILLER_APP` per service), all on port
9000 inside the network, published on 127.0.0.1:8101-8103 on the host. `Dockerfile.worker` runs
`python -m paylink.workers.<name>`; the app image runs `alembic upgrade heads` before uvicorn. Runtime proof:
`docker compose up -d --build --wait` is healthy on all eight services; a payment completes and both SMS and PUSH
notifications are SENT through RabbitMQ; an AquaCo refusal ends Refunded with failure notifications; reconciliation
`POST /reconciliation/runs` and `GET /reconciliation/reports` work. Found and fixed during the test: `httpx` moved to
requirements.txt; cross-module ORM ForeignKeys replaced by plain UUID columns (the DB FKs stay in the migrations);
a PostgreSQL bind-parameter type fix in the reconciliation repository. Added CI `deploy` job (main, self-hosted),
`scripts/deploy.sh` and `scripts/rollback.sh` with health checks and documented rollback
(`docs/deployment/local-deploy.md`).
</details>

<details>
<summary>M4-17: Phase 2 Step 8 (CI deploy workflow)</summary>

```text
ROLE
You are a DevOps engineer who writes GitHub Actions workflows.

CONTEXT- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.- All money uses exact Decimal, never float.- The repository has .github/workflows/ci.yml with one job named exactly "build-test" (it is a required status check
  on main): checkout, setup-python 3.12 with pip cache, install requirements-dev.txt, ruff check ., pytest with
  --cov=src/paylink/modules --cov-fail-under=70, docker build.- The stack is started with docker compose (app, db, broker, two workers, three mock billers).

TASK
Update the workflow:
1. build-test (GitHub-hosted): add a postgres:16 service for the database tests, run all tests, publish the coverage
   report as an artifact, and build every image with docker compose build. Keep the job name build-test.
2. deploy (only on pushes to main, needs build-test, runs-on self-hosted): tag images with the commit SHA, run
   docker compose up -d --build, run scripts/healthcheck.sh (poll GET /health every 5 s for up to 120 s), and if it
   fails run scripts/rollback.sh.
3. scripts/rollback.sh: redeploy the previous commit SHA stored in a file on the runner, then run the health check.
4. docs/deployment.md: how a deploy works, how to run the rollback by hand, and how to check the stack is healthy.

CONSTRAINTS- No secrets in the repository. Official actions at a pinned major version; say if you are unsure about a version.- Bash scripts must stop on errors and print clear messages.- Do not add a deployment target other than Docker Compose on the self-hosted runner.

OUTPUT FORMAT
Each file in its own code block with its path as the heading, then where to see each job run in GitHub and what to do
when the health check fails.
```

Result: see the Verdict column above.
</details>

<details>
<summary>M4-18: Phase 2 Step 9 (hard cases 5 and 7 tests)</summary>

```text
ROLE
You are a QA engineer who writes clear, behaviour-focused pytest tests.

CONTEXT- Project "PayLink": a bill-payment and wallet backend (like Fawry) in Egypt. Python 3.12, FastAPI, SQLAlchemy 2,
  Alembic, PostgreSQL 16, pytest, ruff (line length 100), Docker Compose.- Architecture: a layered monolith cut into bounded contexts. Each module is a package with api/ (presentation),
  application/ and domain/ (business logic), infrastructure/ (data access) and an api.py public interface.
  Notifications and Reconciliation are event-driven: Payment Processing publishes events and they listen.- Design patterns: only classic GoF patterns (Observer, Command, Template Method, ...). Do not add other patterns.- All money uses exact Decimal, never float.- Hard case 5: the SMS provider is down when a payment completes. Required outcome: the payment still completes; the
  SMS is retried and finally marked undelivered.- Hard case 7: the nightly settlement file lists a payment PayLink has as Failed. Required outcome: the difference is
  flagged in the reconciliation report for support to review.- Available: InProcessEventBus, FakePaymentService (publishes PaymentCompleted and keeps the payment state),
  FakeSmsProvider (queue of outcomes), FakePushProvider, InMemoryNotificationRepository, FakePaymentQuery,
  CsvSettlementReconciler.

TASK
Write one test file per hard case. Hard case 5 must assert: publishing returns normally; the fake payment state is
still Completed; the SMS has 4 attempts and the status UNDELIVERED; the push is SENT. Hard case 7 must assert: the
report exists, it has exactly one difference of type LISTED_BUT_FAILED, and it names the right payment reference.
Then list any other behaviour of my two modules that has no test.

CONSTRAINTS- Test names state the rule. No sleeping or real time. No mocking of the code under test.- Do not change production code; report any bug you find instead.

OUTPUT FORMAT
Each test file in its own code block with its path as the heading, then the list of untested behaviour.
```

Result: see the Verdict column above.
</details>

<details>
<summary>M4-19: Phase 2 Step 10 (Observer pattern note)</summary>

```text
ROLE
You are a senior software engineer who explains design patterns.
 
CONTEXT- Python 3.12 / FastAPI. A payment handler calls the SMS and push providers directly (code below). Adding a channel
  means editing the payment handler, and a failing provider breaks the payment.- Observer (from the design patterns sheet): defines a one-to-many dependency so that when one object changes state,
  all its dependents are notified. Use it when several parts must react to the same event.
 
CODE BEFORE
[PASTE YOUR DIRECT-CALL VERSION HERE]
 
TASK
1. Explain in three sentences what is wrong with the code before.
2. Refactor it to the Observer pattern: the payment code publishes an event, the SMS and push handlers subscribe.
3. Say what could go wrong with your refactoring (for example errors in a handler, ordering, duplicates).
 
CONSTRAINTS- Use only the Observer pattern; do not add other patterns or frameworks.- Keep the code short. State any assumption you make.
 
OUTPUT FORMAT
Explanation, then the refactored code in code blocks with file paths, then a list of risks.
```

Result: see the Verdict column above.
</details>

<details>
<summary>M4-20: Phase 2 Step 10 (pipeline and rollback report section)</summary>

```text
ROLE
You are a technical writer for a DevOps pipeline.
 
CONTEXT- Below are my ci.yml, scripts/healthcheck.sh, scripts/rollback.sh and docs/deployment.md: [PASTE THEM]
 
TASK
Write a one-page description for the final report: what runs on every push, what runs on main, how the health check
works, and the rollback step (when it runs, what it restores, how to run it by hand). Then list anything in my files
that does not match your description.
 
CONSTRAINTS- Describe only what is in the files. Do not invent steps or tools. Maximum one page.
 
OUTPUT FORMAT
The section in Markdown, then the list of mismatches.
```

Result: see the Verdict column above.
</details>

