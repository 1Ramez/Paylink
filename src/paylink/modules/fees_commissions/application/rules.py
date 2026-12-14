"""Rules provider used until the database-backed one (Step 7, FR-24) exists."""
from paylink.modules.fees_commissions.api import BusinessRules


class StaticRulesProvider:
    """Returns the section 2.6 defaults (or the rules it was given)."""

    def __init__(self, rules: BusinessRules | None = None) -> None:
        self._rules = rules or BusinessRules()

    def current(self) -> BusinessRules:
        return self._rules
