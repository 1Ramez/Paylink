"""SqlBillerRepository: maps the Biller aggregate to biller, service and service_input_field."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from paylink.modules.biller_catalog.domain.entities import Biller, InputField, Service
from paylink.modules.biller_catalog.infrastructure.models import (
    BillerRow,
    ServiceInputFieldRow,
    ServiceRow,
)

_LOAD = selectinload(BillerRow.services).selectinload(ServiceRow.input_fields)


def _to_domain(row: BillerRow) -> Biller:
    return Biller(
        id=row.id, code=row.code, name=row.name, active=row.active,
        services=[
            Service(
                id=s.id, biller_id=row.id, code=s.code, name=s.name, category=s.category,
                min_amount=s.min_amount, max_amount=s.max_amount, active=s.active,
                input_fields=tuple(
                    InputField(f.name, f.label, f.pattern, f.required) for f in s.input_fields
                ),
            )
            for s in row.services
        ],
    )


class SqlBillerRepository:
    def __init__(self, session: Session, now=lambda: datetime.now(UTC)) -> None:
        self.session = session
        self.now = now

    def _one(self, *where) -> Biller | None:
        row = self.session.scalar(select(BillerRow).options(_LOAD).where(*where))
        return _to_domain(row) if row else None

    def get(self, biller_id: UUID) -> Biller | None:
        return self._one(BillerRow.id == biller_id)

    def get_by_code(self, code: str) -> Biller | None:
        return self._one(BillerRow.code == code)

    def find_by_service(self, service_id: UUID) -> Biller | None:
        owner = select(ServiceRow.biller_id).where(ServiceRow.id == service_id).scalar_subquery()
        return self._one(BillerRow.id == owner)

    def list(self, include_inactive: bool = False) -> list[Biller]:
        query = select(BillerRow).options(_LOAD).order_by(BillerRow.code)
        if not include_inactive:
            query = query.where(BillerRow.active.is_(True))
        return [_to_domain(row) for row in self.session.scalars(query)]

    def save(self, biller: Biller) -> None:
        now = self.now()
        row = self.session.get(BillerRow, biller.id, options=[_LOAD])
        if row is None:
            row = BillerRow(id=biller.id, created_at=now)
            self.session.add(row)
        row.code, row.name, row.active, row.updated_at = (
            biller.code, biller.name, biller.active, now
        )
        existing = {s.id: s for s in row.services}
        for service in biller.services:
            srow = existing.get(service.id)
            if srow is None:
                srow = ServiceRow(id=service.id)
                row.services.append(srow)
            srow.code, srow.name, srow.category = service.code, service.name, service.category
            srow.min_amount, srow.max_amount = service.min_amount, service.max_amount
            srow.active = service.active
            self._save_fields(srow, service.input_fields)
        self.session.flush()

    @staticmethod
    def _save_fields(srow: ServiceRow, fields: tuple[InputField, ...]) -> None:
        by_name = {f.name: f for f in srow.input_fields}
        srow.input_fields = [
            ServiceInputFieldRow(id=uuid4()) if f.name not in by_name else by_name[f.name]
            for f in fields
        ]
        for position, (row, f) in enumerate(zip(srow.input_fields, fields, strict=True)):
            row.name, row.label, row.pattern, row.required, row.position = (
                f.name, f.label, f.pattern, f.required, position
            )
