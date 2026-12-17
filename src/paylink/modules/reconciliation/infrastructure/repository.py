"""SQLAlchemy repository for reconciliation reports."""
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import String, bindparam, select, text
from sqlalchemy.orm import Session

from paylink.modules.reconciliation.application.reconciler import (
    ReconciliationReportData,
    SettlementFileError,
)
from paylink.modules.reconciliation.infrastructure.models import (
    ReconciliationDifference,
    ReconciliationReport,
    SettlementEntry,
    SettlementFile,
)


class BillerNotFound(LookupError):
    """No biller has the requested biller code."""


class SqlReconciliationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def save(self, report: ReconciliationReportData) -> ReconciliationReportData:
        biller_id = self.session.execute(
            text("SELECT id FROM biller WHERE code = :code"), {"code": report.biller_code}
        ).scalar_one_or_none()
        if biller_id is None:
            raise BillerNotFound(report.biller_code)
        if not isinstance(biller_id, UUID):
            biller_id = UUID(str(biller_id))

        settlement_file = self.session.scalar(
            select(SettlementFile).where(
                SettlementFile.biller_id == biller_id,
                SettlementFile.business_date == report.business_date,
            )
        )
        if settlement_file is not None:
            existing_report = self.session.scalar(
                select(ReconciliationReport).where(
                    ReconciliationReport.settlement_file_id == settlement_file.id
                )
            )
            if existing_report is not None:
                return report
            raise SettlementFileError(
                "A settlement file already exists for this biller and date without a report."
            )

        settlement_file = SettlementFile(
            biller_id=biller_id,
            business_date=report.business_date,
            file_name=Path(report.file_path).name,
        )
        self.session.add(settlement_file)
        self.session.flush()

        entry_ids: dict[str, UUID] = {}
        for entry_data in report.entries:
            entry = SettlementEntry(
                settlement_file_id=settlement_file.id,
                payment_reference=entry_data.payment_reference,
                amount=entry_data.amount,
            )
            self.session.add(entry)
            self.session.flush()
            entry_ids[entry_data.payment_reference] = entry.id

        saved_report = ReconciliationReport(settlement_file_id=settlement_file.id)
        self.session.add(saved_report)
        self.session.flush()
        for difference in report.differences:
            self.session.add(
                ReconciliationDifference(
                    report_id=saved_report.id,
                    payment_id=difference.payment_id,
                    settlement_entry_id=entry_ids.get(difference.payment_reference),
                    difference_type=difference.difference_type,
                    paylink_amount=difference.paylink_amount,
                )
            )
        self.session.flush()
        return report

    def reports_for(
        self, business_date: date, biller_code: str | None
    ) -> list[dict[str, Any]]:
        rows = self.session.execute(
            text(
                """
                SELECT report.id AS report_id, biller.code AS biller_code,
                       settlement_file.business_date, report.generated_at
                FROM reconciliation_report AS report
                JOIN settlement_file ON settlement_file.id = report.settlement_file_id
                JOIN biller ON biller.id = settlement_file.biller_id
                WHERE settlement_file.business_date = :business_date
                  AND (:biller_code IS NULL OR biller.code = :biller_code)
                ORDER BY biller.code
                """
            ).bindparams(bindparam("biller_code", type_=String)),
            {"business_date": business_date, "biller_code": biller_code},
        ).mappings().all()

        result: list[dict[str, Any]] = []
        for row in rows:
            report_id = row["report_id"]
            if not isinstance(report_id, UUID):
                report_id = UUID(str(report_id))
            differences = self.session.execute(
                select(
                    ReconciliationDifference.difference_type,
                    ReconciliationDifference.payment_id,
                    ReconciliationDifference.paylink_amount,
                    SettlementEntry.payment_reference,
                    SettlementEntry.amount.label("settlement_amount"),
                )
                .outerjoin(
                    SettlementEntry,
                    SettlementEntry.id == ReconciliationDifference.settlement_entry_id,
                )
                .where(ReconciliationDifference.report_id == report_id)
                .order_by(ReconciliationDifference.id)
            ).all()
            result.append(
                {
                    "report_id": report_id,
                    "biller_code": row["biller_code"],
                    "business_date": row["business_date"],
                    "generated_at": row["generated_at"],
                    "differences": [
                        {
                            "difference_type": difference.difference_type,
                            "payment_id": difference.payment_id,
                            "payment_reference": difference.payment_reference,
                            "paylink_amount": difference.paylink_amount,
                            "settlement_amount": difference.settlement_amount,
                        }
                        for difference in differences
                    ],
                }
            )
        return result
