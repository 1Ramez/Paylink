"""Builds the real collaborators of the payment use cases for one database session."""
from functools import cache
from typing import TYPE_CHECKING

from paylink.events.factory import create_event_bus
from paylink.modules.accounts_wallet.api import wallet_for
from paylink.modules.fees_commissions.api import fees_for
from paylink.modules.payment_processing.infrastructure.repository import SqlPaymentRepository
from paylink.shared.clock import SystemClock

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from paylink.events.bus import EventBus


@cache
def event_publisher() -> "EventBus":
    """One bus per process. Who listens to it is wired by the platform (M4)."""
    return create_event_bus()


def results_dependencies(session: "Session") -> tuple:
    """(payments, wallet, fees, publisher, clock) for ApplyBillerResult."""
    return (SqlPaymentRepository(session), wallet_for(session), fees_for(session),
            event_publisher(), SystemClock())
