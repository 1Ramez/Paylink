from sqlalchemy import DateTime, Text, Uuid

from paylink.modules.notifications.infrastructure.models import Base, Notification


def _table(name: str):
    return Base.metadata.tables[name]


def _unique_column_sets(table) -> set[frozenset[str]]:
    from sqlalchemy import UniqueConstraint

    return {
        frozenset(c.name for c in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }


def _check_names(table) -> set[str]:
    from sqlalchemy import CheckConstraint

    return {c.name for c in table.constraints if isinstance(c, CheckConstraint)}


def test_notification_columns_and_types():
    table = _table("notification")

    assert set(table.columns.keys()) == {
        "id", "payment_id", "channel", "event_type", "template_code", "body",
        "status", "attempt_count", "created_at", "updated_at",
    }  # fmt: skip
    assert isinstance(table.c.id.type, Uuid) and table.c.id.primary_key
    assert isinstance(table.c.body.type, Text)
    assert isinstance(table.c.created_at.type, DateTime) and table.c.created_at.type.timezone
    assert isinstance(table.c.updated_at.type, DateTime) and table.c.updated_at.type.timezone
    assert not any(column.nullable for column in table.columns)


def test_notification_points_at_payment_and_is_unique_per_channel_and_event():
    table = _table("notification")

    # payment is another module's table (ADR 0002): the ORM column is a plain UUID, and the
    # database foreign key lives in the migration.
    assert not table.c.payment_id.foreign_keys
    assert frozenset({"payment_id", "channel", "event_type"}) in _unique_column_sets(table)


def test_notification_model_works_without_the_payment_table_registered():
    """The notifications worker flushes notifications on its own, so its metadata must not
    depend on payment_processing's Base (each module has its own DeclarativeBase)."""
    from uuid import uuid4

    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(
                Notification(
                    id=uuid4(),
                    payment_id=uuid4(),
                    channel="SMS",
                    event_type="PAYMENT_COMPLETED",
                    template_code="payment_completed",
                    body="sent",
                )
            )
            session.flush()
    finally:
        engine.dispose()


def test_notification_value_rules_are_checked():
    assert _check_names(_table("notification")) == {
        "ck_notification_channel",
        "ck_notification_event_type",
        "ck_notification_status",
        "ck_notification_attempt_count",
    }


def test_notification_defaults():
    table = _table("notification")

    assert table.c.status.server_default.arg == "PENDING"
    assert table.c.attempt_count.server_default.arg == "0"


def test_notification_attempt_columns_and_rules():
    table = _table("notification_attempt")

    assert set(table.columns.keys()) == {
        "id", "notification_id", "attempt_number", "outcome", "provider_error", "attempted_at",
    }  # fmt: skip
    assert {fk.target_fullname for fk in table.c.notification_id.foreign_keys} == {
        "notification.id"
    }
    assert table.c.provider_error.nullable
    assert not table.c.outcome.nullable
    assert frozenset({"notification_id", "attempt_number"}) in _unique_column_sets(table)
    assert _check_names(table) == {
        "ck_notification_attempt_attempt_number",
        "ck_notification_attempt_outcome",
    }
