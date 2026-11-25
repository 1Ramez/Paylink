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

## Member 2

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|

## Member 3

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|

## Member 4

| ID | Date | Author | Stage | Tool and model | Prompt | Summary of answer | Verdict and why |
|----|------|--------|-------|----------------|--------|-------------------|-----------------|
| M4-01 | 2026-11-24 | Member 4 | DevOps (repo foundation) | Claude Sonnet 5.5 | Structured prompt (role, context, constraints, output format) asking for the repo folder and file structure as a zip, click-by-click steps to protect `main`, and whether to protect before or after the first push. Full text: M4-01 below. | A zip with the repo skeleton (8 empty module packages, docs with glossary, requirements template and 6 PlantUML stubs, PR template, README, .gitignore, .env.example), a tree view, numbered first-push and branch-protection steps, plan limitations for private repos (flagged as uncertain), and a verification checklist. | Accepted: the structure matched what was asked, it contained no Dockerfile, compose file, CI or app code as the constraints required, and it answered the push-before-protection question (push first, because protection blocks the first commit). |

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
