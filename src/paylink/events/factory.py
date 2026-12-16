"""Select the event bus implementation from application settings."""
from paylink import config
from paylink.events.broker import BrokerEventBus
from paylink.events.bus import EventBus, InProcessEventBus


def create_event_bus(*, consumer_name: str | None = None) -> EventBus:
    """Create the configured bus; worker processes must use the broker."""
    if config.EVENT_BUS == "inprocess":
        if consumer_name is not None:
            raise RuntimeError("Worker processes require EVENT_BUS=broker.")
        return InProcessEventBus()
    if config.EVENT_BUS == "broker":
        return BrokerEventBus(config.BROKER_URL, consumer_name=consumer_name)
    raise ValueError("EVENT_BUS must be either 'inprocess' or 'broker'.")
