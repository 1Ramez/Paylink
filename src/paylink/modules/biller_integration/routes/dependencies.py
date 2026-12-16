"""FastAPI dependencies of biller_integration. Tests override them."""
from collections.abc import Callable

from sqlalchemy.orm import Session

from paylink.modules.biller_integration.api import Billers, default_billers
from paylink.modules.biller_integration.application.ports import PaymentResults
from paylink.modules.biller_integration.infrastructure.settings import load_settings
from paylink.modules.fees_commissions.api import Fees
from paylink.shared.clock import Clock, SystemClock
from paylink.shared.errors import DomainError

PaymentResultsFactory = Callable[[Session], PaymentResults]


def get_payment_results_factory() -> PaymentResultsFactory:
    """Payment Processing's (M2) PaymentResults in the request's session.

    Uses payment_processing.api.payment_results_for(session) once M2 exposes it. Until then the
    callback answers 503 and is NOT stored, so TopUpNet retries it later and nothing is lost.
    """
    try:
        from paylink.modules.payment_processing.api import (  # type: ignore[attr-defined]
            payment_results_for,
        )
    except ImportError as exc:
        raise DomainError(
            "PAYMENT_RESULTS_UNAVAILABLE",
            "Payment Processing cannot receive biller results yet; please retry later.",
            503,
        ) from exc
    return payment_results_for


def get_callback_secret() -> str:
    return load_settings()["TOPUPNET"].options["callback_secret"]


def get_clock() -> Clock:
    return SystemClock()


def get_billers() -> Billers:
    return default_billers()


def get_fees() -> Fees:
    """M1's real Fees (fee calculator, M1 Step 6). Until it exists, inquiries answer 503."""
    try:
        from paylink.modules.fees_commissions.api import default_fees  # type: ignore[attr-defined]
    except ImportError as exc:
        raise DomainError("FEES_UNAVAILABLE",
                          "Fees cannot be calculated yet; please try again later.", 503) from exc
    return default_fees()
