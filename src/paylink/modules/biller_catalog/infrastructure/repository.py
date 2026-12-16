"""Repository implementations for biller_catalog module."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    Service,
    ServiceCategory,
    ServiceInputField,
)
from paylink.modules.biller_catalog.infrastructure.models import (
    BillerModel,
    ServiceModel,
)


class SqlBillerRepository:
    """SQLAlchemy implementation of BillerRepository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, biller_id: UUID) -> Biller | None:
        model = self._session.get(BillerModel, biller_id)
        return self._to_domain(model) if model else None

    def get_by_code(self, code: str) -> Biller | None:
        stmt = select(BillerModel).where(BillerModel.code == code)
        model = self._session.execute(stmt).scalar_one_or_none()
        return self._to_domain(model) if model else None

    def list_active(self) -> list[Biller]:
        stmt = select(BillerModel).where(BillerModel.active.is_(True))
        models = self._session.execute(stmt).scalars().all()
        return [self._to_domain(m) for m in models]

    def list_all(self) -> list[Biller]:
        stmt = select(BillerModel)
        models = self._session.execute(stmt).scalars().all()
        return [self._to_domain(m) for m in models]

    def save(self, biller: Biller) -> None:
        existing = self._session.get(BillerModel, biller.id)
        if existing:
            existing.code = biller.code
            existing.name = biller.name
            existing.active = biller.active
        else:
            model = BillerModel(
                id=biller.id,
                code=biller.code,
                name=biller.name,
                active=biller.active,
            )
            self._session.add(model)

    @staticmethod
    def _to_domain(model: BillerModel) -> Biller:
        return Biller(
            id=model.id,
            code=model.code,
            name=model.name,
            active=model.active,
        )


class SqlServiceRepository:
    """SQLAlchemy implementation of ServiceRepository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, service_id: UUID) -> Service | None:
        model = self._session.get(ServiceModel, service_id)
        return self._to_domain(model) if model else None

    def get_by_code(self, biller_id: UUID, code: str) -> Service | None:
        stmt = select(ServiceModel).where(
            ServiceModel.biller_id == biller_id, ServiceModel.code == code
        )
        model = self._session.execute(stmt).scalar_one_or_none()
        return self._to_domain(model) if model else None

    def list_active_by_biller(self, biller_id: UUID) -> list[Service]:
        stmt = select(ServiceModel).where(
            ServiceModel.biller_id == biller_id, ServiceModel.active.is_(True)
        )
        models = self._session.execute(stmt).scalars().all()
        return [self._to_domain(m) for m in models]

    def list_all_by_biller(self, biller_id: UUID) -> list[Service]:
        stmt = select(ServiceModel).where(ServiceModel.biller_id == biller_id)
        models = self._session.execute(stmt).scalars().all()
        return [self._to_domain(m) for m in models]

    def save(self, service: Service) -> None:
        existing = self._session.get(ServiceModel, service.id)
        if existing:
            existing.code = service.code
            existing.name = service.name
            existing.category = service.category.value
            existing.min_amount = service.min_amount
            existing.max_amount = service.max_amount
            existing.input_fields = [
                {
                    "name": f.name,
                    "label": f.label,
                    "pattern": f.pattern,
                    "required": f.required,
                }
                for f in service.input_fields
            ]
            existing.active = service.active
        else:
            model = ServiceModel(
                id=service.id,
                biller_id=service.biller_id,
                code=service.code,
                name=service.name,
                category=service.category.value,
                min_amount=service.min_amount,
                max_amount=service.max_amount,
                input_fields=[
                    {
                        "name": f.name,
                        "label": f.label,
                        "pattern": f.pattern,
                        "required": f.required,
                    }
                    for f in service.input_fields
                ],
                active=service.active,
            )
            self._session.add(model)

    @staticmethod
    def _to_domain(model: ServiceModel) -> Service:
        input_fields = [
            ServiceInputField(
                name=f["name"],
                label=f["label"],
                pattern=f.get("pattern", ".*"),
                required=f.get("required", True),
            )
            for f in (model.input_fields or [])
        ]
        return Service(
            id=model.id,
            biller_id=model.biller_id,
            code=model.code,
            name=model.name,
            category=ServiceCategory(model.category),
            min_amount=model.min_amount,
            max_amount=model.max_amount,
            input_fields=input_fields,
            active=model.active,
        )
