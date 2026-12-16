"""Notification status endpoint."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from paylink.modules.notifications.infrastructure.repository import SqlNotificationRepository
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work

router = APIRouter(tags=["notifications"])

Factory = Annotated[SessionFactory, Depends(get_session_factory)]
Viewer = Annotated[Actor, Depends(require_role(Role.CUSTOMER, Role.SUPPORT))]
PaymentReference = Annotated[str, Field(min_length=1, max_length=80)]


class NotificationStatusResponse(BaseModel):
    channel: str
    event_type: str
    status: str
    attempt_count: int
    last_error: str | None


@router.get(
    "/payments/{reference}/notifications",
    response_model=list[NotificationStatusResponse],
)
def payment_notifications(
    reference: PaymentReference,
    actor: Viewer,
    factory: Factory,
) -> list[NotificationStatusResponse]:
    payer_id: UUID | None = actor.user_id if actor.role == Role.CUSTOMER else None
    with unit_of_work(factory) as session:
        rows = SqlNotificationRepository(session).for_payment_reference(
            reference, payer_id=payer_id
        )
    return [NotificationStatusResponse(**row) for row in rows]
