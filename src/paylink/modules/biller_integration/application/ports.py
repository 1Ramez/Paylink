"""Ports of the callback use case."""
from datetime import datetime
from typing import Literal, Protocol

from paylink.modules.biller_integration.domain.result import BillerResult


class PaymentResults(Protocol):
    """Payment Processing's (M2) entry point for late biller results; same shape as
    payment_processing.api.PaymentResults in M2's plan."""

    def apply_biller_result(
        self,
        reference: str,
        outcome: Literal["PAID", "REFUSED"],
        source: Literal["callback", "requery", "settlement"],
        code: str | None,
        reason: str | None,
    ) -> Literal["applied", "ignored"]: ...


class CallbackLog(Protocol):
    def record_first(
        self, biller_code: str, reference: str, result: BillerResult, payload: dict,
        received_at: datetime,
    ) -> bool:
        """Store the callback if it is the first for (biller_code, reference) and return True;
        otherwise count it as a duplicate and return False. Safe under concurrency."""
        ...
