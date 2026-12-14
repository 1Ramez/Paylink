"""Ports of the accounts_wallet application layer (implemented in infrastructure/)."""
from datetime import datetime
from typing import Protocol
from uuid import UUID

from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.domain.audit import ActionType, AuditActor


class AuditLogger(Protocol):
    """Writes one append-only audit record in the caller's transaction (FR-25, NFR-02).

    If it raises, the caller's unit of work rolls back: no money movement or admin action
    succeeds without its audit record. Returns the audit record id.
    """

    def record(
        self,
        actor: AuditActor,
        action_type: ActionType,
        action: str,
        reason: str,
        resource_type: str,
        resource_id: UUID,
    ) -> int: ...


class AccountRepository(Protocol):
    def get(self, user_id: UUID, *, for_update: bool = False) -> UserAccount | None: ...

    def phone_exists(self, phone: str) -> bool: ...

    def terminal_id_exists(self, terminal_id: str) -> bool: ...

    def add(self, account: UserAccount) -> None:
        """Insert the account and its wallet. Raise PhoneAlreadyRegistered or
        TerminalIdAlreadyRegistered if a concurrent insert won the race."""
        ...

    def set_blocked_until(self, user_id: UUID, until: datetime | None) -> None: ...

    def staff_is_active(self, staff_id: UUID) -> bool: ...
