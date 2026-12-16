"""Admin catalog endpoints (FR-6): add, edit and disable billers and services. ADMIN only."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from paylink.modules.biller_catalog.application.admin import (
    AddBiller,
    AddService,
    NewService,
    UpdateBiller,
    UpdateService,
)
from paylink.modules.biller_catalog.infrastructure.repository import SqlBillerRepository
from paylink.modules.biller_catalog.routes.dependencies import (
    AdminAuditFactory,
    get_admin_audit_factory,
)
from paylink.modules.biller_catalog.routes.schemas import (
    BillerResponse,
    NewBillerRequest,
    NewServiceRequest,
    ServiceResponse,
    UpdateBillerRequest,
    UpdateServiceRequest,
)
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(prefix="/admin", tags=["admin"])
AdminActor = Annotated[Actor, Depends(require_role(Role.ADMIN))]
Factory = Annotated[SessionFactory, Depends(get_session_factory)]
Audit = Annotated[AdminAuditFactory, Depends(get_admin_audit_factory)]


@router.get("/billers")
def list_all_billers(actor: AdminActor, factory: Factory) -> list[BillerResponse]:
    """Every biller and service, disabled ones included."""
    with unit_of_work(factory) as session:
        billers = SqlBillerRepository(session).list(include_inactive=True)
    return [BillerResponse.of(b) for b in billers]


@router.post("/billers", status_code=status.HTTP_201_CREATED)
def add_biller(
    body: NewBillerRequest, actor: AdminActor, factory: Factory, audit: Audit
) -> BillerResponse:
    with unit_of_work(factory) as session:
        biller = AddBiller(SqlBillerRepository(session), audit(session, actor)).execute(
            body.code, body.name
        )
    return BillerResponse.of(biller)


@router.patch("/billers/{biller_id}")
def update_biller(
    biller_id: UUID, body: UpdateBillerRequest, actor: AdminActor, factory: Factory, audit: Audit
) -> BillerResponse:
    """Rename, disable (active=false) or enable a biller. Disabling keeps its services."""
    with unit_of_work(factory) as session:
        biller = UpdateBiller(SqlBillerRepository(session), audit(session, actor)).execute(
            biller_id, name=body.name, active=body.active
        )
    return BillerResponse.of(biller)


@router.post("/billers/{biller_id}/services", status_code=status.HTTP_201_CREATED)
def add_service(
    biller_id: UUID, body: NewServiceRequest, actor: AdminActor, factory: Factory, audit: Audit
) -> ServiceResponse:
    new = NewService(
        body.code, body.name, body.category, body.min_amount, body.max_amount,
        tuple(f.to_domain() for f in body.input_fields), body.active,
    )
    with unit_of_work(factory) as session:
        service = AddService(SqlBillerRepository(session), audit(session, actor)).execute(
            biller_id, new
        )
    return ServiceResponse.of(service)


@router.patch("/services/{service_id}")
def update_service(
    service_id: UUID, body: UpdateServiceRequest, actor: AdminActor, factory: Factory,
    audit: Audit,
) -> ServiceResponse:
    """Change name, limits, input fields, or disable (active=false) a service."""
    fields = None if body.input_fields is None else tuple(f.to_domain() for f in body.input_fields)
    with unit_of_work(factory) as session:
        service = UpdateService(SqlBillerRepository(session), audit(session, actor)).execute(
            service_id, name=body.name, min_amount=body.min_amount, max_amount=body.max_amount,
            active=body.active, input_fields=fields,
        )
    return ServiceResponse.of(service)
