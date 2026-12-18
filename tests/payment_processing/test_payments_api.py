"""POST /payments, GET /payments/{id}, GET /payments on PostgreSQL with the real wallet, fees,
catalog and fraud chain; the biller is FakeBillers (end to end through every M1/M3 module)."""
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from paylink.main import app
from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.biller_integration.api import BillerResult
from paylink.modules.payment_processing.routes.payments import get_billers
from paylink.shared.db import get_session_factory
from tests.accounts_wallet.test_agent_commission import new_agent
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up
from tests.fakes.billers import FakeBillers

pytestmark = pytest.mark.integration
BODY = {"service_id": str(ELECTROCO_SERVICE_ID), "input_values": {"meter_number": "12345678"},
        "bill_amount": "350.00"}


@pytest.fixture
def api(session_factory):
    billers = FakeBillers()
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_billers] = lambda: billers
    yield TestClient(app), billers
    app.dependency_overrides.clear()


def headers(user, role="CUSTOMER", key=None):
    return {"X-User-Id": str(user), "X-Role": role, "Idempotency-Key": key or uuid4().hex}


def test_customer_pays_a_bill(api, db_session):
    client, _ = api
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    answer = client.post("/payments", json=BODY, headers=headers(customer))
    assert answer.status_code == 201, answer.text
    body = answer.json()
    assert (body["state"], body["total_amount"]) == ("Completed", "352.50")
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("0.00"))
    got = client.get(f"/payments/{body['payment_id']}", headers=headers(customer))
    assert got.json()["reference"] == body["reference"]
    assert [p["reference"] for p in client.get("/payments", headers=headers(customer)).json()] \
        == [body["reference"]]


def test_replay_and_key_reuse(api, db_session):
    client, billers = api
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    first = client.post("/payments", json=BODY, headers=headers(customer, key="same"))
    again = client.post("/payments", json=BODY, headers=headers(customer, key="same"))
    assert again.json() == first.json()
    assert len([c for c in billers.calls if c[0] == "pay"]) == 1
    other = client.post("/payments", json={**BODY, "bill_amount": "300.00"},
                        headers=headers(customer, key="same"))
    assert (other.status_code, other.json()["error"]["code"]) == (409, "IDEMPOTENCY_KEY_REUSED")


def test_timeout_answers_202_and_keeps_the_hold(api, db_session):
    client, billers = api
    billers.answer("ELECTROCO", BillerResult.timeout())
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    answer = client.post("/payments", json=BODY, headers=headers(customer))
    assert (answer.status_code, answer.json()["message"]) == (
        202, "Your payment is being processed")
    assert balances(db_session, customer) == (Decimal("147.50"), Decimal("352.50"))


def test_insufficient_funds_is_a_rejected_payment(api, db_session):
    client, _ = api
    customer = new_customer(db_session)
    answer = client.post("/payments", json=BODY, headers=headers(customer))
    assert (answer.status_code, answer.json()["state"]) == (201, "Rejected")


def test_agent_pays_for_a_customer_and_earns_commission(api, db_session):
    client, _ = api
    customer, agent = new_customer(db_session), new_agent(db_session)
    top_up(db_session, customer, "500.00")
    answer = client.post("/payments", json={**BODY, "customer_id": str(customer)},
                         headers=headers(agent, "AGENT"))
    assert answer.json()["state"] == "Completed"
    assert balances(db_session, agent) == (Decimal("1.00"), Decimal("0.00"))


def test_missing_idempotency_key_and_other_users_payment(api, db_session):
    client, _ = api
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    no_key = client.post("/payments", json=BODY,
                         headers={"X-User-Id": str(customer), "X-Role": "CUSTOMER"})
    assert no_key.status_code in (400, 422)
    paid = client.post("/payments", json=BODY, headers=headers(customer)).json()
    stranger = client.get(f"/payments/{paid['payment_id']}", headers=headers(uuid4()))
    assert stranger.status_code == 404


def test_support_searches_a_payment_by_reference_with_full_history(api, db_session):
    client, _ = api
    customer = new_customer(db_session)
    top_up(db_session, customer, "500.00")
    paid = client.post("/payments", json=BODY, headers=headers(customer)).json()
    support = {"X-User-Id": str(uuid4()), "X-Role": "SUPPORT"}

    found = client.get(f"/support/payments/{paid['reference']}", headers=support)

    assert found.status_code == 200
    body = found.json()
    assert body["reference"] == paid["reference"]
    assert body["payer_id"] == str(customer)
    assert [change["to_state"] for change in body["history"]][-1] == "Completed"
    assert isinstance(body["requeries"], list)
    assert isinstance(body["callbacks"], list)
    assert isinstance(body["notifications"], list)

    missing = client.get("/support/payments/NO-SUCH-REF", headers=support)
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "PAYMENT_NOT_FOUND")
    forbidden = client.get(f"/support/payments/{paid['reference']}", headers=headers(customer))
    assert forbidden.status_code == 403
