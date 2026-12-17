"""The Payment aggregate (brief section 2.5). It delegates every life-cycle question to its
current PaymentState object (State pattern, states.py)."""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from paylink.modules.payment_processing.api import StateChange
from paylink.modules.payment_processing.domain.states import STATES, PaymentState, state_named
from paylink.shared.errors import DomainError


class IllegalTransition(DomainError):
    def __init__(self, from_state: str, to_state: str) -> None:
        super().__init__("ILLEGAL_TRANSITION",
                         f"A payment cannot go from {from_state} to {to_state}.", 409,
                         {"from_state": from_state, "to_state": to_state})


@dataclass
class Payment:
    id: UUID
    reference: str
    payer_id: UUID
    agent_id: UUID | None
    service_id: UUID
    biller_code: str
    bill_amount: Decimal
    fee_amount: Decimal
    state: str
    history: list[StateChange] = field(default_factory=list)
    # How the payment was asked for (stored, er.puml); the life cycle does not use them.
    initiator_id: UUID | None = None
    idempotency_key: str | None = None
    request_hash: str | None = None
    input_values: dict[str, Any] = field(default_factory=dict)
    fee_rule_id: UUID | None = None
    fee_rule_version: int | None = None
    promotion_id: UUID | None = None

    @classmethod
    def initiate(
        cls, payment_id: UUID, reference: str, payer_id: UUID, agent_id: UUID | None,
        service_id: UUID, biller_code: str, bill_amount: Decimal, fee_amount: Decimal,
        at: datetime, *, initiator_id: UUID | None = None, idempotency_key: str | None = None,
        request_hash: str | None = None, input_values: dict[str, Any] | None = None,
        fee_rule_id: UUID | str | None = None, fee_rule_version: int | None = None,
        promotion_id: UUID | str | None = None,
    ) -> "Payment":
        payment = cls(
            payment_id, reference, payer_id, agent_id, service_id, biller_code, bill_amount,
            fee_amount, "Initiated", initiator_id=initiator_id or agent_id or payer_id,
            idempotency_key=idempotency_key, request_hash=request_hash,
            input_values=dict(input_values or {}), fee_rule_id=_uuid(fee_rule_id),
            fee_rule_version=fee_rule_version, promotion_id=_uuid(promotion_id),
        )
        payment.history.append(StateChange(None, "Initiated", "Payment requested", at))
        return payment

    @property
    def current(self) -> PaymentState:
        return state_named(self.state)

    @property
    def total_amount(self) -> Decimal:
        return self.bill_amount + self.fee_amount

    @property
    def is_final(self) -> bool:
        return self.current.is_final

    @property
    def awaits_biller_result(self) -> bool:
        return self.current.awaits_biller_result

    def move_to(self, to_state: str, reason: str, at: datetime) -> None:
        if not reason or not reason.strip():
            raise ValueError("a state change needs a reason")
        if to_state not in STATES or not self.current.can_move_to(to_state):
            raise IllegalTransition(self.state, to_state)
        self.history.append(StateChange(self.state, to_state, reason, at))
        self.state = to_state


def _uuid(value: UUID | str | None) -> UUID | None:
    return None if value is None else UUID(str(value))
