"""Fake RulesProvider: section 2.6 defaults; tests may replace .rules."""
from paylink.modules.fees_commissions.api import BusinessRules


class FakeRulesProvider:
    def __init__(self, rules: BusinessRules | None = None) -> None:
        self.rules = rules or BusinessRules()

    def current(self) -> BusinessRules:
        return self.rules
