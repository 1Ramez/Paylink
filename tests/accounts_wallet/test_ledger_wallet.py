"""LedgerWallet and top-ups on PostgreSQL (FR-3, FR-4, FR-5, FR-25, NFR-01, NFR-02)."""
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from paylink.modules.accounts_wallet.application.topup import TopUpReferenceReused, TopUpWallet
from paylink.modules.accounts_wallet.infrastructure.ledger import SqlLedger
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from paylink.modules.accounts_wallet.api import (
    AccountNotFound,
    HoldNotCaptured,
    Wallet,
    wallet_for,
)
from paylink.modules.accounts_wallet.application.register import RegisterCustomer
from paylink.modules.accounts_wallet.domain.audit import AuditActor
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.models import (
    AuditLog,
    LedgerAccount,
    LedgerTransaction,
)
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.shared.auth import Actor, Role
from paylink.shared.clock import SystemClock
from tests.accounts_wallet.ledger_checks import assert_ledger_consistent
from tests.contracts.wallet_contract import WALLET_CONTRACT

pytestmark = pytest.mark.integration


def new_customer(session) -> UUID:
    phone = "+2011" + str(uuid4().int)[:8]
    result = RegisterCustomer(
        SqlAccountRepository(session), DatabaseAuditLogger(session), SystemClock()
    ).execute("Mona", phone, None)
    return result.user_id


def top_up(session, user_id: UUID, amount: str, reference: str | None = None):
    return TopUpWallet(SqlLedger(session), DatabaseAuditLogger(session)).card_top_up(
        user_id, Decimal(amount), reference or f"CARD-{uuid4().hex[:8]}"
    )


def balances(session, user_id: UUID) -> tuple[Decimal, Decimal]:
    wallet = SqlLedger(session).wallet_accounts(user_id)
    ledger = SqlLedger(session)
    return ledger.balance(wallet.available_id), ledger.balance(wallet.held_id)


@pytest.fixture
def make_wallet(db_session):
    def make(balance: Decimal) -> tuple[Wallet, UUID]:
        payer = new_customer(db_session)
        if balance > 0:
            top_up(db_session, payer, str(balance))
        return wallet_for(db_session, Actor(payer, Role.CUSTOMER)), payer

    return make


@pytest.mark.parametrize("check", WALLET_CONTRACT, ids=lambda c: c.__name__)
def test_ledger_wallet_meets_the_wallet_contract(check, make_wallet, db_session):
    check(make_wallet)
    assert_ledger_consistent(db_session)


# ---------- registration creates the ledger accounts ----------


def test_registration_creates_available_and_held_accounts_at_zero(db_session):
    user = new_customer(db_session)

    assert balances(db_session, user) == (Decimal("0.00"), Decimal("0.00"))


# ---------- top-ups (FR-4, decision 2) ----------


def test_card_top_up_credits_available(db_session):
    user = new_customer(db_session)

    result = top_up(db_session, user, "500.00", "CARD-1")

    assert result.replayed is False
    assert (result.available, result.held) == (Decimal("500.00"), Decimal("0.00"))
    assert balances(db_session, user) == (Decimal("500.00"), Decimal("0.00"))
    assert_ledger_consistent(db_session)


def test_same_top_up_reference_is_applied_once(db_session):
    user = new_customer(db_session)
    first = top_up(db_session, user, "500.00", "CARD-2")

    second = top_up(db_session, user, "500.00", "CARD-2")

    assert second.replayed is True
    assert second.transaction_id == first.transaction_id
    assert balances(db_session, user)[0] == Decimal("500.00")


def test_same_top_up_reference_with_another_amount_is_refused(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "500.00", "CARD-3")

    with pytest.raises(TopUpReferenceReused):
        top_up(db_session, user, "50.00", "CARD-3")


def test_two_customers_may_use_the_same_card_reference(db_session):
    first, second = new_customer(db_session), new_customer(db_session)

    top_up(db_session, first, "10.00", "CARD-SAME")
    top_up(db_session, second, "20.00", "CARD-SAME")

    assert balances(db_session, second)[0] == Decimal("20.00")


def test_top_up_of_unknown_user_raises(db_session):
    with pytest.raises(AccountNotFound):
        top_up(db_session, uuid4(), "10.00")


# ---------- hold, capture, fee, release (brief example 350.00 + 2.50) ----------


def test_hold_capture_and_fee_move_the_money_as_in_the_brief(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "400.00")
    wallet = wallet_for(db_session, Actor(user, Role.CUSTOMER))
    ledger = SqlLedger(db_session)

    wallet.hold("PL-HC-1", user, Decimal("352.50"), biller_code="ELECTROCO")
    assert balances(db_session, user) == (Decimal("47.50"), Decimal("352.50"))

    wallet.capture("PL-HC-1")
    assert balances(db_session, user) == (Decimal("47.50"), Decimal("0.00"))
    payable = ledger.biller_payable_account("ELECTROCO")
    payable_before_fee = ledger.balance(payable)

    wallet.credit_fee_income("PL-HC-1", Decimal("2.50"))
    assert ledger.balance(payable) == payable_before_fee - Decimal("2.50")
    fee = db_session.scalars(
        select(LedgerTransaction).where(
            LedgerTransaction.type == "FEE", LedgerTransaction.reference == "PL-HC-1"
        )
    ).one()
    assert fee.description
    assert_ledger_consistent(db_session)


def test_release_returns_the_whole_held_amount_including_the_fee(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "400.00")
    wallet = wallet_for(db_session, Actor(user, Role.CUSTOMER))

    wallet.hold("PL-REL-1", user, Decimal("352.50"), biller_code="AQUACO")
    wallet.release("PL-REL-1")

    assert balances(db_session, user) == (Decimal("400.00"), Decimal("0.00"))


def test_fee_before_capture_is_refused_and_zero_fee_posts_nothing(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "100.00")
    wallet = wallet_for(db_session, None)
    wallet.hold("PL-FEE-1", user, Decimal("52.50"), biller_code="ELECTROCO")

    with pytest.raises(HoldNotCaptured):
        wallet.credit_fee_income("PL-FEE-1", Decimal("2.50"))
    wallet.capture("PL-FEE-1")
    wallet.credit_fee_income("PL-FEE-1", Decimal("0.00"))  # promotion: fee 0

    fees = db_session.scalars(
        select(LedgerTransaction).where(LedgerTransaction.reference == "PL-FEE-1")
    ).all()
    assert sorted(t.type for t in fees) == ["CAPTURE", "HOLD"]


def test_commission_is_not_implemented_yet(db_session):
    with pytest.raises(NotImplementedError):
        wallet_for(db_session, None).credit_commission(uuid4(), "PL-X", Decimal("1.00"))


# ---------- audit (FR-25, NFR-02) ----------


def test_every_money_movement_has_a_financial_audit_record_with_actor(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "100.00")
    wallet_for(db_session, Actor(user, Role.CUSTOMER)).hold(
        "PL-AUD-1", user, Decimal("10.00"), biller_code="ELECTROCO"
    )

    hold = db_session.scalars(
        select(LedgerTransaction).where(LedgerTransaction.reference == "PL-AUD-1")
    ).one()
    audit = db_session.execute(
        text(
            "SELECT a.* FROM audit_log a JOIN audit_log_ledger_link l ON l.audit_id = a.id"
            " WHERE l.ledger_transaction_id = :id"
        ),
        {"id": hold.id},
    ).one()
    assert audit.action_type == "FINANCIAL_MOVEMENT"
    assert audit.action == "WALLET_HOLD"
    assert audit.actor_type == "CUSTOMER" and audit.actor_user_id == user
    assert "PL-AUD-1" in audit.reason
    assert_ledger_consistent(db_session)


def test_failing_audit_write_rolls_back_the_top_up(session_factory, db_session):
    from paylink.shared.db import unit_of_work

    class FailingAudit:
        def record(self, *args, **kwargs) -> int:
            raise RuntimeError("audit store unavailable")

    user = new_customer(db_session)
    db_session.commit()  # release the savepoint so the next session sees the user

    with pytest.raises(RuntimeError):
        with unit_of_work(session_factory) as session:
            TopUpWallet(SqlLedger(session), FailingAudit()).card_top_up(
                user, Decimal("10.00"), "CARD-FAIL"
            )

    assert balances(db_session, user) == (Decimal("0.00"), Decimal("0.00"))


# ---------- database guarantees ----------


def test_deferred_trigger_rejects_an_unbalanced_transaction(db_session):
    clearing = db_session.scalar(
        select(LedgerAccount.id).where(LedgerAccount.account_type == "TOPUP_CLEARING")
    )
    with pytest.raises(DBAPIError, match="unbalanced"):
        with db_session.begin_nested():
            txn = db_session.execute(text(
                "INSERT INTO ledger_transaction (id, type, reference, description, created_at,"
                " posted_at) VALUES (gen_random_uuid(), 'TOPUP', 'BAD-1', 'x', now(), now())"
                " RETURNING id"
            )).scalar_one()
            db_session.execute(
                text(
                    "INSERT INTO ledger_entry (id, transaction_id, account_id, direction, amount)"
                    " VALUES (gen_random_uuid(), :t, :a, 'DEBIT', 10)"
                ),
                {"t": txn, "a": clearing},
            )
            db_session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def test_real_postings_pass_the_deferred_triggers(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "10.00")

    db_session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))  # raises if any check fails


def test_ledger_rows_are_append_only(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "10.00")

    for statement in (
        "UPDATE ledger_entry SET amount = 1",
        "DELETE FROM ledger_entry",
        "UPDATE ledger_transaction SET description = 'x'",
        "DELETE FROM audit_log_ledger_link",
    ):
        with pytest.raises(DBAPIError, match="append-only"):
            with db_session.begin_nested():
                db_session.execute(text(statement))


def test_zero_amount_entry_is_rejected_by_the_database(db_session):
    clearing = db_session.scalar(
        select(LedgerAccount.id).where(LedgerAccount.account_type == "TOPUP_CLEARING")
    )
    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            txn = db_session.execute(text(
                "INSERT INTO ledger_transaction (id, type, reference, description, created_at,"
                " posted_at) VALUES (gen_random_uuid(), 'TOPUP', 'BAD-2', 'x', now(), now())"
                " RETURNING id"
            )).scalar_one()
            db_session.execute(
                text(
                    "INSERT INTO ledger_entry (id, transaction_id, account_id, direction, amount)"
                    " VALUES (gen_random_uuid(), :t, :a, 'DEBIT', 0)"
                ),
                {"t": txn, "a": clearing},
            )


def test_audit_rows_exist_for_top_ups(db_session):
    user = new_customer(db_session)
    top_up(db_session, user, "10.00", "CARD-AUD")

    actions = db_session.scalars(
        select(AuditLog.action).where(AuditLog.actor_user_id == user)
    ).all()
    assert "WALLET_TOPUP" in actions


def test_audit_actor_mapping_from_auth_roles():
    staff = uuid4()

    assert AuditActor.from_actor(None) == AuditActor.system()
    assert AuditActor.from_actor(Actor(staff, Role.SUPPORT)) == AuditActor.staff(staff)
    assert AuditActor.from_actor(Actor(staff, Role.AGENT)) == AuditActor.agent(staff)
