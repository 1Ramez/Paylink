from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Column, String, Table, Uuid, func, select
from sqlalchemy.orm import Session

from paylink.modules.reconciliation.application.reconciler import (
    AMOUNT_MISMATCH,
    ReconciliationDifferenceData,
    ReconciliationReportData,
    SettlementEntryData,
)
from paylink.modules.reconciliation.infrastructure.models import (
    Base,
    ReconciliationDifference,
    ReconciliationReport,
    SettlementEntry,
)
from paylink.modules.reconciliation.infrastructure.repository import SqlReconciliationRepository
from paylink.shared.db import make_engine


def test_repository_persists_one_report_for_repeated_settlement_runs():
    biller_table = Table(
        "biller",
        Base.metadata,
        Column("id", Uuid, primary_key=True),
        Column("code", String(50), unique=True),
    )
    payment_table = Table("payment", Base.metadata, Column("id", Uuid, primary_key=True))
    engine = make_engine("sqlite://")
    biller_id = uuid4()
    payment_id = UUID("00000000-0000-4000-8000-000000000001")
    report = ReconciliationReportData(
        biller_code="ELECTROCO",
        business_date=date(2026, 12, 15),
        file_path="settlements/ELECTROCO_2026-12-15.csv",
        entries=(SettlementEntryData("PL-MISMATCH", Decimal("15.25")),),
        differences=(
            ReconciliationDifferenceData(
                AMOUNT_MISMATCH,
                payment_id,
                "PL-MISMATCH",
                Decimal("15.00"),
                Decimal("15.25"),
            ),
        ),
    )

    try:
        Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                biller_table.insert().values(id=biller_id, code="ELECTROCO")
            )
            connection.execute(payment_table.insert().values(id=payment_id))
        with Session(engine) as session:
            repository = SqlReconciliationRepository(session)

            repository.save(report)
            repository.save(report)
            session.commit()

            assert session.scalar(select(func.count()).select_from(ReconciliationReport)) == 1
            assert session.scalar(select(func.count()).select_from(SettlementEntry)) == 1
            difference = session.scalar(select(ReconciliationDifference))
            assert difference is not None
            assert difference.difference_type == AMOUNT_MISMATCH
            assert difference.settlement_entry_id is not None
            assert difference.paylink_amount == Decimal("15.00")
            reports = repository.reports_for(date(2026, 12, 15), "ELECTROCO")
            assert len(reports) == 1
            assert reports[0]["biller_code"] == "ELECTROCO"
            difference_data = reports[0]["differences"][0]
            assert difference_data["payment_reference"] == "PL-MISMATCH"
            assert difference_data["paylink_amount"] == Decimal("15.00")
            assert difference_data["settlement_amount"] == Decimal("15.25")
    finally:
        Base.metadata.drop_all(engine)
        Base.metadata.remove(payment_table)
        Base.metadata.remove(biller_table)
        engine.dispose()
