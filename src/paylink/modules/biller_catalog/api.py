"""Public interface of Biller Catalog (M3). Other modules import ONLY this file.

Used by Payment Processing (M2) to check a service before a payment, and by Biller
Integration (M3) to know which biller a service belongs to.
Fake for tests: tests/fakes/catalog.py.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import UUID

from paylink.modules.biller_catalog.domain.errors import (
    AmountOutOfRange,
    BillerCodeTaken,
    BillerNotFound,
    InvalidServiceInputs,
    ServiceCodeTaken,
    ServiceDisabled,
    ServiceNotFound,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

__all__ = [
    "AmountOutOfRange",
    "BillerCodeTaken",
    "BillerNotFound",
    "Catalog",
    "InputFieldInfo",
    "InvalidServiceInputs",
    "ServiceCodeTaken",
    "ServiceDisabled",
    "ServiceInfo",
    "ServiceNotFound",
    "catalog_for",
]


@dataclass(frozen=True)
class InputFieldInfo:
    name: str
    label: str
    pattern: str | None
    required: bool


@dataclass(frozen=True)
class ServiceInfo:
    """What other modules may know about a service.

    active is False when the service OR its biller is disabled. category is ELECTRICITY,
    WATER, MOBILE or INTERNET (it is what Fees.quote needs).
    """

    service_id: UUID
    service_code: str
    service_name: str
    biller_id: UUID
    biller_code: str
    biller_name: str
    category: str
    min_amount: Decimal
    max_amount: Decimal
    active: bool
    input_fields: tuple[InputFieldInfo, ...]


@runtime_checkable
class Catalog(Protocol):
    def get_service(self, service_id: UUID) -> ServiceInfo:
        """Raise ServiceNotFound. Returns disabled services too (active=False)."""
        ...

    def validate_payment(
        self, service_id: UUID, input_values: dict[str, str], amount: Decimal
    ) -> ServiceInfo:
        """Check a payment request against the catalog before any money moves.

        Raise ServiceNotFound, ServiceDisabled, InvalidServiceInputs (details.fields lists the
        problems) or AmountOutOfRange. [Guess] Added to the agreed get_service so the input and
        amount rules live in one place (M3) instead of being repeated by Payment Processing.
        """
        ...


def catalog_for(session: "Session") -> Catalog:
    """The real Catalog, reading in the caller's session."""
    from paylink.modules.biller_catalog.application.catalog import CatalogService
    from paylink.modules.biller_catalog.infrastructure.repository import SqlBillerRepository

    return CatalogService(SqlBillerRepository(session))
