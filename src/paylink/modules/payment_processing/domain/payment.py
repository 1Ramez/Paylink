"""The Payment aggregate and its life cycle (brief section 2.5). Simplest version."""
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from paylink.modules.payment_processing.api import StateChange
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

    @classmethod
    def initiate(cls, payment_id, reference, payer_id, agent_id, service_id, biller_code,
                 bill_amount, fee_amount, at):
        payment = cls(payment_id, reference, payer_id, agent_id, service_id, biller_code,
                      bill_amount, fee_amount, "Initiated")
        payment.history.append(StateChange(None, "Initiated", "Payment requested", at))
        return payment

    @property
    def total_amount(self):
        return self.bill_amount + self.fee_amount

    @property
    def is_final(self):
        return self.state in ("Completed", "Rejected", "Refunded")

    @property
    def awaits_biller_result(self):
        return self.state == "SentToBiller" or self.state == "Unknown"

    def move_to(self, to_state, reason, at):
        if not reason or not reason.strip():
            raise ValueError("a state change needs a reason")
        if self.state == "Initiated":
            ok = to_state == "FundsHeld" or to_state == "Rejected"
        elif self.state == "FundsHeld":
            ok = to_state == "SentToBiller"
        elif self.state == "SentToBiller":
            ok = to_state == "Completed" or to_state == "Failed" or to_state == "Unknown"
        elif self.state == "Unknown":
            ok = to_state == "Completed" or to_state == "Failed"
        elif self.state == "Failed":
            ok = to_state == "Refunded"
        else:
            ok = False
        if not ok:
            raise IllegalTransition(self.state, to_state)
        self.history.append(StateChange(self.state, to_state, reason, at))
        self.state = to_state
