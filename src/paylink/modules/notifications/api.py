"""Public interface of Notifications: what the module needs from other modules."""
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


@dataclass(frozen=True)
class Contact:
    """How to reach a customer."""

    phone: str
    push_token: str


@runtime_checkable
class Accounts(Protocol):
    """Provided by Accounts & Wallet (M1)."""

    def get_contact(self, user_id: UUID) -> Contact: ...


def notification_statuses_for_reference(
    session: "Session", reference: str
) -> list[dict[str, object]]:
    """All notification statuses for a payment reference (support history, FR-20)."""
    from paylink.modules.notifications.infrastructure.repository import SqlNotificationRepository

    return SqlNotificationRepository(session).for_payment_reference(reference, payer_id=None)
