"""Unit tests for the account rules (no database)."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from paylink.modules.accounts_wallet.domain.account import UserAccount

from paylink.modules.fees_commissions.api import BusinessRules

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
RULES = BusinessRules()


def customer(**changes) -> UserAccount:
    account = UserAccount.new_customer("Mona", "+201001234567", None, NOW)
    for key, value in changes.items():
        setattr(account, key, value)
    return account


def test_new_customer_is_active_basic_without_terminal():
    account = customer()

    assert account.user_type == "CUSTOMER"
    assert account.status == "ACTIVE"
    assert account.verification_level == "BASIC"
    assert account.terminal_id is None


def test_new_agent_has_a_terminal_and_no_verification_level():
    agent = UserAccount.new_agent("Kiosk 7", "+201009999999", "T-0007", NOW)

    assert agent.user_type == "AGENT"
    assert agent.verification_level is None
    assert agent.terminal_id == "T-0007"


def test_basic_customer_gets_the_basic_daily_limit():
    assert customer().to_info(NOW, RULES).daily_limit == Decimal("5000.00")


def test_verified_customer_gets_the_verified_daily_limit():
    info = customer(verification_level="VERIFIED").to_info(NOW, RULES)

    assert info.daily_limit == Decimal("30000.00")


def test_daily_limit_follows_the_rules_provider_values():
    rules = BusinessRules(daily_limit_basic=Decimal("100.00"))

    assert customer().to_info(NOW, rules).daily_limit == Decimal("100.00")


def test_blocked_until_in_the_future_reports_blocked():
    until = NOW + timedelta(minutes=10)

    info = customer(blocked_until=until).to_info(NOW, RULES)

    assert info.status == "BLOCKED"
    assert info.blocked_until == until


def test_blocked_until_in_the_past_reports_active():
    info = customer(blocked_until=NOW - timedelta(seconds=1)).to_info(NOW, RULES)

    assert info.status == "ACTIVE"
    assert info.blocked_until is None


def test_block_ends_exactly_at_blocked_until():
    assert customer(blocked_until=NOW).to_info(NOW, RULES).status == "ACTIVE"


def test_status_blocked_without_end_stays_blocked():
    assert customer(status="BLOCKED").to_info(NOW, RULES).status == "BLOCKED"
