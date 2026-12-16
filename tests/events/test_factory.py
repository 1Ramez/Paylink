import pytest

from paylink import config
from paylink.events.bus import InProcessEventBus
from paylink.events.factory import create_event_bus


def test_factory_uses_in_process_bus_by_default(monkeypatch):
    monkeypatch.setattr(config, "EVENT_BUS", "inprocess")

    assert isinstance(create_event_bus(), InProcessEventBus)


def test_worker_factory_requires_broker_mode(monkeypatch):
    monkeypatch.setattr(config, "EVENT_BUS", "inprocess")

    with pytest.raises(RuntimeError, match="EVENT_BUS=broker"):
        create_event_bus(consumer_name="notifications")


def test_factory_rejects_unknown_mode(monkeypatch):
    monkeypatch.setattr(config, "EVENT_BUS", "kafka")

    with pytest.raises(ValueError, match="EVENT_BUS"):
        create_event_bus()
