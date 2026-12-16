"""Committed-data fixture for concurrency tests.

Threads need data that is really committed and their own connections, so these tests cannot
use the rolled-back `db_session`. This fixture gives a session factory on a separate engine
(pool big enough for 50 threads) and removes the accounts_wallet test data before and after.
Seeded rows (staff accounts, FEE_INCOME, TOPUP_CLEARING) are kept. The ledger and audit tables
are append-only for UPDATE/DELETE, but TRUNCATE (test clean-up only) is allowed.
"""
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from paylink.modules.accounts_wallet.api import InsufficientFunds, wallet_for
from paylink.modules.accounts_wallet.application.register import RegisterCustomer
from paylink.modules.accounts_wallet.application.topup import TopUpWallet
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.ledger import SqlLedger
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.shared.auth import Actor, Role
from paylink.shared.clock import SystemClock
from paylink.shared.db import make_engine, unit_of_work
from tests.conftest import TEST_DATABASE_URL

CLEAN_UP = [
    "TRUNCATE agent_commission, audit_log_ledger_link, ledger_entry, ledger_transaction, "
    "audit_log",
    "DELETE FROM ledger_account WHERE wallet_id IS NOT NULL OR account_type = 'BILLER_PAYABLE'",
    "DELETE FROM wallet",
    "DELETE FROM app_user",
]


def clean_accounts_wallet(factory: sessionmaker[Session]) -> None:
    with unit_of_work(factory) as session:
        for statement in CLEAN_UP:
            session.execute(text(statement))


@pytest.fixture
def committed_factory(engine) -> Iterator[sessionmaker[Session]]:
    """`engine` (conftest) makes sure `alembic upgrade heads` ran first."""
    threads_engine = make_engine(TEST_DATABASE_URL, pool_size=60, max_overflow=0)
    factory = sessionmaker(bind=threads_engine, expire_on_commit=False)
    clean_accounts_wallet(factory)
    yield factory
    clean_accounts_wallet(factory)
    threads_engine.dispose()


def funded_customer(factory: sessionmaker[Session], balance: Decimal) -> UUID:
    """Register a customer and top it up, both committed."""
    with unit_of_work(factory) as session:
        user_id = RegisterCustomer(
            SqlAccountRepository(session), DatabaseAuditLogger(session), SystemClock()
        ).execute("Race", "+2015" + str(uuid4().int)[:8], None).user_id
    with unit_of_work(factory) as session:
        TopUpWallet(SqlLedger(session), DatabaseAuditLogger(session)).card_top_up(
            user_id, balance, f"CARD-{uuid4().hex[:8]}"
        )
    return user_id


def balances(factory: sessionmaker[Session], user_id: UUID) -> tuple[Decimal, Decimal]:
    with unit_of_work(factory) as session:
        ledger = SqlLedger(session)
        wallet = ledger.wallet_accounts(user_id)
        return ledger.balance(wallet.available_id), ledger.balance(wallet.held_id)


BARRIER_TIMEOUT_SECONDS = 30


def run_concurrent_holds(factory, payer: UUID, refs: list[str], amount: Decimal) -> list[str]:
    """Call hold once per ref, all at the same moment, each on its own connection.

    Returns "held" or "insufficient" per call.
    """
    barrier = Barrier(len(refs), timeout=BARRIER_TIMEOUT_SECONDS)

    def attempt(ref: str) -> str:
        barrier.wait()
        try:
            with unit_of_work(factory) as session:
                wallet_for(session, Actor(payer, Role.CUSTOMER)).hold(
                    ref, payer, amount, biller_code="ELECTROCO"
                )
            return "held"
        except InsufficientFunds:
            return "insufficient"

    with ThreadPoolExecutor(max_workers=len(refs)) as pool:
        return list(pool.map(attempt, refs))
