from dataclasses import FrozenInstanceError
from datetime import date
from decimal import Decimal

import pytest

from paylink.events.events import SettlementFileReceived
from tests.events.samples import completed, failed, unknown


def test_events_are_frozen():
    event = completed()

    with pytest.raises(FrozenInstanceError):
        event.reference = "other"  # type: ignore[misc]


def test_failed_event_carries_a_reason_and_the_others_do_not():
    assert failed(reason="Error 12").reason == "Error 12"
    assert not hasattr(completed(), "reason")
    assert not hasattr(unknown(), "reason")


def test_amount_is_an_exact_decimal():
    assert completed().amount == Decimal("352.50")
    assert isinstance(completed().amount, Decimal)


def test_settlement_file_received_fields():
    event = SettlementFileReceived("ELECTROCO", date(2026, 1, 1), "/data/settlements/e.csv")

    assert (event.biller_code, event.business_date, event.file_path) == (
        "ELECTROCO",
        date(2026, 1, 1),
        "/data/settlements/e.csv",
    )
