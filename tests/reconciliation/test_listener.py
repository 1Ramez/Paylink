from paylink.events.events import SettlementFileReceived
from paylink.modules.reconciliation.application.wiring import register_reconciliation


def test_register_reconciliation_subscribes_to_settlement_file_events():
    class FakeBus:
        def __init__(self) -> None:
            self.subscriptions: list[tuple[type, object]] = []

        def subscribe(self, event_type: type, handler: object) -> None:
            self.subscriptions.append((event_type, handler))

        def publish(self, event: object) -> None:
            return None

    bus = FakeBus()
    query = object()
    factory = object()

    listener = register_reconciliation(bus, query, factory)

    assert len(bus.subscriptions) == 1
    assert bus.subscriptions[0][0] is SettlementFileReceived
    assert bus.subscriptions[0][1] == listener.handle
    assert listener.payment_query is query
    assert listener.session_factory is factory
