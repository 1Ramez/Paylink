"""DatabaseAuditLogger: writes audit_log rows in the caller's session (same transaction)."""
from uuid import UUID

from sqlalchemy import insert
from sqlalchemy.orm import Session

from paylink.modules.accounts_wallet.domain.audit import ActionType, AuditActor
from paylink.modules.accounts_wallet.infrastructure.models import AuditLog
from paylink.shared.clock import Clock, SystemClock


class DatabaseAuditLogger:
    def __init__(self, session: Session, clock: Clock | None = None) -> None:
        self._session = session
        self._clock = clock or SystemClock()

    def record(
        self,
        actor: AuditActor,
        action_type: ActionType,
        action: str,
        reason: str,
        resource_type: str,
        resource_id: UUID,
    ) -> int:
        if not reason or not reason.strip():
            raise ValueError("an audit record needs a reason")
        now = self._clock.now()
        return self._session.execute(
            insert(AuditLog)
            .values(
                action_type=action_type,
                action=action,
                actor_type=actor.actor_type,
                actor_user_id=actor.user_id,
                actor_staff_id=actor.staff_id,
                reason=reason,
                resource_type=resource_type,
                resource_id=resource_id,
                occurred_at=now,
            )
            .returning(AuditLog.id)
        ).scalar_one()
