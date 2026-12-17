from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from typing import Iterator, cast
from uuid import uuid4

from paylink.modules.payment_processing import api as payment_processing_api
from paylink.modules.payment_processing.infrastructure import payment_query as query_module
from paylink.modules.payment_processing.infrastructure.payment_query import SessionPaymentQuery
from paylink.modules.reconciliation.api import PaymentView
from paylink.shared.db import SessionFactory


class FakeSession:
    def __init__(self) -> None:
        self.closed = False

    def __enter__(self) -> "FakeSession":
        return self

    def __exit__(self, *_: object) -> None:
        self.closed = True


class FakeSqlPaymentQuery:
    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]:
        return [PaymentView("PL-1", "Completed", Decimal("1.00"), uuid4())]


def test_session_payment_query_closes_session_after_each_read(monkeypatch):
    sessions: list[FakeSession] = []

    @contextmanager
    def session_context() -> Iterator[FakeSession]:
        session = FakeSession()
        sessions.append(session)
        with session:
            yield session

    monkeypatch.setattr(query_module, "SqlPaymentQuery", FakeSqlPaymentQuery)
    factory = cast(SessionFactory, session_context)
    query = SessionPaymentQuery(factory)

    result = query.payments_for_day("ELECTROCO", date(2026, 12, 16))
    result += query.payments_for_day("ELECTROCO", date(2026, 12, 16))

    assert [payment.reference for payment in result] == ["PL-1", "PL-1"]
    assert len(sessions) == 2
    assert all(session.closed for session in sessions)


def test_payment_query_worker_factory_uses_application_session_factory(monkeypatch):
    expected_factory = cast(SessionFactory, lambda: None)
    monkeypatch.setattr("paylink.shared.db.get_session_factory", lambda: expected_factory)

    query = payment_processing_api.payment_query_for_worker()

    assert isinstance(query, SessionPaymentQuery)
    assert query.session_factory is expected_factory
