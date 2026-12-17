"""Committed-data helpers for hard cases that run the real payment flow in threads."""
from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from paylink.shared.db import make_engine, unit_of_work
from tests.accounts_wallet.committed import clean_accounts_wallet
from tests.conftest import TEST_DATABASE_URL

PAYMENT_TABLES = (
    "TRUNCATE notification_attempt, notification, reconciliation_difference, "
    "payment_requery, payment_state_history, payment"
)


def clean(factory: sessionmaker[Session]) -> None:
    with unit_of_work(factory) as session:
        session.execute(text(PAYMENT_TABLES))
    clean_accounts_wallet(factory)


@pytest.fixture
def payments_factory(engine) -> Iterator[sessionmaker[Session]]:
    threads_engine = make_engine(TEST_DATABASE_URL, pool_size=60, max_overflow=0)
    factory = sessionmaker(bind=threads_engine, expire_on_commit=False)
    clean(factory)
    yield factory
    clean(factory)
    threads_engine.dispose()
