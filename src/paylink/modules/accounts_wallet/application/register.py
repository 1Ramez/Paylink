"""Use cases: register a customer (FR-1) and an agent (admin only)."""
from dataclasses import dataclass
from uuid import UUID

from paylink.modules.accounts_wallet.application.errors import (
    PhoneAlreadyRegistered,
    StaffNotFound,
    TerminalIdAlreadyRegistered,
)
from paylink.modules.accounts_wallet.application.ports import AccountRepository, AuditLogger
from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.domain.audit import ADMINISTRATIVE, AuditActor
from paylink.shared.clock import Clock


@dataclass(frozen=True)
class RegisteredUser:
    user_id: UUID
    user_type: str
    verification_level: str | None


class RegisterCustomer:
    """Create a BASIC customer and its empty wallet, audited, in the caller's unit of work."""

    def __init__(self, accounts: AccountRepository, audit: AuditLogger, clock: Clock) -> None:
        self._accounts = accounts
        self._audit = audit
        self._clock = clock

    def execute(self, name: str, phone: str, push_token: str | None) -> RegisteredUser:
        if self._accounts.phone_exists(phone):
            raise PhoneAlreadyRegistered()
        account = UserAccount.new_customer(name, phone, push_token, self._clock.now())
        self._accounts.add(account)
        self._audit.record(
            AuditActor.customer(account.id), ADMINISTRATIVE, "CUSTOMER_REGISTERED",
            "Customer self-registration at BASIC level (FR-1)", "app_user", account.id,
        )
        return RegisteredUser(account.id, account.user_type, account.verification_level)


class RegisterAgent:
    """An admin creates an agent with its terminal id. [Guess] separate endpoint from customers."""

    def __init__(self, accounts: AccountRepository, audit: AuditLogger, clock: Clock) -> None:
        self._accounts = accounts
        self._audit = audit
        self._clock = clock

    def execute(self, admin_id: UUID, name: str, phone: str, terminal_id: str) -> RegisteredUser:
        if not self._accounts.staff_is_active(admin_id):
            raise StaffNotFound()
        if self._accounts.phone_exists(phone):
            raise PhoneAlreadyRegistered()
        if self._accounts.terminal_id_exists(terminal_id):
            raise TerminalIdAlreadyRegistered()
        account = UserAccount.new_agent(name, phone, terminal_id, self._clock.now())
        self._accounts.add(account)
        self._audit.record(
            AuditActor.staff(admin_id), ADMINISTRATIVE, "AGENT_REGISTERED",
            f"Admin registered agent with terminal {terminal_id}", "app_user", account.id,
        )
        return RegisteredUser(account.id, account.user_type, None)
