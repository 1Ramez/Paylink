"""Agent commission (FR-17, US-08 AC6-7): 40% of the fee goes to the agent's available balance
when an agent payment completes. COMMISSION ledger transaction FEE_INCOME -> agent
WALLET_AVAILABLE, one agent_commission row (PAID, rate snapshot), audited, idempotent by ref."""
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from paylink.modules.accounts_wallet.api import (
    AccountNotFound,
    HoldNotCaptured,
    HoldNotFound,
    wallet_for,
)
from paylink.modules.accounts_wallet.application.register import RegisterAgent
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.models import AgentCommissionRow
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.shared.clock import SystemClock
from paylink.shared.errors import DomainError
from tests.accounts_wallet.ledger_checks import assert_ledger_consistent
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up

pytestmark = pytest.mark.integration
ADMIN = uuid4().__class__("11111111-1111-4111-8111-111111111111")


def new_agent(session):
    return RegisterAgent(
        SqlAccountRepository(session), DatabaseAuditLogger(session), SystemClock()
    ).execute(ADMIN, "Agent Samy", "+2012" + str(uuid4().int)[:8],
              "T-" + uuid4().hex[:8]).user_id


def completed_payment(session, fee="2.50"):
    """A customer's 352.50 payment (350.00 + fee), captured and its fee recorded."""
    payer = new_customer(session)
    top_up(session, payer, "500.00")
    ref = f"PL-COM-{uuid4().hex[:8]}"
    wallet = wallet_for(session)
    wallet.hold(ref, payer, Decimal("350.00") + Decimal(fee), biller_code="ELECTROCO")
    wallet.capture(ref)
    wallet.credit_fee_income(ref, Decimal(fee))
    return ref


def test_commission_is_credited_to_the_agent_once(db_session):
    agent = new_agent(db_session)
    ref = completed_payment(db_session)
    wallet = wallet_for(db_session)

    wallet.credit_commission(agent, ref, Decimal("1.00"))
    wallet.credit_commission(agent, ref, Decimal("1.00"))  # retry: nothing more

    assert balances(db_session, agent) == (Decimal("1.00"), Decimal("0.00"))
    row = db_session.execute(
        select(AgentCommissionRow).where(AgentCommissionRow.payment_reference == ref)
    ).scalar_one()
    assert (row.agent_id, row.amount, row.rate, row.status) == (
        agent, Decimal("1.00"), Decimal("0.4000"), "PAID"
    )
    assert row.ledger_transaction_id is not None and row.paid_at is not None
    assert_ledger_consistent(db_session)


def test_commission_comes_out_of_fee_income_and_is_audited(db_session):
    agent = new_agent(db_session)
    ref = completed_payment(db_session)
    wallet_for(db_session).credit_commission(agent, ref, Decimal("1.00"))
    entries = db_session.execute(text(
        "SELECT a.account_type, e.direction, e.amount FROM ledger_entry e "
        "JOIN ledger_transaction t ON t.id = e.transaction_id "
        "JOIN ledger_account a ON a.id = e.account_id "
        "WHERE t.type = 'COMMISSION' AND t.reference = :r ORDER BY e.direction"
    ), {"r": ref}).all()
    assert [tuple(e) for e in entries] == [
        ("WALLET_AVAILABLE", "CREDIT", Decimal("1.00")),
        ("FEE_INCOME", "DEBIT", Decimal("1.00")),
    ]
    audited = db_session.execute(text(
        "SELECT count(*) FROM audit_log_ledger_link k JOIN ledger_transaction t "
        "ON t.id = k.ledger_transaction_id WHERE t.type = 'COMMISSION' AND t.reference = :r"
    ), {"r": ref}).scalar_one()
    assert audited == 1


def test_agent_sees_the_commission_in_the_wallet_history(db_session):
    from paylink.modules.accounts_wallet.infrastructure.ledger import SqlLedger

    agent = new_agent(db_session)
    ref = completed_payment(db_session)
    wallet_for(db_session).credit_commission(agent, ref, Decimal("1.00"))
    ledger = SqlLedger(db_session)
    items = ledger.history(ledger.wallet_accounts(agent), 10, 0)
    assert [(i.type, i.reference, i.amount) for i in items] == [
        ("COMMISSION", ref, Decimal("1.00"))
    ]


def test_no_commission_before_the_payment_is_captured(db_session):
    agent = new_agent(db_session)
    payer = new_customer(db_session)
    top_up(db_session, payer, "100.00")
    wallet = wallet_for(db_session)
    wallet.hold("PL-COM-HELD", payer, Decimal("52.50"), biller_code="ELECTROCO")
    with pytest.raises(HoldNotCaptured):
        wallet.credit_commission(agent, "PL-COM-HELD", Decimal("1.00"))
    with pytest.raises(HoldNotFound):
        wallet.credit_commission(agent, "PL-COM-NOPE", Decimal("1.00"))


def test_commission_must_be_positive_and_within_the_fee(db_session):
    agent = new_agent(db_session)
    ref = completed_payment(db_session)
    wallet = wallet_for(db_session)
    for amount in ("0.00", "-1.00", "2.51"):
        with pytest.raises(DomainError) as error:
            wallet.credit_commission(agent, ref, Decimal(amount))
        assert error.value.code == "INVALID_COMMISSION"


def test_commission_goes_to_an_agent_only(db_session):
    ref = completed_payment(db_session)
    customer = new_customer(db_session)
    wallet = wallet_for(db_session)
    with pytest.raises(DomainError) as error:
        wallet.credit_commission(customer, ref, Decimal("1.00"))
    assert error.value.code == "NOT_AN_AGENT"
    with pytest.raises(AccountNotFound):
        wallet.credit_commission(uuid4(), ref, Decimal("1.00"))


def test_commission_needs_the_fee_recorded_first(db_session):
    agent = new_agent(db_session)
    payer = new_customer(db_session)
    top_up(db_session, payer, "100.00")
    wallet = wallet_for(db_session)
    wallet.hold("PL-COM-NOFEE", payer, Decimal("52.50"), biller_code="ELECTROCO")
    wallet.capture("PL-COM-NOFEE")
    with pytest.raises(DomainError) as error:
        wallet.credit_commission(agent, "PL-COM-NOFEE", Decimal("1.00"))
    assert error.value.code == "FEE_NOT_RECORDED"
