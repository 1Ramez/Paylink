"""Admin use cases on the catalog (FR-6, US-15). Each change writes an audit record through
AdminAuditLog in the same unit of work, so the change and its audit commit together."""
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from paylink.modules.biller_catalog.api import (
    BillerCodeTaken,
    BillerNotFound,
    ServiceCodeTaken,
    ServiceNotFound,
)
from paylink.modules.biller_catalog.application.ports import AdminAuditLog, BillerRepository
from paylink.modules.biller_catalog.domain.entities import Biller, InputField, Service
from paylink.shared.errors import DomainError


class InvalidCatalogData(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__("INVALID_CATALOG_DATA", message, 400)


def _checked[T](build: Callable[[], T]) -> T:
    """Turn a domain ValueError (bad code, min above max...) into a 400."""
    try:
        return build()
    except ValueError as exc:
        raise InvalidCatalogData(str(exc)) from exc


@dataclass(frozen=True)
class NewService:
    code: str
    name: str
    category: str
    min_amount: Decimal
    max_amount: Decimal
    input_fields: tuple[InputField, ...]
    active: bool = True


class _UseCase:
    def __init__(self, billers: BillerRepository, audit: AdminAuditLog) -> None:
        self.billers = billers
        self.audit = audit

    def _biller(self, biller_id: UUID) -> Biller:
        biller = self.billers.get(biller_id)
        if biller is None:
            raise BillerNotFound(biller_id)
        return biller


class AddBiller(_UseCase):
    def execute(self, code: str, name: str) -> Biller:
        biller = _checked(lambda: Biller(uuid4(), code, name, True))
        if self.billers.get_by_code(code) is not None:
            raise BillerCodeTaken(code)
        self.billers.save(biller)
        self.audit.record("BILLER_ADDED", f"Admin added biller {code}", "biller", biller.id)
        return biller


class UpdateBiller(_UseCase):
    def execute(
        self, biller_id: UUID, name: str | None = None, active: bool | None = None
    ) -> Biller:
        biller = self._biller(biller_id)
        actions = []
        if name is not None and name != biller.name:
            biller.name = name
            actions.append("BILLER_UPDATED")
        if active is not None and active != biller.active:
            biller.enable() if active else biller.disable()
            actions.append("BILLER_ENABLED" if active else "BILLER_DISABLED")
        self.billers.save(biller)
        for action in actions:
            self.audit.record(action, f"Admin {_verb(action)} biller {biller.code}", "biller",
                              biller.id)
        return biller


class AddService(_UseCase):
    def execute(self, biller_id: UUID, new: NewService) -> Service:
        biller = self._biller(biller_id)
        service = _checked(lambda: Service(
            uuid4(), biller.id, new.code, new.name, new.category, new.min_amount,
            new.max_amount, new.active, new.input_fields,
        ))
        if any(s.code == new.code for s in biller.services):
            raise ServiceCodeTaken(biller.code, new.code)
        biller.add_service(service)
        self.billers.save(biller)
        self.audit.record("SERVICE_ADDED", f"Admin added service {biller.code}/{service.code}",
                          "service", service.id)
        return service


class UpdateService(_UseCase):
    def execute(
        self,
        service_id: UUID,
        name: str | None = None,
        min_amount: Decimal | None = None,
        max_amount: Decimal | None = None,
        active: bool | None = None,
        input_fields: tuple[InputField, ...] | None = None,
    ) -> Service:
        biller = self.billers.find_by_service(service_id)
        if biller is None:
            raise ServiceNotFound(service_id)
        index, old = next((i, s) for i, s in enumerate(biller.services) if s.id == service_id)
        service = _checked(lambda: Service(
            old.id, old.biller_id, old.code,
            old.name if name is None else name,
            old.category,
            old.min_amount if min_amount is None else min_amount,
            old.max_amount if max_amount is None else max_amount,
            old.active if active is None else active,
            old.input_fields if input_fields is None else input_fields,
        ))
        biller.services[index] = service
        self.billers.save(biller)
        actions = []
        if service.active != old.active:
            actions.append("SERVICE_ENABLED" if service.active else "SERVICE_DISABLED")
        if (service.name, service.min_amount, service.max_amount, service.input_fields) != (
            old.name, old.min_amount, old.max_amount, old.input_fields
        ):
            actions.append("SERVICE_UPDATED")
        for action in actions:
            self.audit.record(action, f"Admin {_verb(action)} service {biller.code}/{service.code}",
                              "service", service.id)
        return service


def _verb(action: str) -> str:
    return action.rsplit("_", 1)[1].lower()
