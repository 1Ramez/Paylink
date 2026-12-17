"""Staff actions on accounts: block/unblock by SUPPORT (FR-21, US-14) and the verification
upgrade by ADMIN (FR-2, decision 1). Each one is audited in the same transaction (FR-25).
Payments already in progress are not cancelled by a block (US-14)."""
from uuid import UUID

from paylink.modules.accounts_wallet.api import AccountNotFound
from paylink.modules.accounts_wallet.application.ports import AccountRepository, AuditLogger
from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.domain.audit import ADMINISTRATIVE, AuditActor
from paylink.shared.errors import DomainError


class SupportActions:
    def __init__(self, accounts: AccountRepository, audit: AuditLogger) -> None:
        self._accounts = accounts
        self._audit = audit

    def block(self, staff_id: UUID, user_id: UUID, reason: str) -> None:
        self._load(user_id)
        self._accounts.set_status(user_id, "BLOCKED")
        self._record(staff_id, "ACCOUNT_BLOCKED", reason, user_id)

    def unblock(self, staff_id: UUID, user_id: UUID, reason: str) -> None:
        self._load(user_id)
        self._accounts.set_status(user_id, "ACTIVE")
        self._record(staff_id, "ACCOUNT_UNBLOCKED", reason, user_id)

    def verify(self, admin_id: UUID, user_id: UUID, reason: str) -> None:
        account = self._load(user_id)
        if account.user_type != "CUSTOMER":
            raise DomainError("NOT_A_CUSTOMER", "Only customers have a verification level.",
                              409, {"user_id": str(user_id)})
        if account.verification_level == "VERIFIED":
            raise DomainError("ALREADY_VERIFIED", "This customer is already verified.", 409,
                              {"user_id": str(user_id)})
        self._accounts.set_verification_level(user_id, "VERIFIED")
        self._record(admin_id, "CUSTOMER_VERIFIED", reason, user_id)

    def _load(self, user_id: UUID) -> UserAccount:
        account = self._accounts.get(user_id, for_update=True)
        if account is None:
            raise AccountNotFound(user_id)
        return account

    def _record(self, staff_id: UUID, action: str, reason: str, user_id: UUID) -> None:
        self._audit.record(AuditActor.staff(staff_id), ADMINISTRATIVE, action, reason,
                           "app_user", user_id)
