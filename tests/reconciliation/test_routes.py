from fastapi.testclient import TestClient

from paylink.main import app


def test_reconciliation_routes_are_registered():
    paths = TestClient(app).get("/openapi.json").json()["paths"]

    assert "/reconciliation/reports" in paths
    assert "/reconciliation/runs" in paths


def test_reports_endpoint_requires_admin_or_support():
    response = TestClient(app).get(
        "/reconciliation/reports?date=2026-12-15",
        headers={
            "X-User-Id": "00000000-0000-4000-8000-000000000001",
            "X-Role": "CUSTOMER",
        },
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
