"""Fake Accounts for the notification, payment and fraud tests.

get_contact and DEFAULT_CONTACT are unchanged (M4's tests use them). get_account returns an
ACTIVE BASIC customer with the basic daily limit unless the test registered another account.
"""
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from paylink.modules.accounts_wallet.api import AccountInfo, AccountNotFound
from paylink.modules.fees_commissions.api import BusinessRules
from paylink.modules.notifications.api import Contact

DEFAULT_CONTACT = Contact(phone="+201000000000", push_token="push-token-test")


class FakeAccounts:
    def __init__(
        self,
        contacts: dict[UUID, Contact] | None = None,
        accounts: dict[UUID, AccountInfo] | None = None,
    ) -> None:
        self._contacts = contacts or {}
        self._accounts = accounts or {}
        self._missing: set[UUID] = set()
        self.blocks: list[tuple[UUID, datetime, str]] = []

    def add(self, user_id: UUID, contact: Contact) -> None:
        self._contacts[user_id] = contact

    def get_contact(self, user_id: UUID) -> Contact:
        return self._contacts.get(user_id, DEFAULT_CONTACT)

    def add_account(self, info: AccountInfo) -> None:
        self._accounts[info.user_id] = info
        self._missing.discard(info.user_id)

    def remove(self, user_id: UUID) -> None:
        """Make get_account raise AccountNotFound for this user."""
        self._accounts.pop(user_id, None)
        self._missing.add(user_id)

    def get_account(self, user_id: UUID) -> AccountInfo:
        if user_id in self._missing:
            raise AccountNotFound(user_id)
        if user_id not in self._accounts:
            limit = BusinessRules().daily_limit_basic
            return AccountInfo(user_id, "CUSTOMER", "ACTIVE", None, "BASIC", limit)
        return self._accounts[user_id]

    def block_temporarily(self, user_id: UUID, until: datetime, reason: str) -> None:
        self.blocks.append((user_id, until, reason))
        self._accounts[user_id] = replace(
            self.get_account(user_id), status="BLOCKED", blocked_until=until
        )
