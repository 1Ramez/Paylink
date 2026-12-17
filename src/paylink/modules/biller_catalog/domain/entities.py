"""Biller Catalog domain: billers, their services and the input fields each service needs.

No framework imports. Amounts are Decimal with 2 places (shared.money).
"""
import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from paylink.modules.biller_catalog.domain.errors import (
    AmountOutOfRange,
    InvalidServiceInputs,
    ServiceDisabled,
)
from paylink.shared.money import to_money

CODE = re.compile(r"^[A-Z][A-Z0-9_]{1,49}$")
FIELD_NAME = re.compile(r"^[a-z][a-z0-9_]{0,49}$")


def check_code(code: str, what: str) -> str:
    if not CODE.match(code):
        raise ValueError(f"{what} code must be UPPER_SNAKE_CASE (2 to 50 characters): {code!r}")
    return code


class ServiceCategory(StrEnum):
    """Decides the fee rule (section 2.6)."""

    ELECTRICITY = "ELECTRICITY"
    WATER = "WATER"
    MOBILE = "MOBILE"
    INTERNET = "INTERNET"


@dataclass(frozen=True)
class InputField:
    """One value the customer must give, such as meter_number. pattern is a full-match regex."""

    name: str
    label: str
    pattern: str | None = None
    required: bool = True

    def __post_init__(self) -> None:
        if not FIELD_NAME.match(self.name):
            raise ValueError(f"input field name must be snake_case: {self.name!r}")
        if self.pattern is not None:
            re.compile(self.pattern)

    def problem(self, value: object) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return "must be a non-empty string"
        if self.pattern and not re.fullmatch(self.pattern, value):
            return "does not match the required format"
        return None


@dataclass
class Service:
    id: UUID
    biller_id: UUID
    code: str
    name: str
    category: ServiceCategory
    min_amount: Decimal
    max_amount: Decimal
    active: bool = True
    input_fields: tuple[InputField, ...] = ()

    def __post_init__(self) -> None:
        check_code(self.code, "service")
        self.category = ServiceCategory(self.category)
        self.min_amount = to_money(self.min_amount)
        self.max_amount = to_money(self.max_amount)
        if self.min_amount <= 0 or self.min_amount > self.max_amount:
            raise ValueError("min_amount must be above 0 and not above max_amount")
        self.input_fields = tuple(self.input_fields)
        names = [f.name for f in self.input_fields]
        if len(names) != len(set(names)):
            raise ValueError("input field names must be unique within a service")

    def accepts(self, amount: Decimal) -> bool:
        return self.min_amount <= to_money(amount) <= self.max_amount

    def check_amount(self, amount: Decimal) -> None:
        if not self.accepts(amount):
            raise AmountOutOfRange(to_money(amount), self.min_amount, self.max_amount)

    def validate_inputs(self, values: dict[str, object]) -> dict[str, str]:
        """Return the values if every required field is there and matches; else raise with all
        problems at once (unknown fields too, so typos are not silently dropped)."""
        problems: dict[str, str] = {}
        known = {f.name: f for f in self.input_fields}
        for f in self.input_fields:
            if f.name not in values or values[f.name] in (None, ""):
                if f.required:
                    problems[f.name] = "required"
                continue
            problem = f.problem(values[f.name])
            if problem:
                problems[f.name] = problem
        for name in values:
            if name not in known:
                problems[name] = "unknown field"
        if problems:
            raise InvalidServiceInputs(problems)
        return {name: str(value) for name, value in values.items()}

    def ensure_payable(self, biller_active: bool) -> None:
        if not (self.active and biller_active):
            raise ServiceDisabled(self.id)


@dataclass
class Biller:
    """Aggregate root. Disabling keeps the configuration (US-15 criterion 3)."""

    id: UUID
    code: str
    name: str
    active: bool = True
    services: list[Service] = field(default_factory=list)

    def __post_init__(self) -> None:
        check_code(self.code, "biller")

    def add_service(self, service: Service) -> None:
        if any(s.code == service.code for s in self.services):
            raise ValueError(f"service code {service.code} already exists for {self.code}")
        self.services.append(service)

    def disable(self) -> None:
        self.active = False

    def enable(self) -> None:
        self.active = True
