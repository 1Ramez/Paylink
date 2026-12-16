from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from paylink.modules.reconciliation.api import PaymentView
from paylink.modules.reconciliation.application.reconciler import (
    AMOUNT_MISMATCH,
    CsvSettlementReconciler,
    SettlementFileError,
)

DAY = date(2026, 12, 15)
BILLER = "ELECTROCO"
PAYMENT_ID = UUID("00000000-0000-4000-8000-000000000001")


@dataclass(frozen=True)
class FakeDifference:
    difference_type: str
    payment_id: UUID | None
    payment_reference: str
    paylink_amount: Decimal | None = None
    settlement_amount: Decimal | None = None


@dataclass(frozen=True)
class FakeReport:
    biller_code: str
    business_date: date
    file_path: str
    entries: tuple[object, ...]
    differences: tuple[FakeDifference, ...]


class FakeRepository:
    def __init__(self) -> None:
        self.reports: list[FakeReport] = []

    def save(self, report: FakeReport) -> FakeReport:
        existing = next(
            (
                saved
                for saved in self.reports
                if (saved.biller_code, saved.business_date)
                == (report.biller_code, report.business_date)
            ),
            None,
        )
        if existing is not None:
            return existing
        self.reports.append(report)
        return report


def _payment(reference: str, state: str, amount: str, payment_id: UUID = PAYMENT_ID):
    return PaymentView(
        reference=reference,
        state=state,
        amount=Decimal(amount),
        payment_id=payment_id,
    )


def _csv_file(tmp_path: Path, rows: list[str]) -> Path:
    path = tmp_path / "settlement.csv"
    path.write_text(
        "payment_reference,amount,paid_at\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )
    return path


def _reconciler(payments: list[PaymentView], repository: FakeRepository):
    class PaymentQueryFake:
        def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]:
            return payments

    return CsvSettlementReconciler(PaymentQueryFake(), repository)


def test_file_lists_failed_payment_as_listed_but_failed(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, ["PL-FAILED,10.00,2026-12-15T10:00:00Z"])
    reconciler = _reconciler(
        [_payment("PL-FAILED", "Failed", "10.00")], repository
    )

    report = reconciler.run(BILLER, DAY, str(path))

    assert [difference.difference_type for difference in report.differences] == [
        "LISTED_BUT_FAILED"
    ]
    assert report.differences[0].payment_id == PAYMENT_ID


def test_completed_payment_missing_from_file_is_completed_not_listed(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, [])
    reconciler = _reconciler(
        [_payment("PL-COMPLETED", "Completed", "20.00")], repository
    )

    report = reconciler.run(BILLER, DAY, str(path))

    assert [difference.difference_type for difference in report.differences] == [
        "COMPLETED_NOT_LISTED"
    ]
    assert report.differences[0].payment_id == PAYMENT_ID


def test_file_reference_missing_from_paylink_is_unknown_reference(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, ["PL-UNKNOWN,15.25,2026-12-15T10:00:00Z"])
    report = _reconciler([], repository).run(BILLER, DAY, str(path))

    assert [difference.difference_type for difference in report.differences] == [
        "UNKNOWN_REFERENCE"
    ]
    assert report.differences[0].payment_reference == "PL-UNKNOWN"
    assert report.differences[0].payment_id is None


def test_matching_payments_create_report_with_no_differences(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, ["PL-MATCH,352.50,2026-12-15T10:00:00Z"])
    reconciler = _reconciler(
        [_payment("PL-MATCH", "Completed", "352.50")], repository
    )

    report = reconciler.run(BILLER, DAY, str(path))

    assert report.differences == ()
    assert len(repository.reports) == 1


@pytest.mark.parametrize(
    "row",
    [
        "PL-BAD,not-a-decimal,2026-12-15T10:00:00Z",
        "PL-BAD,10.001,2026-12-15T10:00:00Z",
        "PL-BAD,10.00,not-a-timestamp",
        ",10.00,2026-12-15T10:00:00Z",
    ],
)
def test_malformed_row_raises_and_saves_no_report(tmp_path, row):
    repository = FakeRepository()
    path = _csv_file(tmp_path, [row])

    with pytest.raises(SettlementFileError):
        _reconciler([], repository).run(BILLER, DAY, str(path))

    assert repository.reports == []


def test_same_settlement_file_twice_still_creates_one_report(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, ["PL-MATCH,10.00,2026-12-15T10:00:00Z"])
    reconciler = _reconciler(
        [_payment("PL-MATCH", "Completed", "10.00")], repository
    )

    first = reconciler.run(BILLER, DAY, str(path))
    second = reconciler.run(BILLER, DAY, str(path))

    assert first is second
    assert len(repository.reports) == 1


def test_amount_mismatch_is_reported_with_both_exact_amounts(tmp_path):
    repository = FakeRepository()
    path = _csv_file(tmp_path, ["PL-MATCH,10.01,2026-12-15T10:00:00Z"])

    report = _reconciler(
        [_payment("PL-MATCH", "Completed", "10.00")], repository
    ).run(BILLER, DAY, str(path))

    assert len(report.differences) == 1
    difference = report.differences[0]
    assert difference.difference_type == AMOUNT_MISMATCH
    assert difference.payment_id == PAYMENT_ID
    assert difference.payment_reference == "PL-MATCH"
    assert difference.paylink_amount == Decimal("10.00")
    assert difference.settlement_amount == Decimal("10.01")
    assert len(repository.reports) == 1
