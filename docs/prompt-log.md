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
| M4-02 | 2026-11-25 | Member 4 | DevOps (runnable app and containers) | Claude Sonnet 5.5 | Structured prompt asking for the minimum runnable app and containers: FastAPI `/health`, `config.py`, one pytest test, requirements files, `pyproject.toml`, Dockerfile, `docker-compose.yml` (app + postgres:16 with healthcheck), `.dockerignore`, plus verification commands. Full text: M4-02 below. | Nine files, each in its own code block, plus commands to verify (`docker compose up --build`, a curl to `/health`, `pip install` and `pytest`). It used compatible version ranges and noted that image tags are floating. | Accepted: the file contents were used unchanged; `ruff check .` and `pytest` (1 passed) ran clean on my machine and the stack started. The verification commands needed Windows fixes: `source .venv/bin/activate` does not work in Command Prompt (use `.venv\Scripts\activate`), the curl must use `localhost` not `0.0.0.0`, and Docker Desktop must be running first. |
| M4-03 | 2026-11-25 | Member 4 | DevOps (CI pipeline) | Claude Sonnet 5.5 | Structured prompt asking for `.github/workflows/ci.yml` with one job named exactly `build-test` (checkout, Python 3.12 with pip cache, install, `ruff check .`, pytest with coverage, `docker build`), under 40 lines, plus where to see runs, what to do on failure, and a note on a 70% coverage threshold. Full text: M4-03 below. | A 22-line workflow with a comment per step, pinned `actions/checkout@v4` and `actions/setup-python@v5`, where to see runs, a failure table, and how to add `--cov-fail-under=70` later (not implemented). It said it was unsure whether those action versions are the newest majors. | Accepted: the file was used unchanged; the first run on `feat/ci` passed green in 37 seconds and the job is named `build-test`, so it can be required on `main`. The uncertain action versions worked, and I can bump them later if newer majors exist. |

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
