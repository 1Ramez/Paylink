"""Auth stub (Phase 2): the caller says who it is with X-User-Id and X-Role.

There is no login. Customers and agents use their app_user id, staff (ADMIN, SUPPORT) their
staff_account id. A real identity provider would replace get_actor without touching the routes.
"""
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header

from paylink.shared.errors import DomainError


class Role(StrEnum):
    CUSTOMER = "CUSTOMER"
    AGENT = "AGENT"
    ADMIN = "ADMIN"
    SUPPORT = "SUPPORT"


@dataclass(frozen=True)
class Actor:
    user_id: UUID
    role: Role

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.ADMIN, Role.SUPPORT)


def _unauthenticated(message: str) -> DomainError:
    return DomainError("UNAUTHENTICATED", message, 401)


def get_actor(
    x_user_id: Annotated[str | None, Header()] = None,
    x_role: Annotated[str | None, Header()] = None,
) -> Actor:
    """FastAPI dependency: read the caller from the headers, 401 if missing or malformed."""
    if not x_user_id or not x_role:
        raise _unauthenticated("X-User-Id and X-Role headers are required.")
    try:
        user_id = UUID(x_user_id)
    except ValueError as exc:
        raise _unauthenticated("X-User-Id must be a UUID.") from exc
    try:
        role = Role(x_role.strip().upper())
    except ValueError as exc:
        allowed = ", ".join(r.value for r in Role)
        raise _unauthenticated(f"X-Role must be one of {allowed}.") from exc
    return Actor(user_id=user_id, role=role)


def require_role(*roles: Role) -> Callable[..., Actor]:
    """FastAPI dependency factory: the caller must have one of the roles, else 403."""

    def dependency(actor: Annotated[Actor, Depends(get_actor)]) -> Actor:
        if actor.role not in roles:
            raise DomainError(
                "FORBIDDEN",
                "This action is not allowed for your role.",
                403,
                {"required_roles": [r.value for r in roles], "role": actor.role.value},
            )
        return actor

    return dependency


CurrentActor = Annotated[Actor, Depends(get_actor)]
"""Use as a route parameter type: `def route(actor: CurrentActor)`."""
