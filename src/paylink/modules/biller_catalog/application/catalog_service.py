"""Catalog service: use cases for biller and service management."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from paylink.modules.biller_catalog.application.ports import (
    BillerRepository,
    ServiceRepository,
)
from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    BillerDisabled,
    BillerNotFound,
    Service,
    ServiceCategory,
    ServiceDisabled,
    ServiceInputField,
    ServiceNotFound,
)


@dataclass(frozen=True)
class ServiceInfo:
    """Public view of a service (returned by Catalog.get_service)."""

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


class CatalogService:
    """Application service for catalog operations."""

    def __init__(
        self, biller_repo: BillerRepository, service_repo: ServiceRepository
    ) -> None:
        self._biller_repo = biller_repo
        self._service_repo = service_repo

    # ----- Query operations -----

    def get_service(self, service_id: UUID) -> ServiceInfo:
        """Get service info by ID. Raises ServiceNotFound if not found."""
        service = self._service_repo.get(service_id)
        if not service:
            raise ServiceNotFound(service_id)

        biller = self._biller_repo.get(service.biller_id)
        if not biller:
            raise BillerNotFound(biller_id=service.biller_id)

        return ServiceInfo(
            service_id=service.id,
            biller_code=biller.code,
            category=service.category.value,
            input_fields=[
                {
                    "name": f.name,
                    "label": f.label,
                    "pattern": f.pattern,
                    "required": f.required,
                }
                for f in service.input_fields
            ],
            min_amount=service.min_amount,
            max_amount=service.max_amount,
            active=service.active and biller.active,
        )

    def get_service_for_payment(self, service_id: UUID) -> ServiceInfo:
        """Get service info, raising if service or biller is disabled."""
        info = self.get_service(service_id)
        if not info.active:
            # Check which is disabled
            service = self._service_repo.get(service_id)
            if service and not service.active:
                raise ServiceDisabled(service_id)
            biller = self._biller_repo.get(service.biller_id) if service else None
            if biller:
                raise BillerDisabled(biller.code)
            raise ServiceNotFound(service_id)
        return info

    def list_active_billers(self) -> list[BillerInfo]:
        """List all active billers."""
        billers = self._biller_repo.list_active()
        return [
            BillerInfo(
                biller_id=b.id,
                code=b.code,
                name=b.name,
                active=b.active,
            )
            for b in billers
        ]

    def list_all_billers(self) -> list[BillerInfo]:
        """List all billers (admin view)."""
        billers = self._biller_repo.list_all()
        return [
            BillerInfo(
                biller_id=b.id,
                code=b.code,
                name=b.name,
                active=b.active,
            )
            for b in billers
        ]

    def list_services_for_biller(
        self, biller_id: UUID, include_inactive: bool = False
    ) -> list[ServiceInfo]:
        """List services for a biller."""
        biller = self._biller_repo.get(biller_id)
        if not biller:
            raise BillerNotFound(biller_id=biller_id)

        # Disabled billers must never expose services through the customer-facing
        # listing, even when the caller requests inactive services for an admin view.
        if not biller.active and not include_inactive:
            return []

        if include_inactive:
            services = self._service_repo.list_all_by_biller(biller_id)
        else:
            services = self._service_repo.list_active_by_biller(biller_id)

        return [
            ServiceInfo(
                service_id=s.id,
                biller_code=biller.code,
                category=s.category.value,
                input_fields=[
                    {
                        "name": f.name,
                        "label": f.label,
                        "pattern": f.pattern,
                        "required": f.required,
                    }
                    for f in s.input_fields
                ],
                min_amount=s.min_amount,
                max_amount=s.max_amount,
                active=s.active and biller.active,
            )
            for s in services
        ]

    def validate_service_inputs(self, service_id: UUID, inputs: dict[str, Any]) -> None:
        """Validate inputs for a service. Raises InvalidServiceInput on failure."""
        service = self._service_repo.get(service_id)
        if not service:
            raise ServiceNotFound(service_id)
        service.validate_inputs(inputs)

    # ----- Admin operations -----

    def add_biller(self, code: str, name: str) -> UUID:
        """Add a new biller. Returns the biller ID."""
        biller_id = uuid4()
        biller = Biller(id=biller_id, code=code, name=name, active=True)
        self._biller_repo.save(biller)
        return biller_id

    def update_biller(
        self, biller_id: UUID, name: str | None = None, active: bool | None = None
    ) -> None:
        """Update a biller's name or active status."""
        biller = self._biller_repo.get(biller_id)
        if not biller:
            raise BillerNotFound(biller_id=biller_id)

        if name is not None:
            biller.name = name
        if active is not None:
            if active:
                biller.enable()
            else:
                biller.disable()

        self._biller_repo.save(biller)

    def add_service(
        self,
        biller_id: UUID,
        code: str,
        name: str,
        category: str,
        min_amount: Decimal,
        max_amount: Decimal,
        input_fields: list[dict[str, Any]] | None = None,
    ) -> UUID:
        """Add a service to a biller. Returns the service ID."""
        biller = self._biller_repo.get(biller_id)
        if not biller:
            raise BillerNotFound(biller_id=biller_id)

        _validate_amount_range(min_amount, max_amount)
        service_id = uuid4()
        fields = [
            ServiceInputField(
                name=f["name"],
                label=f["label"],
                pattern=f.get("pattern", ".*"),
                required=f.get("required", True),
            )
            for f in (input_fields or [])
        ]

        service = Service(
            id=service_id,
            biller_id=biller_id,
            code=code,
            name=name,
            category=ServiceCategory(category),
            min_amount=min_amount,
            max_amount=max_amount,
            input_fields=fields,
            active=True,
        )
        self._service_repo.save(service)
        return service_id

    def update_service(
        self,
        service_id: UUID,
        name: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        active: bool | None = None,
    ) -> None:
        """Update a service."""
        service = self._service_repo.get(service_id)
        if not service:
            raise ServiceNotFound(service_id)

        candidate_min = min_amount if min_amount is not None else service.min_amount
        candidate_max = max_amount if max_amount is not None else service.max_amount
        _validate_amount_range(candidate_min, candidate_max)

        if name is not None:
            service.name = name
        service.min_amount = candidate_min
        service.max_amount = candidate_max
        if active is not None:
            service.active = active

        self._service_repo.save(service)


def _validate_amount_range(min_amount: Decimal, max_amount: Decimal) -> None:
    """Reject invalid bill amount bounds before persistence."""
    from paylink.shared.errors import DomainError

    if min_amount < Decimal("0") or max_amount < Decimal("0") or min_amount > max_amount:
        raise DomainError(
            "INVALID_AMOUNT_RANGE",
            "Minimum amount must be non-negative and no greater than maximum amount.",
            400,
            {"min_amount": str(min_amount), "max_amount": str(max_amount)},
        )
