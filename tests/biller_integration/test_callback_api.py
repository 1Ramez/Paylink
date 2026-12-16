"""POST /callbacks/topupnet with the database: the first callback is stored and applied once,
duplicates (also concurrent ones) are counted and ignored."""
import hashlib
import hmac
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from paylink.main import app
from paylink.modules.biller_integration.infrastructure.callback_log import SqlCallbackLog
from paylink.modules.biller_integration.routes.dependencies import (
    get_callback_secret,
    get_payment_results_factory,
)
from paylink.shared.db import get_session_factory
from tests.biller_integration.fakes import FakePaymentResults

pytestmark = pytest.mark.integration
SECRET = "t0p"


def callback(reference: str, status: str = "success", **extra) -> tuple[bytes, dict]:
    body = json.dumps({"transaction_id": "TN-9", "reference": reference, "status": status,
                       **extra}).encode()
    ts = str(int(time.time()))
    sig = hmac.new(SECRET.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    return body, {"X-Timestamp": ts, "X-Signature": sig, "Content-Type": "application/json"}


@pytest.fixture
def results():
    return FakePaymentResults()


@pytest.fixture
def client(session_factory, results):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_payment_results_factory] = lambda: (lambda session: results)
    app.dependency_overrides[get_callback_secret] = lambda: SECRET
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_first_callback_is_applied_and_stored(client, results, db_session):
    body, headers = callback("PL-CB-1")
    response = client.post("/callbacks/topupnet", content=body, headers=headers)
    assert (response.status_code, response.json()) == (200, {"reference": "PL-CB-1",
                                                             "status": "applied"})
    assert results.calls == [("PL-CB-1", "PAID", "callback", None, None)]
    row = db_session.execute(text(
        "SELECT outcome, duplicate_count FROM biller_callback WHERE reference = 'PL-CB-1'"
    )).one()
    assert tuple(row) == ("PAID", 0)


def test_duplicate_callback_is_ignored_and_counted(client, results, db_session):
    body, headers = callback("PL-CB-2")
    client.post("/callbacks/topupnet", content=body, headers=headers)
    second = client.post("/callbacks/topupnet", content=body, headers=headers)
    assert (second.status_code, second.json()["status"]) == (200, "duplicate")
    assert len(results.calls) == 1
    count = db_session.execute(text(
        "SELECT duplicate_count FROM biller_callback WHERE reference = 'PL-CB-2'"
    )).scalar_one()
    assert count == 1


def test_bad_signature_is_401(client, results):
    body, headers = callback("PL-CB-3")
    headers["X-Signature"] = "0" * 64
    response = client.post("/callbacks/topupnet", content=body, headers=headers)
    assert (response.status_code, response.json()["error"]["code"]) == (401, "INVALID_CALLBACK")
    assert results.calls == []


def test_callback_waits_with_503_until_payment_processing_is_available(session_factory):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_callback_secret] = lambda: SECRET
    try:
        body, headers = callback("PL-CB-4")
        response = TestClient(app).post("/callbacks/topupnet", content=body, headers=headers)
    finally:
        app.dependency_overrides.clear()
    assert (response.status_code, response.json()["error"]["code"]) == (
        503, "PAYMENT_RESULTS_UNAVAILABLE"
    )


def test_two_concurrent_identical_callbacks_store_one(engine):
    """Committed sessions on two threads: the unique key lets exactly one through."""
    from sqlalchemy.orm import sessionmaker

    from paylink.shared.db import unit_of_work
    from paylink.modules.biller_integration.api import BillerResult

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    reference = f"PL-CB-RACE-{time.time_ns()}"

    def record() -> bool:
        with unit_of_work(factory) as session:
            return SqlCallbackLog(session).record_first(
                "TOPUPNET", reference, BillerResult.paid(), {"reference": reference},
                __import__("datetime").datetime.now(__import__("datetime").UTC),
            )

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            firsts = list(pool.map(lambda _: record(), range(2)))
        assert sorted(firsts) == [False, True]
    finally:
        with unit_of_work(factory) as session:
            session.execute(text("DELETE FROM biller_callback WHERE reference = :r"),
                            {"r": reference})
