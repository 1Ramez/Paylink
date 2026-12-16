"""Biller catalog routes: list billers, services, admin management."""
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from paylink.modules.biller_catalog.application.catalog_service import CatalogService
from paylink.modules.biller_catalog.infrastructure.repository import (
    SqlBillerRepository,
    SqlServiceRepository,
)
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.db import get_session_factory

router = APIRouter(prefix="/billers", tags=["billers"])
admin_router = APIRouter(prefix="/admin/billers", tags=["admin"])


def get_session() -> Session:
    return get_session_factory()()


def get_catalog_service(
    session: Annotated[Session, Depends(get_session)]
) -> CatalogService:
    return CatalogService(SqlBillerRepository(session), SqlServiceRepository(session))


# ----- Response models -----


class InputFieldResponse(BaseModel):
    name: str
    label: str
    pattern: str
    required: bool


class ServiceResponse(BaseModel):
    service_id: UUID
    biller_code: str
    code: str | None = None
    name: str | None = None
    category: str
    input_fields: list[InputFieldResponse]
    min_amount: Decimal
    max_amount: Decimal
    active: bool


class BillerResponse(BaseModel):
    biller_id: UUID
    code: str
    name: str
    active: bool


class BillerWithServicesResponse(BaseModel):
    biller_id: UUID
    code: str
    name: str
    active: bool
    services: list[ServiceResponse]


# ----- Request models -----


class CreateBillerRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)


class UpdateBillerRequest(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    active: bool | None = None


class CreateServiceRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    category: str = Field(..., pattern="^(ELECTRICITY|WATER|MOBILE|INTERNET)$")
    min_amount: Decimal = Field(..., ge=0)
    max_amount: Decimal = Field(..., ge=0)
    input_fields: list[dict[str, Any]] = Field(default_factory=list)


class UpdateServiceRequest(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    min_amount: Decimal | None = Field(None, ge=0)
    max_amount: Decimal | None = Field(None, ge=0)
    active: bool | None = None


# ----- Public routes (customers) -----


@router.get("", response_model=list[BillerResponse])
def list_billers(
    catalog: Annotated[CatalogService, Depends(get_catalog_service)]
) -> list[BillerResponse]:
    """List all active billers available for payments."""
    billers = catalog.list_active_billers()
    return [
        BillerResponse(
            biller_id=b.biller_id, code=b.code, name=b.name, active=b.active
        )
        for b in billers
    ]


@router.get("/{biller_id}/services", response_model=list[ServiceResponse])
def list_biller_services(
    biller_id: UUID, catalog: Annotated[CatalogService, Depends(get_catalog_service)]
) -> list[ServiceResponse]:
    """List active services for a biller."""
    services = catalog.list_services_for_biller(biller_id, include_inactive=False)
    return [
        ServiceResponse(
            service_id=s.service_id,
            biller_code=s.biller_code,
            category=s.category,
            input_fields=[
                InputFieldResponse(
                    name=f["name"],
                    label=f["label"],
                    pattern=f["pattern"],
                    required=f["required"],
                )
                for f in s.input_fields
            ],
            min_amount=s.min_amount,
            max_amount=s.max_amount,
            active=s.active,
        )
        for s in services
    ]


@router.get("/services/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: UUID, catalog: Annotated[CatalogService, Depends(get_catalog_service)]
) -> ServiceResponse:
    """Get details of a service."""
    s = catalog.get_service(service_id)
    return ServiceResponse(
        service_id=s.service_id,
        biller_code=s.biller_code,
        category=s.category,
        input_fields=[
            InputFieldResponse(
                name=f["name"],
                label=f["label"],
                pattern=f["pattern"],
                required=f["required"],
            )
            for f in s.input_fields
        ],
        min_amount=s.min_amount,
        max_amount=s.max_amount,
        active=s.active,
    )


# ----- Admin routes -----


@admin_router.get("", response_model=list[BillerResponse])
def admin_list_billers(
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
) -> list[BillerResponse]:
    """List all billers (including inactive). Requires ADMIN role."""
    billers = catalog.list_all_billers()
    return [
        BillerResponse(
            biller_id=b.biller_id, code=b.code, name=b.name, active=b.active
        )
        for b in billers
    ]


@admin_router.post("", response_model=BillerResponse, status_code=201)
def create_biller(
    request: CreateBillerRequest,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
) -> BillerResponse:
    """Create a new biller. Requires ADMIN role."""
    biller_id = catalog.add_biller(request.code, request.name)
    session.commit()
    return BillerResponse(
        biller_id=biller_id, code=request.code, name=request.name, active=True
    )


@admin_router.patch("/{biller_id}", response_model=BillerResponse)
def update_biller(
    biller_id: UUID,
    request: UpdateBillerRequest,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
) -> BillerResponse:
    """Update a biller. Requires ADMIN role."""
    catalog.update_biller(biller_id, name=request.name, active=request.active)
    session.commit()
    biller = catalog.list_all_billers()
    b = next((b for b in biller if b.biller_id == biller_id), None)
    if not b:
        from paylink.modules.biller_catalog.domain.entities import BillerNotFound
        raise BillerNotFound(biller_id=biller_id)
    return BillerResponse(biller_id=b.biller_id, code=b.code, name=b.name, active=b.active)


@admin_router.get("/{biller_id}/services", response_model=list[ServiceResponse])
def admin_list_services(
    biller_id: UUID,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
) -> list[ServiceResponse]:
    """List all services for a biller (including inactive). Requires ADMIN role."""
    services = catalog.list_services_for_biller(biller_id, include_inactive=True)
    return [
        ServiceResponse(
            service_id=s.service_id,
            biller_code=s.biller_code,
            category=s.category,
            input_fields=[
                InputFieldResponse(
                    name=f["name"],
                    label=f["label"],
                    pattern=f["pattern"],
                    required=f["required"],
                )
                for f in s.input_fields
            ],
            min_amount=s.min_amount,
            max_amount=s.max_amount,
            active=s.active,
        )
        for s in services
    ]


@admin_router.post("/{biller_id}/services", response_model=ServiceResponse, status_code=201)
def create_service(
    biller_id: UUID,
    request: CreateServiceRequest,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
) -> ServiceResponse:
    """Create a new service for a biller. Requires ADMIN role."""
    service_id = catalog.add_service(
        biller_id,
        request.code,
        request.name,
        request.category,
        request.min_amount,
        request.max_amount,
        request.input_fields,
    )
    session.commit()
    s = catalog.get_service(service_id)
    return ServiceResponse(
        service_id=s.service_id,
        biller_code=s.biller_code,
        category=s.category,
        input_fields=[
            InputFieldResponse(
                name=f["name"],
                label=f["label"],
                pattern=f["pattern"],
                required=f["required"],
            )
            for f in s.input_fields
        ],
        min_amount=s.min_amount,
        max_amount=s.max_amount,
        active=s.active,
    )


@admin_router.patch("/services/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: UUID,
    request: UpdateServiceRequest,
    catalog: Annotated[CatalogService, Depends(get_catalog_service)],
    _: Annotated[Actor, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
) -> ServiceResponse:
    """Update a service. Requires ADMIN role."""
    catalog.update_service(
        service_id,
        name=request.name,
        min_amount=request.min_amount,
        max_amount=request.max_amount,
        active=request.active,
    )
    session.commit()
    s = catalog.get_service(service_id)
    return ServiceResponse(
        service_id=s.service_id,
        biller_code=s.biller_code,
        category=s.category,
        input_fields=[
            InputFieldResponse(
                name=f["name"],
                label=f["label"],
                pattern=f["pattern"],
                required=f["required"],
            )
            for f in s.input_fields
        ],
        min_amount=s.min_amount,
        max_amount=s.max_amount,
        active=s.active,
    )
