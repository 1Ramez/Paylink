"""Admin catalog use cases (FR-6, US-15): every change is audited in the same transaction."""
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.biller_catalog.api import (
    BillerCodeTaken,
    BillerNotFound,
    ServiceCodeTaken,
    ServiceNotFound,
)
from paylink.modules.biller_catalog.application.admin import (
    AddBiller,
    AddService,
    InvalidCatalogData,
    NewService,
    UpdateBiller,
    UpdateService,
)
from paylink.modules.biller_catalog.domain.entities import InputField
from paylink.modules.biller_catalog.domain.seed import ELECTROCO_BILLER_ID, ELECTROCO_SERVICE_ID
from tests.fakes.audit import FakeAdminAudit
from tests.fakes.catalog import InMemoryBillerRepository

GAS = NewService(
    code="GAS_BILL", name="Gas bill", category="WATER",
    min_amount=Decimal("10"), max_amount=Decimal("500"),
    input_fields=(InputField("customer_code", "Customer code", r"G[0-9]{5}"),),
)


@pytest.fixture
def repo():
    return InMemoryBillerRepository()


@pytest.fixture
def audit():
    return FakeAdminAudit()


def test_add_biller_saves_and_audits(repo, audit):
    biller = AddBiller(repo, audit).execute("GASCO", "GasCo")
    assert repo.get_by_code("GASCO") == biller
    assert biller.active and biller.services == []
    assert audit.records == [("BILLER_ADDED", "Admin added biller GASCO", "biller", biller.id)]


def test_add_biller_refuses_a_taken_code(repo, audit):
    with pytest.raises(BillerCodeTaken):
        AddBiller(repo, audit).execute("ELECTROCO", "Another")
    assert audit.records == []


def test_bad_code_is_a_400_not_a_crash(repo, audit):
    with pytest.raises(InvalidCatalogData) as err:
        AddBiller(repo, audit).execute("gas co", "GasCo")
    assert err.value.http_status == 400


def test_disable_biller_keeps_configuration(repo, audit):
    biller = UpdateBiller(repo, audit).execute(ELECTROCO_BILLER_ID, active=False)
    assert biller.active is False
    assert [s.id for s in repo.get(ELECTROCO_BILLER_ID).services] == [ELECTROCO_SERVICE_ID]
    assert audit.actions == ["BILLER_DISABLED"]


def test_rename_and_enable_are_audited_separately(repo, audit):
    UpdateBiller(repo, audit).execute(ELECTROCO_BILLER_ID, active=False)
    UpdateBiller(repo, audit).execute(ELECTROCO_BILLER_ID, name="ElectroCo Egypt", active=True)
    assert repo.get(ELECTROCO_BILLER_ID).name == "ElectroCo Egypt"
    assert audit.actions == ["BILLER_DISABLED", "BILLER_UPDATED", "BILLER_ENABLED"]


def test_update_unknown_biller(repo, audit):
    with pytest.raises(BillerNotFound):
        UpdateBiller(repo, audit).execute(uuid4(), name="x")


def test_add_service_to_a_biller(repo, audit):
    biller = AddBiller(repo, audit).execute("GASCO", "GasCo")
    service = AddService(repo, audit).execute(biller.id, GAS)
    saved = repo.get(biller.id).services
    assert saved == [service]
    assert service.min_amount == Decimal("10.00")
    assert audit.actions == ["BILLER_ADDED", "SERVICE_ADDED"]


def test_add_service_refuses_duplicate_code(repo, audit):
    biller = AddBiller(repo, audit).execute("GASCO", "GasCo")
    AddService(repo, audit).execute(biller.id, GAS)
    with pytest.raises(ServiceCodeTaken):
        AddService(repo, audit).execute(biller.id, GAS)


def test_add_service_with_min_above_max_is_invalid(repo, audit):
    bad = NewService(**{**GAS.__dict__, "min_amount": Decimal("600")})
    with pytest.raises(InvalidCatalogData):
        AddService(repo, audit).execute(ELECTROCO_BILLER_ID, bad)


def test_update_service_changes_only_given_values(repo, audit):
    service = UpdateService(repo, audit).execute(
        ELECTROCO_SERVICE_ID, max_amount=Decimal("8000"), active=False
    )
    assert (service.max_amount, service.active, service.name) == (
        Decimal("8000.00"), False, "Electricity bill"
    )
    assert audit.actions == ["SERVICE_DISABLED", "SERVICE_UPDATED"]


def test_update_service_replaces_input_fields(repo, audit):
    fields = (InputField("meter_number", "Meter", r"[0-9]{10}"),)
    service = UpdateService(repo, audit).execute(ELECTROCO_SERVICE_ID, input_fields=fields)
    assert repo.get(ELECTROCO_BILLER_ID).services[0].input_fields == fields
    assert service.input_fields == fields


def test_update_unknown_service(repo, audit):
    with pytest.raises(ServiceNotFound):
        UpdateService(repo, audit).execute(uuid4(), name="x")


def test_a_failing_audit_write_fails_the_use_case(repo):
    with pytest.raises(RuntimeError):
        AddBiller(repo, FakeAdminAudit(fail=True)).execute("GASCO", "GasCo")
