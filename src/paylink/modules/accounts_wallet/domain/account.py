"""Customer and agent accounts (class.puml: User, Customer, Agent; table app_user)."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from paylink.modules.accounts_wallet.api import AccountInfo
from paylink.modules.fees_commissions.api import BusinessRules


@dataclass
class UserAccount:
    id: UUID
    user_type: str  # CUSTOMER or AGENT
    name: str
    phone: str
    status: str  # ACTIVE or BLOCKED
    blocked_until: datetime | None
    verification_level: str | None  # BASIC or VERIFIED, customers only
    terminal_id: str | None  # agents only
    push_token: str | None
    created_at: datetime

    @classmethod
    def new_customer(
        cls, name: str, phone: str, push_token: str | None, now: datetime
    ) -> "UserAccount":
        """FR-1: a new customer starts ACTIVE at the BASIC verification level."""
        return cls(uuid4(), "CUSTOMER", name, phone, "ACTIVE", None, "BASIC", None, push_token, now)

    @classmethod
    def new_agent(cls, name: str, phone: str, terminal_id: str, now: datetime) -> "UserAccount":
        return cls(uuid4(), "AGENT", name, phone, "ACTIVE", None, None, terminal_id, None, now)

    def is_blocked(self, now: datetime) -> bool:
        """Blocked if the status says so, or while a temporary block has not ended."""
        if self.status == "BLOCKED":
            return True
        return self.blocked_until is not None and self.blocked_until > now

    def daily_limit(self, rules: BusinessRules) -> Decimal:
        """Verified customers get the verified limit; basic customers and agents the basic one.

        [Guess] Agents have no verification level; they pay on behalf of customers, whose own
        limit is what Fraud Checks should apply.
        """
        if self.verification_level == "VERIFIED":
            return rules.daily_limit_verified
        return rules.daily_limit_basic

    def to_info(self, now: datetime, rules: BusinessRules) -> AccountInfo:
        blocked = self.blocked_until
        future_block = blocked if blocked is not None and blocked > now else None
        return AccountInfo(
            user_id=self.id,
            user_type=self.user_type,  # type: ignore[arg-type]
            status="BLOCKED" if self.is_blocked(now) else "ACTIVE",
            blocked_until=future_block,
            verification_level=self.verification_level,  # type: ignore[arg-type]
            daily_limit=self.daily_limit(rules),
        )
