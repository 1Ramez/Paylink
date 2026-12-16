"""Builds the chain. Order matters: cheap checks first, Velocity last because it blocks."""
from paylink.modules.accounts_wallet.api import Accounts
from paylink.modules.fees_commissions.api import RulesProvider
from paylink.modules.fraud_checks.api import FraudDecision, FraudRequest, PaymentActivity
from paylink.modules.fraud_checks.application.handlers import (
    AccountBlocked,
    DailyLimit,
    SingleAmount,
    Velocity,
)
from paylink.shared.clock import Clock


class FraudChain:
    def __init__(self, first) -> None:
        self.first = first

    def check(self, request: FraudRequest) -> FraudDecision:
        return self.first.handle(request)


def build_chain(handlers: list) -> FraudChain:
    for current, following in zip(handlers, handlers[1:], strict=False):
        current.next = following
    return FraudChain(handlers[0])


def default_chain(accounts: Accounts, activity: PaymentActivity, rules: RulesProvider,
                  clock: Clock) -> FraudChain:
    return build_chain([
        AccountBlocked(accounts, clock), SingleAmount(rules),
        DailyLimit(accounts, activity, clock), Velocity(accounts, activity, rules, clock),
    ])
