"""Accounts on PostgreSQL: registration (FR-1), agents, AccountsService, audit log (NFR-02)."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import DBAPIError

from paylink.modules.accounts_wallet.api import AccountNotFound, Accounts
from paylink.modules.accounts_wallet.application.accounts_service import AccountsService
from paylink.modules.accounts_wallet.application.register import RegisterCustomer
from paylink.modules.accounts_wallet.domain.staff import SEED_ADMIN_ID, SEED_SUPPORT_ID
from paylink.modules.accounts_wallet.infrastructure.audit import DatabaseAuditLogger
from paylink.modules.accounts_wallet.infrastructure.models import (
    AppUser,
    AuditLog,
    StaffAccount,
    WalletRow,
)
from paylink.modules.accounts_wallet.infrastructure.repository import SqlAccountRepository
from paylink.modules.fees_commissions.api import BusinessRules
from paylink.modules.notifications.api import Contact
from paylink.shared.db import unit_of_work
from tests.fakes.rules import FakeRulesProvider

pytestmark = pytest.mark.integration

ADMIN = {"X-User-Id": str(SEED_ADMIN_ID), "X-Role": "ADMIN"}


def phone() -> str:
    return "+2010" + str(uuid4().int)[:8]


def register(client, **body):
    payload = {"name": "Mona", "phone": phone()} | body
    return client.post("/customers", json=payload)


# ---------- POST /customers ----------


def test_register_customer_creates_basic_account_wallet_and_audit(client, db_session):
    response = register(client, push_token="tok-1")

    assert response.status_code == 201
    body = response.json()
    assert body["verification_level"] == "BASIC"
    user_id = UUID(body["user_id"])
    user = db_session.get(AppUser, user_id)
    assert user.user_type == "CUSTOMER" and user.push_token == "tok-1"
    assert db_session.scalar(select(WalletRow).where(WalletRow.user_id == user_id)) is not None
    audit = db_session.scalars(select(AuditLog).where(AuditLog.resource_id == user_id)).one()
    assert audit.action == "CUSTOMER_REGISTERED"
    assert audit.action_type == "ADMINISTRATIVE"
    assert audit.actor_type == "CUSTOMER" and audit.actor_user_id == user_id
    assert audit.reason


def test_duplicate_phone_gives_409_and_creates_nothing(client, db_session):
    number = phone()
    register(client, phone=number)

    response = register(client, phone=number, name="Someone else")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PHONE_ALREADY_REGISTERED"
    same_phone = select(func.count()).select_from(AppUser).where(AppUser.phone == number)
    assert db_session.scalar(same_phone) == 1


def test_invalid_phone_gives_422(client):
    response = register(client, phone="call me")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


# ---------- POST /admin/agents ----------


def test_admin_registers_an_agent_with_terminal(client, db_session):
    response = client.post(
        "/admin/agents", json={"name": "Kiosk", "phone": phone(), "terminal_id": "T-1"},
        headers=ADMIN,
    )

    assert response.status_code == 201
    agent_id = UUID(response.json()["user_id"])
    agent = db_session.get(AppUser, agent_id)
    assert agent.user_type == "AGENT" and agent.terminal_id == "T-1"
    assert agent.verification_level is None
    audit = db_session.scalars(select(AuditLog).where(AuditLog.resource_id == agent_id)).one()
    assert audit.actor_type == "STAFF" and audit.actor_staff_id == SEED_ADMIN_ID


def test_duplicate_terminal_gives_409(client):
    body = {"name": "Kiosk", "phone": phone(), "terminal_id": "T-2"}
    client.post("/admin/agents", json=body, headers=ADMIN)

    response = client.post("/admin/agents", json=body | {"phone": phone()}, headers=ADMIN)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TERMINAL_ID_ALREADY_REGISTERED"


def test_only_admin_can_register_agents(client):
    headers = {"X-User-Id": str(SEED_SUPPORT_ID), "X-Role": "SUPPORT"}

    response = client.post(
        "/admin/agents", json={"name": "K", "phone": phone(), "terminal_id": "T-3"},
        headers=headers,
    )

    assert response.status_code == 403


def test_unknown_staff_id_cannot_register_agents(client):
    headers = {"X-User-Id": str(uuid4()), "X-Role": "ADMIN"}

    response = client.post(
        "/admin/agents", json={"name": "K", "phone": phone(), "terminal_id": "T-4"},
        headers=headers,
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "STAFF_NOT_FOUND"


# ---------- GET /accounts/me ----------


def test_customer_reads_own_account(client):
    user_id = register(client).json()["user_id"]

    response = client.get("/accounts/me", headers={"X-User-Id": user_id, "X-Role": "CUSTOMER"})

    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"
    assert response.json()["daily_limit"] == "5000.00"


# ---------- AccountsService ----------


def service(db_session, clock, rules=None) -> AccountsService:
    return AccountsService(
        SqlAccountRepository(db_session), FakeRulesProvider(rules), clock,
        DatabaseAuditLogger(db_session),
    )


def test_accounts_service_meets_the_protocol_and_reads_accounts(client, db_session, clock):
    user_id = UUID(register(client, push_token="tok-9").json()["user_id"])
    accounts = service(db_session, clock, BusinessRules(daily_limit_basic=Decimal("100.00")))

    assert isinstance(accounts, Accounts)
    info = accounts.get_account(user_id)
    assert info.user_type == "CUSTOMER" and info.status == "ACTIVE"
    assert str(info.daily_limit) == "100.00"
    assert accounts.get_contact(user_id).push_token == "tok-9"


def test_contact_without_push_token_gives_empty_string(client, db_session, clock):
    number = phone()
    user_id = UUID(register(client, phone=number).json()["user_id"])

    assert service(db_session, clock).get_contact(user_id) == Contact(phone=number, push_token="")


def test_unknown_user_raises_account_not_found(db_session, clock):
    accounts = service(db_session, clock)

    with pytest.raises(AccountNotFound):
        accounts.get_account(uuid4())
    with pytest.raises(AccountNotFound):
        accounts.get_contact(uuid4())


def test_block_temporarily_blocks_until_then_unblocks_and_is_audited(client, db_session, clock):
    user_id = UUID(register(client).json()["user_id"])
    accounts = service(db_session, clock)
    until = clock.now() + timedelta(minutes=10)

    accounts.block_temporarily(user_id, until, "6 payments in 60 seconds")

    assert accounts.get_account(user_id).status == "BLOCKED"
    clock.at = until + timedelta(seconds=1)
    assert accounts.get_account(user_id).status == "ACTIVE"
    audit = db_session.scalars(
        select(AuditLog).where(
            AuditLog.action == "VELOCITY_BLOCK", AuditLog.resource_id == user_id
        )
    ).one()
    assert audit.actor_type == "SYSTEM" and audit.reason == "6 payments in 60 seconds"


# ---------- Audit log (NFR-02) ----------


class FailingAuditLogger:
    def record(self, *args, **kwargs) -> int:
        raise RuntimeError("audit store unavailable")


def test_failing_audit_write_rolls_back_the_registration(session_factory, db_session, clock):
    number = phone()

    with pytest.raises(RuntimeError):
        with unit_of_work(session_factory) as session:
            RegisterCustomer(SqlAccountRepository(session), FailingAuditLogger(), clock).execute(
                "Mona", number, None
            )

    assert db_session.scalar(select(AppUser).where(AppUser.phone == number)) is None


def test_audit_log_rejects_update_and_delete(client, db_session):
    register(client)
    audit_id = db_session.scalars(select(AuditLog.id).limit(1)).one()

    with pytest.raises(DBAPIError, match="append-only"):
        with db_session.begin_nested():
            db_session.execute(update(AuditLog).where(AuditLog.id == audit_id).values(reason="x"))
    with pytest.raises(DBAPIError, match="append-only"):
        with db_session.begin_nested():
            db_session.execute(text("DELETE FROM audit_log WHERE id = :id"), {"id": audit_id})


def test_audit_log_requires_a_matching_actor_shape(db_session):
    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.execute(text(
                "INSERT INTO audit_log (action_type, action, actor_type, reason, resource_type,"
                " resource_id, occurred_at) VALUES ('ADMINISTRATIVE', 'X', 'STAFF', 'why',"
                " 'app_user', gen_random_uuid(), now())"
            ))


def test_seeded_staff_accounts_exist(db_session):
    admin = db_session.get(StaffAccount, SEED_ADMIN_ID)
    support = db_session.get(StaffAccount, SEED_SUPPORT_ID)

    assert admin.role == "ADMIN" and admin.active
    assert support.role == "SUPPORT" and support.active
