"""Fake Accounts that returns contacts for the notification tests."""
from uuid import UUID

from paylink.modules.notifications.api import Contact

DEFAULT_CONTACT = Contact(phone="+201000000000", push_token="push-token-test")


class FakeAccounts:
    def __init__(self, contacts: dict[UUID, Contact] | None = None) -> None:
        self._contacts = contacts or {}

    def add(self, user_id: UUID, contact: Contact) -> None:
        self._contacts[user_id] = contact

    def get_contact(self, user_id: UUID) -> Contact:
        return self._contacts.get(user_id, DEFAULT_CONTACT)
