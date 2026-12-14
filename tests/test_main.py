from fastapi.testclient import TestClient

from paylink.main import OPENAPI_TAGS, app

EXPECTED_TAGS = [
    "system", "accounts", "wallet", "fees", "admin", "support", "billers", "payments",
    "callbacks", "notifications", "reconciliation",
]


def test_openapi_lists_the_agreed_tags_in_order():
    assert [tag["name"] for tag in OPENAPI_TAGS] == EXPECTED_TAGS
    schema = TestClient(app).get("/openapi.json").json()
    assert [tag["name"] for tag in schema["tags"]] == EXPECTED_TAGS


def test_app_uses_the_shared_error_shape():
    response = TestClient(app).get("/no-such-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
