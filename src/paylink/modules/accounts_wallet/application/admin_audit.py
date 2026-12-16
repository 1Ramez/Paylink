"""AdminAuditLog: lets other modules record ADMINISTRATIVE actions (FR-25), such as the
Biller Catalog's admin changes, through the same AuditLogger in the caller's transaction."""
from uuid import UUID

from paylink.modules.accounts_wallet.application.ports import AuditLogger
from paylink.modules.accounts_wallet.domain.audit import ADMINISTRATIVE, AuditActor


class AdminAuditLog:
    def __init__(self, audit: AuditLogger, actor: AuditActor) -> None:
        self._audit = audit
        self._actor = actor

    def record(self, action: str, reason: str, resource_type: str, resource_id: UUID) -> None:
        self._audit.record(self._actor, ADMINISTRATIVE, action, reason, resource_type,
                           resource_id)
