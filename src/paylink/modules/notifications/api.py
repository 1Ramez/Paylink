"""Public interface of Notifications: what the module needs from other modules."""
from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from uuid import UUID


@dataclass(frozen=True)
class Contact:
    """How to reach a customer."""

    phone: str
    push_token: str


@runtime_checkable
class Accounts(Protocol):
    """Provided by Accounts & Wallet (M1)."""

    def get_contact(self, user_id: UUID) -> Contact: ...
