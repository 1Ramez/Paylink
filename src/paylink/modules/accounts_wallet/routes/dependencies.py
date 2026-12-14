"""FastAPI dependencies of accounts_wallet. Tests override get_clock and get_session_factory."""
from paylink.modules.fees_commissions.api import RulesProvider, default_rules_provider
from paylink.shared.clock import Clock, SystemClock


def get_clock() -> Clock:
    return SystemClock()


def get_rules_provider() -> RulesProvider:
    return default_rules_provider()
