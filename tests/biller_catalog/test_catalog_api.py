"""Catalog endpoints: customers list billers and input fields (FR-7), admins manage them (FR-6)."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from paylink.main import app
from paylink.modules.biller_catalog.domain.seed import (
    ELECTROCO_BILLER_ID,
    ELECTROCO_SERVICE_ID,
)
from paylink.modules.biller_catalog.routes.dependencies import get_admin_audit_factory
from paylink.shared.db import get_session_factory
from tests.fakes.audit import FakeAdminAudit

pytestmark = pytest.mark.integration

ADMIN = {"X-User-Id": "11111111-1111-4111-8111-111111111111", "X-Role": "ADMIN"}
CUSTOMER = {"X-User-Id": str(uuid4()), "X-Role": "CUSTOMER"}
GAS_SERVICE = {
    "code": "GAS_BILL", "name": "Gas bill", "category": "WATER",
    "min_amount": "10.00", "max_amount": "500.00",
    "input_fields": [{"name": "customer_code", "label": "Customer code", "pattern": "G[0-9]{5}"}],
}


@pytest.fixture
def audit():
    return FakeAdminAudit()


@pytest.fixture
def client(session_factory, audit):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_admin_audit_factory] = lambda: (lambda session, actor: audit)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_customer_lists_billers_with_input_fields(client):
    response = client.get("/billers", headers=CUSTOMER)
    assert response.status_code == 200
    billers = {b["code"]: b for b in response.json()}
    assert set(billers) >= {"ELECTROCO", "AQUACO", "TOPUPNET"}
    service = billers["ELECTROCO"]["services"][0]
    assert service == {
        "id": str(ELECTROCO_SERVICE_ID), "code": "ELECTRICITY_BILL", "name": "Electricity bill",
        "category": "ELECTRICITY", "min_amount": "5.00", "max_amount": "10000.00",
        "active": True,
        "input_fields": [{"name": "meter_number", "label": "Meter number",
                          "pattern": "[0-9]{8,12}", "required": True}],
    }


def test_listing_needs_the_auth_headers(client):
    assert client.get("/billers").status_code == 401


def test_get_one_biller_and_one_service(client):
    assert client.get("/billers/ELECTROCO", headers=CUSTOMER).json()["id"] == str(
        ELECTROCO_BILLER_ID
    )
    service = client.get(f"/services/{ELECTROCO_SERVICE_ID}", headers=CUSTOMER).json()
    assert service["biller_code"] == "ELECTROCO"
    assert client.get("/billers/NOPE", headers=CUSTOMER).json()["error"]["code"] == (
        "BILLER_NOT_FOUND"
    )
    assert client.get(f"/services/{uuid4()}", headers=CUSTOMER).status_code == 404


def test_admin_adds_a_biller_and_a_service_then_customers_see_it(client, audit):
    created = client.post("/admin/billers", json={"code": "GASCO", "name": "GasCo"}, headers=ADMIN)
    assert created.status_code == 201
    biller_id = created.json()["id"]
    service = client.post(f"/admin/billers/{biller_id}/services", json=GAS_SERVICE, headers=ADMIN)
    assert service.status_code == 201
    assert service.json()["input_fields"][0]["required"] is True

    listed = {b["code"]: b for b in client.get("/billers", headers=CUSTOMER).json()}
    assert listed["GASCO"]["services"][0]["code"] == "GAS_BILL"
    assert audit.actions == ["BILLER_ADDED", "SERVICE_ADDED"]


def test_disabled_billers_and_services_are_hidden_from_customers(client):
    response = client.patch(
        f"/admin/billers/{ELECTROCO_BILLER_ID}", json={"active": False}, headers=ADMIN
    )
    assert response.status_code == 200 and response.json()["active"] is False
    assert "ELECTROCO" not in [b["code"] for b in client.get("/billers", headers=CUSTOMER).json()]
    assert client.get("/billers/ELECTROCO", headers=CUSTOMER).status_code == 404
    admin_view = client.get("/admin/billers", headers=ADMIN).json()
    assert {b["code"]: b["active"] for b in admin_view}["ELECTROCO"] is False


def test_admin_edits_a_service(client):
    response = client.patch(
        f"/admin/services/{ELECTROCO_SERVICE_ID}",
        json={"max_amount": "8000.00", "active": False}, headers=ADMIN,
    )
    assert response.status_code == 200
    assert response.json()["max_amount"] == "8000.00"
    electroco = client.get("/billers/ELECTROCO", headers=CUSTOMER).json()
    assert electroco["services"] == []


def test_only_admins_manage_the_catalog(client):
    response = client.post("/admin/billers", json={"code": "X1", "name": "X"}, headers=CUSTOMER)
    assert response.status_code == 403


def test_duplicate_biller_code_is_409(client):
    response = client.post("/admin/billers", json={"code": "AQUACO", "name": "x"}, headers=ADMIN)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "BILLER_CODE_TAKEN")


def test_min_above_max_is_400(client):
    body = {**GAS_SERVICE, "min_amount": "900.00"}
    response = client.post(f"/admin/billers/{ELECTROCO_BILLER_ID}/services", json=body,
                           headers=ADMIN)
    assert (response.status_code, response.json()["error"]["code"]) == (
        400, "INVALID_CATALOG_DATA"
    )


def test_without_override_admin_changes_are_written_to_the_real_audit_log(session_factory):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    try:
        response = TestClient(app).post(
            "/admin/billers", json={"code": "GASCO", "name": "GasCo"}, headers=ADMIN
        )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 201
    with session_factory() as session:
        action = session.execute(text(
            "SELECT action FROM audit_log WHERE resource_id = :id"
        ), {"id": response.json()["id"]}).scalar_one()
    assert action == "BILLER_ADDED"
