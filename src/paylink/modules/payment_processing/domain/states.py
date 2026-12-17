"""State pattern: one class per payment state. Each state knows the states it may move to,
so an illegal move (Completed to Refunded) is refused in one place."""
from typing import ClassVar


class PaymentState:
    name: ClassVar[str]
    allowed: ClassVar[frozenset[str]] = frozenset()
    awaits_biller_result: ClassVar[bool] = False

    @property
    def is_final(self) -> bool:
        return not self.allowed

    def can_move_to(self, target: str) -> bool:
        return target in self.allowed


class Initiated(PaymentState):
    name = "Initiated"
    allowed = frozenset({"FundsHeld", "Rejected"})


class FundsHeld(PaymentState):
    name = "FundsHeld"
    allowed = frozenset({"SentToBiller"})


class SentToBiller(PaymentState):
    name = "SentToBiller"
    allowed = frozenset({"Completed", "Failed", "Unknown"})
    awaits_biller_result = True


class Unknown(PaymentState):
    name = "Unknown"
    allowed = frozenset({"Completed", "Failed"})
    awaits_biller_result = True


class Failed(PaymentState):
    name = "Failed"
    allowed = frozenset({"Refunded"})


class Completed(PaymentState):
    name = "Completed"


class Rejected(PaymentState):
    name = "Rejected"


class Refunded(PaymentState):
    name = "Refunded"


STATES: dict[str, PaymentState] = {
    cls.name: cls()
    for cls in (Initiated, FundsHeld, SentToBiller, Unknown, Failed, Completed, Rejected, Refunded)
}


def state_named(name: str) -> PaymentState:
    try:
        return STATES[name]
    except KeyError as exc:
        raise ValueError(f"unknown payment state {name!r}") from exc
