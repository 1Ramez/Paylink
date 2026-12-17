"""FR-24: business rules editable without a redeploy (app_setting), and admin fee rules and
promotions (FR-23). Every change is audited with the staff id and reason (FR-25)."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from paylink.main import app
from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.fees_commissions.api import fees_for, rules_for
from paylink.shared.db import get_session_factory

pytestmark = pytest.mark.integration
ADMIN = {"X-User-Id": "11111111-1111-4111-8111-111111111111", "X-Role": "ADMIN"}


@pytest.fixture
def client(session_factory):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    yield TestClient(app)
    app.dependency_overrides.clear()


def audited(db_session, action):
    return db_session.execute(text("SELECT count(*) FROM audit_log WHERE action = :a"),
                              {"a": action}).scalar_one()


def test_settings_are_seeded_with_the_section_2_6_values(client, db_session):
    settings = {s["key"]: s["value"] for s in client.get("/admin/settings",
                                                         headers=ADMIN).json()}
    assert settings["max_payment"] == "10000.00"
    assert settings["velocity_max_payments"] == 5
    assert settings["requery_delays_minutes"] == [1, 5, 15]
    assert rules_for(db_session).current().daily_limit_basic == Decimal("5000.00")


def test_a_change_applies_to_the_next_read_and_is_audited(client, db_session):
    answer = client.put("/admin/settings/max_payment", headers=ADMIN,
                        json={"value": "8000.00", "reason": "Risk team decision"})
    assert answer.status_code == 200, answer.text
    assert rules_for(db_session).current().max_payment == Decimal("8000.00")
    assert audited(db_session, "SETTING_CHANGED") == 1


@pytest.mark.parametrize("key, value, status", [
    ("no_such_key", "1", 404), ("max_payment", "-5.00", 422), ("max_payment", "abc", 422),
    ("velocity_max_payments", "five", 422), ("requery_delays_minutes", [1, -5], 422),
])
def test_bad_settings_are_refused(client, key, value, status):
    answer = client.put(f"/admin/settings/{key}", headers=ADMIN,
                        json={"value": value, "reason": "x"})
    assert answer.status_code == status, answer.text


def test_only_admins_change_settings(client):
    support = {"X-User-Id": "22222222-2222-4222-8222-222222222222", "X-Role": "SUPPORT"}
    assert client.get("/admin/settings", headers=support).status_code == 403


def test_new_fee_rule_version_is_used_for_the_next_quote(client, db_session):
    answer = client.post("/admin/fee-rules", headers=ADMIN, json={
        "service_id": str(ELECTROCO_SERVICE_ID), "strategy_type": "FIXED",
        "parameters": {"amount": "3.00"}, "reason": "New ElectroCo contract"})
    assert answer.status_code == 201, answer.text
    assert answer.json()["version"] == 2
    quote = fees_for(db_session).quote(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY",
                                       Decimal("350.00"), datetime.now(UTC) + timedelta(seconds=1))
    assert (quote.fee, quote.rule_version) == (Decimal("3.00"), 2)
    rules = client.get("/admin/fee-rules", headers=ADMIN).json()
    assert {r["version"] for r in rules if r["service_id"] == str(ELECTROCO_SERVICE_ID)} == {1, 2}
    assert audited(db_session, "FEE_RULE_ADDED") == 1


def test_a_bad_fee_rule_is_refused(client):
    answer = client.post("/admin/fee-rules", headers=ADMIN, json={
        "service_id": str(ELECTROCO_SERVICE_ID), "strategy_type": "MAGIC", "parameters": {},
        "reason": "x"})
    assert answer.status_code == 422


def test_promotion_created_then_ended(client, db_session):
    now = datetime.now(UTC)
    answer = client.post("/admin/promotions", headers=ADMIN, json={
        "biller_code": "AQUACO", "start_at": (now - timedelta(hours=1)).isoformat(),
        "end_at": (now + timedelta(days=1)).isoformat(), "reason": "Water week"})
    assert answer.status_code == 201, answer.text
    promotion_id = answer.json()["id"]
    ended = client.patch(f"/admin/promotions/{promotion_id}", headers=ADMIN,
                         json={"active": False, "reason": "Ended early"})
    assert (ended.status_code, ended.json()["active"]) == (200, False)
    assert audited(db_session, "PROMOTION_ADDED") == 1
    assert audited(db_session, "PROMOTION_CHANGED") == 1


def test_promotion_must_end_after_it_starts(client):
    now = datetime.now(UTC)
    answer = client.post("/admin/promotions", headers=ADMIN, json={
        "biller_code": "AQUACO", "start_at": now.isoformat(),
        "end_at": (now - timedelta(hours=1)).isoformat(), "reason": "x"})
    assert answer.status_code == 422
