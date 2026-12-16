"""Public interface of Biller Catalog (M3). Other modules import ONLY this file.

Used by Payment Processing (M2) for service info and input validation.
Fakes for tests: tests/fakes/catalog.py.

Contracts provided:
- Catalog.get_service(service_id) -> ServiceInfo
- ServiceInfo(service_id, biller_code, category, input_fields, min_amount, max_amount, active)
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
from uuid import UUID

from paylink.modules.biller_catalog.domain.entities import (
    BillerDisabled,
    BillerNotFound,
    InvalidServiceInput,
    ServiceDisabled,
    ServiceNotFound,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

# Re-export domain errors for other modules
__all__ = [
    "ServiceInfo",
    "BillerInfo",
    "Catalog",
    "catalog_for",
    "BillerNotFound",
    "ServiceNotFound",
    "InvalidServiceInput",
    "ServiceDisabled",
    "BillerDisabled",
]


@dataclass(frozen=True)
class ServiceInfo:
    """Public view of a service.

    service_id: UUID of the service
    biller_code: code of the biller (ELECTROCO, AQUACO, TOPUPNET, NETCO)
    category: ELECTRICITY, WATER, MOBILE, INTERNET
    input_fields: list of {name, label, pattern, required}
    min_amount: minimum bill amount
    max_amount: maximum bill amount
    active: True if both service and biller are active
    """

    service_id: UUID
    biller_code: str
    category: str
    input_fields: list[dict[str, Any]]
    min_amount: Decimal
    max_amount: Decimal
    active: bool


@dataclass(frozen=True)
class BillerInfo:
    """Public view of a biller."""

    biller_id: UUID
    code: str
    name: str
    active: bool


@runtime_checkable
class Catalog(Protocol):
    """Read-only view of the biller catalog for other modules."""

    def get_service(self, service_id: UUID) -> ServiceInfo:
        """Get service info by ID.

        Raises ServiceNotFound if the service does not exist.
        Does NOT raise if the service is disabled (check info.active).
        """
        ...

    def get_service_for_payment(self, service_id: UUID) -> ServiceInfo:
        """Get service info, raising if service or biller is disabled.

        Raises ServiceNotFound, ServiceDisabled, or BillerDisabled.
        """
        ...

    def validate_inputs(self, service_id: UUID, inputs: dict[str, Any]) -> None:
        """Validate inputs for a service.

        Raises ServiceNotFound if the service does not exist.
        Raises InvalidServiceInput if validation fails.
        """
        ...


def catalog_for(session: "Session") -> Catalog:
    """Get the real Catalog implementation, working in the caller's session."""
    from paylink.modules.biller_catalog.application.catalog_service import CatalogService
    from paylink.modules.biller_catalog.infrastructure.repository import (
        SqlBillerRepository,
        SqlServiceRepository,
    )

    return CatalogService(SqlBillerRepository(session), SqlServiceRepository(session))
