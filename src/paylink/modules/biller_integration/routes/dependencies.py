"""FastAPI dependencies of biller_integration. Tests override them."""
from collections.abc import Callable

from sqlalchemy.orm import Session

from paylink.events.bus import EventPublisher
from paylink.modules.biller_integration.api import Billers, default_billers
from paylink.modules.biller_integration.application.ports import PaymentResults
from paylink.modules.biller_integration.infrastructure.settings import load_settings
from paylink.modules.fees_commissions.api import Fees, fees_for
from paylink.modules.payment_processing.api import payment_results_for
from paylink.shared.clock import Clock, SystemClock

PaymentResultsFactory = Callable[[Session, EventPublisher], PaymentResults]


def get_payment_results_factory() -> PaymentResultsFactory:
    """Payment Processing's (M2) PaymentResults in the request's session."""
    return payment_results_for


def get_callback_secret() -> str:
    return load_settings()["TOPUPNET"].options["callback_secret"]


def get_clock() -> Clock:
    return SystemClock()


def get_billers() -> Billers:
    return default_billers()


FeesFactory = Callable[[Session], Fees]


def get_fees_factory() -> FeesFactory:
    """M1's Fees in the request's session."""
    return fees_for
