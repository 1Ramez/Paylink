"""ApplyBillerResult: a late biller result (TopUpNet callback, re-query, settlement) finishes a
payment waiting in SentToBiller or Unknown, exactly once (FR-13, FR-14, hard case 6).

The payment row is locked first, so two results for the same reference at the same moment run
one after the other: the second sees a final payment and is ignored. Runs in the caller's unit
of work; the caller commits.
"""
import logging
from typing import Literal, Protocol

from paylink.events.bus import EventPublisher
from paylink.events.events import PaymentCompleted, PaymentFailed
from paylink.modules.accounts_wallet.api import Wallet
from paylink.modules.fees_commissions.api import Fees
from paylink.modules.payment_processing.api import Outcome, Source
from paylink.modules.payment_processing.domain.payment import Payment
from paylink.shared.clock import Clock

logger = logging.getLogger("paylink.payments")


class Payments(Protocol):
    def lock_by_reference(self, reference: str) -> Payment | None: ...

    def save(self, payment: Payment) -> None: ...


class ApplyBillerResult:
    def __init__(self, payments: Payments, wallet: Wallet, fees: Fees,
                 publisher: EventPublisher, clock: Clock) -> None:
        self.payments = payments
        self.wallet = wallet
        self.fees = fees
        self.publisher = publisher
        self.clock = clock

    def apply_biller_result(
        self, reference: str, outcome: Outcome, source: Source, code: str | None,
        reason: str | None,
    ) -> Literal["applied", "ignored"]:
        payment = self.payments.lock_by_reference(reference)
        if payment is None:
            logger.warning("%s result for unknown payment %s ignored", source, reference)
            return "ignored"
        if not payment.awaits_biller_result:
            logger.warning("%s %s result ignored: %s is already %s",
                           source, outcome, reference, payment.state)
            return "ignored"
        if outcome == "PAID":
            event = self._complete(payment, source)
        else:
            event = self._fail(payment, reason or f"The biller refused the payment ({code}).")
        self.payments.save(payment)
        self.publisher.publish(event)
        return "applied"

    def _complete(self, payment: Payment, source: str) -> PaymentCompleted:
        now = self.clock.now()
        payment.move_to("Completed", f"Biller confirmed the payment ({source})", now)
        self.wallet.capture(payment.reference)
        self.wallet.credit_fee_income(payment.reference, payment.fee_amount)
        if payment.agent_id is not None:
            self.wallet.credit_commission(payment.agent_id, payment.reference,
                                          self.fees.commission_for(payment.fee_amount))
        return PaymentCompleted(payment.id, payment.reference, payment.payer_id,
                                payment.biller_code, payment.bill_amount, now)

    def _fail(self, payment: Payment, message: str) -> PaymentFailed:
        now = self.clock.now()
        payment.move_to("Failed", message, now)
        self.wallet.release(payment.reference)
        payment.move_to("Refunded", "The held amount was returned to the wallet", now)
        return PaymentFailed(payment.id, payment.reference, payment.payer_id,
                             payment.biller_code, payment.bill_amount, now, message)
