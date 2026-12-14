from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from paylink.shared.errors import DomainError, install_error_handlers


class Body(BaseModel):
    amount: int


def make_client() -> TestClient:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise DomainError("PHONE_ALREADY_REGISTERED", "Phone already used", 409, {"phone": "x"})

    @app.post("/body")
    def body(payload: Body):
        return {"ok": True}

    return TestClient(app)


def test_domain_error_uses_the_shared_shape_and_status():
    response = make_client().get("/boom")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "PHONE_ALREADY_REGISTERED",
            "message": "Phone already used",
            "details": {"phone": "x"},
        }
    }


def test_domain_error_defaults_to_400_and_empty_details():
    error = DomainError("SOMETHING", "Something went wrong")

    assert error.http_status == 400
    assert error.details == {}
    assert str(error) == "Something went wrong"


def test_validation_error_uses_the_shared_shape_with_422():
    response = make_client().post("/body", json={"amount": "not a number"})

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"]["errors"][0]["loc"] == ["body", "amount"]


def test_unknown_route_uses_the_shared_shape():
    response = make_client().get("/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
