"""Business rules as settings (FR-24): parse and validate one value, build BusinessRules."""
from dataclasses import fields
from decimal import Decimal, InvalidOperation
from typing import Any

from paylink.modules.fees_commissions.api import BusinessRules
from paylink.shared.errors import DomainError

DEFAULTS = BusinessRules()
KINDS = {f.name: type(getattr(DEFAULTS, f.name)) for f in fields(BusinessRules)}


class UnknownSetting(DomainError):
    def __init__(self, key: str) -> None:
        super().__init__("UNKNOWN_SETTING", f"There is no setting called {key}.", 404,
                         {"key": key})


class InvalidSetting(DomainError):
    def __init__(self, key: str, problem: str) -> None:
        super().__init__("INVALID_SETTING", f"{key}: {problem}", 422, {"key": key})


def parse(key: str, value: Any) -> Any:
    """The typed value for `key`, or InvalidSetting/UnknownSetting."""
    kind = KINDS.get(key)
    if kind is None:
        raise UnknownSetting(key)
    try:
        if kind is Decimal:
            number = Decimal(str(value))
            if not number.is_finite() or number < 0:
                raise InvalidSetting(key, "must be a number of 0 or more")
            if key == "commission_rate" and number > 1:
                raise InvalidSetting(key, "must be between 0 and 1")
            return number
        if kind is int:
            if isinstance(value, bool) or int(value) != value or int(value) < 0:
                raise InvalidSetting(key, "must be a whole number of 0 or more")
            return int(value)
        if kind is tuple:
            items = tuple(int(v) for v in value)
            if not items or any(v <= 0 for v in items):
                raise InvalidSetting(key, "must be a list of positive whole numbers")
            return items
    except (InvalidOperation, TypeError, ValueError) as error:
        raise InvalidSetting(key, "has the wrong type") from error
    raise InvalidSetting(key, "cannot be changed")


def to_json(value: Any) -> Any:
    if isinstance(value, Decimal):
        return f"{value:.2f}" if value.as_tuple().exponent >= -2 else str(value)
    if isinstance(value, tuple):
        return list(value)
    return value


def rules_from(stored: dict[str, Any]) -> BusinessRules:
    """Stored values over the defaults; a key missing from the table keeps its default."""
    return BusinessRules(**{k: parse(k, v) for k, v in stored.items() if k in KINDS})
