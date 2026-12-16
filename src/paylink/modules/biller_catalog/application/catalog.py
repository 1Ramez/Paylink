"""Catalog read side (the Catalog interface of api.py) over any BillerRepository."""
from decimal import Decimal
from uuid import UUID

from paylink.modules.biller_catalog.api import InputFieldInfo, ServiceInfo, ServiceNotFound
from paylink.modules.biller_catalog.application.ports import BillerRepository
from paylink.modules.biller_catalog.domain.entities import Biller, Service


def service_info(biller: Biller, service: Service) -> ServiceInfo:
    return ServiceInfo(
        service_id=service.id,
        service_code=service.code,
        service_name=service.name,
        biller_id=biller.id,
        biller_code=biller.code,
        biller_name=biller.name,
        category=service.category.value,
        min_amount=service.min_amount,
        max_amount=service.max_amount,
        active=service.active and biller.active,
        input_fields=tuple(
            InputFieldInfo(f.name, f.label, f.pattern, f.required) for f in service.input_fields
        ),
    )


class CatalogService:
    def __init__(self, billers: BillerRepository) -> None:
        self.billers = billers

    def _find(self, service_id: UUID) -> tuple[Biller, Service]:
        biller = self.billers.find_by_service(service_id)
        if biller is None:
            raise ServiceNotFound(service_id)
        service = next(s for s in biller.services if s.id == service_id)
        return biller, service

    def get_service(self, service_id: UUID) -> ServiceInfo:
        return service_info(*self._find(service_id))

    def validate_payment(
        self, service_id: UUID, input_values: dict[str, str], amount: Decimal
    ) -> ServiceInfo:
        biller, service = self._find(service_id)
        service.ensure_payable(biller.active)
        service.validate_inputs(input_values)
        service.check_amount(amount)
        return service_info(biller, service)
