"""FastAPI dependencies of biller_catalog. Tests override get_admin_audit_factory."""
from collections.abc import Callable

from sqlalchemy.orm import Session

from paylink.modules.accounts_wallet.api import audit_for
from paylink.modules.biller_catalog.application.ports import AdminAuditLog
from paylink.shared.auth import Actor

AdminAuditFactory = Callable[[Session, Actor], AdminAuditLog]


def get_admin_audit_factory() -> AdminAuditFactory:
    """The audit log for admin catalog changes, owned by Accounts & Wallet (M1)."""
    return audit_for
