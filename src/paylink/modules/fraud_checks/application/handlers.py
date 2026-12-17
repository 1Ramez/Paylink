"""The fraud rules, one handler each (Chain of Responsibility). A handler either rejects with a
clear reason or passes the request to the next one; a new rule is one new handler."""
from datetime import timedelta
from decimal import Decimal

from paylink.modules.accounts_wallet.api import Accounts
from paylink.modules.fees_commissions.api import RulesProvider
from paylink.modules.fraud_checks.api import FraudDecision, FraudRequest, PaymentActivity
from paylink.shared.clock import Clock


class Handler:
    next: "Handler | None" = None

    def handle(self, request: FraudRequest) -> FraudDecision:
        decision = self.check(request)
        if not decision.allowed or self.next is None:
            return decision
        return self.next.handle(request)

    def check(self, request: FraudRequest) -> FraudDecision:
        raise NotImplementedError


class AccountBlocked(Handler):
    def __init__(self, accounts: Accounts, clock: Clock) -> None:
        self.accounts, self.clock = accounts, clock

    def check(self, request: FraudRequest) -> FraudDecision:
        account = self.accounts.get_account(request.payer_id)
        until = account.blocked_until
        if account.status == "BLOCKED" or (until is not None and until > self.clock.now()):
            return FraudDecision.reject("ACCOUNT_BLOCKED", "Your account is temporarily blocked.")
        return FraudDecision.allow()


class SingleAmount(Handler):
    """Global 5 / 10,000 from the rules plus the service's own min and max (bill amount)."""

    def __init__(self, rules: RulesProvider) -> None:
        self.rules = rules

    def check(self, request: FraudRequest) -> FraudDecision:
        rules = self.rules.current()
        low = max(rules.min_payment, request.service_min_amount)
        high = min(rules.max_payment, request.service_max_amount)
        if request.bill_amount < low:
            return FraudDecision.reject(
                "AMOUNT_BELOW_MINIMUM", f"The amount is below the minimum of {low:.2f} EGP.")
        if request.bill_amount > high:
            return FraudDecision.reject(
                "AMOUNT_ABOVE_MAXIMUM",
                f"The amount is above the single-payment limit of {high:.2f} EGP.")
        return FraudDecision.allow()


class DailyLimit(Handler):
    """Today's total plus this amount may reach the limit exactly (US-13 AC4)."""

    def __init__(self, accounts: Accounts, activity: PaymentActivity, clock: Clock) -> None:
        self.accounts, self.activity, self.clock = accounts, activity, clock

    def check(self, request: FraudRequest) -> FraudDecision:
        limit: Decimal = self.accounts.get_account(request.payer_id).daily_limit
        today = self.activity.total_today(request.payer_id, self.clock.now())
        if today + request.bill_amount > limit:
            return FraudDecision.reject(
                "DAILY_LIMIT_EXCEEDED", f"The daily limit of {limit:.2f} EGP would be exceeded.")
        return FraudDecision.allow()


class Velocity(Handler):
    """More than velocity_max_payments in the window: reject and block the account (FR-19)."""

    def __init__(self, accounts: Accounts, activity: PaymentActivity, rules: RulesProvider,
                 clock: Clock) -> None:
        self.accounts, self.activity, self.rules, self.clock = accounts, activity, rules, clock

    def check(self, request: FraudRequest) -> FraudDecision:
        rules, now = self.rules.current(), self.clock.now()
        window = timedelta(seconds=rules.velocity_window_seconds)
        if self.activity.count_since(request.payer_id, now - window) < rules.velocity_max_payments:
            return FraudDecision.allow()
        self.accounts.block_temporarily(
            request.payer_id, now + timedelta(minutes=rules.velocity_block_minutes),
            f"More than {rules.velocity_max_payments} payments in "
            f"{rules.velocity_window_seconds} seconds",
        )
        return FraudDecision.reject(
            "VELOCITY_LIMIT",
            f"Too many payments in a short time; the account is blocked for "
            f"{rules.velocity_block_minutes} minutes.")
