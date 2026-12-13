"""Builders for the events used in tests."""
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from paylink.events.events import PaymentCompleted, PaymentFailed, PaymentUnknown

PAYMENT_ID = UUID("00000000-0000-0000-0000-000000000001")
PAYER_ID = UUID("00000000-0000-0000-0000-000000000002")
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _fields() -> dict:
    return {
        "payment_id": PAYMENT_ID,
        "reference": "PL-0001",
        "payer_id": PAYER_ID,
        "biller_code": "ELECTROCO",
        "amount": Decimal("352.50"),
        "occurred_at": NOW,
    }


def completed() -> PaymentCompleted:
    return PaymentCompleted(**_fields())


def failed(reason: str = "Biller refused the payment") -> PaymentFailed:
    return PaymentFailed(**_fields(), reason=reason)


def unknown() -> PaymentUnknown:
    return PaymentUnknown(**_fields())
