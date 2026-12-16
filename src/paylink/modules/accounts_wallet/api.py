"""Public interface of Accounts & Wallet (M1). Other modules import ONLY this file.

Used by Payment Processing and Fraud Checks (M2) and Notifications (M4).
Fakes for tests: tests/fakes/accounts.py and tests/fakes/wallet.py.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable
from uuid import UUID

from paylink.modules.notifications.api import Contact
from paylink.shared.errors import DomainError

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from paylink.shared.auth import Actor

UserType = Literal["CUSTOMER", "AGENT"]
AccountStatus = Literal["ACTIVE", "BLOCKED"]
VerificationLevel = Literal["BASIC", "VERIFIED"]


@dataclass(frozen=True)
class AccountInfo:
    """What other modules may know about a customer or agent account.

    status is BLOCKED while the account is blocked or blocked_until is in the future.
    verification_level is None for agents. daily_limit comes from the business rules.
    """

    user_id: UUID
    user_type: UserType
    status: AccountStatus
    blocked_until: datetime | None
    verification_level: VerificationLevel | None
    daily_limit: Decimal


class AccountNotFound(DomainError):
    def __init__(self, user_id: UUID) -> None:
        super().__init__(
            "ACCOUNT_NOT_FOUND", "No customer or agent account with this id.", 404,
            {"user_id": str(user_id)},
        )


class InsufficientFunds(DomainError):
    def __init__(self, requested: Decimal, available: Decimal) -> None:
        super().__init__(
            "INSUFFICIENT_FUNDS", "The wallet balance does not cover this amount.", 409,
            {"requested": str(requested), "available": str(available)},
        )


class HoldNotFound(DomainError):
    def __init__(self, ref: str) -> None:
        super().__init__("HOLD_NOT_FOUND", "No hold exists for this reference.", 404, {"ref": ref})


class HoldAlreadyFinal(DomainError):
    """Capture after release, or release after capture."""

    def __init__(self, ref: str, state: str) -> None:
        super().__init__(
            "HOLD_ALREADY_FINAL", f"The hold for this reference is already {state}.", 409,
            {"ref": ref, "state": state},
        )


class HoldNotCaptured(DomainError):
    """credit_fee_income before capture."""

    def __init__(self, ref: str) -> None:
        super().__init__(
            "HOLD_NOT_CAPTURED", "The hold for this reference is not captured yet.", 409,
            {"ref": ref},
        )


@runtime_checkable
class Accounts(Protocol):
    """Customer and agent accounts. Compatible with notifications.api.Accounts (get_contact)."""

    def get_account(self, user_id: UUID) -> AccountInfo:
        """Raise AccountNotFound if the user does not exist."""
        ...

    def get_contact(self, user_id: UUID) -> Contact:
        """Phone and push token of a customer, for Notifications (M4)."""
        ...

    def block_temporarily(self, user_id: UUID, until: datetime, reason: str) -> None:
        """Block the account until `until` (velocity rule, FR-19). Audited.

        [Guess] Added so the block lives on the account M1 owns; Fraud Checks (M2) calls it.
        """
        ...


@runtime_checkable
class Wallet(Protocol):
    """Money movements on a customer's or agent's wallet (double-entry ledger).

    Every method:
    - is idempotent by ref: calling it again with the same ref does nothing and does not fail;
    - runs inside the CALLER's unit of work (the hold, the payment state and the audit record
      commit together or not at all);
    - never lets the available balance go below zero.
    `ref` is the payment reference.
    """

    def hold(
        self, ref: str, payer_id: UUID, amount: Decimal, *, biller_code: str | None = None
    ) -> None:
        """Move `amount` (bill + fee) from available to held. Raise InsufficientFunds.

        biller_code says which biller the money is for when the hold is captured.
        [Guess] Keyword added to the agreed shape: capture needs to know the biller.
        """
        ...

    def capture(self, ref: str) -> None:
        """Payment completed: the held amount leaves the wallet for the biller.

        Raise HoldNotFound for an unknown ref, HoldAlreadyFinal if it was released.
        """
        ...

    def release(self, ref: str) -> None:
        """Payment failed: the held amount goes back to available.

        Raise HoldNotFound for an unknown ref, HoldAlreadyFinal if it was captured.
        """
        ...

    def credit_fee_income(self, ref: str, fee: Decimal) -> None:
        """After capture: record PayLink's fee for this payment as fee income. 0.00 does nothing.

        Raise HoldNotFound for an unknown ref, HoldNotCaptured before capture.
        """
        ...

    def credit_commission(self, agent_id: UUID, ref: str, amount: Decimal) -> None:
        """After capture and fee income of an agent payment: credit the agent's commission
        (FR-17) from fee income to the agent's available balance.

        Raise HoldNotFound, HoldNotCaptured, FEE_NOT_RECORDED (409) before the fee is recorded,
        INVALID_COMMISSION (400) unless 0 < amount <= fee, NOT_AN_AGENT (409), AccountNotFound.
        """
        ...


@runtime_checkable
class AdminAudit(Protocol):
    """Records an ADMINISTRATIVE action in audit_log in the caller's transaction (FR-25).
    The actor is bound by audit_for. Used by the Biller Catalog admin endpoints (M3)."""

    def record(self, action: str, reason: str, resource_type: str, resource_id: UUID) -> None:
        ...


def audit_for(session: "Session", actor: "Actor | None") -> AdminAudit:
    """The audit log for another module's admin actions, writing in the caller's session."""
    from paylink.modules.accounts_wallet.application.admin_audit import AdminAuditLog
    from paylink.modules.accounts_wallet.domain.audit import AuditActor
    from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger

    return AdminAuditLog(DatabaseAuditLogger(session), AuditActor.from_actor(actor))


def wallet_for(session: "Session", actor: "Actor | None" = None) -> Wallet:
    """The real Wallet, working in the caller's session (its unit of work).

    actor is who causes the money movement, for the audit record (None = the system).
    """
    from paylink.modules.accounts_wallet.application.wallet import LedgerWallet
    from paylink.modules.accounts_wallet.domain.audit import AuditActor
    from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
    from paylink.modules.accounts_wallet.infrastructure.commissions import SqlCommissionBook
    from paylink.modules.accounts_wallet.infrastructure.ledger import SqlLedger
    from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
    from paylink.modules.fees_commissions.api import default_rules_provider

    rules = default_rules_provider()
    return LedgerWallet(
        SqlLedger(session), DatabaseAuditLogger(session), AuditActor.from_actor(actor),
        accounts=SqlAccountRepository(session), commissions=SqlCommissionBook(session),
        commission_rate=lambda: rules.current().commission_rate,
    )


def accounts_for(session: "Session") -> Accounts:
    """The real Accounts, working in the caller's session."""
    from paylink.modules.accounts_wallet.application.accounts_service import AccountsService
    from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
    from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
    from paylink.modules.fees_commissions.api import default_rules_provider
    from paylink.shared.clock import SystemClock

    return AccountsService(
        SqlAccountRepository(session), default_rules_provider(), SystemClock(),
        DatabaseAuditLogger(session),
    )
