"""Ports of the accounts_wallet application layer (implemented in infrastructure/)."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.domain.audit import ActionType, AuditActor
from paylink.modules.accounts_wallet.domain.ledger import LedgerPosting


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

    def set_status(self, user_id: UUID, status: str) -> None:
        """ACTIVE also clears blocked_until."""
        ...

    def set_verification_level(self, user_id: UUID, level: str) -> None: ...

    def staff_is_active(self, staff_id: UUID) -> bool: ...


@dataclass(frozen=True)
class WalletAccounts:
    wallet_id: UUID
    user_id: UUID
    available_id: UUID
    held_id: UUID


@dataclass(frozen=True)
class PostedTransaction:
    id: UUID
    type: str
    reference: str
    amount: Decimal
    wallet_id: UUID | None  # wallet touched by the transaction, if any
    biller_code: str | None


@dataclass(frozen=True)
class HistoryItem:
    transaction_id: UUID
    type: str
    reference: str
    description: str
    account: str  # AVAILABLE or HELD
    direction: str
    amount: Decimal
    posted_at: datetime


class AlreadyPosted(Exception):
    """A transaction with this (type, reference) already exists (lost an idempotency race)."""


class Ledger(Protocol):
    """Double-entry ledger storage. Runs in the caller's session."""

    def wallet_accounts(self, user_id: UUID, *, lock: bool = False) -> WalletAccounts | None:
        """lock=True takes SELECT ... FOR UPDATE on the wallet row: every debit of a wallet
        runs after this lock, so two payments cannot spend the same balance (hard case 4)."""
        ...

    def wallet_accounts_by_wallet(self, wallet_id: UUID, *, lock: bool = False) -> WalletAccounts:
        ...

    def system_account(self, account_type: str) -> UUID: ...

    def biller_payable_account(self, biller_code: str) -> UUID:
        """Get or create the BILLER_PAYABLE account of a biller."""
        ...

    def balance(self, account_id: UUID) -> Decimal: ...

    def find(self, type_: str, reference: str) -> PostedTransaction | None: ...

    def post(self, posting: LedgerPosting, *, biller_code: str | None = None) -> UUID:
        """Insert the transaction and its entries; raise AlreadyPosted on (type, reference)."""
        ...

    def link_audit(self, audit_id: int, transaction_id: UUID) -> None: ...

    def history(self, wallet: WalletAccounts, limit: int, offset: int) -> list[HistoryItem]: ...


class CommissionBook(Protocol):
    """agent_commission rows (FR-17). Runs in the caller's session."""

    def record_paid(
        self, agent_id: UUID, payment_reference: str, amount: Decimal, rate: Decimal,
        ledger_transaction_id: UUID, at: datetime,
    ) -> None: ...
