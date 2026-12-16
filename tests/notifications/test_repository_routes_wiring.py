from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from paylink.events.bus import InProcessEventBus
from paylink.modules.notifications.application.wiring import register_notifications
from paylink.modules.notifications.infrastructure.models import Notification
from paylink.modules.notifications.infrastructure.providers import MockPushProvider, MockSmsProvider
from paylink.modules.notifications.infrastructure.repository import SqlNotificationRepository
from paylink.modules.notifications.routes.notifications import router
from paylink.shared.db import get_session_factory
from paylink.shared.errors import install_error_handlers
from tests.events.samples import completed
from tests.fakes.accounts import FakeAccounts
from tests.notifications.fakes import FakeRetryScheduler, InMemoryNotificationRepository


def test_sql_repository_ignores_duplicate_using_database_unique_constraint(
    sqlite_session_factory, payment_row
):
    payment_id, _ = payment_row
    with sqlite_session_factory() as session:
        repository = SqlNotificationRepository(session)
        first = Notification(
            id=uuid4(),
            payment_id=payment_id,
            channel="SMS",
            event_type="PAYMENT_COMPLETED",
            template_code="payment_completed",
            body="sent",
        )
        duplicate = Notification(
            id=uuid4(),
            payment_id=payment_id,
            channel="SMS",
            event_type="PAYMENT_COMPLETED",
            template_code="payment_completed",
            body="duplicate",
        )

        assert repository.add(first)
        assert not repository.add(duplicate)


def test_sql_repository_records_latest_attempt_error_and_scopes_by_payer(
    sqlite_session_factory, payment_row
):
    payment_id, payer_id = payment_row
    with sqlite_session_factory() as session:
        repository = SqlNotificationRepository(session)
        notification = Notification(
            id=uuid4(),
            payment_id=payment_id,
            channel="SMS",
            event_type="PAYMENT_COMPLETED",
            template_code="payment_completed",
            body="sent",
            attempt_count=1,
        )
        assert repository.add(notification)
        repository.record_attempt(notification, "FAILED", "provider offline")
        session.commit()

        assert repository.for_payment_reference("STEP4-REF", payer_id=payer_id) == [
            {
                "channel": "SMS",
                "event_type": "PAYMENT_COMPLETED",
                "status": "PENDING",
                "attempt_count": 1,
                "last_error": "provider offline",
            }
        ]
        assert repository.for_payment_reference("STEP4-REF", payer_id=uuid4()) == []


def test_status_endpoint_requires_auth_and_limits_customer_to_own_payment(
    sqlite_session_factory, payment_row
):
    _, payer_id = payment_row
    with sqlite_session_factory() as session:
        repository = SqlNotificationRepository(session)
        notification = Notification(
            id=uuid4(),
            payment_id=payment_row[0],
            channel="SMS",
            event_type="PAYMENT_COMPLETED",
            template_code="payment_completed",
            body="sent",
            attempt_count=1,
        )
        repository.add(notification)
        repository.record_attempt(notification, "FAILED", "provider offline")
        session.commit()

    app = FastAPI()
    install_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_session_factory] = lambda: sqlite_session_factory
    client = TestClient(app)
    try:
        assert client.get("/payments/STEP4-REF/notifications").status_code == 401

        own = client.get(
            "/payments/STEP4-REF/notifications",
            headers={"X-User-Id": str(payer_id), "X-Role": "CUSTOMER"},
        )
        assert own.status_code == 200
        assert own.json() == [
            {
                "channel": "SMS",
                "event_type": "PAYMENT_COMPLETED",
                "status": "PENDING",
                "attempt_count": 1,
                "last_error": "provider offline",
            }
        ]

        other_customer = client.get(
            "/payments/STEP4-REF/notifications",
            headers={"X-User-Id": str(uuid4()), "X-Role": "CUSTOMER"},
        )
        assert other_customer.status_code == 200
        assert other_customer.json() == []
    finally:
        app.dependency_overrides.clear()


def test_support_can_read_notifications_for_any_payment(sqlite_session_factory, payment_row):
    _, payer_id = payment_row
    with sqlite_session_factory() as session:
        notification = Notification(
            id=uuid4(),
            payment_id=payment_row[0],
            channel="PUSH",
            event_type="PAYMENT_COMPLETED",
            template_code="payment_completed",
            body="sent",
        )
        SqlNotificationRepository(session).add(notification)
        session.commit()

    app = FastAPI()
    install_error_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_session_factory] = lambda: sqlite_session_factory
    client = TestClient(app)
    try:
        response = client.get(
            "/payments/STEP4-REF/notifications",
            headers={"X-User-Id": str(uuid4()), "X-Role": "SUPPORT"},
        )
        assert response.status_code == 200
        assert response.json()[0]["channel"] == "PUSH"
    finally:
        app.dependency_overrides.clear()


def test_register_notifications_subscribes_listener_to_observer_bus():
    bus = InProcessEventBus()
    repository = InMemoryNotificationRepository()
    register_notifications(
        bus,
        FakeAccounts(),
        MockSmsProvider("ok"),
        MockPushProvider(),
        repository,
        FakeRetryScheduler(),
    )

    bus.publish(completed())

    assert {item.channel for item in repository.notifications} == {"SMS", "PUSH"}
