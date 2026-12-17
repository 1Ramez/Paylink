"""Support block/unblock (FR-21, US-14) and admin verification upgrade (FR-2, decision 1)."""
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from tests.accounts_wallet.test_agent_commission import new_agent
from tests.accounts_wallet.test_ledger_wallet import new_customer

pytestmark = pytest.mark.integration
SUPPORT = {"X-User-Id": "22222222-2222-4222-8222-222222222222", "X-Role": "SUPPORT"}
ADMIN = {"X-User-Id": "11111111-1111-4111-8111-111111111111", "X-Role": "ADMIN"}


def me(client, user):
    return client.get("/accounts/me", headers={"X-User-Id": str(user), "X-Role": "CUSTOMER"})


def audit_actions(db_session, user):
    return db_session.execute(text(
        "SELECT action FROM audit_log WHERE resource_id = :u ORDER BY id"), {"u": user}
    ).scalars().all()


def test_support_blocks_and_unblocks_with_a_reason(client, db_session):
    customer = new_customer(db_session)
    blocked = client.post(f"/support/accounts/{customer}/block", headers=SUPPORT,
                          json={"reason": "Customer reported a stolen phone"})
    assert blocked.status_code == 200, blocked.text
    assert me(client, customer).json()["status"] == "BLOCKED"
    client.post(f"/support/accounts/{customer}/unblock", headers=SUPPORT,
                json={"reason": "Identity confirmed"})
    assert me(client, customer).json()["status"] == "ACTIVE"
    assert audit_actions(db_session, customer)[-2:] == ["ACCOUNT_BLOCKED", "ACCOUNT_UNBLOCKED"]


def test_only_support_can_block_and_a_reason_is_required(client, db_session):
    customer = new_customer(db_session)
    as_customer = {"X-User-Id": str(customer), "X-Role": "CUSTOMER"}
    assert client.post(f"/support/accounts/{customer}/block", headers=as_customer,
                       json={"reason": "x"}).status_code == 403
    assert client.post(f"/support/accounts/{customer}/block", headers=SUPPORT,
                       json={"reason": ""}).status_code in (400, 422)
    assert client.post(f"/support/accounts/{uuid4()}/block", headers=SUPPORT,
                       json={"reason": "x"}).status_code == 404


def test_admin_verifies_a_customer_and_the_limit_rises(client, db_session):
    customer = new_customer(db_session)
    answer = client.post(f"/admin/customers/{customer}/verify", headers=ADMIN,
                         json={"reason": "National ID checked at the branch"})
    assert answer.status_code == 200, answer.text
    body = me(client, customer).json()
    assert (body["verification_level"], Decimal(body["daily_limit"])) == (
        "VERIFIED", Decimal("30000.00"))
    assert "CUSTOMER_VERIFIED" in audit_actions(db_session, customer)


def test_verify_refuses_agents_and_already_verified(client, db_session):
    customer, agent = new_customer(db_session), new_agent(db_session)
    client.post(f"/admin/customers/{customer}/verify", headers=ADMIN, json={"reason": "ok"})
    again = client.post(f"/admin/customers/{customer}/verify", headers=ADMIN,
                        json={"reason": "ok"})
    assert (again.status_code, again.json()["error"]["code"]) == (409, "ALREADY_VERIFIED")
    of_agent = client.post(f"/admin/customers/{agent}/verify", headers=ADMIN,
                           json={"reason": "ok"})
    assert (of_agent.status_code, of_agent.json()["error"]["code"]) == (409, "NOT_A_CUSTOMER")
