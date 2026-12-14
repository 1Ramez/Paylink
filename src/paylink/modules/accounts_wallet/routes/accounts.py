"""Account endpoints: POST /customers (FR-1), POST /admin/agents, GET /accounts/me."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from paylink.modules.accounts_wallet.application.accounts_service import AccountsService
from paylink.modules.accounts_wallet.application.register import RegisterAgent, RegisterCustomer
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.modules.accounts_wallet.routes.dependencies import get_clock, get_rules_provider
from paylink.modules.fees_commissions.api import RulesProvider
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(tags=["accounts"])
admin_router = APIRouter(prefix="/admin", tags=["admin"])

PHONE = r"^\+?[0-9]{8,15}$"
Factory = Annotated[SessionFactory, Depends(get_session_factory)]
ClockDep = Annotated[Clock, Depends(get_clock)]
Rules = Annotated[RulesProvider, Depends(get_rules_provider)]


class RegisterCustomerRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(pattern=PHONE, examples=["+201001234567"])
    push_token: str | None = Field(default=None, max_length=255)


class RegisterAgentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(pattern=PHONE, examples=["+201001234567"])
    terminal_id: str = Field(min_length=1, max_length=50)


class RegisteredResponse(BaseModel):
    user_id: UUID
    user_type: str
    verification_level: str | None


class AccountResponse(BaseModel):
    user_id: UUID
    user_type: str
    status: str
    blocked_until: datetime | None
    verification_level: str | None
    daily_limit: Decimal


@router.post("/customers", status_code=status.HTTP_201_CREATED)
def register_customer(
    body: RegisterCustomerRequest, factory: Factory, clock: ClockDep
) -> RegisteredResponse:
    """Register a customer at the BASIC level with an empty wallet (FR-1). No auth needed."""
    with unit_of_work(factory) as session:
        result = RegisterCustomer(
            SqlAccountRepository(session), DatabaseAuditLogger(session, clock), clock
        ).execute(body.name, body.phone, body.push_token)
    return RegisteredResponse(**result.__dict__)


@admin_router.post("/agents", status_code=status.HTTP_201_CREATED)
def register_agent(
    body: RegisterAgentRequest,
    actor: Annotated[Actor, Depends(require_role(Role.ADMIN))],
    factory: Factory,
    clock: ClockDep,
) -> RegisteredResponse:
    """An admin registers an agent with its terminal id."""
    with unit_of_work(factory) as session:
        result = RegisterAgent(
            SqlAccountRepository(session), DatabaseAuditLogger(session, clock), clock
        ).execute(actor.user_id, body.name, body.phone, body.terminal_id)
    return RegisteredResponse(**result.__dict__)


@router.get("/accounts/me")
def my_account(
    actor: Annotated[Actor, Depends(require_role(Role.CUSTOMER, Role.AGENT))],
    factory: Factory,
    clock: ClockDep,
    rules: Rules,
) -> AccountResponse:
    """The caller's own account: status, verification level and daily limit."""
    with unit_of_work(factory) as session:
        info = AccountsService(
            SqlAccountRepository(session), rules, clock, DatabaseAuditLogger(session, clock)
        ).get_account(actor.user_id)
    return AccountResponse(**info.__dict__)
