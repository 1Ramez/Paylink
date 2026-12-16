"""POST /support/accounts/{id}/block and /unblock (SUPPORT), POST /admin/customers/{id}/verify
(ADMIN). Every call needs a reason, which goes to the audit log."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from paylink.modules.accounts_wallet.application.support import SupportActions
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.modules.accounts_wallet.routes.dependencies import get_clock
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

support_router = APIRouter(prefix="/support", tags=["support"])
verify_router = APIRouter(prefix="/admin", tags=["admin"])
Factory = Annotated[SessionFactory, Depends(get_session_factory)]
ClockDep = Annotated[Clock, Depends(get_clock)]
Support = Annotated[Actor, Depends(require_role(Role.SUPPORT))]
Admin = Annotated[Actor, Depends(require_role(Role.ADMIN))]


class ReasonRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ActionResponse(BaseModel):
    user_id: UUID
    done: str


def _actions(session, clock) -> SupportActions:
    return SupportActions(SqlAccountRepository(session), DatabaseAuditLogger(session, clock))


@support_router.post("/accounts/{user_id}/block")
def block(user_id: UUID, body: ReasonRequest, actor: Support, factory: Factory,
          clock: ClockDep) -> ActionResponse:
    with unit_of_work(factory) as session:
        _actions(session, clock).block(actor.user_id, user_id, body.reason)
    return ActionResponse(user_id=user_id, done="BLOCKED")


@support_router.post("/accounts/{user_id}/unblock")
def unblock(user_id: UUID, body: ReasonRequest, actor: Support, factory: Factory,
            clock: ClockDep) -> ActionResponse:
    with unit_of_work(factory) as session:
        _actions(session, clock).unblock(actor.user_id, user_id, body.reason)
    return ActionResponse(user_id=user_id, done="ACTIVE")


@verify_router.post("/customers/{user_id}/verify")
def verify(user_id: UUID, body: ReasonRequest, actor: Admin, factory: Factory,
           clock: ClockDep) -> ActionResponse:
    with unit_of_work(factory) as session:
        _actions(session, clock).verify(actor.user_id, user_id, body.reason)
    return ActionResponse(user_id=user_id, done="VERIFIED")
