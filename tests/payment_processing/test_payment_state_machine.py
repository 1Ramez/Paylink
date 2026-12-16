"""TDD feature of Member 2: the payment life cycle (brief section 2.5, FR-11).

Only the 9 transitions of the state diagram are allowed; every other move is refused; final
states accept nothing; each change is recorded with its reason and time.
"""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import product
from uuid import uuid4

import pytest

from paylink.modules.payment_processing.api import FINAL_STATES, PAYMENT_STATES, StateChange
from paylink.modules.payment_processing.domain.payment import IllegalTransition, Payment

AT = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
ALLOWED = {
    ("Initiated", "FundsHeld"),
    ("Initiated", "Rejected"),
    ("FundsHeld", "SentToBiller"),
    ("SentToBiller", "Completed"),
    ("SentToBiller", "Failed"),
    ("SentToBiller", "Unknown"),
    ("Unknown", "Completed"),
    ("Unknown", "Failed"),
    ("Failed", "Refunded"),
}
PATH_TO = {
    "Initiated": [],
    "FundsHeld": ["FundsHeld"],
    "SentToBiller": ["FundsHeld", "SentToBiller"],
    "Unknown": ["FundsHeld", "SentToBiller", "Unknown"],
    "Completed": ["FundsHeld", "SentToBiller", "Completed"],
    "Failed": ["FundsHeld", "SentToBiller", "Failed"],
    "Rejected": ["Rejected"],
    "Refunded": ["FundsHeld", "SentToBiller", "Failed", "Refunded"],
}


def new_payment() -> Payment:
    return Payment.initiate(
        payment_id=uuid4(), reference="PL-20261216-000001", payer_id=uuid4(), agent_id=None,
        service_id=uuid4(), biller_code="ELECTROCO", bill_amount=Decimal("350.00"),
        fee_amount=Decimal("2.50"), at=AT,
    )


def payment_in(state: str) -> Payment:
    payment = new_payment()
    for step in PATH_TO[state]:
        payment.move_to(step, f"to {step}", AT)
    return payment


def test_a_new_payment_is_initiated_with_one_history_entry():
    payment = new_payment()
    assert payment.state == "Initiated"
    assert payment.total_amount == Decimal("352.50")
    assert payment.history == [StateChange(None, "Initiated", "Payment requested", AT)]


@pytest.mark.parametrize(("source", "target"), sorted(ALLOWED))
def test_the_nine_allowed_transitions(source, target):
    payment = payment_in(source)
    later = AT + timedelta(seconds=5)
    payment.move_to(target, "because", later)
    assert payment.state == target
    assert payment.history[-1] == StateChange(source, target, "because", later)


@pytest.mark.parametrize(
    ("source", "target"),
    sorted(set(product(PAYMENT_STATES, PAYMENT_STATES)) - ALLOWED),
)
def test_every_other_transition_is_refused(source, target):
    payment = payment_in(source)
    before = list(payment.history)
    with pytest.raises(IllegalTransition) as err:
        payment.move_to(target, "not allowed", AT)
    assert payment.state == source
    assert payment.history == before
    assert err.value.code == "ILLEGAL_TRANSITION"
    assert err.value.details == {"from_state": source, "to_state": target}


@pytest.mark.parametrize("state", FINAL_STATES)
def test_final_states_accept_nothing(state):
    payment = payment_in(state)
    assert payment.is_final
    for target in PAYMENT_STATES:
        with pytest.raises(IllegalTransition):
            payment.move_to(target, "x", AT)


def test_non_final_states():
    for state in ("Initiated", "FundsHeld", "SentToBiller", "Unknown", "Failed"):
        assert not payment_in(state).is_final


def test_unknown_state_name_is_refused():
    with pytest.raises(IllegalTransition):
        new_payment().move_to("Paid", "x", AT)


def test_a_reason_is_required():
    with pytest.raises(ValueError):
        new_payment().move_to("FundsHeld", " ", AT)


def test_awaiting_biller_result():
    assert payment_in("SentToBiller").awaits_biller_result
    assert payment_in("Unknown").awaits_biller_result
    assert not payment_in("Completed").awaits_biller_result
