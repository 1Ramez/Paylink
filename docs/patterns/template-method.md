# Pattern note: Template Method (Settlement reconciliation, Member 4)

Folder: `src/paylink/modules/reconciliation/application/reconciler.py`.

## Problem
Nightly reconciliation compares one biller's settlement file with PayLink's payments of that
day. The steps are always the same (load the file, parse it, match payments, build a report,
save it), while the file format may differ per biller (CSV now, another format later). If every
biller format repeated the matching and report rules, the rules would drift apart and a fix in
one would miss the others.

## Code before
Without the pattern each format would carry a copy of the whole algorithm:

```python
def reconcile_electroco_csv(path):
    rows = parse_csv(path)            # format-specific
    payments = payments_for_day(...)
    differences = compare(rows, payments)   # duplicated
    save_report(...)                        # duplicated

def reconcile_aquaco_csv(path):
    rows = parse_csv(path, sep=";")   # format-specific
    payments = payments_for_day(...)
    differences = compare(rows, payments)   # duplicated
    save_report(...)                        # duplicated
```

## AI prompt and answer
Prompt (M4-13, Copilot Chat): "Reconciliation with the Template Method pattern: an abstract
SettlementReconciler.run that calls load, parse (abstract), match, build_report and save in a
fixed order; CsvSettlementReconciler implements parse; tests per difference type, malformed rows
and repeated runs." Answer: `SettlementReconciler` (ABC) with the fixed `run()` skeleton plus
`load`, `match`, `build_report` and `save`; `CsvSettlementReconciler` implements only `parse`
(header check, unique references, Decimal precision, ISO-8601 `paid_at`).

## Critique
- Kept: the order and the difference rules (`LISTED_BUT_FAILED`, `COMPLETED_NOT_LISTED`,
  `UNKNOWN_REFERENCE`, `AMOUNT_MISMATCH`) exist once in `SettlementReconciler`; a new file format
  is one `parse` implementation.
- Fixed in review: listed payments with a state other than Completed/Failed raise
  `SettlementStateMismatch`; the API maps it to 409 instead of silently reporting.
- Kept: `run()` loads and saves through injected `PaymentQuery` and `ReportRepository` ports, so
  the reconciler has no database or FastAPI dependency and is tested with fakes.
- Limit: `parse` may only parse text handed over by `load`; a binary or encrypted settlement file
  would need a `load` override as well.

## Final code (excerpts)
```python
class SettlementReconciler(ABC):
    def run(self, biller_code, business_date, file_path):
        content = self.load(file_path)
        entries = self.parse(content)                  # subclass step
        differences = self.match(biller_code, business_date, entries)
        report = self.build_report(biller_code, business_date, file_path, entries, differences)
        return self.save(report)

    @abstractmethod
    def parse(self, content: str) -> tuple[SettlementEntryData, ...]:
        """Parse a settlement file into validated entries."""


class CsvSettlementReconciler(SettlementReconciler):
    def parse(self, content: str) -> tuple[SettlementEntryData, ...]:
        reader = csv.DictReader(content.splitlines(), strict=True)
        if reader.fieldnames != EXPECTED_HEADER:
            raise SettlementFileError("CSV header must be payment_reference,amount,paid_at.")
        ...
```
Tests: `tests/reconciliation/test_reconciler.py` covers one test per difference type, malformed
rows, repeated runs and `AMOUNT_MISMATCH`; hard case 7 is
`tests/hard_cases/test_hc7_settlement_lists_failed_payment.py`.
