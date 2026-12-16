"""Runtime registration for the Reconciliation Observer listener."""
from paylink.events.bus import EventBus
from paylink.events.events import SettlementFileReceived
from paylink.modules.reconciliation.api import PaymentQuery
from paylink.modules.reconciliation.application.listener import ReconciliationListener
from paylink.shared.db import SessionFactory


def register_reconciliation(
    bus: EventBus, payment_query: PaymentQuery, session_factory: SessionFactory
) -> ReconciliationListener:
    listener = ReconciliationListener(payment_query, session_factory)
    bus.subscribe(SettlementFileReceived, listener.handle)
    return listener
