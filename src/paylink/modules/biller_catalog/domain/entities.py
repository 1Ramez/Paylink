"""Biller catalog domain entities: Biller, Service, ServiceInputField."""
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from paylink.shared.errors import DomainError


class ServiceCategory(StrEnum):
    ELECTRICITY = "ELECTRICITY"
    WATER = "WATER"
    MOBILE = "MOBILE"
    INTERNET = "INTERNET"


@dataclass(frozen=True)
class ServiceInputField:
    """A required input field for a service (e.g., meter_number, phone_number)."""

    name: str
    label: str
    pattern: str  # regex pattern for validation
    required: bool = True


@dataclass
class Service:
    """A billable service offered by a biller."""

    id: UUID
    biller_id: UUID
    code: str
    name: str
    category: ServiceCategory
    min_amount: Decimal
    max_amount: Decimal
    input_fields: list[ServiceInputField] = field(default_factory=list)
    active: bool = True

    def accepts(self, amount: Decimal) -> bool:
        """Check if the amount is within the service's allowed range."""
        return self.min_amount <= amount <= self.max_amount

    def validate_inputs(self, values: dict[str, Any]) -> None:
        """Validate input values against the service's input field definitions.

        Raises InvalidServiceInput if validation fails.
        """
        import re

        for input_field in self.input_fields:
            value = values.get(input_field.name)
            if input_field.required and not value:
                raise InvalidServiceInput(
                    f"Missing required field: {input_field.label}",
                    {"field": input_field.name},
                )
            if value and input_field.pattern:
                if not re.match(input_field.pattern, str(value)):
                    raise InvalidServiceInput(
                        f"Invalid format for {input_field.label}",
                        {"field": input_field.name, "pattern": input_field.pattern},
                    )


@dataclass
class Biller:
    """A biller (payment provider) in the catalog."""

    id: UUID
    code: str
    name: str
    active: bool = True
    services: list[Service] = field(default_factory=list)

    def add_service(self, service: Service) -> None:
        """Add a service to this biller."""
        self.services.append(service)

    def disable(self) -> None:
        """Disable this biller (hide from customers, no new payments)."""
        self.active = False

    def enable(self) -> None:
        """Re-enable this biller."""
        self.active = True


class BillerNotFound(DomainError):
    def __init__(self, biller_id: UUID | None = None, biller_code: str | None = None) -> None:
        details: dict[str, str] = {}
        if biller_id:
            details["biller_id"] = str(biller_id)
        if biller_code:
            details["biller_code"] = biller_code
        super().__init__("BILLER_NOT_FOUND", "Biller not found.", 404, details)


class ServiceNotFound(DomainError):
    def __init__(self, service_id: UUID) -> None:
        super().__init__(
            "SERVICE_NOT_FOUND",
            "Service not found.",
            404,
            {"service_id": str(service_id)},
        )


class InvalidServiceInput(DomainError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__("INVALID_SERVICE_INPUT", message, 400, details)


class ServiceDisabled(DomainError):
    def __init__(self, service_id: UUID) -> None:
        super().__init__(
            "SERVICE_DISABLED",
            "This service is currently disabled.",
            400,
            {"service_id": str(service_id)},
        )


class BillerDisabled(DomainError):
    def __init__(self, biller_code: str) -> None:
        super().__init__(
            "BILLER_DISABLED",
            "This biller is currently disabled.",
            400,
            {"biller_code": biller_code},
        )
