"""Customer catalog endpoints (FR-7): billers, their services and the input fields they need."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from paylink.modules.biller_catalog.api import BillerNotFound, ServiceNotFound
from paylink.modules.biller_catalog.application.catalog import CatalogService
from paylink.modules.biller_catalog.infrastructure.repository import SqlBillerRepository
from paylink.modules.biller_catalog.routes.schemas import (
    BillerResponse,
    ServiceDetailResponse,
    ServiceResponse,
)
from paylink.shared.auth import CurrentActor
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(tags=["billers"])
Factory = Annotated[SessionFactory, Depends(get_session_factory)]


@router.get("/billers")
def list_billers(actor: CurrentActor, factory: Factory) -> list[BillerResponse]:
    """Active billers with their active services and required input fields."""
    with unit_of_work(factory) as session:
        billers = SqlBillerRepository(session).list()
    return [BillerResponse.of(b, only_active=True) for b in billers]


@router.get("/billers/{biller_code}")
def get_biller(biller_code: str, actor: CurrentActor, factory: Factory) -> BillerResponse:
    """One active biller by code (404 BILLER_NOT_FOUND when unknown or disabled)."""
    with unit_of_work(factory) as session:
        biller = SqlBillerRepository(session).get_by_code(biller_code)
    if biller is None or not biller.active:
        raise BillerNotFound(biller_code)
    return BillerResponse.of(biller, only_active=True)


@router.get("/services/{service_id}")
def get_service(service_id: UUID, actor: CurrentActor, factory: Factory) -> ServiceDetailResponse:
    """One service with its biller; 404 SERVICE_NOT_FOUND when unknown or disabled."""
    with unit_of_work(factory) as session:
        catalog = CatalogService(SqlBillerRepository(session))
        biller, service = catalog.find(service_id)
    if not (service.active and biller.active):
        raise ServiceNotFound(service_id)
    return ServiceDetailResponse(
        **ServiceResponse.of(service).model_dump(),
        biller_id=biller.id, biller_code=biller.code, biller_name=biller.name,
    )
