# PayLink

Bill-payment and wallet backend (Python 3.12, FastAPI, PostgreSQL). Year Work Project.

Run instructions are added when the app and Docker setup are merged.

## Structure

- `src/paylink/modules/`: one package per module (accounts_wallet, biller_catalog,
  payment_processing, biller_integration, fees_commissions, notifications, fraud_checks,
  reconciliation). Modules talk only through their public interface.
- `tests/`: unit and integration tests.
- `docs/`: requirements, glossary, and design sources in PlantUML (`docs/design/`).
- `.github/`: pull request template (CI workflow is added later).

## Team rules

- Never push to `main`; open a pull request and get a review from a teammate.
- Name the AI tool in the commit message when AI wrote more than half of a change.
- Never commit secrets or real personal data.
