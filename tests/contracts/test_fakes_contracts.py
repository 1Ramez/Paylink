"""The fakes other members use must behave like the real modules will."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from paylink.modules.accounts_wallet.api import (
    AccountInfo,
    AccountNotFound,
    Accounts,
    InsufficientFunds,
    Wallet,
)
from paylink.modules.fees_commissions.api import (
    BusinessRules,
    FeeQuote,
    Fees,
    RulesProvider,
    default_rules_provider,
)
from paylink.modules.notifications.api import Accounts as NotificationsAccounts
from paylink.shared.errors import DomainError
from tests.contracts.wallet_contract import WALLET_CONTRACT
from tests.fakes.accounts import DEFAULT_CONTACT, FakeAccounts
from tests.fakes.fees import FakeFees
from tests.fakes.rules import FakeRulesProvider
from tests.fakes.wallet import FakeWallet

AT = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
SERVICE = uuid4()


# ---------- Wallet ----------


def make_fake_wallet(balance: Decimal) -> tuple[Wallet, UUID]:
    payer = uuid4()
    return FakeWallet({payer: balance}), payer


@pytest.mark.parametrize("check", WALLET_CONTRACT, ids=lambda c: c.__name__)
def test_fake_wallet_meets_the_wallet_contract(check):
    check(make_fake_wallet)


def test_fake_wallet_records_calls_and_balances():
    payer = uuid4()
    wallet = FakeWallet({payer: Decimal("400.00")})

    wallet.hold("PL-1", payer, Decimal("352.50"), biller_code="ELECTROCO")

    assert wallet.available(payer) == Decimal("47.50")
    assert wallet.held(payer) == Decimal("352.50")
    assert wallet.calls[0] == ("hold", "PL-1", payer, Decimal("352.50"))


def test_fake_wallet_credits_commission_to_the_agent():
    agent = uuid4()
    wallet = FakeWallet()

    wallet.credit_commission(agent, "PL-1", Decimal("1.00"))
    wallet.credit_commission(agent, "PL-1", Decimal("1.00"))

    assert wallet.available(agent) == Decimal("1.00")


def test_insufficient_funds_is_a_domain_error_with_its_code():
    error = InsufficientFunds(Decimal("10.00"), Decimal("5.00"))

    assert isinstance(error, DomainError)
    assert error.code == "INSUFFICIENT_FUNDS"
    assert error.http_status == 409


# ---------- Accounts ----------


def test_fake_accounts_meets_both_accounts_protocols():
    fake = FakeAccounts()

    assert isinstance(fake, Accounts)
    assert isinstance(fake, NotificationsAccounts)


def test_fake_accounts_default_is_an_active_basic_customer_with_5000_limit():
    user = uuid4()

    info = FakeAccounts().get_account(user)

    assert info == AccountInfo(user, "CUSTOMER", "ACTIVE", None, "BASIC", Decimal("5000.00"))


def test_fake_accounts_keeps_the_existing_contact_behaviour():
    assert FakeAccounts().get_contact(uuid4()) == DEFAULT_CONTACT


def test_fake_accounts_blocks_temporarily_and_records_it():
    user = uuid4()
    fake = FakeAccounts()
    until = AT + timedelta(minutes=10)

    fake.block_temporarily(user, until, "velocity")

    info = fake.get_account(user)
    assert info.status == "BLOCKED"
    assert info.blocked_until == until
    assert fake.blocks == [(user, until, "velocity")]


def test_fake_accounts_can_simulate_an_unknown_account():
    user = uuid4()
    fake = FakeAccounts()
    fake.remove(user)

    with pytest.raises(AccountNotFound):
        fake.get_account(user)


# ---------- Fees and rules ----------


def quote(fees: Fees, category: str, amount: str, biller: str = "ELECTROCO", at=AT) -> FeeQuote:
    return fees.quote(SERVICE, biller, category, Decimal(amount), at)


def test_fake_fees_is_a_fees():
    assert isinstance(FakeFees(), Fees)


@pytest.mark.parametrize(
    ("category", "amount", "fee"),
    [
        ("MOBILE", "50.00", "1.00"),
        ("MOBILE", "200.00", "3.00"),
        ("INTERNET", "200.00", "2.00"),
        ("INTERNET", "201.00", "4.00"),
        ("ELECTRICITY", "350.00", "2.50"),
        ("WATER", "120.00", "2.50"),
    ],
)
def test_fake_fees_follow_section_2_6(category, amount, fee):
    result = quote(FakeFees(), category, amount)

    assert result.fee == Decimal(fee)
    assert result.total == Decimal(amount) + Decimal(fee)
    assert result.promotion_id is None


def test_fake_fees_promotion_window_gives_zero_fee_for_that_biller_only():
    fees = FakeFees(promotion=("ELECTROCO", AT - timedelta(days=1), AT + timedelta(days=1)))

    promoted = quote(fees, "ELECTRICITY", "350.00", biller="ELECTROCO")
    other = quote(fees, "WATER", "120.00", biller="AQUACO")
    after = quote(fees, "ELECTRICITY", "350.00", biller="ELECTROCO", at=AT + timedelta(days=2))

    assert promoted.fee == Decimal("0.00")
    assert promoted.promotion_id is not None
    assert other.fee == Decimal("2.50")
    assert after.fee == Decimal("2.50")


def test_commission_is_40_percent_rounded_half_up():
    fees = FakeFees()

    assert fees.commission_for(Decimal("2.50")) == Decimal("1.00")
    assert fees.commission_for(Decimal("1.01")) == Decimal("0.40")
    assert fees.commission_for(Decimal("1.05")) == Decimal("0.42")


def test_business_rules_defaults_match_section_2_6():
    rules = BusinessRules()

    assert rules.daily_limit_basic == Decimal("5000.00")
    assert rules.daily_limit_verified == Decimal("30000.00")
    assert (rules.min_payment, rules.max_payment) == (Decimal("5.00"), Decimal("10000.00"))
    assert rules.commission_rate == Decimal("0.40")
    assert (rules.velocity_max_payments, rules.velocity_window_seconds) == (5, 60)
    assert rules.velocity_block_minutes == 10
    assert rules.biller_timeout_seconds == 10
    assert rules.requery_delays_minutes == (1, 5, 15)
    assert rules.notification_retries == 3


def test_rules_providers_meet_the_protocol_and_are_editable_in_tests():
    fake = FakeRulesProvider()
    fake.rules = BusinessRules(daily_limit_basic=Decimal("100.00"))

    assert isinstance(fake, RulesProvider)
    assert isinstance(default_rules_provider(), RulesProvider)
    assert fake.current().daily_limit_basic == Decimal("100.00")
    assert default_rules_provider().current() == BusinessRules()
