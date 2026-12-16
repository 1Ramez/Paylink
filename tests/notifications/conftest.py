"""SQLite fixtures for notification repository and route tests."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from sqlalchemy import Column, String, Table, Uuid, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from paylink.modules.notifications.infrastructure.models import Base


@pytest.fixture
def sqlite_engine() -> Iterator[Engine]:
    if "payment" not in Base.metadata.tables:
        Table(
            "payment",
            Base.metadata,
            Column("id", Uuid, primary_key=True),
            Column("reference", String(80), nullable=False, unique=True),
            Column("payer_id", Uuid, nullable=False),
        )
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def sqlite_session_factory(sqlite_engine: Engine) -> sessionmaker:
    return sessionmaker(bind=sqlite_engine, expire_on_commit=False)


@pytest.fixture
def payment_row(sqlite_engine: Engine):
    payment_table = Base.metadata.tables["payment"]
    payment_id, payer_id = uuid4(), uuid4()
    with sqlite_engine.begin() as connection:
        connection.execute(
            payment_table.insert().values(
                id=payment_id, payer_id=payer_id, reference="STEP4-REF"
            )
        )
    return payment_id, payer_id
