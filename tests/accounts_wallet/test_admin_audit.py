"""audit_for(session, actor): other modules record ADMINISTRATIVE actions in audit_log in the
caller's transaction (FR-25). First user: the Biller Catalog admin endpoints (M3)."""
from uuid import uuid4

import pytest
from sqlalchemy import text

from paylink.modules.accounts_wallet.api import AdminAudit, audit_for
from paylink.modules.accounts_wallet.domain.staff import SEED_ADMIN_ID
from paylink.shared.auth import Actor, Role

pytestmark = pytest.mark.integration


def test_audit_for_writes_an_administrative_record_for_the_staff_actor(db_session):
    resource = uuid4()
    audit = audit_for(db_session, Actor(SEED_ADMIN_ID, Role.ADMIN))
    assert isinstance(audit, AdminAudit)

    audit.record("BILLER_ADDED", "Admin added biller GASCO", "biller", resource)

    row = db_session.execute(text(
        "SELECT action_type, action, actor_type, actor_staff_id, reason, resource_type "
        "FROM audit_log WHERE resource_id = :id"
    ), {"id": resource}).one()
    assert tuple(row) == ("ADMINISTRATIVE", "BILLER_ADDED", "STAFF", SEED_ADMIN_ID,
                          "Admin added biller GASCO", "biller")


def test_audit_record_rolls_back_with_the_callers_transaction(session_factory):
    resource = uuid4()
    with pytest.raises(RuntimeError):
        with session_factory() as session, session.begin():
            audit_for(session, Actor(SEED_ADMIN_ID, Role.ADMIN)).record(
                "SERVICE_UPDATED", "Admin updated service", "service", resource
            )
            raise RuntimeError("the business change failed")
    with session_factory() as session:
        count = session.execute(text("SELECT count(*) FROM audit_log WHERE resource_id = :id"),
                                {"id": resource}).scalar_one()
    assert count == 0
