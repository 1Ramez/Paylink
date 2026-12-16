"""Settlement reconciliation using the Template Method pattern."""
import csv
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol
from uuid import UUID

from paylink.modules.reconciliation.api import PaymentQuery

LISTED_BUT_FAILED = "LISTED_BUT_FAILED"
COMPLETED_NOT_LISTED = "COMPLETED_NOT_LISTED"
UNKNOWN_REFERENCE = "UNKNOWN_REFERENCE"
AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
EXPECTED_HEADER = ["payment_reference", "amount", "paid_at"]


class SettlementFileError(Exception):
    """The settlement file is unreadable or does not match the required CSV format."""


class SettlementStateMismatch(Exception):
    """A listed payment is not in a state covered by the reconciliation rules."""


@dataclass(frozen=True)
class SettlementEntryData:
    payment_reference: str
    amount: Decimal


@dataclass(frozen=True)
class ReconciliationDifferenceData:
    difference_type: str
    payment_id: UUID | None
    payment_reference: str
    paylink_amount: Decimal | None = None
    settlement_amount: Decimal | None = None


@dataclass(frozen=True)
class ReconciliationReportData:
    biller_code: str
    business_date: date
    file_path: str
    entries: tuple[SettlementEntryData, ...]
    differences: tuple[ReconciliationDifferenceData, ...]


class ReportRepository(Protocol):
    def save(self, report: ReconciliationReportData) -> ReconciliationReportData: ...


class SettlementReconciler(ABC):
    """Fixed reconciliation algorithm; subclasses define only settlement parsing."""

    def __init__(self, payment_query: PaymentQuery, repository: ReportRepository) -> None:
        self.payment_query = payment_query
        self.repository = repository

    def run(
        self, biller_code: str, business_date: date, file_path: str
    ) -> ReconciliationReportData:
        content = self.load(file_path)
        entries = self.parse(content)
        differences = self.match(biller_code, business_date, entries)
        report = self.build_report(biller_code, business_date, file_path, entries, differences)
        return self.save(report)

    def load(self, file_path: str) -> str:
        try:
            return Path(file_path).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise SettlementFileError(f"Could not read settlement file: {file_path}") from exc

    @abstractmethod
    def parse(self, content: str) -> tuple[SettlementEntryData, ...]:
        """Parse a settlement file into validated entries."""

    def match(
        self,
        biller_code: str,
        business_date: date,
        entries: tuple[SettlementEntryData, ...],
    ) -> tuple[ReconciliationDifferenceData, ...]:
        payments = self.payment_query.payments_for_day(biller_code, business_date)
        payments_by_reference = {payment.reference: payment for payment in payments}
        if len(payments_by_reference) != len(payments):
            raise SettlementStateMismatch("PaymentQuery returned duplicate payment references.")

        entry_references = {entry.payment_reference for entry in entries}
        differences: list[ReconciliationDifferenceData] = []
        for entry in entries:
            payment = payments_by_reference.get(entry.payment_reference)
            if payment is None:
                differences.append(
                    ReconciliationDifferenceData(
                        UNKNOWN_REFERENCE, None, entry.payment_reference
                    )
                )
                continue
            if entry.amount != payment.amount:
                differences.append(
                    ReconciliationDifferenceData(
                        AMOUNT_MISMATCH,
                        payment.payment_id,
                        payment.reference,
                        payment.amount,
                        entry.amount,
                    )
                )
            if payment.state == "Failed":
                differences.append(
                    ReconciliationDifferenceData(
                        LISTED_BUT_FAILED, payment.payment_id, payment.reference
                    )
                )
            elif payment.state != "Completed":
                raise SettlementStateMismatch(
                    f"Listed payment {payment.reference} has unsupported state "
                    f"{payment.state!r}."
                )

        for payment in payments:
            if payment.state == "Completed" and payment.reference not in entry_references:
                differences.append(
                    ReconciliationDifferenceData(
                        COMPLETED_NOT_LISTED, payment.payment_id, payment.reference
                    )
                )
        return tuple(differences)

    def build_report(
        self,
        biller_code: str,
        business_date: date,
        file_path: str,
        entries: tuple[SettlementEntryData, ...],
        differences: tuple[ReconciliationDifferenceData, ...],
    ) -> ReconciliationReportData:
        return ReconciliationReportData(
            biller_code, business_date, file_path, entries, differences
        )

    def save(self, report: ReconciliationReportData) -> ReconciliationReportData:
        return self.repository.save(report)


class CsvSettlementReconciler(SettlementReconciler):
    """Reconciler for UTF-8 CSV settlement files."""

    def parse(self, content: str) -> tuple[SettlementEntryData, ...]:
        try:
            reader = csv.DictReader(content.splitlines(), strict=True)
            if reader.fieldnames != EXPECTED_HEADER:
                raise SettlementFileError(
                    "CSV header must be payment_reference,amount,paid_at."
                )

            entries: list[SettlementEntryData] = []
            seen_references: set[str] = set()
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise SettlementFileError("CSV contains a malformed row.")
                reference = row["payment_reference"].strip()
                amount_text = row["amount"].strip()
                paid_at_text = row["paid_at"].strip()
                if not reference or not amount_text or not paid_at_text:
                    raise SettlementFileError("CSV rows require all three values.")
                if reference in seen_references:
                    raise SettlementFileError(f"Duplicate payment reference: {reference}.")
                try:
                    amount = Decimal(amount_text)
                    if not amount.is_finite():
                        raise InvalidOperation
                    if abs(amount) >= Decimal("1e17") or amount.quantize(
                        Decimal("0.01")
                    ) != amount:
                        raise InvalidOperation
                except InvalidOperation as exc:
                    raise SettlementFileError(
                        f"Invalid amount for {reference}; amounts must fit Numeric(19, 2)."
                    ) from exc
                try:
                    datetime.fromisoformat(paid_at_text.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise SettlementFileError(
                        f"Invalid ISO-8601 paid_at value for {reference}."
                    ) from exc
                seen_references.add(reference)
                entries.append(SettlementEntryData(reference, amount))
            return tuple(entries)
        except csv.Error as exc:
            raise SettlementFileError("CSV contains malformed quoting.") from exc
