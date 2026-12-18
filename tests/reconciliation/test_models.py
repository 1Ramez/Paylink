from datetime import date

from sqlalchemy import CheckConstraint, Date, DateTime, Numeric, UniqueConstraint

from paylink.modules.reconciliation.infrastructure.models import Base


def _table(name: str):
    return Base.metadata.tables[name]


def _unique_column_sets(table) -> set[frozenset[str]]:
    return {
        frozenset(c.name for c in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def _fk_targets(table, column: str) -> set[str]:
    return {fk.target_fullname for fk in table.c[column].foreign_keys}


def test_settlement_file_is_unique_per_biller_and_date():
    table = _table("settlement_file")

    assert isinstance(table.c.business_date.type, Date)
    assert isinstance(table.c.received_at.type, DateTime) and table.c.received_at.type.timezone
    # biller is another module's table (ADR 0002): plain UUID column, the database FK is in
    # the migration.
    assert not table.c.biller_id.foreign_keys
    assert frozenset({"biller_id", "business_date"}) in _unique_column_sets(table)


def test_reconciliation_models_work_without_biller_or_payment_tables_registered():
    """The reconciliation worker flushes on its own; its metadata must not depend on the
    biller_catalog or payment_processing Bases."""
    from uuid import uuid4

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from paylink.modules.reconciliation.infrastructure.models import SettlementFile

    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(
                SettlementFile(
                    id=uuid4(),
                    biller_id=uuid4(),
                    business_date=date(2026, 12, 15),
                    file_name="file.csv",
                )
            )
            session.flush()
    finally:
        engine.dispose()


def test_settlement_entry_amount_is_an_exact_decimal_and_has_no_payment_foreign_key():
    table = _table("settlement_entry")

    assert isinstance(table.c.amount.type, Numeric)
    assert (table.c.amount.type.precision, table.c.amount.type.scale) == (19, 2)
    assert _fk_targets(table, "settlement_file_id") == {"settlement_file.id"}
    assert "payment_id" not in table.c
    assert frozenset({"settlement_file_id", "payment_reference"}) in _unique_column_sets(table)


def test_one_report_per_settlement_file():
    table = _table("reconciliation_report")

    assert _fk_targets(table, "settlement_file_id") == {"settlement_file.id"}
    assert table.c.settlement_file_id.unique


def test_difference_links_and_rules():
    table = _table("reconciliation_difference")

    assert _fk_targets(table, "report_id") == {"reconciliation_report.id"}
    assert not table.c.payment_id.foreign_keys
    assert _fk_targets(table, "settlement_entry_id") == {"settlement_entry.id"}
    assert table.c.payment_id.nullable and table.c.settlement_entry_id.nullable
    checks = {c.name: str(c.sqltext) for c in table.constraints if isinstance(c, CheckConstraint)}
    assert set(checks) == {
        "ck_reconciliation_difference_type",
        "ck_reconciliation_difference_has_target",
    }
    assert "payment_id IS NOT NULL OR settlement_entry_id IS NOT NULL" in checks[
        "ck_reconciliation_difference_has_target"
    ]
    for value in (
        "LISTED_BUT_FAILED",
        "COMPLETED_NOT_LISTED",
        "UNKNOWN_REFERENCE",
        "AMOUNT_MISMATCH",
    ):
        assert value in checks["ck_reconciliation_difference_type"]
    assert isinstance(table.c.paylink_amount.type, Numeric)
    assert (table.c.paylink_amount.type.precision, table.c.paylink_amount.type.scale) == (19, 2)
    assert table.c.paylink_amount.nullable
