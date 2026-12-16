"""Catalog errors. They use the shared error shape; api.py re-exports them."""
from decimal import Decimal
from uuid import UUID

from paylink.shared.errors import DomainError


class BillerNotFound(DomainError):
    def __init__(self, key: UUID | str) -> None:
        super().__init__("BILLER_NOT_FOUND", "No biller with this id or code.", 404,
                         {"biller": str(key)})


class ServiceNotFound(DomainError):
    def __init__(self, service_id: UUID) -> None:
        super().__init__("SERVICE_NOT_FOUND", "No service with this id.", 404,
                         {"service_id": str(service_id)})


class BillerCodeTaken(DomainError):
    def __init__(self, code: str) -> None:
        super().__init__("BILLER_CODE_TAKEN", "A biller with this code already exists.", 409,
                         {"code": code})


class ServiceCodeTaken(DomainError):
    def __init__(self, biller_code: str, code: str) -> None:
        super().__init__("SERVICE_CODE_TAKEN", "This biller already has a service with this code.",
                         409, {"biller_code": biller_code, "code": code})


class ServiceDisabled(DomainError):
    """The service or its biller is disabled, so it cannot be inquired or paid."""

    def __init__(self, service_id: UUID) -> None:
        super().__init__("SERVICE_DISABLED", "This service or its biller is disabled.", 409,
                         {"service_id": str(service_id)})


class AmountOutOfRange(DomainError):
    def __init__(self, amount: Decimal, min_amount: Decimal, max_amount: Decimal) -> None:
        super().__init__(
            "AMOUNT_OUT_OF_RANGE", "The amount is outside the limits of this service.", 400,
            {"amount": str(amount), "min_amount": str(min_amount),
             "max_amount": str(max_amount)},
        )


class InvalidServiceInputs(DomainError):
    """details.fields maps each bad field name to what is wrong with it."""

    def __init__(self, fields: dict[str, str]) -> None:
        super().__init__("INVALID_SERVICE_INPUTS", "Some input fields are missing or not valid.",
                         400, {"fields": fields})
