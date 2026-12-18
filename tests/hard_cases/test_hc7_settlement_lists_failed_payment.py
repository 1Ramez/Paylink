"""Hard case 7 (brief 2.7): the settlement file lists a payment PayLink has as Failed.

Required outcome: the difference is flagged in the reconciliation report for support to review.
"""
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from paylink.modules.reconciliation.api import PaymentView
from paylink.modules.reconciliation.application.reconciler import (
    LISTED_BUT_FAILED,
    CsvSettlementReconciler,
    ReconciliationReportData,
)
from tests.fakes.payment_query import FakePaymentQuery

DAY = date(2026, 12, 15)
BILLER = "ELECTROCO"
PAYMENT_REFERENCE = "PL-FAILED-1"
PAYMENT_ID = UUID("00000000-0000-4000-8000-000000000001")


class RecordingReportRepository:
    def __init__(self) -> None:
        self.reports: list[ReconciliationReportData] = []

    def save(self, report: ReconciliationReportData) -> ReconciliationReportData:
        self.reports.append(report)
        return report


def test_settlement_file_listing_a_failed_payment_flags_it_as_listed_but_failed(tmp_path: Path):
    query = FakePaymentQuery()
    query.add(
        BILLER,
        DAY,
        PaymentView(
            reference=PAYMENT_REFERENCE,
            state="Failed",
            amount=Decimal("10.00"),
            payment_id=PAYMENT_ID,
        ),
    )
    settlement_file = tmp_path / f"{BILLER}_{DAY.isoformat()}.csv"
    settlement_file.write_text(
        "payment_reference,amount,paid_at\n"
        f"{PAYMENT_REFERENCE},10.00,2026-12-15T10:00:00Z\n",
        encoding="utf-8",
    )
    repository = RecordingReportRepository()
    reconciler = CsvSettlementReconciler(query, repository)

    report = reconciler.run(BILLER, DAY, str(settlement_file))

    assert repository.reports == [report]
    assert len(report.differences) == 1
    difference = report.differences[0]
    assert difference.difference_type == LISTED_BUT_FAILED
    assert difference.payment_reference == PAYMENT_REFERENCE
    assert difference.payment_id == PAYMENT_ID
