"""Run the Reconciliation RabbitMQ consumer once Payment Processing is wired."""
from paylink.events.broker import BrokerEventBus
from paylink.events.factory import create_event_bus
from paylink.modules.reconciliation.api import PaymentQuery
from paylink.modules.reconciliation.application.wiring import register_reconciliation
from paylink.shared.db import get_session_factory


def load_payment_query() -> PaymentQuery:
    """Load M2's worker-safe PaymentQuery factory from its public API."""
    try:
        from paylink.modules.payment_processing.api import payment_query_for_worker
    except ImportError as exc:
        raise RuntimeError(
            "M2 must expose payment_query_for_worker() in "
            "paylink.modules.payment_processing.api."
        ) from exc
    return payment_query_for_worker()


def run_worker(payment_query: PaymentQuery) -> None:
    """Start the reconciliation consumer with M2's PaymentQuery implementation."""
    bus = create_event_bus(consumer_name="reconciliation")
    if not isinstance(bus, BrokerEventBus):
        raise RuntimeError("The Reconciliation worker requires EVENT_BUS=broker.")
    register_reconciliation(bus, payment_query, get_session_factory())
    try:
        bus.start_consuming()
    finally:
        bus.close()


def main() -> None:
    run_worker(load_payment_query())


if __name__ == "__main__":
    main()
