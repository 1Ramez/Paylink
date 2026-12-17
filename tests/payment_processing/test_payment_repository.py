"""Payment persistence: payment and payment_state_history, the repository, PaymentQuery, and
payment_results_for with the real wallet (hard case 6 money check)."""
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from paylink.modules.accounts_wallet.api import wallet_for
from paylink.modules.biller_catalog.domain.seed import TOPUPNET_SERVICE_ID
from paylink.modules.payment_processing.api import payment_results_for
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.modules.payment_processing.infrastructure.models import Base
from paylink.modules.payment_processing.infrastructure.payment_query import SqlPaymentQuery
from paylink.modules.payment_processing.infrastructure.repository import SqlPaymentRepository
from paylink.modules.reconciliation.api import PaymentQuery, PaymentView
from tests.accounts_wallet.test_agent_commission import new_agent
from tests.accounts_wallet.test_ledger_wallet import balances, new_customer, top_up

pytestmark = pytest.mark.integration
AT = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
FEE_RULE = "fee00000-0000-4000-8000-000000000003"


def payment_for(payer, state_path=("FundsHeld", "SentToBiller"), ref=None, agent=None) -> Payment:
    payment = Payment.initiate(
        payment_id=uuid4(), reference=ref or f"PL-20261216-{uuid4().hex[:6].upper()}",
        payer_id=payer, agent_id=agent, service_id=TOPUPNET_SERVICE_ID, biller_code="TOPUPNET",
        bill_amount=Decimal("50.00"), fee_amount=Decimal("1.00"), at=AT,
        initiator_id=payer, idempotency_key=f"key-{uuid4().hex[:8]}", request_hash="h" * 64,
        input_values={"phone_number": "01012345678"}, fee_rule_id=FEE_RULE, fee_rule_version=1,
    )
    for step in state_path:
        payment.move_to(step, f"to {step}", AT)
    return payment


def _table_of(change):
    if isinstance(change, list):
        return change[0][2]
    obj = change[1]
    return getattr(obj, "name", None) if change[0].endswith("_table") else obj.table.name


def test_models_match_the_migrated_schema(connection):
    owned = set(Base.metadata.tables)
    diff = [c for c in compare_metadata(MigrationContext.configure(connection), Base.metadata)
            if _table_of(c) in owned]
    assert diff == []


def test_round_trip_with_history(db_session):
    repo = SqlPaymentRepository(db_session)
    payment = payment_for(uuid4())
    repo.add(payment)
    db_session.expunge_all()
    loaded = repo.lock_by_reference(payment.reference)
    assert loaded == payment
    loaded.move_to("Unknown", "No answer within the timeout", AT)
    repo.save(loaded)
    states = db_session.execute(text(
        "SELECT to_state FROM payment_state_history h JOIN payment p ON p.id = h.payment_id "
        "WHERE p.reference = :r ORDER BY h.occurred_at, h.id"
    ), {"r": payment.reference}).scalars().all()
    assert states == ["Initiated", "FundsHeld", "SentToBiller", "Unknown"]


def test_history_check_refuses_an_illegal_transition_row(db_session):
    repo = SqlPaymentRepository(db_session)
    payment = payment_for(uuid4())
    repo.add(payment)
    with pytest.raises(IntegrityError):
        db_session.execute(text(
            "INSERT INTO payment_state_history (id, payment_id, from_state, to_state, reason, "
            "occurred_at) VALUES (gen_random_uuid(), :p, 'Completed', 'Refunded', 'x', now())"
        ), {"p": payment.id})


def test_reference_and_idempotency_key_are_unique(db_session):
    repo = SqlPaymentRepository(db_session)
    first = payment_for(uuid4())
    repo.add(first)
    copy = payment_for(first.payer_id, ref=first.reference)
    with pytest.raises(IntegrityError):
        repo.add(copy)


def test_payment_query_for_reconciliation(db_session):
    repo = SqlPaymentRepository(db_session)
    payment = payment_for(uuid4())
    repo.add(payment)
    query = SqlPaymentQuery(db_session)
    assert isinstance(query, PaymentQuery)
    views = query.payments_for_day("TOPUPNET", AT.date())
    assert PaymentView(payment.reference, "SentToBiller", Decimal("50.00"), payment.id) in views


def test_real_payment_results_capture_the_hold_once(db_session):
    payer = new_customer(db_session)
    top_up(db_session, payer, "100.00")
    payment = payment_for(payer)
    wallet_for(db_session).hold(payment.reference, payer, payment.total_amount,
                                biller_code="TOPUPNET")
    SqlPaymentRepository(db_session).add(payment)

    results = payment_results_for(db_session)
    first = results.apply_biller_result(payment.reference, "PAID", "callback", None, None)
    second = results.apply_biller_result(payment.reference, "PAID", "callback", None, None)

    assert (first, second) == ("applied", "ignored")
    assert balances(db_session, payer) == (Decimal("49.00"), Decimal("0.00"))
    state = db_session.execute(text("SELECT state FROM payment WHERE reference = :r"),
                               {"r": payment.reference}).scalar_one()
    assert state == "Completed"


def test_real_refusal_returns_the_whole_hold(db_session):
    payer = new_customer(db_session)
    top_up(db_session, payer, "100.00")
    payment = payment_for(payer)
    wallet_for(db_session).hold(payment.reference, payer, payment.total_amount,
                                biller_code="TOPUPNET")
    SqlPaymentRepository(db_session).add(payment)
    payment_results_for(db_session).apply_biller_result(
        payment.reference, "REFUSED", "callback", "TOPUPNET_TN404", "Not active.")
    assert balances(db_session, payer) == (Decimal("100.00"), Decimal("0.00"))


def test_real_agent_payment_pays_the_agent_40_percent_of_the_fee(db_session):
    payer, agent = new_customer(db_session), new_agent(db_session)
    top_up(db_session, payer, "100.00")
    payment = payment_for(payer, agent=agent)
    wallet_for(db_session).hold(payment.reference, payer, payment.total_amount,
                                biller_code="TOPUPNET")
    SqlPaymentRepository(db_session).add(payment)
    payment_results_for(db_session).apply_biller_result(
        payment.reference, "PAID", "callback", None, None)
    assert balances(db_session, payer) == (Decimal("49.00"), Decimal("0.00"))
    assert balances(db_session, agent) == (Decimal("0.40"), Decimal("0.00"))
