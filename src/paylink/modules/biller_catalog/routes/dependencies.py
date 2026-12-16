"""FastAPI dependencies of biller_catalog. Tests override get_admin_audit_factory."""
from collections.abc import Callable

from sqlalchemy.orm import Session

from paylink.modules.biller_catalog.application.ports import AdminAuditLog
from paylink.shared.auth import Actor
from paylink.shared.errors import DomainError

AdminAuditFactory = Callable[[Session, Actor], AdminAuditLog]


def get_admin_audit_factory() -> AdminAuditFactory:
    """The audit log for admin catalog changes, owned by Accounts & Wallet (M1).

    Uses accounts_wallet.api.audit_for(session, actor) once M1 exposes it; until then admin
    changes are refused with 503, because an unaudited admin change breaks FR-25.
    """
    try:
        from paylink.modules.accounts_wallet.api import audit_for  # type: ignore[attr-defined]
    except ImportError as exc:
        raise DomainError(
            "AUDIT_UNAVAILABLE",
            "Admin changes need the audit log, which Accounts & Wallet has not exposed yet.",
            503,
        ) from exc
    return audit_for
