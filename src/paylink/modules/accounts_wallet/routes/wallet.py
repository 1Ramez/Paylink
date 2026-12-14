"""Wallet endpoints: balance and history (FR-3), card top-up and agent cash deposit (FR-4)."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field

from paylink.modules.accounts_wallet.api import AccountNotFound
from paylink.modules.accounts_wallet.application.topup import TopUpResult, TopUpWallet
from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.ledger import SqlLedger
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.modules.accounts_wallet.routes.dependencies import get_clock
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.clock import Clock
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work
from paylink.shared.errors import DomainError

router = APIRouter(tags=["wallet"])

Factory = Annotated[SessionFactory, Depends(get_session_factory)]
ClockDep = Annotated[Clock, Depends(get_clock)]
Holder = Annotated[Actor, Depends(require_role(Role.CUSTOMER, Role.AGENT))]
Money = Annotated[Decimal, Field(gt=0, max_digits=19, decimal_places=2, examples=["250.00"])]
Reference = Annotated[str, Field(min_length=1, max_length=80)]


class BalanceResponse(BaseModel):
    available: Decimal
    held: Decimal
    currency: str = "EGP"


class TopUpRequest(BaseModel):
    amount: Money
    reference: Reference


class DepositRequest(BaseModel):
    customer_id: UUID
    amount: Money
    reference: Reference


class TopUpResponse(BaseModel):
    transaction_id: UUID
    amount: Decimal
    available: Decimal
    held: Decimal
    currency: str = "EGP"


class HistoryItemResponse(BaseModel):
    transaction_id: UUID
    type: str
    reference: str
    description: str
    account: str
    direction: str
    amount: Decimal
    posted_at: datetime


def _top_up_response(result: TopUpResult, response: Response) -> TopUpResponse:
    response.status_code = status.HTTP_200_OK if result.replayed else status.HTTP_201_CREATED
    return TopUpResponse(
        transaction_id=result.transaction_id, amount=result.amount,
        available=result.available, held=result.held,
    )


@router.get("/wallets/me")
def my_balance(actor: Holder, factory: Factory) -> BalanceResponse:
    """Available and held balance of the caller's wallet, computed from the ledger (FR-3, FR-5)."""
    with unit_of_work(factory) as session:
        ledger = SqlLedger(session)
        wallet = ledger.wallet_accounts(actor.user_id)
        if wallet is None:
            raise AccountNotFound(actor.user_id)
        return BalanceResponse(
            available=ledger.balance(wallet.available_id), held=ledger.balance(wallet.held_id)
        )


@router.get("/wallets/me/transactions")
def my_transactions(
    actor: Holder,
    factory: Factory,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[HistoryItemResponse]:
    """Ledger entries on the caller's wallet, newest first (FR-3)."""
    with unit_of_work(factory) as session:
        ledger = SqlLedger(session)
        wallet = ledger.wallet_accounts(actor.user_id)
        if wallet is None:
            raise AccountNotFound(actor.user_id)
        items = ledger.history(wallet, limit, offset)
        return [HistoryItemResponse(**item.__dict__) for item in items]


@router.post("/wallets/me/topups", status_code=status.HTTP_201_CREATED)
def top_up(
    body: TopUpRequest,
    actor: Annotated[Actor, Depends(require_role(Role.CUSTOMER))],
    factory: Factory,
    clock: ClockDep,
    response: Response,
) -> TopUpResponse:
    """Simulated card top-up. The same reference is applied once: a repeat returns 200 with the
    first result; the same reference with another amount is 409 TOPUP_REFERENCE_REUSED."""
    with unit_of_work(factory) as session:
        result = TopUpWallet(
            SqlLedger(session, clock), DatabaseAuditLogger(session, clock)
        ).card_top_up(actor.user_id, body.amount, body.reference)
    return _top_up_response(result, response)


@router.post("/agent/deposits", status_code=status.HTTP_201_CREATED, tags=["accounts"])
def agent_deposit(
    body: DepositRequest,
    actor: Annotated[Actor, Depends(require_role(Role.AGENT))],
    factory: Factory,
    clock: ClockDep,
    response: Response,
) -> TopUpResponse:
    """An agent takes cash and credits a customer's wallet (FR-4)."""
    with unit_of_work(factory) as session:
        accounts = SqlAccountRepository(session)
        agent = accounts.get(actor.user_id)
        if agent is None or agent.user_type != "AGENT":
            raise DomainError("AGENT_NOT_FOUND", "X-User-Id is not a registered agent.", 403)
        customer: UserAccount | None = accounts.get(body.customer_id)
        if customer is None or customer.user_type != "CUSTOMER":
            raise AccountNotFound(body.customer_id)
        result = TopUpWallet(
            SqlLedger(session, clock), DatabaseAuditLogger(session, clock)
        ).agent_deposit(actor.user_id, body.customer_id, body.amount, body.reference)
    return _top_up_response(result, response)
