"""AccountsService: the real implementation of the Accounts protocol in api.py."""
from datetime import datetime
from uuid import UUID

from paylink.modules.accounts_wallet.api import AccountInfo, AccountNotFound
from paylink.modules.accounts_wallet.application.ports import AccountRepository, AuditLogger
from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.domain.audit import ADMINISTRATIVE, AuditActor
from paylink.modules.fees_commissions.api import RulesProvider
from paylink.modules.notifications.api import Contact
from paylink.shared.clock import Clock


class AccountsService:
    """Runs in the caller's session (the repository and audit logger share it)."""

    def __init__(
        self, accounts: AccountRepository, rules: RulesProvider, clock: Clock, audit: AuditLogger
    ) -> None:
        self._accounts = accounts
        self._rules = rules
        self._clock = clock
        self._audit = audit

    def get_account(self, user_id: UUID) -> AccountInfo:
        return self._load(user_id).to_info(self._clock.now(), self._rules.current())

    def get_contact(self, user_id: UUID) -> Contact:
        account = self._load(user_id)
        return Contact(phone=account.phone, push_token=account.push_token or "")

    def block_temporarily(self, user_id: UUID, until: datetime, reason: str) -> None:
        self._load(user_id, for_update=True)
        self._accounts.set_blocked_until(user_id, until)
        self._audit.record(
            AuditActor.system(), ADMINISTRATIVE, "VELOCITY_BLOCK", reason, "app_user", user_id
        )

    def _load(self, user_id: UUID, *, for_update: bool = False) -> UserAccount:
        account = self._accounts.get(user_id, for_update=for_update)
        if account is None:
            raise AccountNotFound(user_id)
        return account
