"""Fraud checks as a Chain of Responsibility (FR-18, FR-19, US-13): blocked account, single
amount, daily limit, velocity. All numbers come from RulesProvider at check time (FR-24)."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.accounts_wallet.api import AccountInfo
from paylink.modules.fees_commissions.api import BusinessRules
from paylink.modules.fraud_checks.api import FraudRequest, FraudService
from paylink.modules.fraud_checks.application.chain import build_chain, default_chain
from paylink.modules.fraud_checks.application.handlers import (
    AccountBlocked,
    DailyLimit,
    SingleAmount,
    Velocity,
)
from paylink.shared.clock import FixedClock
from tests.fakes.accounts import FakeAccounts
from tests.fakes.rules import FakeRulesProvider

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


class FakeActivity:
    def __init__(self, today: str = "0.00", recent: int = 0) -> None:
        self.today = Decimal(today)
        self.recent = recent
        self.asked: list[tuple] = []

    def total_today(self, payer_id, at):
        self.asked.append(("total_today", payer_id))
        return self.today

    def count_since(self, payer_id, since):
        self.asked.append(("count_since", payer_id, since))
        return self.recent


def request(amount="100.00", payer=None, min_amount="1.00", max_amount="5000.00"):
    return FraudRequest(payer or uuid4(), Decimal(amount), Decimal(min_amount),
                        Decimal(max_amount))


def service(accounts=None, activity=None, rules=None):
    return default_chain(accounts or FakeAccounts(), activity or FakeActivity(),
                         FakeRulesProvider(rules), FixedClock(NOW))


def test_is_a_fraud_service():
    assert isinstance(service(), FraudService)


def test_a_normal_payment_passes():
    decision = service().check(request())
    assert decision.allowed and decision.code is None


def test_blocked_account_is_rejected_first():
    accounts, activity = FakeAccounts(), FakeActivity(today="99999.00")
    payer = uuid4()
    accounts.add_account(AccountInfo(payer, "CUSTOMER", "BLOCKED", NOW + timedelta(minutes=5),
                                     "BASIC", Decimal("5000.00")))
    decision = service(accounts, activity).check(request(payer=payer))
    assert (decision.allowed, decision.code) == (False, "ACCOUNT_BLOCKED")
    assert decision.reason == "Your account is temporarily blocked."
    assert activity.asked == []  # short-circuit: later handlers never ran


@pytest.mark.parametrize("amount, code", [
    ("4.99", "AMOUNT_BELOW_MINIMUM"), ("10000.01", "AMOUNT_ABOVE_MAXIMUM"),
])
def test_global_single_payment_limits(amount, code):
    decision = service().check(request(amount, max_amount="20000.00", min_amount="1.00"))
    assert decision.code == code


def test_service_limits_apply_too():
    decision = service().check(request("50.00", min_amount="60.00"))
    assert decision.code == "AMOUNT_BELOW_MINIMUM"
    assert "60.00" in decision.reason


def test_limit_reasons_are_clear():
    decision = service().check(request("10000.01", max_amount="20000.00"))
    assert decision.reason == "The amount is above the single-payment limit of 10000.00 EGP."


def test_daily_limit_exactly_at_the_limit_is_allowed():
    assert service(activity=FakeActivity(today="4900.00")).check(request("100.00")).allowed


def test_daily_limit_exceeded():
    decision = service(activity=FakeActivity(today="4900.01")).check(request("100.00"))
    assert decision.code == "DAILY_LIMIT_EXCEEDED"
    assert decision.reason == "The daily limit of 5000.00 EGP would be exceeded."


def test_verified_customer_uses_the_account_daily_limit():
    accounts, payer = FakeAccounts(), uuid4()
    accounts.add_account(AccountInfo(payer, "CUSTOMER", "ACTIVE", None, "VERIFIED",
                                     Decimal("30000.00")))
    chain = service(accounts, FakeActivity(today="20000.00"))
    assert chain.check(request("5000.00", payer=payer)).allowed


def test_sixth_payment_in_the_window_blocks_the_account_for_10_minutes():
    accounts, payer = FakeAccounts(), uuid4()
    activity = FakeActivity(recent=5)
    decision = service(accounts, activity).check(request(payer=payer))
    assert decision.code == "VELOCITY_LIMIT"
    assert accounts.blocks == [(payer, NOW + timedelta(minutes=10),
                                "More than 5 payments in 60 seconds")]
    assert ("count_since", payer, NOW - timedelta(seconds=60)) in activity.asked


def test_fifth_payment_in_the_window_passes():
    assert service(activity=FakeActivity(recent=4)).check(request()).allowed


def test_rules_are_read_at_check_time():
    rules = FakeRulesProvider()
    chain = default_chain(FakeAccounts(), FakeActivity(), rules, FixedClock(NOW))
    assert chain.check(request("4000.00", max_amount="20000.00")).allowed
    rules.rules = BusinessRules(max_payment=Decimal("3000.00"))
    assert chain.check(request("4000.00", max_amount="20000.00")).code == "AMOUNT_ABOVE_MAXIMUM"


def test_a_new_rule_is_one_more_handler():
    class AlwaysReject:
        def __init__(self):
            self.next = None

        def handle(self, req):
            from paylink.modules.fraud_checks.api import FraudDecision
            return FraudDecision.reject("TEST", "no")

    rules, clock, accounts = FakeRulesProvider(), FixedClock(NOW), FakeAccounts()
    chain = build_chain([AccountBlocked(accounts, clock), SingleAmount(rules), AlwaysReject(),
                         DailyLimit(accounts, FakeActivity(), clock),
                         Velocity(accounts, FakeActivity(), rules, clock)])
    assert chain.check(request()).code == "TEST"
