"""Wallet endpoints (FR-3, FR-4): balance, history, card top-up, agent cash deposit."""
from uuid import uuid4

import pytest

from paylink.modules.accounts_wallet.domain.staff import SEED_ADMIN_ID

pytestmark = pytest.mark.integration

ADMIN = {"X-User-Id": str(SEED_ADMIN_ID), "X-Role": "ADMIN"}


def phone() -> str:
    return "+2012" + str(uuid4().int)[:8]


def customer(client) -> dict:
    user_id = client.post("/customers", json={"name": "Mona", "phone": phone()}).json()["user_id"]
    return {"X-User-Id": user_id, "X-Role": "CUSTOMER"}


def agent(client) -> dict:
    body = {"name": "Kiosk", "phone": phone(), "terminal_id": f"T-{uuid4().hex[:6]}"}
    user_id = client.post("/admin/agents", json=body, headers=ADMIN).json()["user_id"]
    return {"X-User-Id": user_id, "X-Role": "AGENT"}


def test_new_wallet_is_empty(client):
    response = client.get("/wallets/me", headers=customer(client))

    assert response.status_code == 200
    assert response.json() == {"available": "0.00", "held": "0.00", "currency": "EGP"}


def test_card_top_up_returns_201_then_200_on_replay(client):
    me = customer(client)
    body = {"amount": "250.00", "reference": "CARD-API-1"}

    first = client.post("/wallets/me/topups", json=body, headers=me)
    again = client.post("/wallets/me/topups", json=body, headers=me)

    assert first.status_code == 201
    assert first.json()["available"] == "250.00"
    assert again.status_code == 200
    assert again.json()["transaction_id"] == first.json()["transaction_id"]
    assert client.get("/wallets/me", headers=me).json()["available"] == "250.00"


def test_top_up_reference_reused_with_another_amount_gives_409(client):
    me = customer(client)
    client.post("/wallets/me/topups", json={"amount": "10.00", "reference": "R1"}, headers=me)

    response = client.post(
        "/wallets/me/topups", json={"amount": "11.00", "reference": "R1"}, headers=me
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TOPUP_REFERENCE_REUSED"


@pytest.mark.parametrize("amount", ["0", "-5.00", "1.005", "abc"])
def test_invalid_top_up_amount_gives_422(client, amount):
    response = client.post(
        "/wallets/me/topups", json={"amount": amount, "reference": "R2"}, headers=customer(client)
    )

    assert response.status_code == 422


def test_agent_cannot_use_the_card_top_up(client):
    response = client.post(
        "/wallets/me/topups", json={"amount": "10.00", "reference": "R3"}, headers=agent(client)
    )

    assert response.status_code == 403


def test_agent_deposits_cash_into_a_customer_wallet(client):
    me = customer(client)
    body = {"customer_id": me["X-User-Id"], "amount": "100.00", "reference": "CASH-1"}

    response = client.post("/agent/deposits", json=body, headers=agent(client))

    assert response.status_code == 201
    assert client.get("/wallets/me", headers=me).json()["available"] == "100.00"


def test_deposit_to_unknown_customer_gives_404(client):
    body = {"customer_id": str(uuid4()), "amount": "100.00", "reference": "CASH-2"}

    response = client.post("/agent/deposits", json=body, headers=agent(client))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ACCOUNT_NOT_FOUND"


def test_deposit_into_another_agent_is_refused(client):
    body = {"customer_id": agent(client)["X-User-Id"], "amount": "1.00", "reference": "CASH-3"}

    response = client.post("/agent/deposits", json=body, headers=agent(client))

    assert response.status_code == 404


def test_unregistered_agent_id_cannot_deposit(client):
    me = customer(client)
    body = {"customer_id": me["X-User-Id"], "amount": "1.00", "reference": "CASH-4"}

    response = client.post(
        "/agent/deposits", json=body, headers={"X-User-Id": str(uuid4()), "X-Role": "AGENT"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AGENT_NOT_FOUND"


def test_history_lists_the_wallet_movements_newest_first(client):
    me = customer(client)
    client.post("/wallets/me/topups", json={"amount": "10.00", "reference": "H1"}, headers=me)
    client.post("/wallets/me/topups", json={"amount": "20.00", "reference": "H2"}, headers=me)

    response = client.get("/wallets/me/transactions?limit=1&offset=0", headers=me)
    everything = client.get("/wallets/me/transactions", headers=me).json()

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert len(everything) == 2
    assert {item["amount"] for item in everything} == {"10.00", "20.00"}
    item = everything[0]
    assert item["type"] == "TOPUP" and item["direction"] == "CREDIT"
    assert item["account"] == "AVAILABLE"


def test_wallet_of_unknown_user_gives_404(client):
    response = client.get("/wallets/me", headers={"X-User-Id": str(uuid4()), "X-Role": "CUSTOMER"})

    assert response.status_code == 404
