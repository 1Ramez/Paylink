from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from paylink.shared.auth import Actor, Role, get_actor, require_role
from paylink.shared.errors import install_error_handlers


def make_client() -> TestClient:
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/me")
    def me(actor: Annotated[Actor, Depends(get_actor)]):
        return {"user_id": str(actor.user_id), "role": actor.role.value}

    @app.get("/admin-only")
    def admin_only(actor: Annotated[Actor, Depends(require_role(Role.ADMIN))]):
        return {"role": actor.role.value}

    return TestClient(app)


def test_valid_headers_give_an_actor():
    user_id = uuid4()

    response = make_client().get("/me", headers={"X-User-Id": str(user_id), "X-Role": "CUSTOMER"})

    assert response.status_code == 200
    assert response.json() == {"user_id": str(user_id), "role": "CUSTOMER"}


def test_role_header_is_case_insensitive():
    response = make_client().get("/me", headers={"X-User-Id": str(uuid4()), "X-Role": "agent"})

    assert response.json()["role"] == "AGENT"


def test_missing_headers_give_401_with_the_error_shape():
    response = make_client().get("/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_bad_uuid_gives_401():
    response = make_client().get("/me", headers={"X-User-Id": "not-a-uuid", "X-Role": "CUSTOMER"})

    assert response.status_code == 401


def test_unknown_role_gives_401():
    response = make_client().get("/me", headers={"X-User-Id": str(uuid4()), "X-Role": "ROOT"})

    assert response.status_code == 401


def test_wrong_role_gives_403():
    response = make_client().get(
        "/admin-only", headers={"X-User-Id": str(uuid4()), "X-Role": "CUSTOMER"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_right_role_passes():
    response = make_client().get(
        "/admin-only", headers={"X-User-Id": str(uuid4()), "X-Role": "ADMIN"}
    )

    assert response.status_code == 200
