"""HandleCallback: a biller's final result arrives once to Payment Processing (FR-14).

The first callback per (biller, reference) is stored and applied; any later one is a duplicate:
it is counted, logged and never applied again (hard case 6).
"""
import logging
from dataclasses import dataclass
from typing import Literal

from paylink.modules.biller_integration.application.ports import CallbackLog, PaymentResults
from paylink.modules.biller_integration.domain.errors import InvalidCallback
from paylink.modules.biller_integration.domain.result import BillerResult, BillerResultStatus
from paylink.shared.clock import Clock

log = logging.getLogger("paylink.billers.callbacks")


@dataclass(frozen=True)
class CallbackOutcome:
    reference: str
    status: Literal["applied", "ignored", "duplicate"]


class HandleCallback:
    def __init__(self, callbacks: CallbackLog, payments: PaymentResults, clock: Clock) -> None:
        self.callbacks = callbacks
        self.payments = payments
        self.clock = clock

    def execute(
        self, biller_code: str, reference: str, result: BillerResult, payload: dict
    ) -> CallbackOutcome:
        if not result.is_final:
            raise InvalidCallback("A callback must carry a final result (success or failed).")
        first = self.callbacks.record_first(
            biller_code, reference, result, payload, self.clock.now()
        )
        if not first:
            log.warning("duplicate %s callback for %s ignored (%s)", biller_code, reference,
                        result.status)
            return CallbackOutcome(reference, "duplicate")
        outcome = "PAID" if result.status == BillerResultStatus.PAID else "REFUSED"
        applied = self.payments.apply_biller_result(
            reference, outcome, "callback", result.code, result.reason
        )
        log.info("%s callback for %s: %s %s", biller_code, reference, outcome, applied)
        return CallbackOutcome(reference, applied)
